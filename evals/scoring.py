"""Pure scoring functions for review-ios eval reports.

Only the standard library and PyYAML (for loading expected files) are used.
Every function here is pure: it takes text or plain data and returns plain data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

SEVERITY_RANK = {"minor": 1, "major": 2, "blocker": 3}
VERDICTS = ("APPROVE", "REQUEST_CHANGES", "BLOCK")
RANGE = r"\d+(?:-\d+)?"
# A finding cites one range; models sometimes cite several, separated by commas with an
# optional space or ":" before the next range, as in File.swift:118-120,132-141 or File.swift:115, 122.
FINDING_RE = re.compile(rf"^\[(blocker|major|minor)\]\s+(\S+?):({RANGE}(?:\s*,\s*:?\s*{RANGE})*)")
RANGE_RE = re.compile(r"(\d+)(?:-(\d+))?")
TRAILING_REVIEWERS_RE = re.compile(r"\(([^()]*)\)\s*$")
REVIEWER_NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*-reviewer")
HEADER_REVIEW = "iOS review of"
HEADER_NO_CHANGES = "No iOS changes to review against"
NO_CHANGES_LINE_RE = re.compile(r"^No iOS changes to review against \S+\.$")


@dataclass
class Finding:
    severity: str
    path: str
    start: int
    end: int
    reviewers: list[str] = field(default_factory=list)
    line: str = ""
    ranges: list[tuple[int, int]] = field(default_factory=list)
    format_ok: bool = True

    def __post_init__(self) -> None:
        if not self.ranges:
            self.ranges = [(self.start, self.end)]


@dataclass
class Report:
    header: str | None = None
    no_ios_changes: bool = False
    incomplete: bool = False
    verdict: str | None = None
    reviewers_run: list[str] = field(default_factory=list)
    reviewers_skipped: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    header_ok: bool = False
    skipped_format_deviations: int = 0


def _clean(line: str) -> str:
    """Drop Markdown emphasis and code marks that models sometimes add around labels."""
    return line.replace("**", "").replace("`", "").strip()


def _reviewer_names(text: str) -> list[str]:
    return [name for name in REVIEWER_NAME_RE.findall(text.replace("ios-reviewers:", ""))]


def parse_finding(line: str) -> Finding | None:
    """Parse one finding line. Return None when the line does not match the format."""
    stripped = line.strip()
    match = FINDING_RE.match(stripped)
    if not match:
        return None
    severity, path, cited = match.groups()
    ranges = []
    for start, end in RANGE_RE.findall(cited):
        start_line = int(start)
        end_line = int(end) if end else start_line
        ranges.append((min(start_line, end_line), max(start_line, end_line)))
    reviewers: list[str] = []
    trailing = TRAILING_REVIEWERS_RE.search(stripped)
    if trailing:
        reviewers = _reviewer_names(trailing.group(1))
    start_line, end_line = ranges[0]
    return Finding(severity, path, start_line, end_line, reviewers, stripped, ranges, format_ok=len(ranges) == 1)


def parse_report(text: str) -> Report:
    """Parse a review-ios report into its header, verdict, reviewers and findings."""
    report = Report(header_ok=header_ok(text))
    section: str | None = None
    for raw in text.splitlines():
        line = _clean(raw)
        if not line:
            continue
        if report.header is None and (line.startswith(HEADER_REVIEW) or line.startswith(HEADER_NO_CHANGES)):
            report.header = line
            report.no_ios_changes = line.startswith(HEADER_NO_CHANGES)
            report.incomplete = "(incomplete)" in line
            continue
        finding = parse_finding(raw)
        if finding:
            report.findings.append(finding)
            continue
        label, sep, value = line.partition(":")
        label = label.strip().lower()
        if sep and label == "verdict":
            words = re.findall(r"[A-Z_]+", value)
            report.verdict = next((word for word in words if word in VERDICTS), None)
            section = None
        elif sep and label == "reviewers run":
            report.reviewers_run = _reviewer_names(value)
            section = None
        elif sep and label == "skipped":
            section = "skipped"
            _add_skipped(report, value)
        elif sep and label in {"removed files", "findings", "not verified"}:
            section = None
        elif section == "skipped":
            _add_skipped(report, line)
    return report


def header_ok(text: str) -> bool:
    """The first non-empty line starts with "iOS review of" or is the exact no-changes line."""
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return first.startswith(HEADER_REVIEW) or bool(NO_CHANGES_LINE_RE.fullmatch(first))


def _add_skipped(report: Report, value: str) -> None:
    """Add the reviewers of one skipped line; several on one line, split by ";", is a format deviation."""
    names = [name for entry in value.split(";") for name in _skipped_name(entry)]
    report.reviewers_skipped.extend(names)
    if len(names) > 1:
        report.skipped_format_deviations += 1


def _skipped_name(entry: str) -> list[str]:
    """Return the reviewer named at the start of a skipped entry, ignoring the reason."""
    entry = entry.strip().lstrip("-* ").strip()
    if not entry or entry.lower().startswith("none"):
        return []
    names = _reviewer_names(entry.split(" - ", 1)[0])
    return names[:1]


def load_expected(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "defects" not in data:
        raise ValueError(f"{path}: expected a mapping with 'defects'")
    return data


def _path_matches(finding_path: str, expected_path: str) -> bool:
    finding_path = finding_path.removeprefix("./")
    return finding_path == expected_path or finding_path.endswith("/" + expected_path)


def finding_matches(finding: Finding, defect: dict[str, Any], tolerance: int) -> bool:
    if not _path_matches(finding.path, defect["path"]):
        return False
    line = int(defect["line"])
    return any(start - tolerance <= line <= end + tolerance for start, end in finding.ranges)


def score_defects(findings: list[Finding], expected: dict[str, Any]) -> dict[str, Any]:
    """Match findings to seeded defects.

    A defect is detected when a finding's path ends with the expected path and any of
    the finding's line ranges, widened by the tolerance, contains the expected line.
    Severity is OK when the best matching finding is at least the minimum severity.
    """
    tolerance = int(expected.get("tolerance", 2))
    matched_findings: set[int] = set()
    results = []
    for defect in expected["defects"]:
        hits = [i for i, f in enumerate(findings) if finding_matches(f, defect, tolerance)]
        matched_findings.update(hits)
        best = max((findings[i] for i in hits), key=lambda f: SEVERITY_RANK[f.severity], default=None)
        severity_ok = best is not None and SEVERITY_RANK[best.severity] >= SEVERITY_RANK[defect["min_severity"]]
        results.append(
            {
                "id": defect["id"],
                "detected": best is not None,
                "severity": best.severity if best else None,
                "severity_ok": severity_ok,
            }
        )
    return {
        "defects": results,
        "detected": sum(r["detected"] for r in results),
        "expected": len(results),
        "severity_ok": sum(r["severity_ok"] for r in results),
        "extra": len(findings) - len(matched_findings),
    }


def score_clean(findings: list[Finding]) -> dict[str, Any]:
    """A clean review passes when it has no blocker or major finding."""
    serious = [f for f in findings if f.severity in {"blocker", "major"}]
    return {"pass": not serious, "serious": len(serious), "extra": len(findings)}


def check_selection(report: Report, case: dict[str, Any]) -> dict[str, Any]:
    """Compare the reviewers that ran and were skipped with what the case expects."""
    if case.get("no_ios_changes"):
        ok = report.no_ios_changes and report.header is not None and report.header.startswith(
            "No iOS changes to review against main"
        )
        return {"ok": ok, "missing_run": [], "unexpected_run": [], "missing_skip": []}
    expected = case.get("reviewers") or {}
    run = set(expected.get("run") or [])
    skip = set(expected.get("skip") or [])
    ran = set(report.reviewers_run)
    skipped = set(report.reviewers_skipped)
    result = {
        "missing_run": sorted(run - ran),
        "unexpected_run": sorted(skip & ran),
        "missing_skip": sorted(skip - skipped),
    }
    result["ok"] = not report.no_ios_changes and not any(result.values())
    return result


def expected_verdict(findings: list[Finding]) -> str:
    severities = {f.severity for f in findings}
    if "blocker" in severities:
        return "BLOCK"
    if "major" in severities:
        return "REQUEST_CHANGES"
    return "APPROVE"


def verdict_coherent(report: Report) -> bool:
    """The verdict follows the contract rule for the findings in the report."""
    if report.no_ios_changes:
        return report.verdict is None and not report.findings
    return report.verdict == expected_verdict(report.findings)


def format_deviations(findings: list[Finding]) -> int:
    """Count findings that do not follow the one-range format of the contract."""
    return sum(not f.format_ok for f in findings)
