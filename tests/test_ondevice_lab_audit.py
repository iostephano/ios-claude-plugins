"""Regression tests for the findings of the independent audit of ondevice-lab."""

import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent / "plugins" / "ondevice-lab" / "server"
sys.path.insert(0, str(SERVER_DIR))

from ondevice_lab import swift, tools  # noqa: E402
from ondevice_lab.runner import ToolFailure  # noqa: E402

INFO = {
    "minimum_ios": "iOS16",
    "inputs": [{"name": "input", "kind": "multiArrayType", "dtype": "FLOAT32", "shape": [1, 3, 8, 8]}],
    "outputs": [{"name": "out", "kind": "multiArrayType", "dtype": "FLOAT32", "shape": [4]}],
}


class Recorder:
    def __init__(self, answer: dict) -> None:
        self.answer = answer
        self.kwargs: list[dict] = []

    def __call__(self, interpreter, command, request, **kwargs) -> dict:
        self.kwargs.append(kwargs)
        return dict(self.answer)


def make_package(root: Path, name: str) -> None:
    folder = root / name
    folder.mkdir()
    (folder / "weights.bin").write_bytes(b"x" * 10)


@pytest.mark.parametrize("name", ["Task", "Error", "URL", "Bundle", "MLModel", "Data", "Any", "Self", "Type", "Protocol"])
def test_type_names_that_would_shadow_swift_types_are_refused(name: str) -> None:
    with pytest.raises(swift.WrapperProblem, match="would shadow"):
        swift.render(INFO, name, "net")


def test_default_type_name_does_not_collide_with_the_class_xcode_generates(tmp_path: Path) -> None:
    make_package(tmp_path, "Classifier.mlpackage")
    result = tools.generate_swift_wrapper("Classifier.mlpackage", tmp_path, sys.executable, call=Recorder(INFO))
    assert result["type_name"] == "ClassifierPredictor"


def test_an_explicit_type_name_that_collides_with_xcode_is_refused(tmp_path: Path) -> None:
    make_package(tmp_path, "Classifier.mlpackage")
    with pytest.raises(ToolFailure, match="Xcode already generates"):
        tools.generate_swift_wrapper("Classifier.mlpackage", tmp_path, sys.executable, type_name="Classifier", call=Recorder(INFO))


def test_xcode_class_name() -> None:
    assert swift.xcode_class_name("classifier") == "Classifier"
    assert swift.xcode_class_name("model-fp16") == "Model_fp16"


def test_benchmark_timeout_grows_with_packages_and_units(tmp_path: Path) -> None:
    for index in range(8):
        make_package(tmp_path, f"m{index}.mlpackage")
    recorder = Recorder({"models": [], "settings": {}})
    tools.benchmark_model([f"m{i}.mlpackage" for i in range(8)], tmp_path, sys.executable, max_seconds_per_unit=60, call=recorder)
    assert recorder.kwargs[0]["timeout"] >= 8 * 4 * 60


def test_benchmark_keeps_the_default_timeout_for_small_jobs(tmp_path: Path) -> None:
    make_package(tmp_path, "m.mlpackage")
    recorder = Recorder({"models": [], "settings": {}})
    tools.benchmark_model(["m.mlpackage"], tmp_path, sys.executable, compute_units=["cpu_only"], max_seconds_per_unit=5, call=recorder)
    assert recorder.kwargs[0]["timeout"] == 900


def test_the_environment_probe_ignores_the_current_folder() -> None:
    source = (SERVER_DIR / "ondevice_lab" / "environment.py").read_text()
    assert '"-I", "-c", PROBE_SCRIPT' in source
