"""Tests for the --model and --resume logic of evals/run_evals.py. They never call claude."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "evals"))

import run_evals  # noqa: E402
from run_evals import build_command, can_reuse, load_previous_runs, merge_runs, report_path  # noqa: E402


def write_summary(out_dir: Path, runs: list[dict]) -> None:
    (out_dir / "summary.json").write_text(json.dumps({"runs": runs}), encoding="utf-8")


def test_build_command_without_model() -> None:
    command = build_command()
    assert "--model" not in command
    assert command[-1] == "/ios-reviewers:review-ios main"


def test_build_command_preapproves_only_read_only_git() -> None:
    command = build_command()
    allowed = [arg for arg in command if arg.startswith("--allowedTools=")]
    assert allowed == ["--allowedTools=" + ",".join(run_evals.GIT_COMMANDS)]
    assert all(entry.startswith("Bash(git ") for entry in run_evals.GIT_COMMANDS)


def test_build_command_with_model() -> None:
    command = build_command("claude-sonnet-5-5")
    index = command.index("--model")
    assert command[index + 1] == "claude-sonnet-5-5"
    assert command[-1] == "/ios-reviewers:review-ios main"


def test_load_previous_runs_without_summary(tmp_path: Path) -> None:
    assert load_previous_runs(tmp_path) == {}


def test_load_previous_runs_with_invalid_json(tmp_path: Path) -> None:
    (tmp_path / "summary.json").write_text("{not json", encoding="utf-8")
    assert load_previous_runs(tmp_path) == {}


def test_reuses_finished_run(tmp_path: Path) -> None:
    write_summary(tmp_path, [{"case": "demo", "run": 1, "detected": 5}])
    report_path(tmp_path, "demo", 1).write_text("report", encoding="utf-8")
    previous = load_previous_runs(tmp_path)
    assert can_reuse(tmp_path, "demo", 1, previous)


def test_does_not_reuse_run_with_error(tmp_path: Path) -> None:
    write_summary(tmp_path, [{"case": "demo", "run": 1, "error": "timeout after 600 s"}])
    report_path(tmp_path, "demo", 1).write_text("partial", encoding="utf-8")
    assert not can_reuse(tmp_path, "demo", 1, load_previous_runs(tmp_path))


def test_does_not_reuse_run_without_report(tmp_path: Path) -> None:
    write_summary(tmp_path, [{"case": "demo", "run": 1, "detected": 5}])
    assert not can_reuse(tmp_path, "demo", 1, load_previous_runs(tmp_path))


def test_does_not_reuse_report_without_summary_entry(tmp_path: Path) -> None:
    write_summary(tmp_path, [{"case": "demo", "run": 1, "detected": 5}])
    report_path(tmp_path, "demo", 2).write_text("report", encoding="utf-8")
    assert not can_reuse(tmp_path, "demo", 2, load_previous_runs(tmp_path))


def test_merge_runs_keeps_previous_and_replaces_errors() -> None:
    previous = {
        ("demo", 1): {"case": "demo", "run": 1, "detected": 5},
        ("demo", 2): {"case": "demo", "run": 2, "error": "timeout"},
        ("security-clean", 1): {"case": "security-clean", "run": 1, "clean_pass": True},
    }
    current = {("demo", 2): {"case": "demo", "run": 2, "detected": 4}}
    merged = merge_runs(previous, current, ["security-clean", "demo"])
    assert [(r["case"], r["run"]) for r in merged] == [("security-clean", 1), ("demo", 1), ("demo", 2)]
    assert merged[2] == {"case": "demo", "run": 2, "detected": 4}


def test_resume_skips_finished_runs_and_reruns_failed(tmp_path: Path, monkeypatch) -> None:
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    write_summary(
        out_dir,
        [
            {"case": "demo", "run": 1, "detected": 5, "expected": 5},
            {"case": "demo", "run": 2, "error": "usage limit"},
        ],
    )
    report_path(out_dir, "demo", 1).write_text("report", encoding="utf-8")
    calls = []

    def fake_run_case(case, run_number, out, model=None, version=None):
        calls.append((case["name"], run_number, model))
        return {"case": case["name"], "run": run_number, "detected": 3, "expected": 5}

    monkeypatch.setattr(run_evals, "run_case", fake_run_case)
    monkeypatch.setattr(run_evals, "claude_version", lambda: "test")
    monkeypatch.setattr(run_evals, "current_commit", lambda: "abc1234")
    monkeypatch.setattr(run_evals, "resolve_out", lambda path: out_dir)

    run_evals.main(["--case", "demo", "--runs", "2", "--model", "m1", "--out", str(out_dir), "--resume"])

    assert calls == [("demo", 2, "m1")]
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["requested_model"] == "m1"
    assert [(r["run"], r["detected"]) for r in summary["runs"]] == [(1, 5), (2, 3)]
    assert "Requested model: m1" in (out_dir / "summary.md").read_text(encoding="utf-8")


def test_rescore_rebuilds_summary_without_calling_claude(tmp_path: Path, monkeypatch) -> None:
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    case = {"name": "multi", "kind": "clean"}
    old = {
        "date_utc": "2026-11-29 22:56",
        "claude_version": "test",
        "requested_model": "m1",
        "models": ["m1"],
        "plugin_version": "0.1.0",
        "commit": "old1234",
        "runs": [
            {"case": "multi", "run": 1, "cost_usd": 0.5, "duration_seconds": 10.0, "clean_pass": True, "extra": 0},
            {"case": "multi", "run": 2, "error": "usage limit", "wall_seconds": 1.0},
        ],
    }
    (out_dir / "summary.json").write_text(json.dumps(old), encoding="utf-8")
    report_path(out_dir, "multi", 1).write_text(
        "iOS review of main (merge-base abc) to working tree (1 files)\n"
        "Verdict: REQUEST_CHANGES\n"
        "Findings:\n"
        "[major] Sources/App/File.swift:115, 122 - a - b - c\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(run_evals, "load_cases", lambda: [case])
    monkeypatch.setattr(run_evals, "current_commit", lambda: "new5678")
    monkeypatch.setattr(run_evals, "resolve_out", lambda path: out_dir)
    monkeypatch.setattr(run_evals, "run_claude", lambda *a, **k: (_ for _ in ()).throw(AssertionError("called")))

    assert run_evals.main(["--rescore", str(out_dir)]) == 0

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    first, second = summary["runs"]
    assert (first["clean_pass"], first["format_deviations"], first["cost_usd"]) == (False, 1, 0.5)
    assert second == {"case": "multi", "run": 2, "error": "usage limit", "wall_seconds": 1.0}
    assert (summary["commit"], summary["rescore_commit"]) == ("old1234", "new5678")
    assert summary["cases"][0]["format_deviations"] == 1
    text = (out_dir / "summary.md").read_text(encoding="utf-8")
    assert "Format deviations" in text
    assert "at commit new5678" in text
