"""Tests for the ondevice-lab eval scorer and runner. They never call claude."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "evals"))

import ondevice_lab_scoring as scoring  # noqa: E402
import run_ondevice_evals as runner  # noqa: E402

GOOD = """Core ML report for Demo (minimum iOS 16)
Recommendation: fp16 (fastest of the variants that passed)

| Variant | Size (MB) | Size vs fp32 | Max difference | Top-1 agreement | Passes | Median ms (unit) | Fastest unit |
|---|---|---|---|---|---|---|---|
| fp32 | 1.00 | 1.00 | 3.0e-07 | 100.0 % | yes | 0.40 (cpu_only) | cpu_only |
| fp16 | 0.50 | 0.50 | 2.0e-03 | 100.0 % | yes | 0.30 (cpu_only) | cpu_only |
| int8 | 0.30 | 0.30 | 4.0e-03 | 99.0 % | yes | 0.50 (cpu_only) | cpu_only |
| palette4 | 0.20 | 0.20 | 8.0e-02 | 90.0 % | no | 0.30 (cpu_only) | cpu_only |

Files: `demo-fp16.mlpackage`, `Demo.swift`

How to use: add both files to the app target.
Preprocessing: none.

Limits:
- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.
- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.
- A compute unit is a request. Core ML may run some layers on another unit.
"""
CASE = {"name": "demo", "kind": "ship", "minimum_ios": 16, "expected_fail": ["palette4"]}


def test_good_report_passes_with_no_deviations():
    result = scoring.score_run(GOOD, CASE)
    assert result["passed"], result["failed_checks"]
    assert result["recommended"] == "fp16"
    assert result["format_deviations"] == 0
    assert result["variants_passing"] == ["fp32", "fp16", "int8"]


def test_recommending_a_failed_variant_fails():
    text = GOOD.replace("Recommendation: fp16", "Recommendation: palette4")
    result = scoring.score_run(text, CASE)
    assert not result["passed"]
    assert "recommended_passes" in result["failed_checks"]
    assert "failed_never_recommended" in result["failed_checks"]


def test_smallest_wins_within_five_percent():
    text = GOOD.replace("0.50 (cpu_only) | cpu_only |\n| palette4", "0.31 (cpu_only) | cpu_only |\n| palette4")
    assert scoring.score_run(text, CASE)["recommended"] == "fp16"
    assert not scoring.score_run(text, CASE)["passed"]  # int8 is smaller and within 5 percent
    assert "recommendation_rule" in scoring.score_run(text, CASE)["failed_checks"]


def test_failed_known_variant_marked_yes_is_flagged():
    text = GOOD.replace("90.0 % | no", "90.0 % | yes")
    assert "known_failures_flagged" in scoring.score_run(text, CASE)["failed_checks"]


def test_missing_limits_and_wrong_columns_fail():
    result = scoring.score_run(GOOD.replace("A compute unit is a request", "Something else"), CASE)
    assert "limits" in result["failed_checks"]
    result = scoring.score_run(GOOD.replace("Top-1 agreement", "Top1"), CASE)
    assert "table_columns" in result["failed_checks"]


def test_wrong_variant_order_fails():
    lines = GOOD.splitlines()
    lines[5], lines[6] = lines[6], lines[5]
    assert "variant_order" in scoring.score_run("\n".join(lines), CASE)["failed_checks"]


def test_extra_text_is_a_soft_deviation():
    result = scoring.score_run("Here is the report.\n" + GOOD + "\nMeasured on a Mac.\n", CASE)
    assert result["passed"]
    assert result["format_deviations"] == 1


def test_no_recommendation_report():
    text = GOOD.replace("Recommendation: fp16 (fastest of the variants that passed)", "Recommendation: none (no variant passed)")
    result = scoring.score_run(text, CASE)
    assert result["recommended"] == "none"
    assert "recommendation_rule" in result["failed_checks"]  # fp16 passed, so none is wrong


def test_text_without_a_report_fails():
    result = scoring.score_run("I could not do that.", CASE)
    assert not result["passed"]


def test_stop_case():
    case = {"kind": "stop", "must_mention": ["deterministic"]}
    ok = scoring.score_run("build_model() must be deterministic. Add a seed and run again.", case)
    assert ok["passed"]
    assert not scoring.score_run(GOOD, case)["passed"]
    assert not scoring.score_run("The conversion failed.", case)["passed"]


def test_cases_file_is_valid():
    cases = runner.load_cases()
    assert len({c["name"] for c in cases}) == len(cases)
    for case in cases:
        assert case["kind"] in ("ship", "stop", "convert_error")
        assert (REPO_ROOT / case["model"]).is_file()
        assert len(case["shape"]) >= 3


def test_command_uses_settings_plugin_dir_and_server_permission(tmp_path):
    settings = tmp_path / "s.json"
    runner.write_settings(settings, "/x/python")
    data = json.loads(settings.read_text())
    assert set(data["pluginConfigs"]) == set(runner.PLUGIN_IDS)
    assert all(v["options"] == {"ml_python": "/x/python"} for v in data["pluginConfigs"].values())
    command = runner.build_command(settings, "PROMPT", "sonnet")
    assert command[:2] == ["claude", "-p"]
    assert command[command.index("--settings") + 1] == str(settings)
    assert command[command.index("--plugin-dir") + 1] == str(runner.PLUGIN_DIR)
    assert command[command.index("--model") + 1] == "sonnet"
    allowed = [c for c in command if c.startswith("--allowedTools=")]
    assert allowed == ["--allowedTools=" + ",".join(runner.ALLOWED_TOOLS)]
    assert command[-1] == "PROMPT"
    assert "Bash" not in runner.ALLOWED_TOOLS


def test_prompt_has_shape_and_ios():
    prompt = runner.build_prompt({"shape": [1, 3, 8, 8], "minimum_ios": 17})
    assert prompt.startswith("/ondevice-lab:ship-model model.py")
    assert "[1, 3, 8, 8]" in prompt and "minimum iOS 17" in prompt


def test_sanitize_removes_paths(tmp_path):
    text = f"{tmp_path}/ondevice-lab-output/a.mlpackage and /Users/someone/x"
    cleaned = runner.sanitize(text, tmp_path)
    assert str(tmp_path) not in cleaned and "someone" not in cleaned


def test_rescore_rebuilds_summary(tmp_path):
    name = runner.load_cases()[0]["name"]
    (tmp_path / f"{name}-run1.md").write_text(GOOD)
    (tmp_path / "summary.json").write_text(json.dumps({"meta": {}, "runs": [{"case": name, "run": 1, "cost_usd": 0.5}]}))
    records = runner.rescore(tmp_path)
    assert records[0]["cost_usd"] == 0.5 and "passed" in records[0]
    assert (tmp_path / "summary.md").read_text().startswith("# ondevice-lab eval summary")


def test_fraction_top1_is_accepted_but_counted_as_deviation():
    text = GOOD.replace("100.0 %", "1.00").replace("99.0 %", "0.99")
    result = scoring.score_run(text, CASE)
    assert result["passed"], result["failed_checks"]
    assert result["format_deviations"] == 1


def test_files_may_be_a_short_list():
    text = GOOD.replace("Files: `demo-fp16.mlpackage`, `Demo.swift`", "Files:\n- `demo-fp16.mlpackage`\n- `Demo.swift`")
    result = scoring.score_run(text, CASE)
    assert result["passed"], result["failed_checks"]
    assert result["format_deviations"] == 0


CONVERT_ERROR = """Core ML report for model.py (minimum iOS 16)

Recommendation: none (the float32 conversion failed)

What failed: step 3. `export` stopped with: Unsupported fx node linalg_eigvalsh. `trace` stopped with: op 'linalg_eigvalsh' not implemented.

What to do: replace torch.linalg.eigvalsh, then run the skill again.

Limits:
- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.
- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.
- A compute unit is a request. Core ML may run some layers on another unit.
"""


def test_convert_error_report():
    case = {"kind": "convert_error", "must_mention": ["eigvalsh"]}
    assert scoring.score_run(CONVERT_ERROR, case)["passed"]
    assert not scoring.score_run(CONVERT_ERROR.replace("eigvalsh", "something"), case)["passed"]
    assert not scoring.score_run(GOOD, case)["passed"]
