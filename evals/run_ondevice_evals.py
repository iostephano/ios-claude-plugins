"""Run the ship-model skill of the ondevice-lab plugin on known models and score the reports.

Usage:
    python evals/run_ondevice_evals.py --ml-python <python> --out evals/ondevice-lab/results/<name>
    python evals/run_ondevice_evals.py --rescore evals/ondevice-lab/results/<name>

<python> is an interpreter that has torch, coremltools, numpy and scikit-learn. The runner gives it to
the plugin through a temporary settings file (pluginConfigs), so the plugin setting is never changed
and the path is never written to the results. Each run happens in a new temporary folder that holds
only a copy of the model file as model.py. Needs the real `claude` CLI and a Mac; it costs API usage.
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

EVALS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EVALS_DIR))
from ondevice_lab_scoring import score_run  # noqa: E402

REPO_ROOT = EVALS_DIR.parent
PLUGIN_DIR = REPO_ROOT / "plugins" / "ondevice-lab"
PLUGINS_ROOT = REPO_ROOT / "plugins"
CASES_FILE = EVALS_DIR / "ondevice-lab" / "cases.yaml"
TIMEOUT_SECONDS = 1800
HOME_PATH_RE = re.compile(r"(?:/Users|/home)/[^/\s]+")
MCP_SERVER_PERMISSION = "mcp__plugin_ondevice-lab_ondevice-lab"
# The plugin id depends on how the plugin is loaded, so the settings file lists every spelling.
PLUGIN_IDS = ("ondevice-lab", "ondevice-lab@inline", "ondevice-lab@ios-claude-plugins")
ALLOWED_TOOLS = (MCP_SERVER_PERMISSION, "Read", "Grep", "Glob", "LS")


def load_cases(path: Path = CASES_FILE) -> list[dict[str, Any]]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["cases"]


def build_prompt(case: dict[str, Any]) -> str:
    parts = [
        "/ondevice-lab:ship-model model.py",
        f"The input shape is {json.dumps(case['shape'])}.",
        f"Use minimum iOS {case.get('minimum_ios', 16)}.",
        "The file is mine and I confirm that it may run on this Mac.",
        "There is no weights file.",
    ]
    if case.get("preprocessing"):
        parts.append(f"Preprocessing: {case['preprocessing']}")
    parts.append("Run every step and answer with the report only. Do not ask questions.")
    return " ".join(parts)


def write_settings(path: Path, ml_python: str) -> None:
    config = {name: {"options": {"ml_python": ml_python}} for name in PLUGIN_IDS}
    path.write_text(json.dumps({"pluginConfigs": config}), encoding="utf-8")


def build_command(settings: Path, prompt: str, model: str | None = None) -> list[str]:
    command = [
        "claude", "-p",
        "--setting-sources", "project",
        "--settings", str(settings),
        "--output-format", "json",
        "--plugin-dir", str(PLUGIN_DIR),
        "--allowedTools=" + ",".join(ALLOWED_TOOLS),
    ]
    if model:
        command += ["--model", model]
    return command + [prompt]


def sanitize(text: str, *roots: Path | str) -> str:
    """Replace absolute paths of temporary folders, the repository and home folders with short forms."""
    for root in sorted({str(r) for r in roots} | {str(Path(r).resolve()) for r in roots}, key=len, reverse=True):
        text = text.replace(root + "/", "").replace(root, ".")
    return HOME_PATH_RE.sub("~", text)


def model_from(payload: dict[str, Any]) -> str | None:
    if isinstance(payload.get("model"), str):
        return payload["model"]
    usage = payload.get("modelUsage")
    if isinstance(usage, dict) and usage:
        return ", ".join(sorted(usage))
    return None


def run_claude(work: Path, command: list[str]) -> dict[str, Any]:
    started = time.monotonic()
    try:
        with open("/dev/null", "rb") as devnull:
            completed = subprocess.run(
                command, cwd=work, stdin=devnull, capture_output=True, text=True, timeout=TIMEOUT_SECONDS
            )
    except subprocess.TimeoutExpired:
        return {"error": f"timeout after {TIMEOUT_SECONDS} s", "wall_seconds": time.monotonic() - started}
    wall = time.monotonic() - started
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        tail = (completed.stderr or completed.stdout).strip()[-500:]
        return {"error": f"exit {completed.returncode}, output is not JSON: {tail}", "wall_seconds": wall}
    return {"payload": payload, "wall_seconds": wall}


def report_path(out_dir: Path, case_name: str, run_number: int) -> Path:
    return out_dir / f"{case_name}-run{run_number}.md"


def run_case(
    case: dict[str, Any], run_number: int, out_dir: Path, ml_python: str, model: str | None, version: str
) -> dict[str, Any]:
    record: dict[str, Any] = {"case": case["name"], "run": run_number, "requested_model": model, "claude_version": version}
    work = Path(tempfile.mkdtemp(prefix="ondevice-eval-"))
    settings_dir = Path(tempfile.mkdtemp(prefix="ondevice-eval-settings-"))
    try:
        shutil.copy(REPO_ROOT / case["model"], work / "model.py")
        settings = settings_dir / "settings.json"
        write_settings(settings, ml_python)
        outcome = run_claude(work, build_command(settings, build_prompt(case), model))
        record["wall_seconds"] = round(outcome["wall_seconds"], 1)
        roots = (work, settings_dir, REPO_ROOT, ml_python)
        if "error" in outcome:
            record["error"] = sanitize(outcome["error"], *roots)
            return record
        payload = outcome["payload"]
        text = sanitize(str(payload.get("result") or ""), *roots)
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
        record.update(score_run(text, case))
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(settings_dir, ignore_errors=True)
    return record


def claude_version() -> str:
    try:
        completed = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"unknown ({exc.__class__.__name__})"
    return completed.stdout.strip() or "unknown"


def current_commit() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    return completed.stdout.strip() or "unknown"


def summary_markdown(meta: dict[str, Any], records: list[dict[str, Any]]) -> str:
    lines = [
        "# ondevice-lab eval summary",
        "",
        f"Date (UTC): {meta.get('date_utc')}. Claude Code: {meta.get('claude_version')}. "
        f"Models: {', '.join(meta.get('models') or []) or 'unknown'}. Plugin: {meta.get('plugin_version')}. "
        f"Commit: {meta.get('commit')}.",
        "",
        "| Case | Run | Result | Recommended | Failed checks | Format deviations | Seconds | Cost (USD) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in records:
        if r.get("error"):
            lines.append(f"| {r['case']} | {r['run']} | error: {r['error'][:80]} | | | | {r.get('wall_seconds')} | |")
            continue
        result = "pass" if r.get("passed") else "fail"
        failed = ", ".join(r.get("failed_checks") or []) or "none"
        lines.append(
            f"| {r['case']} | {r['run']} | {result} | {r.get('recommended') or '-'} | {failed} | "
            f"{r.get('format_deviations')} | {r.get('duration_seconds')} | {r.get('cost_usd')} |"
        )
    ok = [r for r in records if not r.get("error")]
    passed = sum(1 for r in ok if r.get("passed"))
    lines += ["", f"Runs scored: {len(ok)}. Passed: {passed}. Errors: {len(records) - len(ok)}.", ""]
    return "\n".join(lines)


def write_summary(out_dir: Path, meta: dict[str, Any], records: list[dict[str, Any]]) -> None:
    (out_dir / "summary.json").write_text(
        json.dumps({"meta": meta, "runs": records}, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    (out_dir / "summary.md").write_text(summary_markdown(meta, records), encoding="utf-8")


def resolve_out(path: str) -> Path:
    out_dir = Path(path).expanduser().resolve()
    if out_dir == PLUGINS_ROOT.resolve() or PLUGINS_ROOT.resolve() in out_dir.parents:
        raise SystemExit("--out must not be inside plugins/")
    return out_dir


def rescore(out_dir: Path) -> list[dict[str, Any]]:
    """Rebuild the summaries from the saved reports with the current scorer. Cost and timing are kept."""
    previous = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    cases = {c["name"]: c for c in load_cases()}
    records = []
    for old in previous["runs"]:
        record = dict(old)
        path = report_path(out_dir, old["case"], old["run"])
        if not old.get("error") and path.exists() and old["case"] in cases:
            for key in ("passed", "checks", "failed_checks", "format_deviations", "recommended", "variants", "variants_passing"):
                record.pop(key, None)
            record.update(score_run(path.read_text(encoding="utf-8"), cases[old["case"]]))
        records.append(record)
    write_summary(out_dir, previous["meta"], records)
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case", action="append", help="case name; repeat for several (default: all cases)")
    parser.add_argument("--runs", type=int, default=1, help="runs per case (default: 1)")
    parser.add_argument("--out", help="output directory for reports and summaries")
    parser.add_argument("--cases", help="cases file to use instead of evals/ondevice-lab/cases.yaml; model paths may be absolute")
    parser.add_argument("--ml-python", help="interpreter with torch, coremltools, numpy and scikit-learn")
    parser.add_argument("--model", help="model passed to claude -p as --model (default: the CLI default)")
    parser.add_argument("--rescore", metavar="DIR", help="rebuild the summaries in DIR without calling claude")
    args = parser.parse_args(argv)
    if args.rescore:
        out_dir = resolve_out(args.rescore)
        records = rescore(out_dir)
        print(f"rescored {len(records)} run(s) in {out_dir / 'summary.md'}", file=sys.stderr)
        return 0
    if not args.out or not args.ml_python:
        parser.error("--out and --ml-python are required unless --rescore is given")
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    cases = load_cases(Path(args.cases).expanduser()) if args.cases else load_cases()
    if args.case:
        known = {c["name"] for c in cases}
        unknown = [n for n in args.case if n not in known]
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
    records: list[dict[str, Any]] = []
    for case in cases:
        for run_number in range(1, args.runs + 1):
            print(f"running {case['name']} run {run_number}", file=sys.stderr)
            records.append(run_case(case, run_number, out_dir, args.ml_python, args.model, version))
            meta["models"] = sorted({r["model"] for r in records if r.get("model")})
            write_summary(out_dir, meta, records)
    print(f"ran {len(records)} run(s); wrote {out_dir / 'summary.md'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
