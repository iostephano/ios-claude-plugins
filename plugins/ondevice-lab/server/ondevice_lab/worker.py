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
    inputs = [ct.TensorType(name=request["input_name"], shape=example.shape)]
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


HANDLERS = {"inspect": inspect, "convert": convert}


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
