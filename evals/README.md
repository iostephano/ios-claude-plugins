# Evals for ios-reviewers

These evals run `/ios-reviewers:review-ios` on known code and score the report automatically.
They are not shipped with the plugin.

## Cases

All cases are listed in `ios-reviewers/cases.yaml`.

- `<reviewer>-defects` (4 cases): a small package with five seeded defects in one area. Measures how many defects are found, at the right line and with at least the expected severity. The defects are listed in `ios-reviewers/<reviewer>/expected.yaml`.
- `<reviewer>-clean` (4 cases): the same package with the defects fixed. Measures false alarms: the report must have no blocker or major finding.
- `demo`: the TripNotes demo from `examples/ios-reviewers/demo-app`, reviewed as a real diff from `base/` to `feature/`. Expected defects are in `ios-reviewers/demo/expected.yaml`.
- `selection-config-only`: the change adds only an xcconfig file. Only security-reviewer must run; the other three must be skipped.
- `selection-no-ios-changes`: the change adds only a README. The report must be "No iOS changes to review against main."

## Isolation

For every case and run, the runner creates a new git repository in a temporary folder outside this repository, with a local test identity and `core.hooksPath=/dev/null`. The base commit goes on `main` and the change on a `change` branch. In the `-defects` and `-clean` cases the base has only `Package.swift` and the change adds `Sources/`, so the code enters as new files and there is no diff against the fixed version. Folder names such as `bad` and `clean`, the expected files and commit messages that describe the defects never reach the temporary repository. The temporary folder is deleted after each run, also when the run fails.

## Running

```bash
.venv/bin/python evals/run_evals.py --out evals/ios-reviewers/results/<name>
.venv/bin/python evals/run_evals.py --case demo --case security-defects --runs 3 --out evals/ios-reviewers/results/<name>
```

- `--model <name>` passes `--model <name>` to `claude -p` and records it in the summary; without it, the CLI default model is used.
- `--resume` skips runs whose report exists and whose `summary.json` entry has no error, then rewrites both summaries with every run in the folder.
- `--rescore DIR` rebuilds `summary.json` and `summary.md` in `DIR` from its existing reports with the current scorer, without calling `claude`. Duration, cost, model and errors are kept from the earlier `summary.json`.

Each run calls `claude -p --setting-sources project --output-format json --plugin-dir <plugin> --allowedTools=<read-only git commands> "/ios-reviewers:review-ios main"` with a 600 second timeout. The runner writes `<case>-run<N>.md` (the report, with absolute paths made relative), `summary.json` and `summary.md` under `--out`, with the Claude Code version, the model, duration and cost when the JSON output includes them. It never writes outside `--out` or inside `plugins/`.

## Scoring

`scoring.py` parses the report and applies these rules:

- A seeded defect is detected when a finding's path ends with the expected path and the finding's line range, widened by 2 lines on each side, contains the expected line.
- The contract asks for one line range per finding. A finding that cites several ranges separated by commas (`File.swift:118-120,132-141` or `File.swift:115, 122`) is still scored: the defect is detected if any of the ranges, widened by the tolerance, contains the line. Such findings are counted under "Format deviations".
- Severity is OK when the best matching finding is at least `min_severity` (minor < major < blocker).
- A clean case passes when the report has no blocker or major finding.
- The verdict is coherent when it follows the contract: BLOCK with any blocker, REQUEST_CHANGES when the highest finding is major, APPROVE otherwise.
- Findings that match no expected defect are counted as extra. They are not scored automatically; read them for false positives.
- Lines that do not follow the finding format are ignored.

## Language modes

The concurrency fixture with defects uses Swift 5 language mode (`swiftLanguageModes: [.v5]`), so its seeded data races still compile and the reviewer has to find them as runtime problems, not as compiler errors. The fixed fixture uses the default Swift 6 mode, where the compiler would reject those races, so a clean review is the expected result.

## Variability

Model output varies between runs. Use `--runs` greater than 1 and compare the aggregated table, not a single run.

## Changelog

### 2026-12-25

- The review-ios skill now describes how to find the change in plain words instead of exact git command lines (plugin 1.0.5). One run per case, in `results/2026-12-25-text`: all 25 seeded defects found with the expected severity, reviewer selection 11 of 11, verdict consistent 11 of 11, header line 11 of 11. `swiftui-performance-clean` did not pass because the accessibility reviewer rated a real accessibility gap in that fixture as major; the same gap was reported as minor in earlier runs.

### 2026-12-02

- The review-ios skill no longer lists its git commands in `allowed-tools`, a rule of the plugin directory. The runner now pre-approves the same read-only git commands with `--allowedTools`, so the recorded runs stay comparable.

### 2026-11-30 (second run)

- The shared contract now states that sensitive data stored insecurely on the device is major, and that credentials written to logs are blocker, which removes the conflict between the shared severity scale and the security reviewer.
- Reviewers must report each problem once, must not report findings that need no change, and must not rate a finding above minor when the fact it depends on is listed under "Not verified".
- The 2026-11-30 run is kept in `results/2026-11-30`; the new run is in `results/2026-11-30-r2`.
- The scorer accepts several skipped reviewers on one "Skipped:" line, split by ";", and counts that as a format deviation. It also measures whether the first line of the report follows the format (`header_ok`).
- In r2, 4 of 33 reports start with a sentence before the header line. This is a known limitation that will be addressed in a later version.

### 2026-11-30

- The first full run, from 2026-11-29, is kept in `results/2026-11-29` and was rescored with the scorer below.
- The reviewers found real problems in two clean fixtures, and the fixtures were corrected: in concurrency, a cancelled task still wrote state and `try?` swallowed `CancellationError`; in security, a settlement could be sent twice, errors were swallowed, and the Keychain was read in `SessionStore.init`.
- The scorer now accepts findings that cite several line ranges and counts them as format deviations.
- The review-ios skill now states that, when there are no iOS changes, its whole output is the single "No iOS changes to review against <base>." line.
