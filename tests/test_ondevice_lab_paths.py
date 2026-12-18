"""Path safety rules of ondevice-lab: nothing is overwritten and nothing is written outside the output folder."""

import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent / "plugins" / "ondevice-lab" / "server"
sys.path.insert(0, str(SERVER_DIR))

from ondevice_lab import paths  # noqa: E402


def test_default_output_dir_is_created_inside_the_project(tmp_path: Path) -> None:
    folder = paths.resolve_output_dir(None, tmp_path)
    assert folder == (tmp_path / "ondevice-lab-output").resolve()
    assert folder.is_dir()


def test_relative_and_absolute_output_dirs(tmp_path: Path) -> None:
    assert paths.resolve_output_dir("out/models", tmp_path) == (tmp_path / "out" / "models").resolve()
    absolute = tmp_path / "elsewhere"
    assert paths.resolve_output_dir(str(absolute), tmp_path) == absolute.resolve()


@pytest.mark.parametrize("raw", ["../escape", "a/../../escape", "out/.."])
def test_output_dir_rejects_parent_segments(tmp_path: Path, raw: str) -> None:
    with pytest.raises(paths.PathProblem, match=r"\.\."):
        paths.resolve_output_dir(raw, tmp_path)


def test_output_dir_rejects_a_symlink(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real, target_is_directory=True)
    with pytest.raises(paths.PathProblem, match="symbolic link"):
        paths.resolve_output_dir("link", tmp_path)


def test_output_dir_rejects_a_file(tmp_path: Path) -> None:
    (tmp_path / "file").write_text("x")
    with pytest.raises(paths.PathProblem, match="not a folder"):
        paths.resolve_output_dir("file", tmp_path)


def test_unique_package_path_never_reuses_a_name(tmp_path: Path) -> None:
    folder = tmp_path.resolve()
    first = paths.unique_package_path(folder, "model")
    assert first.name == "model.mlpackage"
    first.mkdir()
    second = paths.unique_package_path(folder, "model")
    assert second.name == "model-2.mlpackage"
    second.mkdir()
    assert paths.unique_package_path(folder, "model").name == "model-3.mlpackage"


def test_a_symlink_in_the_way_counts_as_taken(tmp_path: Path) -> None:
    folder = tmp_path.resolve()
    outside = tmp_path / "outside"
    outside.mkdir()
    (folder / "model.mlpackage").symlink_to(outside, target_is_directory=True)
    assert paths.unique_package_path(folder, "model").name == "model-2.mlpackage"


@pytest.mark.parametrize("name", ["", ".hidden", "a/b", "a b", "../x", "x" * 65, "mod\u00e9l"])
def test_names_with_unsafe_characters_are_rejected(tmp_path: Path, name: str) -> None:
    with pytest.raises(paths.PathProblem):
        paths.unique_package_path(tmp_path.resolve(), name)


def test_input_file_checks(tmp_path: Path) -> None:
    model = tmp_path / "model.py"
    model.write_text("x = 1\n")
    assert paths.resolve_input_file("model.py", tmp_path, ".py", "model_file") == model.resolve()
    with pytest.raises(paths.PathProblem, match="not found"):
        paths.resolve_input_file("missing.py", tmp_path, ".py", "model_file")
    with pytest.raises(paths.PathProblem, match=r"must be a \.py"):
        paths.resolve_input_file("model.txt", tmp_path, ".py", "model_file")
    with pytest.raises(paths.PathProblem, match="empty"):
        paths.resolve_input_file("  ", tmp_path, ".py", "model_file")


def test_package_must_be_an_mlpackage_folder(tmp_path: Path) -> None:
    package = tmp_path / "m.mlpackage"
    package.mkdir()
    assert paths.resolve_package("m.mlpackage", tmp_path) == package.resolve()
    with pytest.raises(paths.PathProblem, match="not found"):
        paths.resolve_package("gone.mlpackage", tmp_path)
    with pytest.raises(paths.PathProblem, match=r"must be a \.mlpackage"):
        paths.resolve_package("m.zip", tmp_path)
