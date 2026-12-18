"""Worker tests that need a real ML environment (torch and coremltools).

Set ONDEVICE_LAB_TEST_ML_PYTHON to the python of such an environment to run them. Tests that
save or read a Core ML package also need macOS, because coremltools cannot write ML Programs elsewhere.
"""

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent / "plugins" / "ondevice-lab" / "server"
sys.path.insert(0, str(SERVER_DIR))

from ondevice_lab import tools  # noqa: E402
from ondevice_lab.runner import ToolFailure  # noqa: E402

ML_PYTHON = os.environ.get("ONDEVICE_LAB_TEST_ML_PYTHON", "")
needs_ml = pytest.mark.skipif(not ML_PYTHON, reason="set ONDEVICE_LAB_TEST_ML_PYTHON to an environment with torch and coremltools")
needs_macos = pytest.mark.skipif(sys.platform != "darwin", reason="Core ML packages can only be written and read on macOS")

TINY_MODEL = """
import torch.nn as nn

def build_model():
    return nn.Sequential(
        nn.Conv2d(3, 64, 3, padding=1), nn.ReLU(),
        nn.Conv2d(64, 64, 3, padding=1), nn.ReLU(),
        nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(64, 10),
    )
"""
SHAPE = [1, 3, 32, 32]


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    (tmp_path / "tiny.py").write_text(TINY_MODEL)
    return tmp_path


def write_model(project: Path, name: str, body: str) -> None:
    (project / name).write_text(textwrap.dedent(body))


def convert(project: Path, **overrides):
    arguments = {"model_file": "tiny.py", "input_shape": SHAPE, "cwd": project, "ml_python": ML_PYTHON}
    arguments.update(overrides)
    return tools.convert_model(**arguments)


@needs_ml
def test_a_model_file_that_crashes_is_reported_by_name(project: Path) -> None:
    write_model(project, "broken.py", "raise RuntimeError('boom')\n")
    with pytest.raises(ToolFailure, match=r"Running broken\.py failed: RuntimeError: boom"):
        convert(project, model_file="broken.py")


@needs_ml
def test_a_model_file_without_build_model_says_what_to_define(project: Path) -> None:
    write_model(project, "empty.py", "x = 1\n")
    with pytest.raises(ToolFailure, match="no build_model function"):
        convert(project, model_file="empty.py")


@needs_ml
def test_build_model_must_return_a_module(project: Path) -> None:
    write_model(project, "wrong.py", "def build_model():\n    return {'weights': 1}\n")
    with pytest.raises(ToolFailure, match="not a torch.nn.Module"):
        convert(project, model_file="wrong.py")


@needs_ml
def test_a_wrong_input_shape_is_explained(project: Path) -> None:
    with pytest.raises(ToolFailure, match=r"forward: The model failed on an input of shape \[1, 3\]"):
        convert(project, input_shape=[1, 3])
    assert not (project / "ondevice-lab-output").exists() or not list((project / "ondevice-lab-output").iterdir())


@needs_ml
def test_a_model_returning_a_tuple_is_refused(project: Path) -> None:
    write_model(
        project,
        "pair.py",
        """
        import torch.nn as nn
        class Pair(nn.Module):
            def forward(self, x):
                return x, x
        def build_model():
            return Pair()
        """,
    )
    with pytest.raises(ToolFailure, match="single tensor"):
        convert(project, model_file="pair.py")


@needs_ml
def test_an_unsupported_ios_target_lists_the_valid_ones(project: Path) -> None:
    with pytest.raises(ToolFailure, match="iOS16"):
        convert(project, minimum_ios=25)


@needs_ml
def test_a_checkpoint_that_does_not_fit_is_refused(project: Path) -> None:
    script = "import torch; torch.save({'wrong.weight': torch.zeros(1)}, 'bad.pt')"
    subprocess.run([ML_PYTHON, "-c", script], cwd=project, check=True, capture_output=True)
    with pytest.raises(ToolFailure, match="do not match the model"):
        convert(project, checkpoint="bad.pt")


@needs_ml
def test_a_pickled_checkpoint_is_not_executed(project: Path) -> None:
    script = textwrap.dedent(
        """
        import os, pickle
        class Evil:
            def __reduce__(self):
                return (os.system, ("touch pwned.txt",))
        pickle.dump(Evil(), open("evil.pt", "wb"))
        """
    )
    subprocess.run([ML_PYTHON, "-c", script], cwd=project, check=True, capture_output=True)
    with pytest.raises(ToolFailure, match="checkpoint"):
        convert(project, checkpoint="evil.pt")
    assert not (project / "pwned.txt").exists()


def torch_has_jit_trace() -> bool:
    probe = subprocess.run([ML_PYTHON, "-c", "import torch; print(hasattr(torch.jit, 'trace'))"], capture_output=True, text=True, check=True)
    return probe.stdout.strip().splitlines()[-1] == "True"


@needs_ml
@needs_macos
@pytest.mark.parametrize("route", ["export", "trace", "auto"])
def test_conversion_writes_a_valid_package_and_inspect_reads_it(project: Path, route: str) -> None:
    if route == "trace" and not torch_has_jit_trace():
        with pytest.raises(ToolFailure, match="torch.jit.trace is not available"):
            convert(project, route=route)
        return
    result = convert(project, route=route)
    package = Path(result["output_path"])
    assert package.is_dir() and package.suffix == ".mlpackage"
    assert result["route_used"] in ("export", "trace")
    assert result["minimum_ios"] == "iOS16"
    inspected = tools.inspect_model(str(package), project, ML_PYTHON)
    assert inspected["model_type"] == "mlProgram"
    assert inspected["minimum_ios"] == "iOS16"
    assert inspected["inputs"][0]["name"] == "input"
    assert inspected["inputs"][0]["shape"] == SHAPE
    assert inspected["outputs"][0]["shape"] in ([], [1, 10])
    assert inspected["size_bytes"] == result["size_bytes"]


@needs_ml
@needs_macos
def test_float16_is_smaller_and_a_second_conversion_never_overwrites(project: Path) -> None:
    full = convert(project, precision="float32", name="net")
    half = convert(project, precision="float16", name="net")
    assert Path(full["output_path"]).name == "net.mlpackage"
    assert Path(half["output_path"]).name == "net-2.mlpackage"
    assert half["size_bytes"] < full["size_bytes"]
    assert Path(full["output_path"]).is_dir()


@needs_ml
@needs_macos
def test_a_checkpoint_is_loaded_with_weights_only(project: Path) -> None:
    script = textwrap.dedent(
        """
        import runpy, torch
        model = runpy.run_path("tiny.py")["build_model"]()
        torch.save(model.state_dict(), "weights.pt")
        """
    )
    subprocess.run([ML_PYTHON, "-c", script], cwd=project, check=True, capture_output=True)
    assert Path(convert(project, checkpoint="weights.pt")["output_path"]).is_dir()


@needs_ml
@needs_macos
def test_inspect_rejects_a_folder_that_is_not_a_model(project: Path) -> None:
    (project / "fake.mlpackage").mkdir()
    with pytest.raises(ToolFailure, match="could not be read"):
        tools.inspect_model("fake.mlpackage", project, ML_PYTHON)
