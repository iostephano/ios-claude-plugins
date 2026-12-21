"""MCP server entry point for ondevice-lab. Tools are registered here."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from ondevice_lab import tools
from ondevice_lab.environment import collect_environment
from ondevice_lab.runner import ToolFailure

mcp = FastMCP("ondevice-lab")


@mcp.tool(
    name="check_environment",
    title="Check the Core ML environment",
    annotations=ToolAnnotations(
        title="Check the Core ML environment",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def check_environment() -> dict[str, Any]:
    """Report the macOS, Xcode, uv and ML-environment versions on this Mac and list what is missing.

    Reads only. The configured ml_python interpreter is asked for its package versions and nothing else.
    Every problem comes with the exact command to fix it.
    """
    return collect_environment()


def configured_ml_python() -> str:
    return os.environ.get("ONDEVICE_LAB_ML_PYTHON", "")


@mcp.tool(
    name="inspect_model",
    title="Inspect a Core ML model",
    annotations=ToolAnnotations(
        title="Inspect a Core ML model",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def inspect_model(
    model_path: Annotated[str, Field(description="Path to a .mlpackage folder.")],
) -> dict[str, Any]:
    """Read a .mlpackage and report its inputs, outputs, shapes, data types, size on disk and minimum iOS version.

    Reads only. Needs the ML environment set in ml_python.
    """
    try:
        return tools.inspect_model(model_path, Path.cwd(), configured_ml_python())
    except ToolFailure as failure:
        raise ToolError(str(failure)) from None


@mcp.tool(
    name="convert_coreml",
    title="Convert a PyTorch model to Core ML",
    annotations=ToolAnnotations(
        title="Convert a PyTorch model to Core ML",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
def convert_coreml(
    model_file: Annotated[str, Field(description="Path to a .py file that defines build_model(), a function returning a torch.nn.Module. The file is executed on this Mac.")],
    input_shape: Annotated[list[int], Field(description="Shape of one example input, for example [1, 3, 224, 224].")],
    checkpoint: Annotated[str | None, Field(description="Optional weights file saved with torch.save(model.state_dict(), path). Loaded with weights_only=True.")] = None,
    input_name: Annotated[str, Field(description="Name of the Core ML input.")] = "input",
    output_dir: Annotated[str | None, Field(description="Folder for the result. Defaults to ./ondevice-lab-output in the current project.")] = None,
    name: Annotated[str | None, Field(description="File name without extension. Defaults to the name of model_file.")] = None,
    route: Annotated[Literal["auto", "export", "trace"], Field(description="auto tries torch.export first and falls back to torch.jit.trace.")] = "auto",
    minimum_ios: Annotated[int, Field(description="Minimum iOS version the model must run on, from 15 to 26.", ge=15, le=26)] = 16,
    precision: Annotated[Literal["float32", "float16"], Field(description="Compute precision. float32 is the reference for later comparisons.")] = "float32",
) -> dict[str, Any]:
    """Convert a PyTorch model to a Core ML ML Program (.mlpackage).

    Writes a new file in the output folder and never overwrites an existing one: if the name is taken, a number is added.
    Runs model_file on this Mac, so only use files you trust. Needs the ML environment set in ml_python.
    """
    try:
        return tools.convert_model(
            model_file,
            input_shape,
            cwd=Path.cwd(),
            ml_python=configured_ml_python(),
            checkpoint=checkpoint,
            input_name=input_name,
            output_dir=output_dir,
            name=name,
            route=route,
            minimum_ios=minimum_ios,
            precision=precision,
        )
    except ToolFailure as failure:
        raise ToolError(str(failure)) from None


@mcp.tool(
    name="compress_model",
    title="Compress a Core ML model",
    annotations=ToolAnnotations(
        title="Compress a Core ML model",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
def compress_model(
    model_path: Annotated[str, Field(description="Path to a float32 .mlpackage made by convert_coreml with minimum_ios 16 or higher.")],
    variants: Annotated[
        list[Literal["int8", "palette8", "palette6", "palette4"]] | None,
        Field(description="Variants to create. Defaults to int8, palette6 and palette4. fp16 comes from convert_coreml with precision float16."),
    ] = None,
    output_dir: Annotated[str | None, Field(description="Folder for the results. Defaults to ./ondevice-lab-output in the current project.")] = None,
) -> dict[str, Any]:
    """Create smaller variants of a Core ML model: int8 weights or palettized weights (8, 6 or 4 bits).

    Writes new files named after the source and the variant, never overwrites, and reports each variant's size
    against the source. A variant that fails is reported without stopping the others. Compressed variants must be
    checked with verify_numerics before they are used.
    """
    try:
        return tools.compress_model(model_path, Path.cwd(), configured_ml_python(), variants=variants, output_dir=output_dir)
    except ToolFailure as failure:
        raise ToolError(str(failure)) from None


@mcp.tool(
    name="verify_numerics",
    title="Check Core ML outputs against PyTorch",
    annotations=ToolAnnotations(
        title="Check Core ML outputs against PyTorch",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def verify_numerics(
    model_file: Annotated[str, Field(description="The same .py file used for convert_coreml. build_model() must return the same weights every time (load a checkpoint or set a seed). The file is executed on this Mac.")],
    input_shape: Annotated[list[int], Field(description="Shape of one input, the same as in convert_coreml.")],
    model_paths: Annotated[list[str], Field(description="The .mlpackage variants to check, up to 8.")],
    checkpoint: Annotated[str | None, Field(description="Optional weights file, the same as in convert_coreml.")] = None,
    samples: Annotated[int, Field(description="Number of random inputs, from 1 to 64.", ge=1, le=64)] = 8,
    seed: Annotated[int, Field(description="Seed for the random inputs.", ge=0)] = 0,
    min_top1: Annotated[float, Field(description="Minimum share of inputs where the largest output matches PyTorch's.", ge=0, le=1)] = 0.99,
    compute_units: Annotated[Literal["cpu_only", "all"], Field(description="cpu_only gives the reference numbers. all also uses the GPU and Neural Engine, which can differ more.")] = "cpu_only",
) -> dict[str, Any]:
    """Run the PyTorch model and each Core ML variant on the same random inputs and compare the outputs.

    Reports the largest and mean absolute difference and the top-1 agreement per variant, and whether it meets min_top1.
    A variant that does not meet it must not be recommended. Writes no files, but it executes model_file (and its build_model()) on this Mac, so it is not read-only.
    """
    try:
        return tools.verify_numerics(
            model_file,
            input_shape,
            model_paths,
            Path.cwd(),
            configured_ml_python(),
            checkpoint=checkpoint,
            samples=samples,
            seed=seed,
            min_top1=min_top1,
            compute_units=compute_units,
        )
    except ToolFailure as failure:
        raise ToolError(str(failure)) from None


@mcp.tool(
    name="benchmark_model",
    title="Measure Core ML latency on this Mac",
    annotations=ToolAnnotations(
        title="Measure Core ML latency on this Mac",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def benchmark_model(
    model_paths: Annotated[list[str], Field(description="The .mlpackage variants to measure, up to 8. Inputs must have a fixed shape.")],
    compute_units: Annotated[
        list[Literal["cpu_only", "cpu_and_gpu", "cpu_and_ne", "all"]] | None,
        Field(description="Compute units to measure. Defaults to all four."),
    ] = None,
    warmup: Annotated[int, Field(description="Predictions before measuring, from 0 to 100.", ge=0, le=100)] = 10,
    runs: Annotated[int, Field(description="Measured predictions per compute unit, from 5 to 1000.", ge=5, le=1000)] = 100,
    seed: Annotated[int, Field(description="Seed for the random input values.", ge=0)] = 0,
    max_seconds_per_unit: Annotated[int, Field(description="Stops measuring a compute unit after this many seconds, keeping the runs done so far.", ge=5, le=300)] = 60,
) -> dict[str, Any]:
    """Measure prediction latency of each Core ML variant on this Mac, per compute unit.

    Reports load time, first prediction, and the median, 90th percentile, minimum, mean and standard deviation of
    the measured runs, and which unit was fastest. Reads only. These are Mac numbers, not iPhone numbers.
    """
    try:
        return tools.benchmark_model(
            model_paths,
            Path.cwd(),
            configured_ml_python(),
            compute_units=compute_units,
            warmup=warmup,
            runs=runs,
            seed=seed,
            max_seconds_per_unit=max_seconds_per_unit,
        )
    except ToolFailure as failure:
        raise ToolError(str(failure)) from None


@mcp.tool(
    name="generate_swift_wrapper",
    title="Generate a Swift wrapper for a Core ML model",
    annotations=ToolAnnotations(
        title="Generate a Swift wrapper for a Core ML model",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
def generate_swift_wrapper(
    model_path: Annotated[str, Field(description="The .mlpackage folder to wrap. Inputs must be fixed-shape Float32 multi-arrays.")],
    type_name: Annotated[str | None, Field(description="Swift type name, such as ImageClassifier. Defaults to the package name in CamelCase.")] = None,
    output_dir: Annotated[str | None, Field(description="Folder for the new .swift file. Defaults to ./ondevice-lab-output.")] = None,
    preprocessing_note: Annotated[
        str | None,
        Field(description="One plain ASCII sentence about the preprocessing the model expects, for example the normalization used. It is written into a comment."),
    ] = None,
) -> dict[str, Any]:
    """Create a Swift 6 file that loads a Core ML package once and predicts off the main thread.

    The file holds a small protocol (input to output), an actor that implements it, Sendable input and output
    types, and an error enum. It is a new file and never overwrites another. Check it with the compiler in your app.
    """
    try:
        return tools.generate_swift_wrapper(
            model_path,
            Path.cwd(),
            configured_ml_python(),
            type_name=type_name,
            output_dir=output_dir,
            preprocessing_note=preprocessing_note,
        )
    except ToolFailure as failure:
        raise ToolError(str(failure)) from None


def main() -> None:
    mcp.run(transport="stdio")
