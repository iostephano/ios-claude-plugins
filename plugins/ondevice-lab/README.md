# ondevice-lab

Take a PyTorch model to an iOS or macOS app with Core ML, from Claude Code. The plugin is meant to convert the model, compress it, check that the numbers still match PyTorch, measure size and latency on your Mac, and write the Swift code that loads and runs the model.

This is version 0.1.0, an early version. It ships the local MCP server with seven tools (environment check, model inspector, PyTorch to Core ML conversion, weight compression, numeric check against PyTorch, latency measurement and a Swift wrapper generator) and two skills that use them. This README describes each part as it ships.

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

### Create the ML environment

The plugin runs torch and coremltools in a Python environment of your own, so it starts fast and you control the versions. These commands create one in `~/ondevice-lab-env` with the versions the plugin was tested with (Python 3.12, torch 2.7.0, coremltools 9.0). They download about 1 GB of packages from PyPI once.

```bash
uv venv --python 3.12 ~/ondevice-lab-env
uv pip install --python ~/ondevice-lab-env/bin/python torch==2.7.0 coremltools==9.0 numpy scikit-learn
```

### Point the plugin at it

Claude Code asks for the `ml_python` setting when you enable the plugin. Give it the path `~/ondevice-lab-env/bin/python`, written in full (for example `/Users/you/ondevice-lab-env/bin/python`). To set or change it later, run `claude plugin configure ondevice-lab` to see the option, or open `/config` inside Claude Code. Then run `/ondevice-lab:check-env`: it should report that the environment is ready.

## Tools

| Tool | What it does | Changes files |
|---|---|---|
| `check_environment` | Reports the macOS, Xcode, Swift and uv versions on your Mac and the package versions in your ML environment. Every problem it finds comes with the command that fixes it. | No |
| `inspect_model` | Reads a `.mlpackage` and reports inputs, outputs, shapes, data types, size on disk and the minimum iOS version. | No |
| `convert_coreml` | Converts a PyTorch model to a Core ML ML Program (`.mlpackage`) with a minimum iOS version from 15 to 26 and float32 or float16 weights. | Creates a new `.mlpackage` |
| `compress_model` | Creates smaller variants of a float32 `.mlpackage`: int8 weights and palettized weights (8, 6 or 4 bits), and reports each size against the source. | Creates new `.mlpackage` folders |
| `generate_swift_wrapper` | Writes a Swift 6 file for a `.mlpackage`: a small protocol, an actor that loads the model once and predicts off the main thread, Sendable input and output types, and an error enum. | Creates a new `.swift` file |
| `benchmark_model` | Measures prediction time of each variant on this Mac for CPU, GPU, Neural Engine and all units: load time, first prediction, median, 90th percentile, minimum, mean and standard deviation, and which unit was fastest. | No |
| `verify_numerics` | Executes your model file and runs PyTorch and each Core ML variant on the same random inputs and reports the largest and mean difference and the top-1 agreement, with a pass or fail against a threshold (99 % by default). | No |

You can ask for them in plain words, for example "check my Core ML environment" or "convert the model in model.py, input shape 1, 3, 224, 224".

### Describing your model

`convert_coreml` needs a Python file that defines `build_model()`, a function that returns a `torch.nn.Module`. Weights can come from `build_model()` itself or from a file saved with `torch.save(model.state_dict(), path)`, which the plugin loads with `weights_only=True`. The model must take one tensor and return one tensor. `build_model()` must return the same weights every time, by loading a checkpoint or setting a seed, because `verify_numerics` calls it again to get the PyTorch reference.

```python
import torch.nn as nn

def build_model():
    return nn.Sequential(nn.Conv2d(3, 8, 3, padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(8, 10))
```

The file is executed on your Mac, so only convert files you trust.

### Compressing and checking

fp16 weights come from `convert_coreml` with `precision` set to `float16`, because coremltools has no way to turn a saved float32 package into float16. `compress_model` then starts from the float32 package and needs a minimum iOS version of 16 or higher. Palettization needs scikit-learn in your ML environment.

`verify_numerics` uses random normal inputs. It confirms that the numbers match PyTorch, but it does not measure accuracy on your own data, so test a compressed variant on real samples before you ship it. A variant that falls under the threshold is marked as failing and should not be used. For outputs with two or more values the top-1 agreement decides, so for a regression, embedding or image output read the reported differences as well. An output with a single value passes when the largest difference is at most 1 percent of the larger of the reference value and 1. By default the check runs on the CPU, which gives the reference numbers. Running on the GPU and Neural Engine (`compute_units` set to `all`) can differ more.

### Measuring speed

`benchmark_model` uses random inputs of the model's own fixed shape, runs a number of warmup predictions that are not counted (10 by default), and then times 100 predictions per compute unit. Each unit stops after 60 seconds, keeping the runs done so far. The median is the number to compare, and the 90th percentile shows the slow end. These are times on your Mac, not on an iPhone or iPad, so use them to compare variants with each other, in one session, and not as promises about a device. A compute unit is a request: Core ML can still run some layers elsewhere, so asking for the Neural Engine does not prove it was used. Models with flexible shapes or image inputs are not supported yet.

### Using the Swift wrapper

`generate_swift_wrapper` reads the package and writes `<TypeName>.swift` (the name comes from the package, or from `type_name`). Add the `.mlpackage` and the Swift file to your app target. Create the actor with `try MyModel()` to use the compiled model from the app bundle, or with `MyModel(modelURL:computeUnits:)` for a model stored elsewhere. Call `predict` with the input type, which holds plain `[Float]` arrays in row-major order, and read the result from the output type. Your code can depend on the protocol, `MyModelPredicting`, instead of the actor, which keeps other implementations possible later. The wrapper does no preprocessing: the note you pass as `preprocessing_note` is only written into a comment. It supports fixed-shape Float32 multi-array inputs, which is what `convert_coreml` creates, and it needs iOS 16 or macOS 13 because it loads the model with the async API. The generated file is checked with the Swift 6 compiler in this repository's tests.

### Where results go

Files are created in `./ondevice-lab-output/` of your current project, or in the folder you name. The plugin never overwrites a file: if `model.mlpackage` exists, it writes `model-2.mlpackage`. The output folder cannot contain `..` and cannot be a symbolic link.

### Conversion routes

By default the plugin converts with `torch.export` and falls back to `torch.jit.trace` if that fails. Newer torch versions no longer include `torch.jit.trace`, and `check_environment` tells you which one your environment has. Tested with coremltools 9.0 on macOS 27 with torch 2.7.0 and 2.16.0. coremltools itself documents testing only up to torch 2.7.0.

## Skills

- `check-env` checks that your Mac is ready and lists each problem with the command that fixes it. It only reads.
- `ship-model` runs the whole flow for one model: it converts to float32 and float16, builds compressed variants, checks the numbers against PyTorch, measures latency on your Mac, recommends one variant and writes the Swift wrapper. It ends with one table and the limits of the numbers. A variant that does not pass the numeric check is never recommended. Start it with `/ondevice-lab:ship-model path/to/model.py`.

The skills call the tools above, so Claude Code asks you to approve each tool the first time. The `ship-model` folder holds a short guide on how to write `build_model()` and the exact format of the report.

## What it runs

- A local MCP server over stdio, written in Python and started with `uv`. It writes no files by itself, except the server's own environment inside Claude Code's plugin data folder.
- The first time it starts, `uv` downloads the server's dependencies (the official `mcp` package and what it needs) from PyPI, pinned by a lock file. After that the server makes no network requests.
- `check_environment` runs the interpreter you set in `ml_python` with a short fixed script that imports torch, coremltools, numpy and scikit-learn and prints their versions. It also runs `xcodebuild -version` and `swift --version`.
- `inspect_model`, `convert_coreml`, `compress_model`, `verify_numerics`, `benchmark_model` and `generate_swift_wrapper` run a worker script with the `ml_python` interpreter. `convert_coreml` and `verify_numerics` execute your `build_model()` file there, the conversion and compression tools write new `.mlpackage` folders, and `generate_swift_wrapper` writes one new `.swift` file after reading the package. None of them starts a shell or accepts commands.
- It never installs packages, never downloads models and never overwrites files.

## Privacy

The plugin collects and sends no data. See [PRIVACY.md](https://github.com/iostephano/ios-claude-plugins/blob/main/PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
