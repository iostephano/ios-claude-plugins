"""Tool logic of ondevice-lab with a fake worker: validation, request contents and error mapping."""

import asyncio
import json
import stat
import sys
import textwrap
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent / "plugins" / "ondevice-lab" / "server"
sys.path.insert(0, str(SERVER_DIR))

from mcp.server.fastmcp.exceptions import ToolError  # noqa: E402
from ondevice_lab import tools  # noqa: E402
from ondevice_lab.runner import ToolFailure, call_worker, require_ml_python  # noqa: E402
from ondevice_lab.server import mcp  # noqa: E402


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    (tmp_path / "model.py").write_text("def build_model():\n    raise NotImplementedError\n")
    return tmp_path


class FakeWorker:
    def __init__(self, answer: dict) -> None:
        self.answer = answer
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, interpreter: Path, command: str, request: dict, **kwargs) -> dict:
        self.calls.append((command, request))
        return dict(self.answer)


CONVERT_ANSWER = {"output_path": "x", "route_used": "export", "precision": "float32", "size_bytes": 905000, "notes": []}


def convert(project: Path, call: FakeWorker, **overrides):
    arguments = {"model_file": "model.py", "input_shape": [1, 3, 8, 8], "cwd": project, "ml_python": sys.executable, "call": call}
    arguments.update(overrides)
    return tools.convert_model(**arguments)


def test_convert_sends_a_complete_request_with_a_new_output_path(project: Path) -> None:
    worker = FakeWorker(CONVERT_ANSWER)
    result = convert(project, worker)
    command, request = worker.calls[0]
    assert command == "convert"
    assert request["output_path"] == str((project / "ondevice-lab-output" / "model.mlpackage").resolve())
    assert request["route"] == "auto" and request["minimum_ios"] == 16 and request["precision"] == "float32"
    assert request["checkpoint"] is None
    assert result["size_mb"] == 0.905


def test_convert_always_warns_that_the_model_file_runs(project: Path) -> None:
    result = convert(project, FakeWorker(CONVERT_ANSWER))
    assert any("executed on this Mac" in note for note in result["notes"])


def test_convert_picks_a_free_name_in_an_existing_output_folder(project: Path) -> None:
    (project / "ondevice-lab-output" / "model.mlpackage").mkdir(parents=True)
    worker = FakeWorker(CONVERT_ANSWER)
    convert(project, worker)
    assert worker.calls[0][1]["output_path"].endswith("model-2.mlpackage")


def test_convert_uses_the_given_name_and_folder(project: Path) -> None:
    worker = FakeWorker(CONVERT_ANSWER)
    convert(project, worker, name="classifier", output_dir="build/models")
    assert worker.calls[0][1]["output_path"] == str((project / "build" / "models" / "classifier.mlpackage").resolve())


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"input_shape": []}, "input_shape"),
        ({"input_shape": [1, 0, 4]}, "input_shape"),
        ({"input_shape": [1] * 7}, "input_shape"),
        ({"input_shape": [100000, 100000]}, "too large"),
        ({"route": "magic"}, "route"),
        ({"precision": "int4"}, "precision"),
        ({"minimum_ios": 14}, "minimum_ios"),
        ({"minimum_ios": 27}, "minimum_ios"),
        ({"input_name": "bad name"}, "input_name"),
        ({"model_file": "missing.py"}, "not found"),
        ({"model_file": "model.txt"}, r"must be a \.py"),
        ({"output_dir": "../escape"}, r"\.\."),
        ({"name": "../evil"}, "cannot be used"),
        ({"checkpoint": "missing.pt"}, "not found"),
    ],
)
def test_convert_rejects_bad_arguments_before_running_anything(project: Path, overrides: dict, message: str) -> None:
    worker = FakeWorker(CONVERT_ANSWER)
    with pytest.raises(ToolFailure, match=message):
        convert(project, worker, **overrides)
    assert worker.calls == []
    assert not (project / "evil.mlpackage").exists()


def test_convert_without_ml_python_points_to_check_environment(project: Path) -> None:
    with pytest.raises(ToolFailure, match="check_environment"):
        convert(project, FakeWorker(CONVERT_ANSWER), ml_python="")


def test_convert_with_a_missing_interpreter_says_so(project: Path) -> None:
    with pytest.raises(ToolFailure, match="executable"):
        convert(project, FakeWorker(CONVERT_ANSWER), ml_python="/no/such/python")


def test_default_name_cleans_the_file_stem(tmp_path: Path) -> None:
    assert tools.default_name(tmp_path / "my model (v2).py") == "my-model--v2"
    assert tools.default_name(tmp_path / "---.py") == "model"


def test_inspect_adds_megabytes_and_checks_the_folder(tmp_path: Path) -> None:
    (tmp_path / "m.mlpackage").mkdir()
    worker = FakeWorker({"model_type": "mlProgram", "size_bytes": 456000, "inputs": [], "outputs": []})
    result = tools.inspect_model("m.mlpackage", tmp_path, sys.executable, call=worker)
    assert result["size_mb"] == 0.456
    assert worker.calls[0][0] == "inspect"
    with pytest.raises(ToolFailure, match="not found"):
        tools.inspect_model("gone.mlpackage", tmp_path, sys.executable, call=worker)


def write_worker(tmp_path: Path, body: str) -> Path:
    script = tmp_path / "fake_worker.py"
    script.write_text(textwrap.dedent(body))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def run_fake(tmp_path: Path, body: str, **kwargs) -> dict:
    return call_worker(Path(sys.executable), "convert", {"a": 1}, worker=write_worker(tmp_path, body), **kwargs)


def test_runner_returns_the_json_answer_and_ignores_other_output(tmp_path: Path) -> None:
    body = """
        import json, sys
        json.load(sys.stdin)
        print("noise before")
        print(json.dumps({"ok": True, "value": 7}))
    """
    assert run_fake(tmp_path, body) == {"value": 7}


def test_runner_turns_a_worker_error_into_one_readable_message(tmp_path: Path) -> None:
    body = """
        import json
        print(json.dumps({"ok": False, "stage": "forward", "message": "bad shape", "hint": "Check input_shape."}))
    """
    with pytest.raises(ToolFailure, match="forward: bad shape Check input_shape."):
        run_fake(tmp_path, body)


def test_runner_reports_a_crash_without_a_traceback_dump(tmp_path: Path) -> None:
    body = """
        import sys
        sys.stderr.write("Traceback...\\nSegmentation fault\\n")
        sys.exit(139)
    """
    with pytest.raises(ToolFailure, match=r"exit 139.*Segmentation fault"):
        run_fake(tmp_path, body)


def test_runner_stops_a_worker_that_takes_too_long(tmp_path: Path) -> None:
    with pytest.raises(ToolFailure, match="longer than 1 s"):
        run_fake(tmp_path, "import time\ntime.sleep(30)\n", timeout=1)


def test_runner_does_not_pass_the_server_environment_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYTHONPATH", "/server")
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", "/server-venv")
    body = """
        import json, os
        print(json.dumps({"ok": True, "pythonpath": os.environ.get("PYTHONPATH"), "uv": os.environ.get("UV_PROJECT_ENVIRONMENT")}))
    """
    assert run_fake(tmp_path, body) == {"pythonpath": None, "uv": None}


def test_require_ml_python(tmp_path: Path) -> None:
    assert require_ml_python(sys.executable) == Path(sys.executable)
    with pytest.raises(ToolFailure, match="empty"):
        require_ml_python("")
    not_executable = tmp_path / "python"
    not_executable.write_text("")
    with pytest.raises(ToolFailure, match="executable"):
        require_ml_python(str(not_executable))


def call_tool(name: str, arguments: dict):
    return asyncio.run(mcp.call_tool(name, arguments))


def test_server_tool_errors_reach_the_client_as_tool_errors(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(project)
    monkeypatch.setenv("ONDEVICE_LAB_ML_PYTHON", "")
    with pytest.raises(ToolError, match="ml_python"):
        call_tool("convert_coreml", {"model_file": "model.py", "input_shape": [1, 3, 8, 8]})
    with pytest.raises(ToolError, match="not found"):
        call_tool("inspect_model", {"model_path": "nothing.mlpackage"})


def test_tool_schemas_describe_every_argument() -> None:
    listed = {tool.name: tool for tool in asyncio.run(mcp.list_tools())}
    schema = listed["convert_coreml"].inputSchema
    assert schema["required"] == ["model_file", "input_shape"]
    for name, spec in schema["properties"].items():
        assert spec.get("description"), f"{name} has no description"
    assert schema["properties"]["route"]["enum"] == ["auto", "export", "trace"]
    assert json.dumps(listed["inspect_model"].inputSchema)


COMPRESS_ANSWER = {
    "source": "x",
    "variants": [
        {"variant": "int8", "ok": True, "output_path": "a", "size_bytes": 250000},
        {"variant": "palette6", "ok": False, "error": "ValueError: boom"},
    ],
}


@pytest.fixture()
def package(tmp_path: Path) -> Path:
    folder = tmp_path / "net.mlpackage"
    folder.mkdir()
    (folder / "weights.bin").write_bytes(b"x" * 1_000_000)
    return tmp_path


def test_compress_defaults_to_three_variants_with_new_names(package: Path) -> None:
    worker = FakeWorker(COMPRESS_ANSWER)
    tools.compress_model("net.mlpackage", package, sys.executable, call=worker)
    command, request = worker.calls[0]
    outputs = request["output_paths"]
    assert command == "compress"
    assert list(outputs) == ["int8", "palette6", "palette4"]
    folder = (package / "ondevice-lab-output").resolve()
    assert outputs["int8"] == str(folder / "net-int8.mlpackage")


def test_compress_reports_sizes_and_keeps_failed_variants(package: Path) -> None:
    result = tools.compress_model("net.mlpackage", package, sys.executable, call=FakeWorker(COMPRESS_ANSWER))
    assert result["source_size_mb"] == 1.0
    good, bad = result["variants"]
    assert good["size_mb"] == 0.25 and good["size_ratio"] == 0.25
    assert bad["ok"] is False and "size_mb" not in bad


def test_compress_never_reuses_an_existing_name_and_drops_duplicates(package: Path) -> None:
    (package / "ondevice-lab-output" / "net-int8.mlpackage").mkdir(parents=True)
    worker = FakeWorker(COMPRESS_ANSWER)
    tools.compress_model("net.mlpackage", package, sys.executable, variants=["int8", "int8", "palette4"], call=worker)
    outputs = worker.calls[0][1]["output_paths"]
    assert list(outputs) == ["int8", "palette4"]
    assert outputs["int8"].endswith("net-int8-2.mlpackage")


@pytest.mark.parametrize(
    "arguments, message",
    [
        ({"variants": ["fp16"]}, "convert_coreml with precision float16"),
        ({"variants": ["int4"]}, "Unknown variant"),
        ({"model_path": "gone.mlpackage"}, "not found"),
        ({"model_path": "net.zip"}, r"must be a \.mlpackage"),
        ({"output_dir": "../escape"}, r"\.\."),
        ({"ml_python": ""}, "check_environment"),
    ],
)
def test_compress_rejects_bad_arguments_before_running(package: Path, arguments: dict, message: str) -> None:
    worker = FakeWorker(COMPRESS_ANSWER)
    base = {"model_path": "net.mlpackage", "cwd": package, "ml_python": sys.executable, "call": worker}
    base.update(arguments)
    with pytest.raises(ToolFailure, match=message):
        tools.compress_model(**base)
    assert worker.calls == []


VERIFY_ANSWER = {"variants": [{"path": "p", "ok": True, "passes": True}], "all_pass": True}


def verify(package: Path, call: FakeWorker, **overrides):
    (package / "model.py").write_text("def build_model():\n    raise NotImplementedError\n")
    arguments = {
        "model_file": "model.py",
        "input_shape": [1, 3, 8, 8],
        "model_paths": ["net.mlpackage"],
        "cwd": package,
        "ml_python": sys.executable,
        "call": call,
    }
    arguments.update(overrides)
    return tools.verify_numerics(**arguments)


def test_verify_sends_resolved_paths_and_the_threshold(package: Path) -> None:
    worker = FakeWorker(VERIFY_ANSWER)
    result = verify(package, worker)
    command, request = worker.calls[0]
    assert command == "verify"
    assert request["model_paths"] == [str((package / "net.mlpackage").resolve())]
    assert request["samples"] == 8 and request["seed"] == 0 and request["min_top1"] == 0.99
    assert request["compute_units"] == "cpu_only"
    assert any("random normal" in note for note in result["notes"])
    assert any("executed on this Mac" in note for note in result["notes"])


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"model_paths": []}, "model_paths"),
        ({"model_paths": ["net.mlpackage"] * 9}, "model_paths"),
        ({"samples": 0}, "samples"),
        ({"samples": 65}, "samples"),
        ({"seed": -1}, "seed"),
        ({"min_top1": 1.5}, "min_top1"),
        ({"compute_units": "gpu"}, "compute_units"),
        ({"input_shape": []}, "input_shape"),
        ({"model_paths": ["gone.mlpackage"]}, "not found"),
        ({"model_file": "missing.py"}, "not found"),
    ],
)
def test_verify_rejects_bad_arguments_before_running(package: Path, overrides: dict, message: str) -> None:
    worker = FakeWorker(VERIFY_ANSWER)
    with pytest.raises(ToolFailure, match=message):
        verify(package, worker, **overrides)
    assert worker.calls == []


BENCH_ANSWER = {
    "models": [{"path": "p", "units": {"cpu_only": {"ok": True, "median_ms": 1.0}}, "fastest_unit": "cpu_only"}],
    "settings": {},
}


def bench(package: Path, call: FakeWorker, **overrides):
    arguments = {"model_paths": ["net.mlpackage"], "cwd": package, "ml_python": sys.executable, "call": call}
    arguments.update(overrides)
    return tools.benchmark_model(**arguments)


def test_benchmark_sends_defaults_and_resolved_paths(package: Path) -> None:
    worker = FakeWorker(BENCH_ANSWER)
    result = bench(package, worker)
    command, request = worker.calls[0]
    assert command == "benchmark"
    assert request["model_paths"] == [str((package / "net.mlpackage").resolve())]
    assert request["compute_units"] == ["cpu_only", "cpu_and_gpu", "cpu_and_ne", "all"]
    assert (request["warmup"], request["runs"], request["seed"], request["max_seconds_per_unit"]) == (10, 100, 0, 60)
    assert result["models"][0]["size_mb"] >= 0
    assert any("not on an iPhone" in note for note in result["notes"])


def test_benchmark_removes_repeated_units_and_keeps_the_order(package: Path) -> None:
    worker = FakeWorker(BENCH_ANSWER)
    bench(package, worker, compute_units=["all", "cpu_only", "all"])
    assert worker.calls[0][1]["compute_units"] == ["all", "cpu_only"]


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"model_paths": []}, "model_paths"),
        ({"model_paths": ["net.mlpackage"] * 9}, "model_paths"),
        ({"compute_units": ["gpu"]}, "Unknown compute unit"),
        ({"warmup": -1}, "warmup"),
        ({"warmup": 101}, "warmup"),
        ({"runs": 4}, "runs"),
        ({"runs": 1001}, "runs"),
        ({"runs": True}, "runs"),
        ({"seed": -1}, "seed"),
        ({"max_seconds_per_unit": 4}, "max_seconds_per_unit"),
        ({"model_paths": ["gone.mlpackage"]}, "not found"),
        ({"ml_python": ""}, "ml_python"),
    ],
)
def test_benchmark_rejects_bad_arguments_before_running(package: Path, overrides: dict, message: str) -> None:
    worker = FakeWorker(BENCH_ANSWER)
    with pytest.raises(ToolFailure, match=message):
        bench(package, worker, **overrides)
    assert worker.calls == []
