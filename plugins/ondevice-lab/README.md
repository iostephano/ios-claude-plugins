# ondevice-lab

Take a PyTorch model to an iOS or macOS app with Core ML, from Claude Code. The plugin converts the model, compresses it, checks that the numbers still match PyTorch, measures size and latency on your Mac, and writes the Swift code that loads and runs the model.

It is for iOS and macOS developers who have a PyTorch model and want to know which Core ML variant is safe to ship. It is version 0.1.0, an early version, and it supports Core ML with PyTorch models only. Support for Core AI is planned for a later version.

## Requirements

- A Mac with Apple silicon, macOS and Claude Code. Measurements need macOS.
- `uv` to start the plugin's server.
- A Python environment of your own with torch, coremltools and scikit-learn. You point the plugin at it with the `ml_python` setting. The plugin does not install packages and does not download models.

## Install

```bash
claude plugin marketplace add iostephano/ios-claude-plugins
claude plugin install ondevice-lab@ios-claude-plugins
```

### Create the ML environment

The plugin runs torch and coremltools in a Python environment of your own, so it starts fast and you control the versions. These commands create one in `~/ondevice-lab-env` with the versions the plugin was tested with (Python 3.12, torch 2.7.0, coremltools 9.0). They download about 1 GB of packages from PyPI once.

```bash
uv venv --python 3.12 ~/ondevice-lab-env
uv pip install --python ~/ondevice-lab-env/bin/python torch==2.7.0 coremltools==9.0 numpy scikit-learn
```

### Point the plugin at it

Claude Code asks for the `ml_python` setting when you enable the plugin. Give it the path `~/ondevice-lab-env/bin/python`, written in full (for example `/Users/you/ondevice-lab-env/bin/python`). To set or change it later, run `claude plugin configure ondevice-lab` to see the option, or open `/config` inside Claude Code. Then run `/ondevice-lab:check-env`: it should report that the environment is ready.

## Use

Start the whole flow for one model with `/ondevice-lab:ship-model path/to/model.py`. The model file defines `build_model()`, a function that returns a `torch.nn.Module` with the same weights every time:

```python
import torch.nn as nn

def build_model():
    return nn.Sequential(nn.Conv2d(3, 8, 3, padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(8, 10))
```

The skill converts to float32 and float16, builds compressed variants, checks the numbers against PyTorch, measures latency on your Mac, recommends one variant and writes the Swift wrapper. It ends with one table and the limits of the numbers. A variant that does not pass the numeric check is never recommended. Claude Code asks you to approve each tool the first time.

You can also call the tools one by one in plain words. A full example report is in [examples/ondevice-lab](https://github.com/iostephano/ios-claude-plugins/tree/main/examples/ondevice-lab).

## Tools

| Tool | What it does | Changes files |
|---|---|---|
| `check_environment` | Reports the macOS, Xcode, Swift and uv versions and the package versions in your ML environment, with the command that fixes each problem. | No |
| `inspect_model` | Reads a `.mlpackage` and reports inputs, outputs, shapes, data types, size and minimum iOS version. | No |
| `convert_coreml` | Converts a PyTorch model to a Core ML ML Program with a minimum iOS version from 15 to 26 and float32 or float16 weights. | Creates a new `.mlpackage` |
| `compress_model` | Creates int8 and palettized (8, 6 or 4 bits) variants of a float32 package and reports each size against the source. | Creates new `.mlpackage` folders |
| `verify_numerics` | Executes your model file, runs PyTorch and each variant on the same random inputs and reports the differences and the top-1 agreement against a threshold (99 % by default). | No |
| `benchmark_model` | Measures load time, first prediction, median, 90th percentile, minimum, mean and standard deviation on CPU, GPU, Neural Engine and all units of this Mac. | No |
| `generate_swift_wrapper` | Writes a Swift 6 file with a protocol, an actor, Sendable input and output types and an error enum. | Creates a new `.swift` file |

Files are created in `./ondevice-lab-output/` of your current project, or in the folder you name. The plugin never overwrites a file: if `model.mlpackage` exists, it writes `model-2.mlpackage`. The [guide](https://github.com/iostephano/ios-claude-plugins/blob/main/docs/ondevice-lab.md) explains each tool in detail.

## What it runs

- A local MCP server over stdio, written in Python and started with `uv`. It writes no files by itself, except the server's own environment inside Claude Code's plugin data folder.
- The first time it starts, `uv` downloads the server's dependencies (the official `mcp` package and what it needs) from PyPI, pinned by a lock file. After that the server makes no network requests.
- `check_environment` runs the interpreter you set in `ml_python` with a short fixed script that imports torch, coremltools, numpy and scikit-learn and prints their versions. It also runs `xcodebuild -version` and `swift --version`.
- The other tools run a worker script with the `ml_python` interpreter. `convert_coreml` and `verify_numerics` execute your `build_model()` file there, so only use files you trust. None of the tools starts a shell or accepts commands.
- It never installs packages, never downloads models and never overwrites files.

## Limits

- The numeric check uses random inputs. It does not measure accuracy on your own data, so test a compressed variant on real samples before you ship it.
- Latencies are times on your Mac, not on an iPhone or iPad. Use them to compare variants with each other in one session.
- Models must take one fixed-shape Float32 tensor and return one tensor. Flexible shapes and image inputs are not supported yet.
- Tested with coremltools 9.0 on macOS 27 with torch 2.7.0 and 2.16.0. coremltools itself documents testing only up to torch 2.7.0.

## Privacy

The plugin collects and sends no data. See [PRIVACY.md](https://github.com/iostephano/ios-claude-plugins/blob/main/PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
