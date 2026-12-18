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


def main() -> None:
    mcp.run(transport="stdio")
