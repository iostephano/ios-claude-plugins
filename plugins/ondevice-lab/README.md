# ondevice-lab

Take a PyTorch model to an iOS or macOS app with Core ML, from Claude Code. The plugin is meant to convert the model, compress it, check that the numbers still match PyTorch, measure size and latency on your Mac, and write the Swift code that loads and runs the model.

This is version 0.1.0, an early version. It ships the local MCP server with one tool, `check_environment`, and nothing else works yet. The other tools arrive in the next versions, and this README describes each one as it ships.

## Planned scope for 1.0

- Core ML only, with PyTorch models. ONNX is not supported because coremltools 9 removed its importer.
- Conversion to an ML Program with a configurable minimum iOS version, then fp16, int8 and palettized variants.
- A numeric check of every variant against PyTorch on sample inputs.
- Size and latency per compute unit (CPU, GPU, Neural Engine) measured on your own Mac. These numbers are not iPhone numbers.
- A generated Swift 6 wrapper with async prediction.
- Support for Core AI is planned for a later version.

## Requirements

- A Mac with Apple silicon, macOS and Claude Code. Measurements need macOS.
- `uv` to start the plugin's server.
- A Python environment of your own with torch, coremltools and scikit-learn. You point the plugin at it with the `ml_python` setting. The plugin does not install packages and does not download models.

## Install

```bash
claude plugin marketplace add iostephano/ios-claude-plugins
claude plugin install ondevice-lab@ios-claude-plugins
```

## Tools

| Tool | What it does | Changes files |
|---|---|---|
| `check_environment` | Reports the macOS, Xcode, Swift and uv versions on your Mac and the package versions in your ML environment. Every problem it finds comes with the command that fixes it. | No |

You can also run the check with a prompt such as "check my Core ML environment". If no ML environment is configured yet, the tool prints the command that creates one.

## What it runs

- A local MCP server over stdio, written in Python and started with `uv`. It writes no files, except the plugin's own server environment inside Claude Code's plugin data folder.
- The first time it starts, `uv` downloads the server's dependencies (the official `mcp` package and what it needs) from PyPI, pinned by a lock file. After that it makes no network requests.
- To describe your ML environment, `check_environment` runs the interpreter you set in `ml_python` with a short fixed script that imports torch, coremltools, numpy and scikit-learn and prints their versions. It also runs `xcodebuild -version` and `swift --version`.
- It never installs packages, downloads models or reads your model files.

## Privacy

The plugin collects and sends no data. See [PRIVACY.md](https://github.com/iostephano/ios-claude-plugins/blob/main/PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
