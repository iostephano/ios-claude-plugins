# ondevice-lab

Take a PyTorch model to an iOS or macOS app with Core ML, from Claude Code. The plugin is meant to convert the model, compress it, check that the numbers still match PyTorch, measure size and latency on your Mac, and write the Swift code that loads and runs the model.

This is version 0.1.0, an early skeleton. It declares the configuration and the entry for a local MCP server, and nothing else works yet. The tools arrive in the next versions, and this README will describe each one as it ships.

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

## What it runs

In this version the manifest points to a local MCP server that is not included yet, so nothing from the plugin runs. When the server ships, it will run on your machine over stdio, make no network requests, and write only inside an output folder you choose. This section will list every tool and what it touches.

## Privacy

The plugin collects and sends no data. See [PRIVACY.md](https://github.com/iostephano/ios-claude-plugins/blob/main/PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
