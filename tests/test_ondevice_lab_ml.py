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
import torch
import torch.nn as nn

def build_model():
    torch.manual_seed(0)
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


def make_package(project: Path, **overrides) -> Path:
    return Path(convert(project, **overrides)["output_path"])


@needs_ml
@needs_macos
def test_compress_makes_smaller_variants_that_inspect_can_read(project: Path) -> None:
    source = make_package(project, name="net")
    result = tools.compress_model(str(source), project, ML_PYTHON)
    by_name = {entry["variant"]: entry for entry in result["variants"]}
    assert set(by_name) == {"int8", "palette6", "palette4"}
    for name, entry in by_name.items():
        assert entry["ok"], f"{name}: {entry.get('error')}"
        assert entry["size_ratio"] < 1.0, name
        assert Path(entry["output_path"]).name == f"net-{name}.mlpackage"
        assert tools.inspect_model(entry["output_path"], project, ML_PYTHON)["model_type"] == "mlProgram"
    assert by_name["palette4"]["size_bytes"] < by_name["palette6"]["size_bytes"]
    again = tools.compress_model(str(source), project, ML_PYTHON, variants=["int8"])
    assert Path(again["variants"][0]["output_path"]).name == "net-int8-2.mlpackage"


@needs_ml
@needs_macos
def test_compress_refuses_a_model_below_ios_16(project: Path) -> None:
    source = make_package(project, name="old", minimum_ios=15)
    with pytest.raises(ToolFailure, match="iOS version of 16"):
        tools.compress_model(str(source), project, ML_PYTHON)


@needs_ml
@needs_macos
def test_verify_matches_pytorch_for_float32_and_float16(project: Path) -> None:
    full = make_package(project, name="net", precision="float32")
    half = make_package(project, name="net16", precision="float16")
    result = tools.verify_numerics("tiny.py", SHAPE, [str(full), str(half)], project, ML_PYTHON, samples=16)
    by_path = {Path(entry["path"]).name: entry for entry in result["variants"]}
    assert by_path["net.mlpackage"]["max_abs_diff"] < 1e-3
    assert by_path["net.mlpackage"]["top1_agreement"] >= 0.99
    assert by_path["net16.mlpackage"]["max_abs_diff"] < 5e-2
    assert result["all_pass"] is True
    assert result["samples"] == 16


@needs_ml
@needs_macos
def test_verify_reports_every_compressed_variant_with_numbers(project: Path) -> None:
    source = make_package(project, name="net")
    variants = [entry["output_path"] for entry in tools.compress_model(str(source), project, ML_PYTHON)["variants"] if entry["ok"]]
    result = tools.verify_numerics("tiny.py", SHAPE, variants, project, ML_PYTHON)
    assert len(result["variants"]) == len(variants)
    for entry in result["variants"]:
        assert entry["ok"], entry
        assert entry["max_abs_diff"] >= 0 and 0 <= entry["top1_agreement"] <= 1
        assert entry["passes"] == (entry["top1_agreement"] >= 0.99)


@needs_ml
@needs_macos
def test_verify_flags_a_model_that_does_not_match(project: Path) -> None:
    package = make_package(project, name="net")
    write_model(project, "other.py", TINY_MODEL.replace("manual_seed(0)", "manual_seed(7)"))
    result = tools.verify_numerics("other.py", SHAPE, [str(package)], project, ML_PYTHON, samples=16)
    entry = result["variants"][0]
    assert entry["passes"] is False
    assert entry["max_abs_diff"] > 1e-3
    assert result["all_pass"] is False


@needs_ml
@needs_macos
def test_verify_reports_a_variant_that_cannot_run_without_stopping_the_others(project: Path) -> None:
    good = make_package(project, name="net")
    (project / "fake.mlpackage").mkdir()
    result = tools.verify_numerics("tiny.py", SHAPE, [str(project / "fake.mlpackage"), str(good)], project, ML_PYTHON)
    broken, working = result["variants"]
    assert broken["ok"] is False and broken["passes"] is False and broken["error"]
    assert working["ok"] is True
    assert result["all_pass"] is False


@needs_ml
def test_verify_with_a_failing_model_file_is_reported_before_any_package_is_read(project: Path) -> None:
    (project / "net.mlpackage").mkdir()
    write_model(project, "broken.py", "raise RuntimeError('boom')\n")
    with pytest.raises(ToolFailure, match=r"Running broken\.py failed"):
        tools.verify_numerics("broken.py", SHAPE, ["net.mlpackage"], project, ML_PYTHON)


@needs_ml
@needs_macos
def test_benchmark_measures_every_unit_and_names_the_fastest(project: Path) -> None:
    package = make_package(project, name="net")
    result = tools.benchmark_model([str(package)], project, ML_PYTHON, warmup=2, runs=10)
    entry = result["models"][0]
    assert set(entry["units"]) == {"cpu_only", "cpu_and_gpu", "cpu_and_ne", "all"}
    for name, data in entry["units"].items():
        assert data["ok"], f"{name}: {data.get('error')}"
        assert data["runs"] == 10
        assert 0 < data["min_ms"] <= data["median_ms"] <= data["p90_ms"]
    assert entry["fastest_unit"] in entry["units"]
    assert entry["size_mb"] > 0
    assert result["settings"]["runs"] == 10


@needs_ml
@needs_macos
def test_benchmark_stops_a_unit_at_its_time_budget(project: Path) -> None:
    package = make_package(project, name="net")
    result = tools.benchmark_model([str(package)], project, ML_PYTHON, compute_units=["cpu_only"], warmup=0, runs=1000, max_seconds_per_unit=5)
    data = result["models"][0]["units"]["cpu_only"]
    assert data["ok"]
    assert 5 <= data["runs"] <= 1000


@needs_ml
@needs_macos
def test_benchmark_is_stable_between_two_runs(project: Path) -> None:
    package = make_package(project, name="net")
    medians = []
    for _ in range(2):
        result = tools.benchmark_model([str(package)], project, ML_PYTHON, compute_units=["cpu_only"], warmup=20, runs=200)
        medians.append(result["models"][0]["units"]["cpu_only"]["median_ms"])
    assert abs(medians[0] - medians[1]) / max(medians) < 0.5


@needs_ml
@needs_macos
def test_benchmark_reports_a_broken_package_and_still_measures_the_others(project: Path) -> None:
    good = make_package(project, name="net")
    broken = project / "broken.mlpackage"
    broken.mkdir()
    result = tools.benchmark_model([str(broken), str(good)], project, ML_PYTHON, compute_units=["cpu_only"], warmup=1, runs=5)
    by_name = {Path(entry["path"]).name: entry for entry in result["models"]}
    assert by_name["broken.mlpackage"]["units"]["cpu_only"]["ok"] is False
    assert by_name["broken.mlpackage"]["fastest_unit"] is None
    assert by_name["net.mlpackage"]["units"]["cpu_only"]["ok"] is True


@needs_ml
@needs_macos
def test_benchmark_fails_clearly_when_nothing_can_be_measured(project: Path) -> None:
    broken = project / "broken.mlpackage"
    broken.mkdir()
    with pytest.raises(ToolFailure, match="No measurement could be made"):
        tools.benchmark_model([str(broken)], project, ML_PYTHON, compute_units=["cpu_only"])


@needs_ml
@needs_macos
@pytest.mark.parametrize("precision", ["float32", "float16"])
def test_converted_packages_always_take_float32_inputs(project: Path, precision: str) -> None:
    package = make_package(project, name="net", precision=precision)
    description = tools.inspect_model(str(package), project, ML_PYTHON)
    assert [item["dtype"] for item in description["inputs"]] == ["FLOAT32"]


CUSTOM_CLASS_MODEL = """
import torch
import torch.nn as nn

class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv = nn.Conv2d(3, 3, 3, padding=1)

    def forward(self, x):
        return torch.relu(x + self.conv(x))

def build_model():
    torch.manual_seed(0)
    return nn.Sequential(Block(), nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(3, 4))
"""


@needs_ml
@needs_macos
@pytest.mark.parametrize("route", ["export", "auto"])
def test_a_model_file_with_its_own_module_classes_converts(project: Path, route: str) -> None:
    write_model(project, "custom.py", CUSTOM_CLASS_MODEL)
    result = convert(project, model_file="custom.py", route=route)
    package = Path(result["output_path"])
    assert package.is_dir() and package.suffix == ".mlpackage"


@needs_ml
def test_the_loaded_model_file_can_be_exported_when_it_defines_its_own_classes(project: Path) -> None:
    """The part of the custom-class fix that does not need macOS: torch.export must find the classes."""
    write_model(project, "custom.py", CUSTOM_CLASS_MODEL)
    script = (
        "import sys, torch\n"
        f"sys.path.insert(0, {str(SERVER_DIR)!r})\n"
        "from ondevice_lab import worker\n"
        f"model = worker.load_model(torch, {{'model_file': {str(project / 'custom.py')!r}}})\n"
        "torch.export.export(model, (torch.randn(1, 3, 32, 32),))\n"
        "print('exported')\n"
    )
    done = subprocess.run([ML_PYTHON, "-c", script], capture_output=True, text=True, timeout=300)
    assert "exported" in done.stdout, done.stderr[-800:]


@needs_ml
def test_a_model_file_can_import_helpers_that_sit_next_to_it(project: Path) -> None:
    (project / "helpers.py").write_text("SIZE = 4\n")
    write_model(
        project,
        "uses_helper.py",
        """
        import torch
        import torch.nn as nn
        from helpers import SIZE

        def build_model():
            torch.manual_seed(0)
            return nn.Sequential(nn.Flatten(), nn.Linear(3 * 4 * 4, SIZE))
        """,
    )
    script = (
        "import sys, torch\n"
        f"sys.path.insert(0, {str(SERVER_DIR)!r})\n"
        "from ondevice_lab import worker\n"
        f"model = worker.load_model(torch, {{'model_file': {str(project / 'uses_helper.py')!r}}})\n"
        "print('loaded', type(model).__name__)\n"
    )
    done = subprocess.run([ML_PYTHON, "-I", "-c", script], capture_output=True, text=True, timeout=300, cwd="/")
    assert "loaded Sequential" in done.stdout, done.stderr[-800:]
