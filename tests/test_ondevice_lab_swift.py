"""Tests for the Swift wrapper generator and the generate_swift_wrapper tool.

The compiler tests need macOS with Xcode. Everything else runs anywhere.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent / "plugins" / "ondevice-lab" / "server"
sys.path.insert(0, str(SERVER_DIR))

from ondevice_lab import swift, tools  # noqa: E402
from ondevice_lab.runner import ToolFailure  # noqa: E402

needs_swiftc = pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("xcrun") is None,
    reason="the Swift compiler checks need macOS with Xcode",
)


def feature(name: str, shape=None, dtype: str = "FLOAT32", kind: str = "multiArrayType", **extra) -> dict:
    return {"name": name, "kind": kind, "dtype": dtype, "shape": shape if shape is not None else [1, 3, 8, 8], **extra}


def info(inputs=None, outputs=None, minimum_ios: str = "iOS16") -> dict:
    return {
        "minimum_ios": minimum_ios,
        "inputs": inputs if inputs is not None else [feature("input")],
        "outputs": outputs if outputs is not None else [feature("var_42", shape=[])],
    }


class FakeWorker:
    def __init__(self, answer: dict) -> None:
        self.answer = answer
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, interpreter, command, request, **kwargs) -> dict:
        self.calls.append((command, request))
        return dict(self.answer)


# --- names -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "stem, expected",
    [("net", "Net"), ("mobilenet_v3-small", "MobilenetV3Small"), ("3d-model", "Model3dModel"), ("---", ""), ("a.b", "AB")],
)
def test_type_names_come_from_the_file_stem(stem: str, expected: str) -> None:
    assert swift.type_name_from(stem) == expected


@pytest.mark.parametrize(
    "name, expected",
    [("input", "input"), ("var_42", "var42"), ("class", "classValue"), ("1st-layer", "feature1stLayer"), ("a.b:c", "aBC"), ("___", "value")],
)
def test_feature_names_become_safe_identifiers(name: str, expected: str) -> None:
    assert swift.identifier_from(name, set()) == expected


def test_clashing_identifiers_get_numbers() -> None:
    taken: set[str] = set()
    assert [swift.identifier_from(name, taken) for name in ("a_b", "a-b", "aB")] == ["aB", "aB2", "aB3"]


# --- generated text ----------------------------------------------------------------------------


def test_the_wrapper_has_the_public_surface_the_spec_asks_for() -> None:
    source = swift.render(info(), "Net", "net", "Pixels scaled to 0 to 1.")
    for expected in (
        "public protocol NetPredicting: Sendable",
        "func predict(_ input: NetInput) async throws -> NetOutput",
        "public actor Net: NetPredicting",
        "public struct NetInput: Sendable",
        "public struct NetOutput: Sendable",
        "public enum NetError: Error, Sendable, Equatable",
        "computeUnits: MLComputeUnits = .all",
        '"mlmodelc"',
        "// Preprocessing: Pixels scaled to 0 to 1.",
        "@available(iOS 16.0, macOS 13.0, *)",
        "[1, 3, 8, 8]",
    ):
        assert expected in source, expected


def test_the_wrapper_never_force_unwraps_or_touches_the_main_thread() -> None:
    source = swift.render(info(), "Net", "net")
    assert "MainActor" not in source and "DispatchQueue.main" not in source
    code = "\n".join(line.split("//")[0] for line in source.splitlines())
    assert not re.search(r"[A-Za-z0-9_\)\]]!(?!=)", code), "force unwrap found"
    assert "try!" not in code and "as!" not in code
    assert source.isascii()


def test_without_a_note_the_wrapper_says_preprocessing_was_not_recorded() -> None:
    assert "Preprocessing: not recorded" in swift.render(info(), "Net", "net")


def test_several_inputs_and_outputs_are_all_wired() -> None:
    source = swift.render(
        info(inputs=[feature("image", [1, 3, 4, 4]), feature("mask", [1, 1, 4, 4])], outputs=[feature("scores"), feature("embedding")]),
        "Pair",
        "pair",
    )
    for expected in ('features["image"]', 'features["mask"]', 'name: "scores"', 'name: "embedding"', "public init(image: [Float], mask: [Float])"):
        assert expected in source, expected


def test_availability_follows_the_model_but_never_goes_below_ios_16() -> None:
    assert "iOS 16.0, macOS 13.0" in swift.render(info(minimum_ios="iOS15"), "Net", "net")
    assert "iOS 17.0, macOS 14.0" in swift.render(info(minimum_ios="iOS17"), "Net", "net")
    assert "iOS 26.0, macOS 26.0" in swift.render(info(minimum_ios="iOS26"), "Net", "net")


@pytest.mark.parametrize(
    "bad, message",
    [
        (info(inputs=[feature("x", kind="imageType")]), "not a multi-array"),
        (info(inputs=[feature("x", dtype="FLOAT16")]), "not FLOAT32"),
        (info(inputs=[feature("x", shape=[])]), "fixed shape"),
        (info(inputs=[feature("x", shape_range=[[1, 8]])]), "fixed shape"),
        (info(outputs=[feature("y", kind="dictionaryType")]), "not a multi-array"),
        (info(inputs=[]), "no inputs"),
        (info(inputs=[feature('bad"name')]), "characters"),
    ],
)
def test_models_the_wrapper_cannot_handle_are_refused_with_a_reason(bad: dict, message: str) -> None:
    with pytest.raises(swift.WrapperProblem, match=message):
        swift.render(bad, "Net", "net")


@pytest.mark.parametrize("name", ["net", "Net Model", "1Net", "Net-2", "", "N" * 65])
def test_bad_type_names_are_refused(name: str) -> None:
    with pytest.raises(swift.WrapperProblem, match="type_name"):
        swift.render(info(), name, "net")


@pytest.mark.parametrize("note", ["line\nbreak\twith tab is fine", "caf\u00e9", "x" * 301, "*/ not a problem"])
def test_notes_are_plain_ascii_and_short(note: str) -> None:
    if note.startswith("line") or note.startswith("*/"):
        assert "\n" not in swift.render(info(), "Net", "net", note).split("// Preprocessing: ")[1].split("\n")[0]
    else:
        with pytest.raises(swift.WrapperProblem, match="preprocessing_note"):
            swift.render(info(), "Net", "net", note)


# --- the tool ----------------------------------------------------------------------------------


@pytest.fixture()
def package(tmp_path: Path) -> Path:
    folder = tmp_path / "mobile-net.mlpackage"
    folder.mkdir()
    (folder / "weights.bin").write_bytes(b"x" * 10)
    return tmp_path


def wrapper(package: Path, worker: FakeWorker, **overrides):
    arguments = {"model_path": "mobile-net.mlpackage", "cwd": package, "ml_python": sys.executable, "call": worker}
    arguments.update(overrides)
    return tools.generate_swift_wrapper(**arguments)


def test_the_tool_writes_a_new_swift_file_and_never_overwrites(package: Path) -> None:
    worker = FakeWorker(info())
    first = wrapper(package, worker)
    second = wrapper(package, worker)
    assert first["type_name"] == "MobileNet"
    assert Path(first["output_path"]).name == "MobileNet.swift"
    assert Path(second["output_path"]).name == "MobileNet-2.swift"
    assert Path(first["output_path"]).read_text().count("public actor MobileNet") == 1
    assert worker.calls[0][0] == "inspect"
    assert first["resource_name"] == "mobile-net" and first["protocol_name"] == "MobileNetPredicting"
    assert first["inputs"] == [{"name": "input", "shape": [1, 3, 8, 8]}]


def test_the_tool_uses_the_given_type_name_and_folder(package: Path) -> None:
    result = wrapper(package, FakeWorker(info()), type_name="ImageClassifier", output_dir="swift-out")
    assert Path(result["output_path"]) == (package / "swift-out" / "ImageClassifier.swift").resolve()


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"type_name": "bad name"}, "type_name"),
        ({"output_dir": "../outside"}, "must not contain"),
        ({"preprocessing_note": "caf\u00e9"}, "preprocessing_note"),
        ({"model_path": "gone.mlpackage"}, "not found"),
        ({"ml_python": ""}, "ml_python"),
    ],
)
def test_the_tool_rejects_bad_arguments_before_running_the_worker(package: Path, overrides: dict, message: str) -> None:
    worker = FakeWorker(info())
    with pytest.raises(ToolFailure, match=message):
        wrapper(package, worker, **overrides)
    assert worker.calls == []
    assert not list(package.glob("**/*.swift"))


def test_a_model_the_wrapper_cannot_handle_leaves_no_file(package: Path) -> None:
    with pytest.raises(ToolFailure, match="not FLOAT32"):
        wrapper(package, FakeWorker(info(inputs=[feature("x", dtype="DOUBLE")])))
    assert not list(package.glob("**/*.swift"))


# --- the compiler ------------------------------------------------------------------------------

VARIANTS = {
    "single": info(),
    "multi": info(inputs=[feature("image", [1, 3, 4, 4]), feature("mask", [1, 1, 4, 4])], outputs=[feature("scores", [1, 10]), feature("class", [1])]),
    "odd_names": info(inputs=[feature("1st-layer.in:0", [2, 2])], outputs=[feature("var_9", [])], minimum_ios="iOS17"),
    "ios15_model": info(minimum_ios="iOS15"),
}


def typecheck(file: Path, target: str, sdk: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["xcrun", "--sdk", sdk, "swiftc", "-typecheck", "-swift-version", "6", "-warnings-as-errors", "-target", target, str(file)],
        capture_output=True,
        text=True,
        timeout=300,
    )


@needs_swiftc
@pytest.mark.parametrize("variant", sorted(VARIANTS))
@pytest.mark.parametrize("target, sdk", [("arm64-apple-ios16.0-simulator", "iphonesimulator"), ("arm64-apple-macos13.0", "macosx")])
def test_generated_wrappers_compile_in_swift_6_without_warnings(tmp_path: Path, variant: str, target: str, sdk: str) -> None:
    name = "Sample" + variant.title().replace("_", "")
    file = tmp_path / f"{name}.swift"
    file.write_text(swift.render(VARIANTS[variant], name, "sample"))
    result = typecheck(file, target, sdk)
    assert result.returncode == 0, result.stderr[-2000:]
    assert "warning" not in result.stderr


EXAMPLE_WRAPPERS = sorted((Path(__file__).resolve().parent.parent / "examples" / "ondevice-lab").glob("*/*.swift"))


def test_the_example_wrappers_exist() -> None:
    assert [path.name for path in EXAMPLE_WRAPPERS] == ["KeywordCNN.swift", "MobileNetV3Small.swift"]


@needs_swiftc
@pytest.mark.parametrize("path", EXAMPLE_WRAPPERS, ids=lambda p: p.name)
@pytest.mark.parametrize("target, sdk", [("arm64-apple-ios16.0-simulator", "iphonesimulator"), ("arm64-apple-macos13.0", "macosx")])
def test_the_saved_example_wrappers_compile_in_swift_6_without_warnings(path: Path, target: str, sdk: str) -> None:
    result = typecheck(path, target, sdk)
    assert result.returncode == 0, result.stderr[-2000:]
    assert "warning" not in result.stderr
