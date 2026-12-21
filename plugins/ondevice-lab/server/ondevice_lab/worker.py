"""Worker that runs inside the user's ML environment (torch and coremltools).

It is started as a script by the server, never imported, so it uses only the standard library
plus torch and coremltools. The request arrives as JSON on stdin. The answer is one JSON line
on the real stdout. Anything the user's model code prints is redirected to stderr.
"""

import importlib.util
import json
import os
import sys
import time
from pathlib import Path


SINGLE_VALUE_TOLERANCE = 0.01


class WorkerError(Exception):
    def __init__(self, stage, message, hint=""):
        super().__init__(message)
        self.stage = stage
        self.message = message
        self.hint = hint


def import_ml():
    try:
        import torch
    except Exception as error:
        raise WorkerError("environment", f"torch could not be imported ({type(error).__name__}).", "Run check_environment.") from None
    try:
        import coremltools as ct
    except Exception as error:
        raise WorkerError("environment", f"coremltools could not be imported ({type(error).__name__}).", "Run check_environment.") from None
    return torch, ct


def target_names(ct):
    return {getattr(ct.target, name).value: name for name in dir(ct.target) if name.startswith("iOS")}


def folder_size(path):
    return sum(item.stat().st_size for item in Path(path).rglob("*") if item.is_file())


def describe_feature(ct, feature):
    kind = feature.type.WhichOneof("Type")
    info = {"name": feature.name, "kind": kind}
    if kind == "multiArrayType":
        array = feature.type.multiArrayType
        info["dtype"] = ct.proto.FeatureTypes_pb2.ArrayFeatureType.ArrayDataType.Name(array.dataType)
        info["shape"] = list(array.shape)
        ranges = [[r.lowerBound, r.upperBound] for r in array.shapeRange.sizeRanges]
        if ranges:
            info["shape_range"] = ranges
    elif kind == "imageType":
        image = feature.type.imageType
        info["width"] = image.width
        info["height"] = image.height
        info["color_space"] = ct.proto.FeatureTypes_pb2.ImageFeatureType.ColorSpace.Name(image.colorSpace)
    return info


def inspect(request):
    _, ct = import_ml()
    path = request["model_path"]
    try:
        model = ct.models.MLModel(path, skip_model_load=True)
        spec = model.get_spec()
    except Exception as error:
        raise WorkerError("inspect", f"The model could not be read ({type(error).__name__}: {str(error)[:200]}).", "Check that the folder is a complete .mlpackage.") from None
    version = spec.specificationVersion
    names = target_names(ct)
    return {
        "model_path": path,
        "model_type": spec.WhichOneof("Type"),
        "specification_version": version,
        "minimum_ios": names.get(version, f"unknown (specification version {version})"),
        "inputs": [describe_feature(ct, f) for f in spec.description.input],
        "outputs": [describe_feature(ct, f) for f in spec.description.output],
        "size_bytes": folder_size(path),
    }


def load_model(torch, request):
    path = Path(request["model_file"])
    spec = importlib.util.spec_from_file_location("ondevice_lab_user_model", path)
    module = importlib.util.module_from_spec(spec)
    # torch.export looks classes up by module name, so a model file that defines its own nn.Module
    # classes only converts when the module is registered under the name used above.
    sys.modules["ondevice_lab_user_model"] = module
    # The model file may import helper files that sit next to it.
    folder = str(path.resolve().parent)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    try:
        spec.loader.exec_module(module)
    except Exception as error:
        raise WorkerError("load_model", f"Running {path.name} failed: {type(error).__name__}: {str(error)[:300]}", "Fix the error in the model file first.") from None
    build = getattr(module, "build_model", None)
    if not callable(build):
        raise WorkerError("load_model", f"{path.name} has no build_model function.", "Define build_model() so that it returns a torch.nn.Module.")
    try:
        model = build()
    except Exception as error:
        raise WorkerError("load_model", f"build_model() failed: {type(error).__name__}: {str(error)[:300]}", "Fix build_model() first.") from None
    if not isinstance(model, torch.nn.Module):
        raise WorkerError("load_model", f"build_model() returned {type(model).__name__}, not a torch.nn.Module.", "Return the model itself, not a function or a dict.")

    checkpoint = request.get("checkpoint")
    if checkpoint:
        try:
            state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        except Exception as error:
            raise WorkerError(
                "checkpoint",
                f"The checkpoint could not be loaded ({type(error).__name__}: {str(error)[:200]}).",
                "Only plain weight files are accepted, saved with torch.save(model.state_dict(), path). They are loaded with weights_only=True.",
            ) from None
        if isinstance(state, dict) and isinstance(state.get("state_dict"), dict):
            state = state["state_dict"]
        try:
            model.load_state_dict(state)
        except Exception as error:
            raise WorkerError("checkpoint", f"The weights do not match the model ({type(error).__name__}: {str(error)[:300]}).", "Check that the checkpoint was saved from this model.") from None
    return model.eval()


def convert(request):
    torch, ct = import_ml()
    names = target_names(ct)
    target = getattr(ct.target, f"iOS{request['minimum_ios']}", None)
    if target is None:
        raise WorkerError("convert", f"iOS {request['minimum_ios']} is not a supported deployment target.", "Use one of: " + ", ".join(sorted(names.values())))

    started = time.time()
    model = load_model(torch, request)
    shape = request["input_shape"]
    torch.manual_seed(0)
    example = torch.randn(*shape)
    try:
        with torch.no_grad():
            output = model(example)
    except Exception as error:
        raise WorkerError("forward", f"The model failed on an input of shape {shape} ({type(error).__name__}: {str(error)[:300]}).", "Check input_shape against what the model's forward expects.") from None
    if not isinstance(output, torch.Tensor):
        raise WorkerError("forward", f"The model returns {type(output).__name__}. Only models that return a single tensor are supported.", "Wrap the model so that forward returns one tensor.")

    precision = ct.precision.FLOAT16 if request["precision"] == "float16" else ct.precision.FLOAT32
    import numpy as np

    # Always accept Float32. With float16 compute and iOS 16 or later, coremltools would otherwise make the
    # input Float16, which most callers (and the generated Swift wrapper) do not use.
    inputs = [ct.TensorType(name=request["input_name"], shape=example.shape, dtype=np.float32)]
    route = request["route"]
    notes = []

    def run(kind):
        if kind == "export":
            program = torch.export.export(model, (example,)).run_decompositions({})
        else:
            program = torch.jit.trace(model, example)
        return ct.convert(program, inputs=inputs, convert_to="mlprogram", minimum_deployment_target=target, compute_precision=precision)

    attempts = ["export", "trace"] if route == "auto" else [route]
    converted, used, failures = None, None, []
    for kind in attempts:
        if kind == "export" and not hasattr(torch, "export"):
            failures.append("torch.export is not available in this torch")
            continue
        if kind == "trace" and not hasattr(torch.jit, "trace"):
            failures.append("torch.jit.trace is not available in this torch")
            continue
        try:
            converted, used = run(kind), kind
            break
        except Exception as error:
            failures.append(f"{kind}: {type(error).__name__}: {str(error)[:200]}")
    if converted is None:
        raise WorkerError("convert", "The conversion failed. " + " | ".join(failures), "Try route='auto', or the other route, or simplify the model." if route != "auto" else "Simplify the model, or check it with the torch version listed by check_environment.")
    if route == "auto" and failures:
        notes.append("The torch.export route failed, so torch.jit.trace was used instead: " + failures[0])

    destination = request["output_path"]
    if os.path.lexists(destination):
        raise WorkerError("save", f"{destination} already exists and is never overwritten.", "Choose another name or output folder.")
    converted.short_description = "Converted from PyTorch with ondevice-lab"
    converted.save(destination)

    return {
        "output_path": destination,
        "route_used": used,
        "precision": request["precision"],
        "minimum_ios": names.get(target.value, f"iOS{request['minimum_ios']}"),
        "size_bytes": folder_size(destination),
        "convert_seconds": round(time.time() - started, 2),
        "torch": torch.__version__,
        "coremltools": ct.__version__,
        "notes": notes,
    }


COMPRESSION_MIN_SPEC_VERSION = 7  # iOS 16: the first target that can hold compressed weights


def variant_config(cto, variant):
    if variant == "int8":
        return cto.linear_quantize_weights, cto.OpLinearQuantizerConfig(mode="linear_symmetric", dtype="int8")
    bits = int(variant.removeprefix("palette"))
    return cto.palettize_weights, cto.OpPalettizerConfig(mode="kmeans", nbits=bits)


def compress(request):
    _, ct = import_ml()
    cto = ct.optimize.coreml
    source = request["model_path"]
    try:
        model = ct.models.MLModel(source)
    except Exception as error:
        raise WorkerError("compress", f"The model could not be read ({type(error).__name__}: {str(error)[:200]}).", "Check that the folder is a complete .mlpackage.") from None
    version = model.get_spec().specificationVersion
    if version < COMPRESSION_MIN_SPEC_VERSION:
        raise WorkerError("compress", "Compressed weights need a minimum iOS version of 16 or higher.", "Convert the model again with minimum_ios 16 or higher.")

    results = []
    for variant, destination in request["output_paths"].items():
        entry = {"variant": variant}
        try:
            if os.path.lexists(destination):
                raise FileExistsError(f"{destination} already exists and is never overwritten")
            apply, op_config = variant_config(cto, variant)
            compressed = apply(model, cto.OptimizationConfig(global_config=op_config))
            compressed.short_description = f"Compressed ({variant}) with ondevice-lab"
            compressed.save(destination)
            entry.update({"ok": True, "output_path": destination, "size_bytes": folder_size(destination)})
        except Exception as error:
            entry.update({"ok": False, "error": f"{type(error).__name__}: {str(error)[:300]}"})
        results.append(entry)
    if not any(entry["ok"] for entry in results):
        raise WorkerError("compress", "No variant could be created. " + " | ".join(f"{e['variant']}: {e['error']}" for e in results), "Check the coremltools version with check_environment. Palettization needs scikit-learn.")
    return {"source": source, "variants": results, "coremltools": ct.__version__}


def verify(request):
    torch, ct = import_ml()
    import numpy as np

    model = load_model(torch, request)
    torch.manual_seed(request["seed"])
    inputs = [torch.randn(*request["input_shape"]) for _ in range(request["samples"])]
    try:
        with torch.no_grad():
            references = [model(x) for x in inputs]
    except Exception as error:
        raise WorkerError("forward", f"The model failed on an input of shape {request['input_shape']} ({type(error).__name__}: {str(error)[:300]}).", "Check input_shape against what the model's forward expects.") from None
    if not all(isinstance(r, torch.Tensor) for r in references):
        raise WorkerError("forward", "The model must return a single tensor.", "Wrap the model so that forward returns one tensor.")
    reference_values = [r.detach().numpy().astype("float64").reshape(-1) for r in references]
    units = ct.ComputeUnit.ALL if request["compute_units"] == "all" else ct.ComputeUnit.CPU_ONLY

    results = []
    for path in request["model_paths"]:
        entry = {"path": path}
        try:
            package = ct.models.MLModel(path, compute_units=units)
            description = package.get_spec().description
            names_in = [f.name for f in description.input]
            names_out = [f.name for f in description.output]
            if len(names_in) != 1 or len(names_out) != 1:
                raise ValueError(f"only models with one input and one output are supported (this one has {len(names_in)} and {len(names_out)})")
            max_abs, max_ref, abs_means, matches = 0.0, 0.0, [], []
            for x, expected in zip(inputs, reference_values):
                got = np.asarray(package.predict({names_in[0]: x.numpy()})[names_out[0]], dtype="float64").reshape(-1)
                if got.size != expected.size:
                    raise ValueError(f"the model returns {got.size} values but PyTorch returned {expected.size}")
                difference = np.abs(got - expected)
                max_abs = max(max_abs, float(difference.max()))
                max_ref = max(max_ref, float(np.abs(expected).max()))
                abs_means.append(float(difference.mean()))
                if expected.size >= 2:
                    matches.append(bool(got.argmax() == expected.argmax()))
            top1 = sum(matches) / len(matches) if matches else None
            entry.update(
                {
                    "ok": True,
                    "max_abs_diff": max_abs,
                    "mean_abs_diff": sum(abs_means) / len(abs_means),
                    "top1_agreement": top1,
                    "passes": (max_abs <= SINGLE_VALUE_TOLERANCE * max(max_ref, 1.0)) if top1 is None else top1 >= request["min_top1"],
                }
            )
            if top1 is None:
                entry["note"] = f"The output has a single value, so top-1 agreement does not apply. It passes when the largest difference is at most {SINGLE_VALUE_TOLERANCE:g} times the larger of the reference value and 1."
        except Exception as error:
            entry.update({"ok": False, "passes": False, "error": f"{type(error).__name__}: {str(error)[:300]}"})
        results.append(entry)
    return {
        "variants": results,
        "samples": request["samples"],
        "seed": request["seed"],
        "min_top1": request["min_top1"],
        "compute_units": request["compute_units"],
        "all_pass": all(entry["passes"] for entry in results),
        "torch": torch.__version__,
        "coremltools": ct.__version__,
    }


UNIT_NAMES = {"cpu_only": "CPU_ONLY", "cpu_and_gpu": "CPU_AND_GPU", "cpu_and_ne": "CPU_AND_NE", "all": "ALL"}
ARRAY_DTYPES = {"FLOAT16": "float16", "FLOAT32": "float32", "DOUBLE": "float64", "INT32": "int32"}


def percentile(sorted_values, fraction):
    """Linear interpolation between the closest ranks. ``sorted_values`` must be sorted and not empty."""
    position = (len(sorted_values) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)


def summarize(times_ms):
    ordered = sorted(times_ms)
    count = len(ordered)
    mean = sum(ordered) / count
    variance = sum((value - mean) ** 2 for value in ordered) / (count - 1) if count > 1 else 0.0
    return {
        "runs": count,
        "median_ms": round(percentile(ordered, 0.5), 4),
        "p90_ms": round(percentile(ordered, 0.9), 4),
        "min_ms": round(ordered[0], 4),
        "mean_ms": round(mean, 4),
        "stdev_ms": round(variance ** 0.5, 4),
    }


def benchmark_inputs(ct, description, seed):
    import numpy as np

    generator = np.random.default_rng(seed)
    feed = {}
    for feature in description.input:
        kind = feature.type.WhichOneof("Type")
        if kind != "multiArrayType":
            raise ValueError(f"input '{feature.name}' is an {kind}; only multi-array inputs are supported")
        array = feature.type.multiArrayType
        shape = list(array.shape)
        if not shape or any(dim <= 0 for dim in shape) or len(array.shapeRange.sizeRanges) > 0:
            raise ValueError(f"input '{feature.name}' has a flexible shape; only fixed shapes are supported")
        dtype = ARRAY_DTYPES.get(ct.proto.FeatureTypes_pb2.ArrayFeatureType.ArrayDataType.Name(array.dataType))
        if dtype is None:
            raise ValueError(f"input '{feature.name}' has an unsupported data type")
        feed[feature.name] = generator.standard_normal(shape).astype(dtype)
    return feed


def measure_unit(ct, path, unit, request):
    units = getattr(ct.ComputeUnit, UNIT_NAMES[unit])
    started = time.perf_counter()
    package = ct.models.MLModel(path, compute_units=units)
    load_ms = (time.perf_counter() - started) * 1000
    feed = benchmark_inputs(ct, package.get_spec().description, request["seed"])
    started = time.perf_counter()
    package.predict(feed)
    first_ms = (time.perf_counter() - started) * 1000
    for _ in range(request["warmup"]):
        package.predict(feed)
    times, budget_end = [], time.perf_counter() + request["max_seconds_per_unit"]
    for _ in range(request["runs"]):
        started = time.perf_counter()
        package.predict(feed)
        times.append((time.perf_counter() - started) * 1000)
        if time.perf_counter() > budget_end and len(times) >= MIN_RUNS:
            break
    entry = {"ok": True, "load_ms": round(load_ms, 2), "first_predict_ms": round(first_ms, 3), **summarize(times)}
    entry["truncated"] = len(times) < request["runs"]
    return entry


MIN_RUNS = 5


def benchmark(request):
    import platform

    _, ct = import_ml()
    results = []
    for path in request["model_paths"]:
        entry = {"path": path, "units": {}}
        for unit in request["compute_units"]:
            try:
                entry["units"][unit] = measure_unit(ct, path, unit, request)
            except Exception as error:
                entry["units"][unit] = {"ok": False, "error": f"{type(error).__name__}: {str(error)[:300]}"}
        working = {name: data["median_ms"] for name, data in entry["units"].items() if data["ok"]}
        entry["fastest_unit"] = min(working, key=working.get) if working else None
        results.append(entry)
    if not any(unit["ok"] for entry in results for unit in entry["units"].values()):
        errors = " | ".join(f"{Path(e['path']).name} {name}: {u['error']}" for e in results for name, u in e["units"].items())
        raise WorkerError("benchmark", "No measurement could be made. " + errors[:600], "Check that the folder is a complete .mlpackage and that this is a Mac.")
    return {
        "models": results,
        "settings": {key: request[key] for key in ("compute_units", "warmup", "runs", "seed", "max_seconds_per_unit")},
        "machine": {"macos": platform.mac_ver()[0] or None, "arch": platform.machine()},
        "coremltools": ct.__version__,
    }


HANDLERS = {"inspect": inspect, "convert": convert, "compress": compress, "verify": verify, "benchmark": benchmark}


def main():
    real_stdout = sys.stdout
    sys.stdout = sys.stderr
    try:
        command = sys.argv[1] if len(sys.argv) > 1 else ""
        if command not in HANDLERS:
            raise WorkerError("worker", f"Unknown command '{command}'.")
        result = {"ok": True, **HANDLERS[command](json.load(sys.stdin))}
    except WorkerError as error:
        result = {"ok": False, "stage": error.stage, "message": error.message, "hint": error.hint}
    except Exception as error:
        result = {"ok": False, "stage": "unexpected", "message": f"{type(error).__name__}: {str(error)[:300]}", "hint": "This is a bug in the plugin. Please open an issue."}
    real_stdout.write(json.dumps(result) + "\n")
    real_stdout.flush()


if __name__ == "__main__":
    main()
