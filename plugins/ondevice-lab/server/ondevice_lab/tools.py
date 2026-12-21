"""Tool logic: validates the request, picks safe paths and runs the worker in the ML environment."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ondevice_lab import paths, swift
from ondevice_lab.runner import DEFAULT_TIMEOUT_SECONDS, ToolFailure, call_worker, require_ml_python

Call = Callable[..., dict[str, Any]]

ROUTES = ("auto", "export", "trace")
PRECISIONS = ("float32", "float16")
MIN_IOS, MAX_IOS = 15, 26
MAX_RANK = 6
MAX_ELEMENTS = 50_000_000
VARIANTS = ("int8", "palette8", "palette6", "palette4")
DEFAULT_VARIANTS = ("int8", "palette6", "palette4")
COMPUTE_UNITS = ("cpu_only", "all")
BENCHMARK_UNITS = ("cpu_only", "cpu_and_gpu", "cpu_and_ne", "all")
MAX_PACKAGES = 8
MAX_SAMPLES = 64
EXECUTION_NOTE = "The model file was executed on this Mac to build the model. Only convert model files you trust."


def _megabytes(size_bytes: int) -> float:
    return round(size_bytes / 1_000_000, 3)


def _guard(action: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return action()
    except paths.PathProblem as problem:
        raise ToolFailure(str(problem)) from None


def validate_input_shape(shape: list[int]) -> list[int]:
    if not shape or len(shape) > MAX_RANK:
        raise ToolFailure(f"input_shape needs between 1 and {MAX_RANK} dimensions, for example [1, 3, 224, 224].")
    if any(isinstance(dim, bool) or not isinstance(dim, int) or dim < 1 for dim in shape):
        raise ToolFailure("input_shape must hold whole numbers of at least 1, for example [1, 3, 224, 224].")
    if math.prod(shape) > MAX_ELEMENTS:
        raise ToolFailure(f"input_shape holds more than {MAX_ELEMENTS:,} values, which is too large for the example input.")
    return list(shape)


def inspect_model(model_path: str, cwd: Path, ml_python: str, call: Call = call_worker) -> dict[str, Any]:
    def action() -> dict[str, Any]:
        package = paths.resolve_package(model_path, cwd)
        interpreter = require_ml_python(ml_python)
        result = call(interpreter, "inspect", {"model_path": str(package)})
        result["size_mb"] = _megabytes(result["size_bytes"])
        return result

    return _guard(action)


def default_name(model_file: Path) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "-", model_file.stem).strip(".-_") or "model"
    return cleaned[:64]


def convert_model(
    model_file: str,
    input_shape: list[int],
    cwd: Path,
    ml_python: str,
    checkpoint: str | None = None,
    input_name: str = "input",
    output_dir: str | None = None,
    name: str | None = None,
    route: str = "auto",
    minimum_ios: int = 16,
    precision: str = "float32",
    call: Call = call_worker,
) -> dict[str, Any]:
    def action() -> dict[str, Any]:
        if route not in ROUTES:
            raise ToolFailure(f"route must be one of: {', '.join(ROUTES)}.")
        if precision not in PRECISIONS:
            raise ToolFailure(f"precision must be one of: {', '.join(PRECISIONS)}.")
        if not MIN_IOS <= minimum_ios <= MAX_IOS:
            raise ToolFailure(f"minimum_ios must be between {MIN_IOS} and {MAX_IOS}.")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", input_name):
            raise ToolFailure("input_name must be a plain identifier such as 'input' or 'image'.")
        shape = validate_input_shape(input_shape)
        source = paths.resolve_input_file(model_file, cwd, ".py", "model_file")
        weights = paths.resolve_input_file(checkpoint, cwd, Path(checkpoint).suffix, "checkpoint") if checkpoint else None
        interpreter = require_ml_python(ml_python)
        folder = paths.resolve_output_dir(output_dir, cwd)
        destination = paths.unique_package_path(folder, name if name else default_name(source))

        request = {
            "model_file": str(source),
            "checkpoint": str(weights) if weights else None,
            "input_shape": shape,
            "input_name": input_name,
            "route": route,
            "minimum_ios": minimum_ios,
            "precision": precision,
            "output_path": str(destination),
        }
        result = call(interpreter, "convert", request)
        result["size_mb"] = _megabytes(result["size_bytes"])
        result["notes"] = [*result.get("notes", []), EXECUTION_NOTE]
        return result

    return _guard(action)


def compress_model(
    model_path: str,
    cwd: Path,
    ml_python: str,
    variants: list[str] | None = None,
    output_dir: str | None = None,
    call: Call = call_worker,
) -> dict[str, Any]:
    def action() -> dict[str, Any]:
        chosen = list(dict.fromkeys(variants if variants else DEFAULT_VARIANTS))
        unknown = [name for name in chosen if name not in VARIANTS]
        if unknown:
            raise ToolFailure(f"Unknown variant: {', '.join(unknown)}. Use any of: {', '.join(VARIANTS)}. fp16 comes from convert_coreml with precision float16.")
        package = paths.resolve_package(model_path, cwd)
        interpreter = require_ml_python(ml_python)
        folder = paths.resolve_output_dir(output_dir, cwd)
        stem = package.name.removesuffix(".mlpackage")
        destinations = {name: paths.unique_package_path(folder, f"{stem}-{name}") for name in chosen}

        result = call(interpreter, "compress", {"model_path": str(package), "output_paths": {k: str(v) for k, v in destinations.items()}})
        source_bytes = sum(item.stat().st_size for item in package.rglob("*") if item.is_file())
        result["source_size_mb"] = _megabytes(source_bytes)
        for entry in result["variants"]:
            if entry.get("ok"):
                entry["size_mb"] = _megabytes(entry["size_bytes"])
                entry["size_ratio"] = round(entry["size_bytes"] / source_bytes, 3) if source_bytes else None
        return result

    return _guard(action)


def verify_numerics(
    model_file: str,
    input_shape: list[int],
    model_paths: list[str],
    cwd: Path,
    ml_python: str,
    checkpoint: str | None = None,
    samples: int = 8,
    seed: int = 0,
    min_top1: float = 0.99,
    compute_units: str = "cpu_only",
    call: Call = call_worker,
) -> dict[str, Any]:
    def action() -> dict[str, Any]:
        if not model_paths or len(model_paths) > MAX_PACKAGES:
            raise ToolFailure(f"model_paths needs between 1 and {MAX_PACKAGES} .mlpackage paths.")
        if isinstance(samples, bool) or not 1 <= samples <= MAX_SAMPLES:
            raise ToolFailure(f"samples must be between 1 and {MAX_SAMPLES}.")
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise ToolFailure("seed must be a whole number of 0 or more.")
        if not 0.0 <= min_top1 <= 1.0:
            raise ToolFailure("min_top1 must be between 0 and 1, for example 0.99.")
        if compute_units not in COMPUTE_UNITS:
            raise ToolFailure(f"compute_units must be one of: {', '.join(COMPUTE_UNITS)}.")
        shape = validate_input_shape(input_shape)
        source = paths.resolve_input_file(model_file, cwd, ".py", "model_file")
        weights = paths.resolve_input_file(checkpoint, cwd, Path(checkpoint).suffix, "checkpoint") if checkpoint else None
        packages = [str(paths.resolve_package(raw, cwd)) for raw in model_paths]
        interpreter = require_ml_python(ml_python)

        request = {
            "model_file": str(source),
            "checkpoint": str(weights) if weights else None,
            "input_shape": shape,
            "model_paths": packages,
            "samples": samples,
            "seed": seed,
            "min_top1": min_top1,
            "compute_units": compute_units,
        }
        result = call(interpreter, "verify", request)
        result["notes"] = [
            EXECUTION_NOTE,
            "Inputs are random normal values, so they check that the numbers match PyTorch but not accuracy on your real data.",
        ]
        return result

    return _guard(action)


def benchmark_model(
    model_paths: list[str],
    cwd: Path,
    ml_python: str,
    compute_units: list[str] | None = None,
    warmup: int = 10,
    runs: int = 100,
    seed: int = 0,
    max_seconds_per_unit: int = 60,
    call: Call = call_worker,
) -> dict[str, Any]:
    def action() -> dict[str, Any]:
        if not model_paths or len(model_paths) > MAX_PACKAGES:
            raise ToolFailure(f"model_paths needs between 1 and {MAX_PACKAGES} .mlpackage paths.")
        units = list(dict.fromkeys(compute_units if compute_units else BENCHMARK_UNITS))
        unknown = [name for name in units if name not in BENCHMARK_UNITS]
        if unknown:
            raise ToolFailure(f"Unknown compute unit: {', '.join(unknown)}. Use any of: {', '.join(BENCHMARK_UNITS)}.")
        for label, value, low, high in (("warmup", warmup, 0, 100), ("runs", runs, 5, 1000), ("max_seconds_per_unit", max_seconds_per_unit, 5, 300)):
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ToolFailure(f"{label} must be a whole number between {low} and {high}.")
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise ToolFailure("seed must be a whole number of 0 or more.")
        packages = [paths.resolve_package(raw, cwd) for raw in model_paths]
        interpreter = require_ml_python(ml_python)

        request = {
            "model_paths": [str(package) for package in packages],
            "compute_units": units,
            "warmup": warmup,
            "runs": runs,
            "seed": seed,
            "max_seconds_per_unit": max_seconds_per_unit,
        }
        # Every package runs on every unit for up to max_seconds_per_unit, plus load and warmup time.
        timeout = max(DEFAULT_TIMEOUT_SECONDS, len(packages) * len(units) * (max_seconds_per_unit + 60) + 120)
        result = call(interpreter, "benchmark", request, timeout=timeout)
        sizes = {str(package): sum(item.stat().st_size for item in package.rglob("*") if item.is_file()) for package in packages}
        for entry in result["models"]:
            entry["size_mb"] = _megabytes(sizes.get(entry["path"], 0))
        result["notes"] = [
            "These are latencies on this Mac, not on an iPhone or iPad. Real devices have different chips and thermal limits.",
            "Close other heavy apps while measuring. Compare variants measured in the same session.",
            "A compute unit is a request: Core ML may run some layers elsewhere, so cpu_and_ne is not a guarantee of Neural Engine use.",
        ]
        return result

    return _guard(action)


def generate_swift_wrapper(
    model_path: str,
    cwd: Path,
    ml_python: str,
    type_name: str | None = None,
    output_dir: str | None = None,
    preprocessing_note: str | None = None,
    call: Call = call_worker,
) -> dict[str, Any]:
    def action() -> dict[str, Any]:
        package = paths.resolve_package(model_path, cwd)
        given = bool(type_name and type_name.strip())
        name = type_name.strip() if given else swift.type_name_from(package.stem)
        if not name:
            raise ToolFailure("The package name cannot become a Swift type name. Pass type_name, for example 'ImageClassifier'.")
        interpreter = require_ml_python(ml_python)
        try:
            # Validate everything that does not need the model before running the worker.
            swift.clean_note(preprocessing_note)
            if not swift.TYPE_NAME_RE.fullmatch(name):
                raise swift.WrapperProblem("type_name must start with a capital letter and hold only letters and digits (up to 64).")
            if name == swift.xcode_class_name(package.stem):
                if given:
                    raise swift.WrapperProblem(f"Xcode already generates a class named {name} from this package, so the build would fail with a redeclaration. Pass another type_name, for example {name}Predictor.")
                name += "Predictor"
            folder = paths.resolve_output_dir(output_dir, cwd)
            info = call(interpreter, "inspect", {"model_path": str(package)})
            source = swift.render(info, name, package.stem, preprocessing_note)
        except swift.WrapperProblem as problem:
            raise ToolFailure(str(problem)) from None
        destination = paths.unique_file_path(folder, name, ".swift")
        destination.write_text(source, encoding="utf-8")
        ios, macos = swift.availability(int(re.sub(r"\D", "", str(info.get("minimum_ios", "16"))) or 16))
        return {
            "output_path": str(destination),
            "type_name": name,
            "resource_name": package.stem,
            "protocol_name": f"{name}Predicting",
            "wrapper_requires": f"iOS {ios}, macOS {macos}",
            "inputs": [{"name": item["name"], "shape": item["shape"]} for item in info["inputs"]],
            "outputs": [item["name"] for item in info["outputs"]],
            "notes": [
                f"Add {package.name} to your app target in Xcode. Xcode compiles it, and {name}() finds it in the app bundle by the name '{package.stem}'.",
                "The wrapper does no preprocessing. Give it the same values you used when you checked the model, in row-major order.",
                "The file is new. Nothing existing was changed.",
            ],
        }

    return _guard(action)
