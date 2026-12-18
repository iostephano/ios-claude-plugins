"""Tool logic: validates the request, picks safe paths and runs the worker in the ML environment."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ondevice_lab import paths
from ondevice_lab.runner import ToolFailure, call_worker, require_ml_python

Call = Callable[..., dict[str, Any]]

ROUTES = ("auto", "export", "trace")
PRECISIONS = ("float32", "float16")
MIN_IOS, MAX_IOS = 15, 26
MAX_RANK = 6
MAX_ELEMENTS = 50_000_000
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
