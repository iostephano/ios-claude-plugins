# ondevice-lab

Take a PyTorch model to an iOS or macOS app with Core ML, from Claude Code. The plugin is meant to convert the model, compress it, check that the numbers still match PyTorch, measure size and latency on your Mac, and write the Swift code that loads and runs the model.

This is version 0.1.0, an early version. It ships the local MCP server with three tools: an environment check, a model inspector and the PyTorch to Core ML conversion. Compression, numeric checks, benchmarks and the Swift wrapper arrive in the next versions, and this README describes each tool as it ships.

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
| `inspect_model` | Reads a `.mlpackage` and reports inputs, outputs, shapes, data types, size on disk and the minimum iOS version. | No |
| `convert_coreml` | Converts a PyTorch model to a Core ML ML Program (`.mlpackage`) with a minimum iOS version from 15 to 26 and float32 or float16 weights. | Creates a new `.mlpackage` |

You can ask for them in plain words, for example "check my Core ML environment" or "convert the model in model.py, input shape 1, 3, 224, 224".

### Describing your model

`convert_coreml` needs a Python file that defines `build_model()`, a function that returns a `torch.nn.Module`. Weights can come from `build_model()` itself or from a file saved with `torch.save(model.state_dict(), path)`, which the plugin loads with `weights_only=True`. The model must take one tensor and return one tensor.

```python
import torch.nn as nn

def build_model():
    return nn.Sequential(nn.Conv2d(3, 8, 3, padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(8, 10))
```

The file is executed on your Mac, so only convert files you trust.

### Where results go

Files are created in `./ondevice-lab-output/` of your current project, or in the folder you name. The plugin never overwrites a file: if `model.mlpackage` exists, it writes `model-2.mlpackage`. The output folder cannot contain `..` and cannot be a symbolic link.

### Conversion routes

By default the plugin converts with `torch.export` and falls back to `torch.jit.trace` if that fails. Newer torch versions no longer include `torch.jit.trace`, and `check_environment` tells you which one your environment has. Tested with coremltools 9.0 on macOS 27 with torch 2.7.0 and 2.16.0. coremltools itself documents testing only up to torch 2.7.0.

## What it runs

- A local MCP server over stdio, written in Python and started with `uv`. It writes no files by itself, except the server's own environment inside Claude Code's plugin data folder.
- The first time it starts, `uv` downloads the server's dependencies (the official `mcp` package and what it needs) from PyPI, pinned by a lock file. After that the server makes no network requests.
- `check_environment` runs the interpreter you set in `ml_python` with a short fixed script that imports torch, coremltools, numpy and scikit-learn and prints their versions. It also runs `xcodebuild -version` and `swift --version`.
- `inspect_model` and `convert_coreml` run a worker script with the `ml_python` interpreter. `convert_coreml` executes your `build_model()` file there and writes the new `.mlpackage`. Neither tool starts a shell or accepts commands.
- It never installs packages, never downloads models and never overwrites files.

## Privacy

The plugin collects and sends no data. See [PRIVACY.md](https://github.com/iostephano/ios-claude-plugins/blob/main/PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
