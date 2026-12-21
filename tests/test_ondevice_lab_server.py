"""Tests for the ondevice-lab MCP server: environment report, tool annotations and stdio round trip."""

import asyncio
import json
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent / "plugins" / "ondevice-lab" / "server"
sys.path.insert(0, str(SERVER_DIR))

from ondevice_lab import environment as env  # noqa: E402
from ondevice_lab.server import mcp  # noqa: E402

MAX_FILE_BYTES = 256 * 1024
PROBE_OK = {
    "python": "3.12.16",
    "packages": {"torch": "2.7.0", "coremltools": "9.0", "numpy": "2.5.5", "sklearn": "1.9.0"},
    "has_jit_trace": True,
    "has_export": True,
}


def make_runner(probe: dict | None = None, xcode_ok: bool = True):
    def runner(command: list[str], timeout: int) -> env.CommandResult:
        if command[0] == "xcodebuild":
            if not xcode_ok:
                return env.CommandResult(127, "", "command not found")
            return env.CommandResult(0, "Xcode 27.3\nBuild version 27C47\n")
        if command[0] == "swift":
            return env.CommandResult(0, "Apple Swift version 6.4.4 (swiftlang-6.4.4.3.6)\n")
        if probe is not None:
            return env.CommandResult(0, "warning line\n" + json.dumps(probe) + "\n")
        return env.CommandResult(1, "", "boom")

    return runner


@pytest.fixture(autouse=True)
def uv_is_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(env.shutil, "which", lambda name: "/usr/local/bin/" + name)


def report(probe: dict | None = PROBE_OK, ml_python: str | None = None, **overrides):
    values = {"system": "Darwin", "machine": "arm64", "mac_version": "27.2.1"}
    values.update(overrides)
    return env.collect_environment(
        ml_python=ml_python if ml_python is not None else sys.executable,
        runner=make_runner(probe),
        **values,
    )


def items(result: dict) -> list[str]:
    return [problem["item"] for problem in result["problems"]]


def test_ready_when_everything_is_in_place() -> None:
    result = report()
    assert result["ready"] is True
    assert result["problems"] == []
    assert result["system"]["apple_silicon"] is True
    assert result["tools"]["xcode"]["version"] == "27.3"
    assert result["ml_python"]["packages"]["coremltools"] == "9.0"


def test_not_macos_blocks_the_work() -> None:
    result = report(system="Linux", machine="aarch64", mac_version="")
    assert result["ready"] is False
    assert "macOS" in items(result)


def test_empty_ml_python_explains_how_to_create_the_environment() -> None:
    result = env.collect_environment(ml_python="", runner=make_runner(), system="Darwin", machine="arm64", mac_version="27.2.1")
    problem = next(p for p in result["problems"] if p["item"] == "ml_python")
    assert "uv venv" in problem["fix"]
    assert f"torch=={env.TESTED_TORCH}" in problem["fix"]
    assert result["ready"] is False


def test_missing_path_is_reported_without_running_anything() -> None:
    result = report(ml_python="/definitely/not/here/python")
    problem = next(p for p in result["problems"] if p["item"] == "ml_python")
    assert "executable" in problem["message"]


def test_missing_packages_come_with_the_install_command() -> None:
    probe = {**PROBE_OK, "packages": {**PROBE_OK["packages"], "sklearn": None}}
    result = report(probe=probe)
    problem = next(p for p in result["problems"] if p["item"] == "ML packages")
    assert "scikit-learn" in problem["message"]
    assert "uv pip install --python" in problem["fix"]
    assert problem["fix"].endswith("scikit-learn")


def test_newer_torch_and_missing_jit_trace_are_warnings_not_problems() -> None:
    probe = {**PROBE_OK, "packages": {**PROBE_OK["packages"], "torch": "2.16.0"}, "has_jit_trace": False}
    result = report(probe=probe)
    assert result["ready"] is True
    assert any("2.16.0" in warning for warning in result["warnings"])
    assert any("torch.jit.trace" in warning for warning in result["warnings"])


def test_xcode_missing_is_a_problem() -> None:
    result = env.collect_environment(
        ml_python=sys.executable,
        runner=make_runner(PROBE_OK, xcode_ok=False),
        system="Darwin",
        machine="arm64",
        mac_version="27.2.1",
    )
    assert "Xcode" in items(result)


def test_probe_failure_is_reported_as_unusable() -> None:
    result = report(probe=None)
    problem = next(p for p in result["problems"] if p["item"] == "ml_python")
    assert "failed to run the probe" in problem["message"]


def test_real_probe_against_an_environment_without_the_ml_packages() -> None:
    result = env.collect_environment(ml_python=sys.executable, system="Darwin", machine="arm64", mac_version="27.2.1")
    assert result["ml_python"]["usable"] is True
    assert result["ml_python"]["packages"]["torch"] is None
    assert "ML packages" in items(result)


def test_version_tuple() -> None:
    assert env.version_tuple("2.16.0") == (2, 16, 0)
    assert env.version_tuple("2.7.0+cpu") == (2, 7, 0)
    assert env.version_tuple(None) == ()


def list_tools() -> list:
    return asyncio.run(mcp.list_tools())


def test_every_tool_is_annotated_and_named_within_limits() -> None:
    tools = list_tools()
    assert sorted(tool.name for tool in tools) == ["benchmark_model", "check_environment", "compress_model", "convert_coreml", "generate_swift_wrapper", "inspect_model", "verify_numerics"]
    for tool in tools:
        assert len(tool.name) <= 64, tool.name
        assert tool.title and tool.title.strip(), f"{tool.name} has no title"
        assert tool.annotations is not None, f"{tool.name} has no annotations"
        assert tool.annotations.readOnlyHint is not None, f"{tool.name} has no readOnlyHint"
        assert tool.annotations.destructiveHint is not None, f"{tool.name} has no destructiveHint"
        assert tool.description and tool.description.strip()


EXPECTED_HINTS = {
    "check_environment": {"readOnlyHint": True, "destructiveHint": False},
    "inspect_model": {"readOnlyHint": True, "destructiveHint": False},
    "convert_coreml": {"readOnlyHint": False, "destructiveHint": False},
    "compress_model": {"readOnlyHint": False, "destructiveHint": False},
    "verify_numerics": {"readOnlyHint": False, "destructiveHint": False},
    "benchmark_model": {"readOnlyHint": True, "destructiveHint": False},
    "generate_swift_wrapper": {"readOnlyHint": False, "destructiveHint": False},
}


def test_each_tool_has_the_expected_hints() -> None:
    for tool in list_tools():
        for hint, expected in EXPECTED_HINTS[tool.name].items():
            assert getattr(tool.annotations, hint) is expected, f"{tool.name}.{hint}"
        assert tool.annotations.openWorldHint is False


def test_server_files_are_small_and_clean() -> None:
    files = [path for path in SERVER_DIR.rglob("*") if path.is_file() and "__pycache__" not in path.parts]
    assert files
    for path in files:
        assert path.stat().st_size < MAX_FILE_BYTES, path.name
        assert path.suffix != ".pyc"
    assert not (SERVER_DIR / ".venv").exists()


def test_server_answers_over_stdio() -> None:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "ondevice_lab"],
        env={"PYTHONPATH": str(SERVER_DIR), "ONDEVICE_LAB_ML_PYTHON": "", "PATH": "/usr/bin:/bin"},
    )

    async def exercise() -> tuple[list[str], dict]:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                called = await session.call_tool("check_environment", {})
                return [tool.name for tool in listed.tools], called.structuredContent

    names, content = asyncio.run(asyncio.wait_for(exercise(), timeout=60))
    assert sorted(names) == ["benchmark_model", "check_environment", "compress_model", "convert_coreml", "generate_swift_wrapper", "inspect_model", "verify_numerics"]
    assert content["ready"] is False
    assert any(problem["item"] == "ml_python" for problem in content["problems"])
