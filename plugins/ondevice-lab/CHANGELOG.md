# Changelog

## 0.1.0 - unreleased

- Plugin manifest, the `ml_python` setting and the local MCP server entry.
- `check_environment` tool: macOS, Xcode, Swift, uv and ML environment report, with the command that fixes each problem.
- `inspect_model` tool: inputs, outputs, shapes, data types, size and minimum iOS version of a `.mlpackage`.
- `convert_coreml` tool: PyTorch to Core ML ML Program through `torch.export`, with `torch.jit.trace` as fallback. New files only, inside the output folder.
