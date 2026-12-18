"""Run the ship-model flow on one example model and save the report and the Swift wrapper.

Usage (with any Python 3.10 or newer; the ML work runs in the interpreter you pass):

    python run_example.py <ml_python> <example> [<output_folder>]

<example> is mobilenet_v3_small or keyword_cnn. The Core ML packages are written to a temporary
folder outside the repository and are removed afterwards: no model binary is ever saved here.
The report and the Swift wrapper are written to <output_folder> (default: this example's folder).
The flow and the report format are the ones in plugins/ondevice-lab/skills/ship-model.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO / "plugins" / "ondevice-lab" / "server"))

from ondevice_lab import tools  # noqa: E402

EXAMPLES = {
    "mobilenet_v3_small": {
        "title": "MobileNetV3-Small",
        "shape": [1, 3, 224, 224],
        "type_name": "MobileNetV3Small",
        "note": "Input is a 224 by 224 RGB image as a [1, 3, 224, 224] tensor of Float32. The example uses random normal values, so no normalization is applied.",
    },
    "keyword_cnn": {
        "title": "Keyword CNN",
        "shape": [1, 1, 40, 98],
        "type_name": "KeywordCNN",
        "note": "Input is a log-mel spectrogram of 40 bands by 98 frames as a [1, 1, 40, 98] tensor of Float32.",
    },
}
MINIMUM_IOS = 16
ORDER = ["fp32", "fp16", "int8", "palette8", "palette6", "palette4"]
LIMITS = (
    "- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.\n"
    "- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.\n"
    "- A compute unit is a request. Core ML may run some layers on another unit.\n"
)


def best_unit(units: dict[str, Any]) -> tuple[str, float] | None:
    working = {name: data["median_ms"] for name, data in units.items() if data.get("ok")}
    if not working:
        return None
    name = min(working, key=working.get)
    return name, working[name]


def recommend(rows: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, str]:
    """Among variants that passed the numbers check and were measured, take the lowest median;
    within 5 percent of the best, take the smaller one."""
    candidates = [row for row in rows if row.get("passes") and row.get("median_ms") is not None]
    if not candidates:
        return None, "no variant passed the numbers check and was measured"
    fastest = min(row["median_ms"] for row in candidates)
    close = [row for row in candidates if row["median_ms"] <= fastest * 1.05]
    chosen = min(close, key=lambda row: row["size_mb"])
    return chosen, f"median {chosen['median_ms']:.2f} ms on {chosen['unit']}, {chosen['size_mb']:.2f} MB, passes the numbers check"


def build_report(title: str, rows: list[dict[str, Any]], chosen: dict[str, Any] | None, reason: str, files: list[str], note: str, machine: dict[str, Any]) -> str:
    lines = [f"Core ML report for {title} (minimum iOS {MINIMUM_IOS})"]
    lines.append(f"Recommendation: {chosen['variant']} ({reason})" if chosen else f"Recommendation: none ({reason})")
    lines += ["", "| Variant | Size (MB) | Size vs fp32 | Max difference | Top-1 agreement | Passes | Median ms (unit) | Fastest unit |", "|---|---|---|---|---|---|---|---|"]
    errors = []
    for row in sorted(rows, key=lambda r: ORDER.index(r["variant"])):
        if row.get("error"):
            lines.append(f"| {row['variant']} | failed | failed | failed | failed | no | failed | failed |")
            errors.append(f"- {row['variant']}: {row['error']}")
            continue
        median = f"{row['median_ms']:.2f} ({row['unit']})" if row.get("median_ms") is not None else "not measured"
        difference = f"{row['max_abs_diff']:.1e}" if row.get("max_abs_diff") is not None else "not checked"
        top1 = f"{row['top1_agreement'] * 100:.1f} %" if row.get("top1_agreement") is not None else "not checked"
        passes = "yes" if row.get("passes") else "no"
        lines.append(f"| {row['variant']} | {row['size_mb']:.2f} | {row['ratio']:.2f} | {difference} | {top1} | {passes} | {median} | {row.get('unit') or 'none'} |")
    if errors:
        lines += ["", *errors]
    lines += ["", "Files: " + (", ".join(f"`{name}`" for name in files) if files else "none"), ""]
    lines += [
        "How to use: add the recommended `.mlpackage` and the Swift file to your app target.",
        f"Preprocessing: {note}",
        "",
        "Limits:",
        LIMITS.rstrip("\n"),
        "",
        f"Measured on macOS {machine.get('macos') or 'unknown'}, {machine.get('arch') or 'unknown'}. Example weights are random and fixed by a seed.",
    ]
    return "\n".join(lines) + "\n"


def run(ml_python: str, example: str, output: Path) -> Path:
    spec = EXAMPLES[example]
    model_file = HERE / "models" / f"{example}.py"
    scratch = Path(tempfile.mkdtemp(prefix="ondevice-example-"))
    try:
        common = {"model_file": str(model_file), "input_shape": spec["shape"], "cwd": scratch, "ml_python": ml_python, "output_dir": str(scratch / "packages"), "minimum_ios": MINIMUM_IOS}
        packages: dict[str, str] = {}
        sizes: dict[str, float] = {}
        for variant, precision in (("fp32", "float32"), ("fp16", "float16")):
            result = tools.convert_model(**common, precision=precision, name=f"{example}-{variant}")
            packages[variant], sizes[variant] = result["output_path"], result["size_mb"]
        compressed = tools.compress_model(packages["fp32"], scratch, ml_python, output_dir=str(scratch / "packages"))
        errors: dict[str, str] = {}
        for entry in compressed["variants"]:
            if entry["ok"]:
                packages[entry["variant"]], sizes[entry["variant"]] = entry["output_path"], entry["size_mb"]
            else:
                errors[entry["variant"]] = entry["error"]

        by_path = {path: variant for variant, path in packages.items()}
        verified: dict[str, dict[str, Any]] = {}
        names = list(packages.values())
        for start in range(0, len(names), tools.MAX_PACKAGES):
            result = tools.verify_numerics(
                str(model_file), spec["shape"], names[start : start + tools.MAX_PACKAGES], scratch, ml_python, samples=16
            )
            for entry in result["variants"]:
                verified[by_path[entry["path"]]] = entry
        benchmark = tools.benchmark_model(names[: tools.MAX_PACKAGES], scratch, ml_python)
        measured: dict[str, dict[str, Any]] = {by_path[entry["path"]]: entry for entry in benchmark["models"]}
        machine = benchmark["machine"]

        rows = []
        for variant in ORDER:
            if variant in errors:
                rows.append({"variant": variant, "error": errors[variant]})
                continue
            if variant not in packages:
                continue
            check, speed = verified.get(variant, {}), measured.get(variant, {})
            best = best_unit(speed.get("units", {}))
            row = {
                "variant": variant,
                "size_mb": sizes[variant],
                "ratio": sizes[variant] / sizes["fp32"],
                "max_abs_diff": check.get("max_abs_diff") if check.get("ok") else None,
                "top1_agreement": check.get("top1_agreement") if check.get("ok") else None,
                "passes": bool(check.get("passes")),
                "unit": best[0] if best else None,
                "median_ms": best[1] if best else None,
            }
            if check and not check.get("ok"):
                row["error"] = check.get("error", "verification failed")
            rows.append(row)

        chosen, reason = recommend(rows)
        output.mkdir(parents=True, exist_ok=True)
        files: list[str] = []
        if chosen:
            wrapper = tools.generate_swift_wrapper(packages[chosen["variant"]], scratch, ml_python, type_name=spec["type_name"], output_dir=str(scratch / "swift"), preprocessing_note=spec["note"])
            target = output / f"{spec['type_name']}.swift"
            shutil.copyfile(wrapper["output_path"], target)
            files = [f"{example}-{chosen['variant']}.mlpackage", target.name]
        report = output / "report.md"
        report.write_text(build_report(spec["title"], rows, chosen, reason, files, spec["note"], machine), encoding="utf-8")
        return report
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[2] not in EXAMPLES:
        raise SystemExit(f"usage: python run_example.py <ml_python> <{'|'.join(EXAMPLES)}> [output_folder]")
    output = Path(sys.argv[3]) if len(sys.argv) > 3 else HERE / sys.argv[2].replace("_", "-")
    print(f"Report written to {run(sys.argv[1], sys.argv[2], output)}")


if __name__ == "__main__":
    main()
