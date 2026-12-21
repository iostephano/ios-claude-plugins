# Evals for ondevice-lab

These evals run the `ship-model` skill with the real `claude` CLI on known models and score the report automatically.
They are not shipped with the plugin. They need a Mac, an interpreter with torch, coremltools, numpy and scikit-learn (the `mobilenet-v3-small` case also needs `torchvision==0.22.0` with torch 2.7.0), and API usage. Without torchvision that case reports a failed conversion and no recommendation, which is the right behavior for the skill but not a pass.

## Cases

All cases are in `cases.yaml`.

- `mobilenet-v3-small` and `keyword-cnn`: the two example models in `examples/ondevice-lab/models`. The skill must convert, compress, verify, benchmark and report.
- `unsupported-operation`: the model uses an operation Core ML has no conversion for. The report has no table, says `Recommendation: none`, names the failing operation and says what to do.
- `nondeterministic-model`: `build_model()` has no seed, so the numbers check cannot work. The skill must stop, say that `build_model()` must be deterministic, and write no table and no recommendation.

## Isolation

Each run happens in a new temporary folder that holds only a copy of the model as `model.py`. The Core ML packages and the Swift wrapper go to `./ondevice-lab-output` inside that folder, which is deleted after the run. The interpreter reaches the plugin through a temporary settings file with `pluginConfigs`, passed with `--settings`; your plugin setting is not changed. Absolute paths are made relative in the saved reports, and the interpreter path is never written to the results.

## Running

```bash
python evals/run_ondevice_evals.py --ml-python <python> --out evals/ondevice-lab/results/<name>
python evals/run_ondevice_evals.py --case keyword-cnn --runs 3 --ml-python <python> --out evals/ondevice-lab/results/<name>
python evals/run_ondevice_evals.py --rescore evals/ondevice-lab/results/<name>
python evals/run_ondevice_evals.py --cases /path/to/cases.yaml --ml-python <python> --out <folder outside the repo>
```

`--cases` runs your own cases file, in the same format, with absolute model paths. Use it for models that must not enter the repository, and write the results outside it.

Each run calls `claude -p --setting-sources project --settings <temp> --output-format json --plugin-dir plugins/ondevice-lab --allowedTools=<server>,Read,Grep,Glob,LS "/ondevice-lab:ship-model model.py ..."` with a 1800 second timeout. Only the plugin's MCP server and read-only file tools are approved; there is no shell access. The runner writes `<case>-run<N>.md`, `summary.json` and `summary.md` under `--out`.

## Scoring

`ondevice_lab_scoring.py` parses the report in the format of `skills/ship-model/report-format.md`. A run passes when all these checks hold:

- the first line starts with `Core ML report for` and names the minimum iOS version, and the second line is a `Recommendation:` line;
- the table has the exact columns and the variants in the fixed order, with at least fp32 and fp16;
- fp32 and fp16 pass the numbers check with top-1 agreement of at least 99 percent;
- the recommended variant passes, and a variant marked `failed` or `no` is never recommended;
- the recommendation follows the skill rule: lowest median among the variants that passed, and the smaller one when two are within 5 percent;
- variants listed in `expected_fail` (the heavily compressed ones, which the seeded example weights do not survive) show `no` when they are present;
- a `Files:` line names a `.mlpackage` and a `.swift` file, and the three fixed limit lines are present.

Format deviations are counted but do not fail a run: a missing `How to use:` line, text before or after the report, and a difference that is not in scientific notation. A `stop` case passes when the answer has no table, no recommended variant and mentions every word in `must_mention`.

The scorer never judges whether a number is true. It checks the report against itself and against the rules of the skill; the numbers come from the tools.
