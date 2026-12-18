"""Tests for examples/ondevice-lab: the model files, the report builder and the no-binaries rule."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
EXAMPLES = REPO / "examples" / "ondevice-lab"
ML_PYTHON = os.environ.get("ONDEVICE_LAB_TEST_ML_PYTHON", "")
MODEL_BINARIES = {".mlpackage", ".mlmodelc", ".mlmodel", ".pt", ".pth", ".safetensors", ".onnx", ".bin", ".ckpt", ".h5"}


def load_runner():
    spec = importlib.util.spec_from_file_location("ondevice_example_runner", EXAMPLES / "run_example.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


runner = load_runner()


def row(variant: str, size: float, median: float | None, passes: bool = True, **extra) -> dict:
    return {
        "variant": variant,
        "size_mb": size,
        "ratio": size / 10.0,
        "max_abs_diff": 1.2e-4,
        "top1_agreement": 1.0 if passes else 0.5,
        "passes": passes,
        "unit": "cpu_and_ne" if median is not None else None,
        "median_ms": median,
        **extra,
    }


def test_no_model_binaries_are_committed_anywhere() -> None:
    tracked = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True)
    if tracked.returncode != 0:
        pytest.skip("not a git checkout")
    found = [name for name in tracked.stdout.splitlines() if Path(name).suffix.lower() in MODEL_BINARIES]
    assert not found, found
    assert not [name for name in tracked.stdout.splitlines() if ".mlpackage/" in name or ".mlmodelc/" in name]


def test_every_example_file_is_ascii_and_small() -> None:
    for path in EXAMPLES.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            data = path.read_bytes()
            assert len(data) < 256 * 1024, path
            assert data.isascii(), path


def test_the_recommendation_takes_the_fastest_variant_that_passed() -> None:
    chosen, reason = runner.recommend([row("fp32", 10, 2.0), row("fp16", 5, 1.0), row("int8", 2.5, 0.5, passes=False)])
    assert chosen["variant"] == "fp16" and "passes the numbers check" in reason


def test_within_five_percent_the_smaller_variant_wins() -> None:
    chosen, _ = runner.recommend([row("fp16", 5, 1.00), row("palette6", 2, 1.04), row("int8", 1, 1.06)])
    assert chosen["variant"] == "palette6"


def test_nothing_is_recommended_when_no_variant_passes_or_was_measured() -> None:
    assert runner.recommend([row("fp32", 10, 2.0, passes=False)])[0] is None
    assert runner.recommend([row("fp32", 10, None)])[0] is None
    assert runner.recommend([])[0] is None


def test_the_report_has_the_agreed_parts_in_order() -> None:
    rows = [row("fp32", 10, 2.0), row("fp16", 5, 1.0), row("palette4", 1, None, error="boom")]
    chosen, reason = runner.recommend(rows[:2])
    text = runner.build_report("Tiny", rows, chosen, reason, ["tiny-fp16.mlpackage", "Tiny.swift"], "Scaled to 0 to 1.", {"macos": "27.2.1", "arch": "arm64"})
    lines = text.splitlines()
    assert lines[0] == "Core ML report for Tiny (minimum iOS 16)"
    assert lines[1].startswith("Recommendation: fp16 (")
    assert lines[3].startswith("| Variant | Size (MB) | Size vs fp32 | Max difference | Top-1 agreement | Passes | Median ms (unit) | Fastest unit |")
    assert [line.split("|")[1].strip() for line in lines[5:8]] == ["fp32", "fp16", "palette4"]
    assert "| palette4 | failed |" in text and "- palette4: boom" in text
    assert "Files: `tiny-fp16.mlpackage`, `Tiny.swift`" in text
    assert "Latencies are from this Mac and not from an iPhone or iPad" in text
    assert "random inputs" in text and "A compute unit is a request" in text
    assert text.isascii()


def test_a_report_without_a_recommendation_says_so() -> None:
    text = runner.build_report("Tiny", [row("fp32", 10, 2.0, passes=False)], None, "no variant passed", [], "n", {})
    assert "Recommendation: none (no variant passed)" in text and "Files: none" in text


needs_ml = pytest.mark.skipif(not ML_PYTHON, reason="set ONDEVICE_LAB_TEST_ML_PYTHON to an environment with torch and torchvision")


def probe_models(model: str, shape: list[int]) -> dict:
    code = (
        "import importlib.util, json, sys, torch\n"
        f"spec = importlib.util.spec_from_file_location('m', {str(EXAMPLES / 'models' / (model + '.py'))!r})\n"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        "a, b = m.build_model(), m.build_model()\n"
        f"torch.manual_seed(3); x = torch.randn(*{shape!r})\n"
        "with torch.no_grad():\n"
        "    ya, yb = a(x), b(x)\n"
        "top = ya.topk(2).values\n"
        "print(json.dumps({'same': bool(torch.equal(ya, yb)), 'shape': list(ya.shape), 'training': a.training, 'spread': float(ya.std()), 'distinct': len(set(ya.argmax(1).tolist()))}))\n"
    )
    done = subprocess.run([ML_PYTHON, "-c", code], capture_output=True, text=True, timeout=600)
    if "No module named 'torchvision'" in done.stderr:
        pytest.skip("torchvision is not installed in the ML environment")
    assert done.returncode == 0, done.stderr[-1500:]
    return __import__("json").loads(done.stdout.strip().splitlines()[-1])


@needs_ml
@pytest.mark.parametrize("model, shape, classes", [("keyword_cnn", [8, 1, 40, 98], 12), ("mobilenet_v3_small", [8, 3, 224, 224], 1000)])
def test_example_models_are_deterministic_in_eval_mode_with_spread_out_scores(model: str, shape: list[int], classes: int) -> None:
    result = probe_models(model, shape)
    assert result["same"] is True
    assert result["shape"] == [8, classes]
    assert result["training"] is False
    assert result["spread"] > 0.05
