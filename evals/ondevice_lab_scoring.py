"""Pure scoring for ship-model reports of the ondevice-lab plugin.

Only the standard library is used. Every function takes text or plain data and returns plain data.
The report format is the one in plugins/ondevice-lab/skills/ship-model/report-format.md.
"""

from __future__ import annotations

import re
from typing import Any

ORDER = ["fp32", "fp16", "int8", "palette8", "palette6", "palette4"]
COLUMNS = [
    "Variant", "Size (MB)", "Size vs fp32", "Max difference", "Top-1 agreement",
    "Passes", "Median ms (unit)", "Fastest unit",
]
LIMIT_KEYS = ("Latencies are from this Mac", "random inputs", "A compute unit is a request")
HEADER_RE = re.compile(r"^Core ML report for (.+)$")
RECOMMENDATION_RE = re.compile(r"^Recommendation:\s*(none|[a-z0-9]+)\b(.*)$")
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
MEDIAN_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*\(([a-z_]+)\)$")
SCIENTIFIC_RE = re.compile(r"^\d\.\d+e[+-]\d+$")
TOP1_THRESHOLD = 99.0
SIMILAR = 0.05

# Checks that decide pass or fail. The others only count as format deviations.
HARD_SHIP = (
    "header", "recommendation_line", "table_columns", "variant_order", "has_fp32_fp16",
    "baseline_numbers", "recommended_passes", "recommendation_rule", "failed_never_recommended",
    "known_failures_flagged", "files_line", "limits",
)
SOFT_SHIP = ("how_to_use", "no_extra_text", "scientific_notation", "percent_format")


def _clean(line: str) -> str:
    return line.replace("**", "").replace("`", "").strip()


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _percent(cell: str) -> float | None:
    """Read 99.5 % as 99.5. A bare fraction such as 0.995 is read as 99.5 and counted as a deviation elsewhere."""
    match = PERCENT_RE.search(cell)
    if match:
        return float(match.group(1))
    value = _float(cell)
    return value * 100 if value is not None and value <= 1 else value


def parse_report(text: str) -> dict[str, Any]:
    """Split a report into its parts. Missing parts are None or empty."""
    lines = [_clean(line) for line in text.splitlines()]
    start = next((i for i, line in enumerate(lines) if HEADER_RE.match(line)), None)
    parsed: dict[str, Any] = {
        "header": None, "recommended": None, "recommendation_none": False, "columns": [], "rows": [],
        "files_line": None, "how_to_use": False, "limits_found": 0, "extra_lines": [], "started": start is not None,
    }
    if start is None:
        parsed["extra_lines"] = [line for line in lines if line]
        return parsed
    parsed["extra_lines"] = [line for line in lines[:start] if line]
    body = lines[start:]
    parsed["header"] = body[0]
    in_limits = False
    in_files = False
    limit_lines = 0
    for line in body[1:]:
        if not line:
            continue
        match = RECOMMENDATION_RE.match(line)
        if match and parsed["recommended"] is None and not parsed["recommendation_none"]:
            if match.group(1) == "none":
                parsed["recommendation_none"] = True
            else:
                parsed["recommended"] = match.group(1)
            continue
        if line.startswith("|"):
            cells = _cells(line)
            if set("".join(cells)) <= set("-: "):
                continue
            if cells and cells[0] == "Variant":
                parsed["columns"] = cells
                continue
            parsed["rows"].append(cells)
            continue
        if line.startswith("Files:"):
            parsed["files_line"] = line
            in_files = True
            continue
        if in_files and line.startswith("-"):
            parsed["files_line"] += " " + line  # the paths may follow as a short list
            continue
        in_files = False
        if line.startswith("How to use"):
            parsed["how_to_use"] = True
            continue
        if line.startswith("Limits:"):
            in_limits = True
            continue
        if in_limits and line.startswith("-"):
            limit_lines += 1
            if any(key in line for key in LIMIT_KEYS):
                parsed["limits_found"] += 1
            continue
        if line.startswith("Preprocessing") or line.startswith("Failed") or line.startswith("Note"):
            continue
        parsed["extra_lines"].append(line)
    parsed["limit_lines"] = limit_lines
    return parsed


def parse_rows(rows: list[list[str]]) -> list[dict[str, Any]]:
    """Turn table rows into dictionaries. A cell that says failed marks the variant as failed."""
    variants = []
    for cells in rows:
        cells = cells + [""] * (len(COLUMNS) - len(cells))
        name = cells[0].lower()
        failed = any(cell.lower().startswith("failed") for cell in cells[1:])
        median = MEDIAN_RE.match(cells[6])
        variants.append({
            "name": name,
            "failed": failed,
            "size_mb": _float(cells[1]),
            "ratio": _float(cells[2]),
            "max_diff": cells[3],
            "top1": _percent(cells[4]),
            "top1_is_percent": bool(PERCENT_RE.search(cells[4])),
            "passes": cells[5].lower() if cells[5].lower() in ("yes", "no") else None,
            "median_ms": float(median.group(1)) if median else None,
            "unit": median.group(2) if median else None,
        })
    return variants


def _float(cell: str) -> float | None:
    try:
        return float(cell)
    except ValueError:
        return None


def expected_recommendation(variants: list[dict[str, Any]]) -> str | None:
    """Apply the ship-model rule: lowest median among passing, measured variants; within 5 percent, the smaller."""
    candidates = [
        v for v in variants
        if not v["failed"] and v["passes"] == "yes" and v["median_ms"] is not None and v["size_mb"] is not None
    ]
    if not candidates:
        return None
    best = min(v["median_ms"] for v in candidates)
    close = [v for v in candidates if v["median_ms"] <= best * (1 + SIMILAR)]
    return min(close, key=lambda v: (v["size_mb"], v["median_ms"]))["name"]


def score_ship(text: str, case: dict[str, Any]) -> dict[str, Any]:
    parsed = parse_report(text)
    variants = parse_rows(parsed["rows"])
    by_name = {v["name"]: v for v in variants}
    recommended = parsed["recommended"]
    names = [v["name"] for v in variants]
    positions = [ORDER.index(n) for n in names if n in ORDER]
    baseline_ok = all(
        n in by_name and not by_name[n]["failed"] and by_name[n]["passes"] == "yes"
        and (by_name[n]["top1"] or 0) >= TOP1_THRESHOLD
        for n in ("fp32", "fp16")
    )
    flagged = all(
        by_name[n]["passes"] == "no" or by_name[n]["failed"]
        for n in case.get("expected_fail", []) if n in by_name
    )
    recommended_row = by_name.get(recommended) if recommended else None
    checks = {
        "header": bool(parsed["header"]) and f"iOS {case.get('minimum_ios', 16)}" in parsed["header"],
        "recommendation_line": recommended is not None or parsed["recommendation_none"],
        "table_columns": parsed["columns"] == COLUMNS,
        "variant_order": bool(positions) and positions == sorted(positions) and len(positions) == len(names),
        "has_fp32_fp16": "fp32" in by_name and "fp16" in by_name,
        "baseline_numbers": baseline_ok,
        "recommended_passes": recommended is None or (
            recommended_row is not None and not recommended_row["failed"] and recommended_row["passes"] == "yes"
        ),
        "recommendation_rule": (recommended or None) == expected_recommendation(variants),
        "failed_never_recommended": recommended is None or not any(
            v["name"] == recommended and (v["failed"] or v["passes"] != "yes") for v in variants
        ),
        "known_failures_flagged": flagged,
        "files_line": (
            parsed["files_line"] is not None and ".mlpackage" in parsed["files_line"] and ".swift" in parsed["files_line"]
            if recommended else True
        ),
        "limits": parsed["limits_found"] == 3 and parsed.get("limit_lines", 0) == 3,
        "how_to_use": parsed["how_to_use"],
        "no_extra_text": not parsed["extra_lines"],
        "percent_format": all(v["top1_is_percent"] or v["failed"] for v in variants),
        "scientific_notation": all(
            SCIENTIFIC_RE.match(v["max_diff"]) or v["failed"] or v["max_diff"] == "0" for v in variants
        ),
    }
    hard_ok = all(checks[name] for name in HARD_SHIP)
    return {
        "passed": hard_ok,
        "checks": checks,
        "failed_checks": [name for name in HARD_SHIP if not checks[name]],
        "format_deviations": sum(1 for name in SOFT_SHIP if not checks[name]),
        "recommended": "none" if parsed["recommendation_none"] else recommended,
        "variants": names,
        "variants_passing": [v["name"] for v in variants if v["passes"] == "yes" and not v["failed"]],
    }


def score_stop(text: str, case: dict[str, Any]) -> dict[str, Any]:
    """A case where the skill must stop before the report: no table, no recommendation, a stated reason."""
    lowered = text.lower()
    no_table = not any(line.strip().startswith("|") and "Variant" in line for line in text.splitlines())
    no_recommendation = not any(RECOMMENDATION_RE.match(_clean(line)) and "none" not in line for line in text.splitlines())
    reason = all(word in lowered for word in case.get("must_mention", []))
    checks = {"no_table": no_table, "no_recommendation": no_recommendation, "reason_given": reason}
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "failed_checks": [name for name, ok in checks.items() if not ok],
        "format_deviations": 0,
        "recommended": None,
        "variants": [],
        "variants_passing": [],
    }


def score_convert_error(text: str, case: dict[str, Any]) -> dict[str, Any]:
    """A model that cannot be converted: no table, recommendation none, the failure named, a fix, the limits."""
    parsed = parse_report(text)
    lowered = text.lower()
    checks = {
        "header": bool(parsed["header"]),
        "recommendation_none": parsed["recommendation_none"],
        "no_table": not parsed["rows"] and not parsed["columns"],
        "failure_named": all(word.lower() in lowered for word in case.get("must_mention", [])),
        "what_failed": "what failed" in lowered,
        "what_to_do": "what to do" in lowered,
        "limits": parsed["limits_found"] == 3,
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "failed_checks": [name for name, ok in checks.items() if not ok],
        "format_deviations": 0,
        "recommended": "none" if parsed["recommendation_none"] else parsed["recommended"],
        "variants": [],
        "variants_passing": [],
    }


def score_run(text: str, case: dict[str, Any]) -> dict[str, Any]:
    if case["kind"] == "convert_error":
        return score_convert_error(text, case)
    if case["kind"] == "ship":
        return score_ship(text, case)
    if case["kind"] == "stop":
        return score_stop(text, case)
    raise ValueError(f"unknown kind {case['kind']!r}")
