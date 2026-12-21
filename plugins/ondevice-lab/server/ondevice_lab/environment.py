"""Environment check: what is installed on this Mac and what the ML environment lacks.

Everything here only reads. The one subprocess that can import heavy packages is the
interpreter the user configured as ``ml_python``, and it runs a fixed probe script.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Versions the plugin was tested with (macOS 27, Apple silicon, December 2026).
TESTED_PYTHON = "3.12"
TESTED_TORCH = "2.7.0"
TESTED_COREMLTOOLS = "9.0"
REQUIRED_PACKAGES = ("torch", "coremltools", "numpy", "sklearn")
PIP_NAMES = {"torch": "torch", "coremltools": "coremltools", "numpy": "numpy", "sklearn": "scikit-learn"}

CREATE_ENV_COMMAND = (
    f"uv venv ~/ondevice-lab-env --python {TESTED_PYTHON} && "
    f"uv pip install --python ~/ondevice-lab-env/bin/python "
    f"torch=={TESTED_TORCH} coremltools=={TESTED_COREMLTOOLS} numpy scikit-learn"
)

PROBE_SCRIPT = """
import importlib, json, sys
out = {"python": sys.version.split()[0], "packages": {}}
for name in ("torch", "coremltools", "numpy", "sklearn"):
    try:
        out["packages"][name] = getattr(importlib.import_module(name), "__version__", "unknown")
    except Exception:
        out["packages"][name] = None
try:
    import torch
    out["has_jit_trace"] = hasattr(torch.jit, "trace")
    out["has_export"] = hasattr(torch, "export")
except Exception:
    pass
print(json.dumps(out))
"""

PROBE_TIMEOUT_SECONDS = 120
TOOL_TIMEOUT_SECONDS = 15

Runner = Callable[[list[str], int], "CommandResult"]


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str = ""


def run_command(command: list[str], timeout: int) -> CommandResult:
    """Run a command without a shell. Never raises: failures come back as a result."""
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argument lists, no shell
            command, capture_output=True, text=True, timeout=timeout, check=False
        )
    except FileNotFoundError:
        return CommandResult(127, "", "command not found")
    except subprocess.TimeoutExpired:
        return CommandResult(124, "", f"timed out after {timeout} s")
    except OSError as error:
        return CommandResult(126, "", str(error))
    return CommandResult(completed.returncode, completed.stdout, completed.stderr)


def first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def check_system(system: str, machine: str, mac_version: str) -> dict[str, Any]:
    info: dict[str, Any] = {
        "os": system,
        "macos_version": mac_version or None,
        "arch": machine,
        "apple_silicon": system == "Darwin" and machine == "arm64",
    }
    return info


def check_developer_tools(runner: Runner, is_macos: bool) -> dict[str, Any]:
    tools: dict[str, Any] = {}
    uv_path = shutil.which("uv")
    tools["uv"] = {"found": uv_path is not None}
    if not is_macos:
        tools["xcode"] = {"found": False}
        tools["swift"] = {"found": False}
        return tools
    xcode = runner(["xcodebuild", "-version"], TOOL_TIMEOUT_SECONDS)
    lines = [line.strip() for line in xcode.stdout.splitlines() if line.strip()]
    tools["xcode"] = {
        "found": xcode.returncode == 0,
        "version": lines[0].removeprefix("Xcode ").strip() if xcode.returncode == 0 and lines else None,
    }
    swift = runner(["swift", "--version"], TOOL_TIMEOUT_SECONDS)
    tools["swift"] = {
        "found": swift.returncode == 0,
        "version": first_line(swift.stdout) if swift.returncode == 0 else None,
    }
    return tools


def probe_ml_python(runner: Runner, ml_python: str) -> dict[str, Any]:
    """Describe the configured interpreter. Returns keys: configured, path, usable and details."""
    if not ml_python.strip():
        return {"configured": False, "usable": False}
    path = Path(ml_python).expanduser()
    result: dict[str, Any] = {"configured": True, "path": str(path), "usable": False}
    if not path.is_file() or not os.access(path, os.X_OK):
        result["error"] = "The path does not point to an executable file."
        return result
    probe = runner([str(path), "-I", "-c", PROBE_SCRIPT], PROBE_TIMEOUT_SECONDS)
    if probe.returncode != 0:
        result["error"] = f"The interpreter failed to run the probe (exit {probe.returncode}): {first_line(probe.stderr)}"
        return result
    try:
        details = json.loads(probe.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        result["error"] = "The interpreter answered with something that is not the expected report."
        return result
    result.update(details)
    result["usable"] = True
    return result


def version_tuple(version: str | None) -> tuple[int, ...]:
    if not version:
        return ()
    parts = []
    for piece in version.split("+")[0].split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


def evaluate(system: dict[str, Any], tools: dict[str, Any], ml: dict[str, Any]) -> tuple[list[dict[str, str]], list[str]]:
    """Return (problems that block the work, warnings that do not)."""
    problems: list[dict[str, str]] = []
    warnings: list[str] = []

    if system["os"] != "Darwin":
        problems.append(
            {
                "item": "macOS",
                "message": f"This is {system['os']}. Core ML models can only be run and measured on macOS.",
                "fix": "Run Claude Code on a Mac.",
            }
        )
    elif not system["apple_silicon"]:
        warnings.append("This Mac does not report Apple silicon, so Neural Engine measurements will not be available.")

    if not tools["uv"]["found"]:
        problems.append({"item": "uv", "message": "uv was not found.", "fix": "Install it with: brew install uv"})
    if system["os"] == "Darwin" and not tools["xcode"]["found"]:
        problems.append(
            {
                "item": "Xcode",
                "message": "xcodebuild was not found, so the generated Swift code cannot be checked.",
                "fix": "Install Xcode from the App Store, then run: xcode-select --install",
            }
        )

    if not ml["configured"]:
        problems.append(
            {
                "item": "ml_python",
                "message": "The ml_python setting is empty, so no ML environment is configured.",
                "fix": f"Create one with: {CREATE_ENV_COMMAND} . Then set ml_python to the full path of ~/ondevice-lab-env/bin/python in the plugin settings.",
            }
        )
        return problems, warnings
    if not ml["usable"]:
        problems.append(
            {
                "item": "ml_python",
                "message": ml.get("error", "The configured interpreter cannot be used."),
                "fix": "Set ml_python to the full path of the python executable of your ML environment.",
            }
        )
        return problems, warnings

    missing = [PIP_NAMES[name] for name in REQUIRED_PACKAGES if not ml["packages"].get(name)]
    if missing:
        problems.append(
            {
                "item": "ML packages",
                "message": "Missing in the ML environment: " + ", ".join(missing) + ".",
                "fix": f"Install them with: uv pip install --python {ml['path']} " + " ".join(missing),
            }
        )
    if not ml["python"].startswith(TESTED_PYTHON + "."):
        warnings.append(f"The ML environment uses Python {ml['python']}. The plugin was tested with Python {TESTED_PYTHON}.")
    torch_version = ml["packages"].get("torch")
    if torch_version and version_tuple(torch_version)[:2] > version_tuple(TESTED_TORCH)[:2]:
        warnings.append(
            f"torch {torch_version} is newer than {TESTED_TORCH}, the newest version coremltools {TESTED_COREMLTOOLS} was tested with. "
            "Conversion through torch.export worked in the plugin's tests, but it is not covered by coremltools itself."
        )
    if torch_version and ml.get("has_jit_trace") is False:
        warnings.append("This torch has no torch.jit.trace, so only the torch.export conversion route is available.")
    return problems, warnings


def collect_environment(
    ml_python: str | None = None,
    runner: Runner = run_command,
    system: str | None = None,
    machine: str | None = None,
    mac_version: str | None = None,
) -> dict[str, Any]:
    """Build the full report. All inputs can be overridden so tests need no Mac."""
    system_name = system if system is not None else platform.system()
    arch = machine if machine is not None else platform.machine()
    macos = mac_version if mac_version is not None else platform.mac_ver()[0]
    configured = ml_python if ml_python is not None else os.environ.get("ONDEVICE_LAB_ML_PYTHON", "")

    system_info = check_system(system_name, arch, macos)
    tools = check_developer_tools(runner, system_name == "Darwin")
    ml = probe_ml_python(runner, configured)
    problems, warnings = evaluate(system_info, tools, ml)
    return {
        "ready": not problems,
        "system": system_info,
        "tools": tools,
        "ml_python": ml,
        "problems": problems,
        "warnings": warnings,
        "tested_with": {"python": TESTED_PYTHON, "torch": TESTED_TORCH, "coremltools": TESTED_COREMLTOOLS},
    }
