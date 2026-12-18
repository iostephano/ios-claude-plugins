"""Path rules for the tools that read or write files.

Reads may come from anywhere the user points to. Writes only ever create new files inside the
output folder: no overwriting, no ``..`` in the folder path, and no symlinks that lead out of it.
"""

from __future__ import annotations

import re
from pathlib import Path

DEFAULT_OUTPUT_DIR = "ondevice-lab-output"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MAX_SUFFIX = 999


class PathProblem(ValueError):
    """A path the user gave cannot be used. The message says what to change."""


def _absolute(raw: str, cwd: Path) -> Path:
    path = Path(raw).expanduser()
    return path if path.is_absolute() else cwd / path


def resolve_input_file(raw: str, cwd: Path, suffix: str, label: str) -> Path:
    if not raw or not raw.strip():
        raise PathProblem(f"{label} is empty. Give the path to a {suffix} file.")
    path = _absolute(raw.strip(), cwd)
    if path.suffix != suffix:
        raise PathProblem(f"{label} must be a {suffix} file, but got '{path.name}'.")
    if not path.is_file():
        raise PathProblem(f"{label} was not found: {path}")
    return path.resolve()


def resolve_package(raw: str, cwd: Path) -> Path:
    if not raw or not raw.strip():
        raise PathProblem("model_path is empty. Give the path to a .mlpackage folder.")
    path = _absolute(raw.strip(), cwd)
    if path.suffix != ".mlpackage":
        raise PathProblem(f"model_path must be a .mlpackage folder, but got '{path.name}'.")
    if not path.is_dir():
        raise PathProblem(f"The .mlpackage was not found: {path}")
    return path.resolve()


def check_name(name: str) -> str:
    if not NAME_RE.fullmatch(name):
        raise PathProblem(
            f"'{name}' cannot be used as a file name. Use letters, digits, dots, dashes and underscores "
            "(up to 64 characters, starting with a letter or digit)."
        )
    return name


def resolve_output_dir(raw: str | None, cwd: Path) -> Path:
    """Return the folder where files may be created, creating it when it does not exist."""
    given = raw.strip() if raw and raw.strip() else DEFAULT_OUTPUT_DIR
    if ".." in Path(given).parts:
        raise PathProblem("output_dir must not contain '..'. Give a folder name or a full path instead.")
    folder = _absolute(given, cwd)
    if folder.is_symlink():
        raise PathProblem("output_dir must not be a symbolic link. Give the real folder instead.")
    if folder.exists() and not folder.is_dir():
        raise PathProblem(f"output_dir exists but is not a folder: {folder}")
    folder.mkdir(parents=True, exist_ok=True)
    return folder.resolve()


def unique_package_path(directory: Path, name: str) -> Path:
    """Return a not-yet-existing ``<name>.mlpackage`` path inside ``directory``, adding -2, -3... if needed."""
    check_name(name)
    for number in range(1, MAX_SUFFIX + 1):
        stem = name if number == 1 else f"{name}-{number}"
        candidate = directory / f"{stem}.mlpackage"
        if candidate.is_symlink() or candidate.exists():
            continue
        if candidate.resolve().parent != directory:
            raise PathProblem("The output path leads outside the output folder.")
        return candidate
    raise PathProblem(f"The output folder already holds {MAX_SUFFIX} files named {name}. Choose another name or folder.")


def unique_file_path(directory: Path, name: str, extension: str) -> Path:
    """Return a not-yet-existing ``<name><extension>`` path inside ``directory``, adding -2, -3... if needed."""
    check_name(name)
    for number in range(1, MAX_SUFFIX + 1):
        stem = name if number == 1 else f"{name}-{number}"
        candidate = directory / f"{stem}{extension}"
        if candidate.is_symlink() or candidate.exists():
            continue
        if candidate.resolve().parent != directory:
            raise PathProblem("The output path leads outside the output folder.")
        return candidate
    raise PathProblem(f"The output folder already holds {MAX_SUFFIX} files named {name}. Choose another name or folder.")
