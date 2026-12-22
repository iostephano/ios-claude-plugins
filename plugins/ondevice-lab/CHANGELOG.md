# Changelog

## 0.1.0 - 2026-12-22

- Plugin manifest, the `ml_python` setting and the local MCP server entry.
- `check_environment` tool: macOS, Xcode, Swift, Python tool manager and ML environment report, with a fix for each problem.
- `inspect_model` tool: inputs, outputs, shapes, data types, size and minimum iOS version of a `.mlpackage`.
- `convert_coreml` tool: PyTorch to Core ML ML Program through `torch.export`, with `torch.jit.trace` as fallback. New files only, inside the output folder.
- `compress_model` tool: int8 and palettized (8, 6, 4 bits) variants of a float32 package, with sizes against the source. New files only.
- `verify_numerics` tool: compares each variant with PyTorch on seeded random inputs (largest and mean difference, top-1 agreement) and marks variants under the threshold.
- `benchmark_model` tool: load time, first prediction, median, 90th percentile, minimum, mean and standard deviation per compute unit, with warmup and a time budget per unit. Read only.
- `generate_swift_wrapper` tool: a Swift 6 file with a protocol, an actor, Sendable input and output types and an error enum, built from the package description. New files only.
- Skills `check-env` (environment report with fix commands) and `ship-model` (convert, compress, verify, measure, recommend, wrap). Read-only tools only.
- Model files that define their own `nn.Module` classes, or import helper files that sit next to them, now convert.
- `verify_numerics` is no longer marked read-only, because it runs your model file. A single-value output now passes only when its difference is within 1 percent of the larger of the reference value and 1.
- `benchmark_model` raises its time limit with the number of packages and compute units.
- `generate_swift_wrapper` refuses type names that would shadow a Swift, Foundation or Core ML type, and avoids the class name that Xcode generates from the package.
- `ship-model` stops with a short message when `build_model()` is not deterministic, and reports a failed float32 conversion with what failed and what to do.
