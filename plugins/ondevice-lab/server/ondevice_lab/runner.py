"""Runs ``worker.py`` with the user's ML interpreter and reads its JSON answer."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

WORKER_PATH = Path(__file__).resolve().parent / "worker.py"
DEFAULT_TIMEOUT_SECONDS = 900
STDERR_EXCERPT = 400


class ToolFailure(Exception):
    """A tool could not finish. The message is written for the user and says what to do next."""


def require_ml_python(configured: str) -> Path:
    if not configured or not configured.strip():
        raise ToolFailure(
            "The ml_python setting is empty, so there is no ML environment to run this in. "
            "Run check_environment: it prints the command that creates one."
        )
    path = Path(configured).expanduser()
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ToolFailure(
            f"The ml_python setting does not point to an executable file ({path}). "
            "Set it to the full path of the python executable of your ML environment."
        )
    return path


def _last_line(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def call_worker(
    ml_python: Path,
    command: str,
    request: dict[str, Any],
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    worker: Path = WORKER_PATH,
) -> dict[str, Any]:
    env = {key: value for key, value in os.environ.items() if key not in ("PYTHONPATH", "UV_PROJECT_ENVIRONMENT")}
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argument list, no shell
            [str(ml_python), str(worker), command],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=env,
        )
    except subprocess.TimeoutExpired:
        raise ToolFailure(f"The ML environment took longer than {timeout} s and was stopped.") from None
    except OSError as error:
        raise ToolFailure(f"The ML interpreter could not be started: {error}") from None

    try:
        payload = json.loads(_last_line(completed.stdout))
    except ValueError:
        excerpt = _last_line(completed.stderr)[:STDERR_EXCERPT]
        raise ToolFailure(
            f"The ML environment stopped without an answer (exit {completed.returncode}). Last message: {excerpt or 'none'}"
        ) from None

    if not payload.get("ok"):
        parts = [f"{payload.get('stage', 'error')}: {payload.get('message', 'unknown error')}"]
        if payload.get("hint"):
            parts.append(payload["hint"])
        raise ToolFailure(" ".join(parts))
    payload.pop("ok")
    return payload
