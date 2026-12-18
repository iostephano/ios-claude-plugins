"""MCP server entry point for ondevice-lab. Tools are registered here."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ondevice_lab.environment import collect_environment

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


def main() -> None:
    mcp.run(transport="stdio")
