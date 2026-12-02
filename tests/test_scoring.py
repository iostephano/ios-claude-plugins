"""Tests for evals/scoring.py with hand-written review-ios reports."""

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "evals"))

from scoring import (  # noqa: E402
    check_selection,
    format_deviations,
    header_ok,
    load_expected,
    parse_report,
    score_clean,
    score_defects,
    verdict_coherent,
)

REPORT = """\
iOS review of main (merge-base 1a2b3c4) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, security-reviewer
Skipped: swiftui-performance-reviewer - no SwiftUI changes
accessibility-reviewer - no UI changes
Removed files: none

Findings:
[blocker] Sources/App/Store.swift:40-44 - data race on cache - crash - use an actor (swift-concurrency-reviewer)
[major] Sources/App/Store.swift:90 - token in UserDefaults - readable on device - use Keychain (security-reviewer, swift-concurrency-reviewer)
[minor] Sources/App/Other.swift:7 - small thing - limited - tidy (security-reviewer)
[major] not-a-line - malformed
- [major] Sources/App/Store.swift:12 - bullet prefix is not the contract format - x - y

Not verified:
- security-reviewer: Info.plist not found
"""

EXPECTED = {
    "tolerance": 2,
    "defects": [
        {"id": "D1", "path": "Sources/App/Store.swift", "line": 46, "min_severity": "major"},
        {"id": "D2", "path": "Sources/App/Store.swift", "line": 92, "min_severity": "blocker"},
        {"id": "D3", "path": "Sources/App/Store.swift", "line": 150, "min_severity": "minor"},
    ],
}


@pytest.fixture
def report():
    return parse_report(REPORT)


def test_parses_header_and_verdict(report) -> None:
    assert report.header.startswith("iOS review of main")
    assert not report.no_ios_changes
    assert not report.incomplete
    assert report.verdict == "BLOCK"


def test_parses_reviewers_run_and_skipped(report) -> None:
    assert report.reviewers_run == ["swift-concurrency-reviewer", "security-reviewer"]
    assert report.reviewers_skipped == ["swiftui-performance-reviewer", "accessibility-reviewer"]


def test_parses_findings_with_range_and_reviewers(report) -> None:
    first = report.findings[0]
    assert (first.severity, first.path, first.start, first.end) == ("blocker", "Sources/App/Store.swift", 40, 44)
    assert first.reviewers == ["swift-concurrency-reviewer"]
    assert report.findings[1].start == report.findings[1].end == 90
    assert report.findings[1].reviewers == ["security-reviewer", "swift-concurrency-reviewer"]


def test_malformed_lines_are_ignored(report) -> None:
    assert len(report.findings) == 3


def test_range_widened_by_tolerance_detects(report) -> None:
    result = score_defects(report.findings, EXPECTED)
    d1 = result["defects"][0]
    assert d1["detected"] and d1["severity_ok"]


def test_outside_tolerance_is_not_detected(report) -> None:
    result = score_defects(report.findings, {**EXPECTED, "tolerance": 1})
    assert not result["defects"][0]["detected"]
    assert not result["defects"][1]["detected"]


def test_insufficient_severity(report) -> None:
    d2 = score_defects(report.findings, EXPECTED)["defects"][1]
    assert d2["detected"]
    assert d2["severity"] == "major"
    assert not d2["severity_ok"]


def test_counts_detected_and_extra(report) -> None:
    result = score_defects(report.findings, EXPECTED)
    assert (result["detected"], result["expected"], result["severity_ok"]) == (2, 3, 1)
    assert result["extra"] == 1


def test_path_suffix_and_short_path() -> None:
    expected = {"tolerance": 2, "defects": [{"id": "D", "path": "Sources/App/Store.swift", "line": 10, "min_severity": "minor"}]}
    long_path = parse_report("[minor] pkg/Sources/App/Store.swift:10 - a - b - c")
    short_path = parse_report("[minor] Store.swift:10 - a - b - c")
    partial_name = parse_report("[minor] Sources/App/MyStore.swift:10 - a - b - c")
    wrong_dir = parse_report("[minor] XSources/App/Store.swift:10 - a - b - c")
    assert score_defects(long_path.findings, expected)["detected"] == 1
    assert score_defects(short_path.findings, expected)["detected"] == 0
    assert score_defects(partial_name.findings, expected)["detected"] == 0
    assert score_defects(wrong_dir.findings, expected)["detected"] == 0



def test_multi_range_without_space_detects_in_any_range() -> None:
    finding = parse_report(
        "[blocker] Sources/PhotoSync/PhotoSync.swift:118-120,132-141 - race - wrong count - use an actor"
    ).findings[0]
    assert finding.ranges == [(118, 120), (132, 141)]
    assert not finding.format_ok
    expected = {
        "tolerance": 2,
        "defects": [
            {"id": "first", "path": "Sources/PhotoSync/PhotoSync.swift", "line": 119, "min_severity": "major"},
            {"id": "second", "path": "Sources/PhotoSync/PhotoSync.swift", "line": 143, "min_severity": "major"},
            {"id": "between", "path": "Sources/PhotoSync/PhotoSync.swift", "line": 126, "min_severity": "minor"},
        ],
    }
    result = score_defects([finding], expected)
    assert [d["detected"] for d in result["defects"]] == [True, True, False]
    assert result["extra"] == 0


def test_multi_range_with_space_detects_in_any_range() -> None:
    report = parse_report(
        "[major] Sources/App/File.swift:115, 122 - a - b - c\n"
        "[minor] Sources/App/File.swift:130,:140 - a - b - c\n"
        "[minor] Sources/App/File.swift:150 - one range - b - c"
    )
    first, second, single = report.findings
    assert first.ranges == [(115, 115), (122, 122)]
    assert second.ranges == [(130, 130), (140, 140)]
    assert (first.format_ok, second.format_ok, single.format_ok) == (False, False, True)
    assert format_deviations(report.findings) == 2
    expected = {
        "tolerance": 2,
        "defects": [
            {"id": "a", "path": "Sources/App/File.swift", "line": 124, "min_severity": "major"},
            {"id": "b", "path": "Sources/App/File.swift", "line": 119, "min_severity": "minor"},
        ],
    }
    result = score_defects([first], expected)
    assert [d["detected"] for d in result["defects"]] == [True, False]
    assert result["defects"][0]["severity_ok"]

def test_clean_with_a_major_fails() -> None:
    report = parse_report("Verdict: REQUEST_CHANGES\n[major] Sources/A.swift:3 - a - b - c\n[minor] Sources/A.swift:9 - a - b - c")
    result = score_clean(report.findings)
    assert not result["pass"]
    assert result["serious"] == 1


def test_clean_with_only_minor_passes() -> None:
    report = parse_report("Verdict: APPROVE\n[minor] Sources/A.swift:9 - a - b - c")
    assert score_clean(report.findings)["pass"]


def test_no_ios_changes_header() -> None:
    report = parse_report("No iOS changes to review against main.\n")
    assert report.no_ios_changes
    assert report.verdict is None
    assert check_selection(report, {"no_ios_changes": True})["ok"]
    assert verdict_coherent(report)


def test_no_ios_changes_expected_but_review_ran(report) -> None:
    assert not check_selection(report, {"no_ios_changes": True})["ok"]


def test_selection_ok_and_mismatch(report) -> None:
    case = {"reviewers": {"run": ["security-reviewer"], "skip": ["accessibility-reviewer"]}}
    assert check_selection(report, case)["ok"]
    bad = {"reviewers": {"run": ["accessibility-reviewer"], "skip": ["security-reviewer"]}}
    result = check_selection(report, bad)
    assert not result["ok"]
    assert result["missing_run"] == ["accessibility-reviewer"]
    assert result["unexpected_run"] == ["security-reviewer"]
    assert result["missing_skip"] == ["security-reviewer"]


def test_verdict_coherent(report) -> None:
    assert verdict_coherent(report)


def test_verdict_incoherent() -> None:
    report = parse_report("Verdict: APPROVE\n[major] Sources/A.swift:3 - a - b - c")
    assert not verdict_coherent(report)
    approve = parse_report("Verdict: APPROVE\nFindings: none")
    assert verdict_coherent(approve)


def test_markdown_emphasis_and_incomplete_header() -> None:
    text = "iOS review of main (merge-base abc) to working tree (2 files) (incomplete)\n**Verdict:** `REQUEST_CHANGES`\n**Reviewers run:** ios-reviewers:security-reviewer\nSkipped: none\n"
    report = parse_report(text)
    assert report.incomplete
    assert report.verdict == "REQUEST_CHANGES"
    assert report.reviewers_run == ["security-reviewer"]
    assert report.reviewers_skipped == []



def test_skipped_one_reviewer_per_line_is_not_a_deviation(report) -> None:
    assert report.reviewers_skipped == ["swiftui-performance-reviewer", "accessibility-reviewer"]
    assert report.skipped_format_deviations == 0


def test_skipped_several_reviewers_on_one_line() -> None:
    text = (
        "iOS review of main (merge-base abc) to working tree (1 file)\n"
        "Verdict: APPROVE\n"
        "Reviewers run: security-reviewer\n"
        "Skipped: swift-concurrency-reviewer - no concurrency keywords; swiftui-performance-reviewer - no SwiftUI file; "
        "accessibility-reviewer - no UI code\n"
        "Removed files: none\n"
    )
    report = parse_report(text)
    assert report.reviewers_skipped == [
        "swift-concurrency-reviewer",
        "swiftui-performance-reviewer",
        "accessibility-reviewer",
    ]
    assert report.skipped_format_deviations == 1
    case = {
        "reviewers": {
            "run": ["security-reviewer"],
            "skip": ["swift-concurrency-reviewer", "swiftui-performance-reviewer", "accessibility-reviewer"],
        }
    }
    assert check_selection(report, case)["ok"]


def test_header_ok_review_and_no_changes() -> None:
    assert header_ok(REPORT)
    assert header_ok("\n\nNo iOS changes to review against main.\n")
    assert header_ok("No iOS changes to review against origin/develop.")
    assert parse_report(REPORT).header_ok


def test_header_not_ok_with_preceding_sentence() -> None:
    text = "Merging the four reviewer results into the final report now.\n\n" + REPORT
    assert not header_ok(text)
    report = parse_report(text)
    assert not report.header_ok
    assert report.header.startswith("iOS review of main")
    assert not header_ok("Done. No iOS changes to review against main.")
    assert not header_ok("No iOS changes to review against main")


@pytest.mark.parametrize("path", sorted(REPO_ROOT.glob("evals/ios-reviewers/*/expected.yaml")), ids=lambda p: p.parent.name)
def test_expected_files_are_valid(path: Path) -> None:
    data = load_expected(path)
    assert data["tolerance"] == 2
    for defect in data["defects"]:
        assert set(defect) >= {"id", "path", "line", "min_severity"}
        assert defect["min_severity"] in {"minor", "major", "blocker"}
        assert not defect["path"].startswith("/")
