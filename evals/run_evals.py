"""Run the review-ios eval cases in isolated temporary git repositories and score them.

Usage:
    .venv/bin/python evals/run_evals.py --case demo --runs 1 --out evals/ios-reviewers/results/smoke
    .venv/bin/python evals/run_evals.py --rescore evals/ios-reviewers/results/2026-11-29

Each case and run gets a fresh temporary repository outside this repository. The
reviewed code enters as a commit on a `change` branch, and review-ios is run against
`main`. The temporary repository is always deleted. Results are written only under --out.
--rescore rebuilds summary.json and summary.md from the reports in a directory, without
calling claude.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scoring import (  # noqa: E402
    check_selection,
    format_deviations,
    load_expected,
    parse_report,
    score_clean,
    score_defects,
    verdict_coherent,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
CASES_FILE = REPO_ROOT / "evals" / "ios-reviewers" / "cases.yaml"
PLUGIN_DIR = REPO_ROOT / "plugins" / "ios-reviewers"
PLUGINS_ROOT = REPO_ROOT / "plugins"
PROMPT = "/ios-reviewers:review-ios main"
TIMEOUT_SECONDS = 600
HOME_PATH_RE = re.compile(r"/Users/[^/\s]+")


def load_cases() -> list[dict[str, Any]]:
    data = yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))
    return data["cases"]


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def commit_all(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def copy_tree(source: Path, target: Path) -> None:
    shutil.copytree(source, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".DS_Store"))


def build_repo(repo: Path, case: dict[str, Any]) -> None:
    """Create `main` with the base commit and a `change` branch with the change commit."""
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Eval User")
    git(repo, "config", "user.email", "eval@example.com")
    git(repo, "config", "core.hooksPath", "/dev/null")
    git(repo, "config", "commit.gpgsign", "false")
    mode = case["mode"]
    if mode == "new-files":
        package = REPO_ROOT / case["package"]
        shutil.copy2(package / "Package.swift", repo / "Package.swift")
        commit_all(repo, "chore: add package manifest")
        git(repo, "switch", "-q", "-c", "change")
        copy_tree(package / "Sources", repo / "Sources")
        commit_all(repo, "feat: add sources")
    elif mode == "diff":
        copy_tree(REPO_ROOT / case["base"], repo)
        commit_all(repo, "feat: add app")
        git(repo, "switch", "-q", "-c", "change")
        copy_tree(REPO_ROOT / case["change"], repo)
        commit_all(repo, "feat: update app")
    elif mode == "added":
        copy_tree(REPO_ROOT / case["base"], repo)
        commit_all(repo, "feat: add app")
        git(repo, "switch", "-q", "-c", "change")
        change = REPO_ROOT / case["change"]
        for relative in case["added_files"]:
            target = repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(change / relative, target)
        commit_all(repo, "chore: add files")
    else:
        raise ValueError(f"{case['name']}: unknown mode {mode!r}")


def sanitize(text: str, temp_dir: Path) -> str:
    """Replace absolute paths of the temporary repo and of home folders with relative ones."""
    for root in sorted({str(temp_dir), str(temp_dir.resolve())}, key=len, reverse=True):
        text = text.replace(root + "/", "").replace(root, ".")
    for root in sorted({str(REPO_ROOT), str(REPO_ROOT.resolve())}, key=len, reverse=True):
        text = text.replace(root + "/", "").replace(root, ".")
    return HOME_PATH_RE.sub("~", text)


def model_from(payload: dict[str, Any]) -> str | None:
    if isinstance(payload.get("model"), str):
        return payload["model"]
    usage = payload.get("modelUsage")
    if isinstance(usage, dict) and usage:
        return ", ".join(sorted(usage))
    return None


# Read-only git commands the review-ios skill runs. The directory does not accept them in the
# skill's allowed-tools, so non-interactive runs pre-approve them here.
GIT_COMMANDS = (
    "Bash(git rev-parse *)",
    "Bash(git symbolic-ref *)",
    "Bash(git merge-base *)",
    "Bash(git diff *)",
    "Bash(git ls-files *)",
)


def build_command(model: str | None = None) -> list[str]:
    command = [
        "claude", "-p",
        "--setting-sources", "project",
        "--output-format", "json",
        "--plugin-dir", str(PLUGIN_DIR),
        "--allowedTools=" + ",".join(GIT_COMMANDS),
    ]
    if model:
        command += ["--model", model]
    return command + [PROMPT]


def run_claude(repo: Path, model: str | None = None) -> dict[str, Any]:
    command = build_command(model)
    started = time.monotonic()
    try:
        with open("/dev/null", "rb") as devnull:
            completed = subprocess.run(
                command, cwd=repo, stdin=devnull, capture_output=True, text=True, timeout=TIMEOUT_SECONDS
            )
    except subprocess.TimeoutExpired:
        return {"error": f"timeout after {TIMEOUT_SECONDS} s", "wall_seconds": time.monotonic() - started}
    wall = time.monotonic() - started
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        tail = (completed.stderr or completed.stdout).strip()[-500:]
        return {"error": f"exit {completed.returncode}, output is not JSON: {tail}", "wall_seconds": wall}
    return {"payload": payload, "wall_seconds": wall, "exit_code": completed.returncode}


def score_run(case: dict[str, Any], text: str) -> dict[str, Any]:
    report = parse_report(text)
    scores: dict[str, Any] = {
        "header": report.header,
        "verdict": report.verdict,
        "verdict_coherent": verdict_coherent(report),
        "findings": len(report.findings),
        "header_ok": report.header_ok,
        "format_deviations": format_deviations(report.findings) + report.skipped_format_deviations,
        "reviewers_run": report.reviewers_run,
        "reviewers_skipped": report.reviewers_skipped,
    }
    if case["kind"] == "defects":
        result = score_defects(report.findings, load_expected(REPO_ROOT / case["expected"]))
        scores.update(
            detected=result["detected"],
            expected=result["expected"],
            severity_ok=result["severity_ok"],
            extra=result["extra"],
            defects=result["defects"],
        )
    elif case["kind"] == "clean":
        result = score_clean(report.findings)
        scores.update(clean_pass=result["pass"], extra=result["extra"])
    else:
        scores["extra"] = len(report.findings)
    if case.get("reviewers") or case.get("no_ios_changes"):
        selection = check_selection(report, case)
        scores["selection_ok"] = selection["ok"]
        scores["selection"] = selection
    return scores


def run_case(
    case: dict[str, Any], run_number: int, out_dir: Path, model: str | None = None, version: str | None = None
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "case": case["name"],
        "run": run_number,
        "requested_model": model,
        "claude_version": version,
    }
    temp_dir = Path(tempfile.mkdtemp(prefix="review-"))
    try:
        build_repo(temp_dir, case)
        outcome = run_claude(temp_dir, model)
        record["wall_seconds"] = round(outcome["wall_seconds"], 1)
        if "error" in outcome:
            record["error"] = sanitize(outcome["error"], temp_dir)
            return record
        payload = outcome["payload"]
        text = sanitize(str(payload.get("result") or ""), temp_dir)
        report_path(out_dir, case["name"], run_number).write_text(text + "\n", encoding="utf-8")
        record.update(
            duration_seconds=round(payload.get("duration_ms", 0) / 1000, 1),
            cost_usd=payload.get("total_cost_usd"),
            num_turns=payload.get("num_turns"),
            model=model_from(payload),
            is_error=payload.get("is_error"),
        )
        if payload.get("is_error"):
            record["error"] = "claude reported an error: " + " ".join(text.split())[:300]
            return record
        record.update(score_run(case, text))
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return record


def claude_version() -> str:
    try:
        completed = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=60)
        return completed.stdout.strip() or completed.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"unknown ({exc.__class__.__name__})"


def fmt(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def aggregate(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for name in dict.fromkeys(r["case"] for r in records):
        runs = [r for r in records if r["case"] == name]
        ok = [r for r in runs if "error" not in r]

        def rate(key: str) -> str | None:
            values = [r[key] for r in ok if key in r]
            return f"{sum(values)}/{len(values)}" if values else None

        rows.append(
            {
                "case": name,
                "runs": len(runs),
                "errors": len(runs) - len(ok),
                "mean_detected": mean([r["detected"] for r in ok if "detected" in r]),
                "expected": next((r["expected"] for r in ok if "expected" in r), None),
                "mean_severity_ok": mean([r["severity_ok"] for r in ok if "severity_ok" in r]),
                "clean_pass": rate("clean_pass"),
                "selection_ok": rate("selection_ok"),
                "verdict_coherent": rate("verdict_coherent"),
                "header_ok": rate("header_ok"),
                "mean_extra": mean([r["extra"] for r in ok if "extra" in r]),
                "format_deviations": sum(r.get("format_deviations", 0) for r in ok),
                "mean_duration_s": mean([r["duration_seconds"] for r in ok if "duration_seconds" in r]),
                "total_cost_usd": round(sum(r.get("cost_usd") or 0 for r in ok), 4),
            }
        )
    return rows


def write_summary(out_dir: Path, meta: dict[str, Any], records: list[dict[str, Any]]) -> None:
    rows = aggregate(records)
    summary = {**meta, "runs": records, "cases": rows}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# review-ios eval summary",
        "",
        f"- Date (UTC): {meta['date_utc']}",
        f"- Claude Code: {meta['claude_version']}",
        f"- Requested model: {meta.get('requested_model') or 'CLI default'}",
        f"- Models reported: {', '.join(meta['models']) or 'not reported'}",
        f"- Plugin version: {meta['plugin_version']}",
        f"- Commit: {meta['commit']}",
    ]
    if meta.get("rescored_utc"):
        lines.append(f"- Rescored (UTC): {meta['rescored_utc']} at commit {meta['rescore_commit']}")
    lines += [
        "",
        "## Runs",
        "",
        "| Case | Run | Detected | Severity OK | Clean pass | Selection OK | Verdict coherent | Extra | Duration (s) | Cost (USD) |",
        "|------|-----|----------|-------------|------------|--------------|------------------|-------|--------------|------------|",
    ]
    for r in records:
        if "error" in r:
            lines.append(f"| {r['case']} | {r['run']} | error: {str(r['error']).replace('|', '/')} | | | | | | {fmt(r.get('wall_seconds'))} | |")
            continue
        detected = f"{r['detected']}/{r['expected']}" if "detected" in r else "-"
        severity = f"{r['severity_ok']}/{r['expected']}" if "severity_ok" in r else "-"
        lines.append(
            f"| {r['case']} | {r['run']} | {detected} | {severity} | {fmt(r.get('clean_pass'))} | "
            f"{fmt(r.get('selection_ok'))} | {fmt(r.get('verdict_coherent'))} | {fmt(r.get('extra'))} | "
            f"{fmt(r.get('duration_seconds'))} | {fmt(r.get('cost_usd'))} |"
        )
    lines += [
        "",
        "## By case",
        "",
        "| Case | Runs | Errors | Mean detected | Mean severity OK | Clean pass | Selection OK | Verdict coherent | Header OK | Mean extra | Format deviations | Mean duration (s) | Total cost (USD) |",
        "|------|------|--------|---------------|------------------|------------|--------------|------------------|-----------|------------|-------------------|-------------------|------------------|",
    ]
    for row in rows:
        detected = f"{fmt(row['mean_detected'])}/{fmt(row['expected'])}" if row["expected"] else "-"
        severity = f"{fmt(row['mean_severity_ok'])}/{fmt(row['expected'])}" if row["expected"] else "-"
        lines.append(
            f"| {row['case']} | {row['runs']} | {row['errors']} | {detected} | {severity} | {fmt(row['clean_pass'])} | "
            f"{fmt(row['selection_ok'])} | {fmt(row['verdict_coherent'])} | {fmt(row['header_ok'])} | {fmt(row['mean_extra'])} | "
            f"{row['format_deviations']} | {fmt(row['mean_duration_s'])} | {row['total_cost_usd']} |"
        )
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def report_path(out_dir: Path, case_name: str, run_number: int) -> Path:
    return out_dir / f"{case_name}-run{run_number}.md"


def load_previous_runs(out_dir: Path) -> dict[tuple[str, int], dict[str, Any]]:
    """Return the run records of an earlier summary.json in out_dir, keyed by (case, run)."""
    path = out_dir / "summary.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return {(r["case"], int(r["run"])): r for r in data.get("runs", []) if "case" in r and "run" in r}


def can_reuse(out_dir: Path, case_name: str, run_number: int, previous: dict[tuple[str, int], dict[str, Any]]) -> bool:
    """A run is reused when its report file exists and its summary entry has no error."""
    record = previous.get((case_name, run_number))
    return record is not None and "error" not in record and report_path(out_dir, case_name, run_number).is_file()


def merge_runs(
    previous: dict[tuple[str, int], dict[str, Any]],
    current: dict[tuple[str, int], dict[str, Any]],
    case_order: list[str],
) -> list[dict[str, Any]]:
    """Combine earlier and current records; current wins. Sort by case order, then run."""
    merged = {**previous, **current}
    order = {name: index for index, name in enumerate(case_order)}
    return sorted(merged.values(), key=lambda r: (order.get(r["case"], len(order)), r["case"], int(r["run"])))


# Fields of a run record that come from the claude run itself and survive a rescore.
RUN_FIELDS = (
    "case", "run", "requested_model", "claude_version", "wall_seconds", "error",
    "duration_seconds", "cost_usd", "num_turns", "model", "is_error",
)


def rescore(out_dir: Path) -> list[dict[str, Any]]:
    """Rebuild summary.json and summary.md from the reports in out_dir, without calling claude.

    Run metadata (duration, cost, model, errors) is kept from the earlier summary.json;
    the scores of every run without an error are computed again from its report.
    """
    path = out_dir / "summary.json"
    if not path.is_file():
        raise SystemExit(f"{path} not found")
    data = json.loads(path.read_text(encoding="utf-8"))
    cases = {c["name"]: c for c in load_cases()}
    records = []
    for old in data.get("runs", []):
        record = {key: old[key] for key in RUN_FIELDS if key in old}
        if "error" not in record:
            report = report_path(out_dir, record["case"], int(record["run"]))
            if record["case"] not in cases or not report.is_file():
                raise SystemExit(f"cannot rescore {record['case']} run {record['run']}: missing case or report")
            record.update(score_run(cases[record["case"]], report.read_text(encoding="utf-8")))
        records.append(record)
    meta = {key: value for key, value in data.items() if key not in {"runs", "cases"}}
    meta["rescored_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    meta["rescore_commit"] = current_commit()
    write_summary(out_dir, meta, records)
    return records


def resolve_out(path: str) -> Path:
    out_dir = Path(path).expanduser().resolve()
    if out_dir == PLUGINS_ROOT.resolve() or PLUGINS_ROOT.resolve() in out_dir.parents:
        raise SystemExit("--out must not be inside plugins/")
    return out_dir


def current_commit() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    return completed.stdout.strip() or "unknown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case", action="append", help="case name; repeat for several (default: all cases)")
    parser.add_argument("--runs", type=int, default=1, help="runs per case (default: 1)")
    parser.add_argument("--out", help="output directory for reports and summaries")
    parser.add_argument("--model", help="model passed to claude -p as --model (default: the CLI default)")
    parser.add_argument(
        "--resume",
        action="store_true",
        help="skip runs whose report exists and whose summary entry has no error",
    )
    parser.add_argument(
        "--rescore",
        metavar="DIR",
        help="rebuild summary.json and summary.md in DIR from its existing reports, without calling claude",
    )
    args = parser.parse_args(argv)
    if args.rescore:
        out_dir = resolve_out(args.rescore)
        records = rescore(out_dir)
        print(f"rescored {len(records)} run(s) in {out_dir / 'summary.md'}", file=sys.stderr)
        return 0
    if not args.out:
        parser.error("--out is required unless --rescore is given")
    if args.runs < 1:
        parser.error("--runs must be at least 1")

    all_cases = load_cases()
    case_order = [c["name"] for c in all_cases]
    cases = all_cases
    if args.case:
        known = {c["name"] for c in cases}
        unknown = [name for name in args.case if name not in known]
        if unknown:
            parser.error(f"unknown case(s): {', '.join(unknown)}; known: {', '.join(sorted(known))}")
        cases = [c for c in cases if c["name"] in args.case]

    out_dir = resolve_out(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    plugin = json.loads((PLUGIN_DIR / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    version = claude_version()
    meta: dict[str, Any] = {
        "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        "claude_version": version,
        "requested_model": args.model,
        "plugin_version": plugin.get("version"),
        "commit": current_commit(),
    }

    previous = load_previous_runs(out_dir) if args.resume else {}
    current: dict[tuple[str, int], dict[str, Any]] = {}
    reused = 0
    for case in cases:
        for run_number in range(1, args.runs + 1):
            key = (case["name"], run_number)
            if args.resume and can_reuse(out_dir, case["name"], run_number, previous):
                reused += 1
                continue
            print(f"running {case['name']} run {run_number}", file=sys.stderr)
            current[key] = run_case(case, run_number, out_dir, args.model, version)
            # Write after every run so an interrupted batch can be resumed.
            records = merge_runs(previous, current, case_order)
            meta["models"] = sorted({r["model"] for r in records if r.get("model")})
            write_summary(out_dir, meta, records)
    records = merge_runs(previous, current, case_order)
    meta["models"] = sorted({r["model"] for r in records if r.get("model")})
    write_summary(out_dir, meta, records)
    print(
        f"ran {len(current)}, reused {reused}; wrote {len(records)} run(s) to {out_dir / 'summary.md'}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
