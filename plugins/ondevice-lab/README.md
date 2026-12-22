# ondevice-lab

Take a PyTorch model to an iOS or macOS app with Core ML, from Claude Code. The plugin converts the model, compresses it, checks that the numbers still match PyTorch, measures size and latency on your Mac, and writes the Swift code that loads and runs the model.

It is for iOS and macOS developers who have a PyTorch model and want to know which Core ML variant is safe to ship. It is version 0.1.0, an early version. It supports Core ML with PyTorch models only. Support for Core AI is planned for a later version.

## What you need

- A Mac with Apple silicon, macOS and Claude Code. Measurements need macOS.
- A Python environment of your own with torch, coremltools and scikit-learn. You choose it in the plugin's Python setting, which Claude Code asks for when you enable the plugin. The plugin does not create or change that environment and does not download models.
- Step-by-step setup is in the [setup guide](https://github.com/iostephano/ios-claude-plugins/blob/main/docs/ondevice-lab.md).

## Use

Ask for the `ship-model` skill with the path of a model file. The file defines `build_model()`, a function that returns a `torch.nn.Module` with the same weights every time. The skill converts to float32 and float16, builds compressed variants, checks the numbers against PyTorch, measures latency on your Mac, recommends one variant and writes the Swift wrapper. It ends with one table and the limits of the numbers. A variant that does not pass the numeric check is never recommended. Claude Code asks you to approve each tool the first time. The `check-env` skill checks that your Mac is ready.

## Tools

| Tool | What it does | Changes files |
|---|---|---|
| `check_environment` | Reports the macOS, Xcode and Swift versions and the package versions in your Python environment, with a fix for each problem. | No |
| `inspect_model` | Reads a `.mlpackage` and reports inputs, outputs, shapes, data types, size and minimum iOS version. | No |
| `convert_coreml` | Converts a PyTorch model to a Core ML ML Program with a minimum iOS version from 15 to 26 and float32 or float16 weights. | Creates a new `.mlpackage` |
| `compress_model` | Creates int8 and palettized (8, 6 or 4 bits) variants of a float32 package and reports each size against the source. | Creates new `.mlpackage` folders |
| `verify_numerics` | Executes your model file, runs PyTorch and each variant on the same random inputs and reports the differences and the top-1 agreement against a threshold (99 % by default). | No |
| `benchmark_model` | Measures load time, first prediction, median, 90th percentile, minimum, mean and standard deviation on CPU, GPU, Neural Engine and all units of this Mac. | No |
| `generate_swift_wrapper` | Writes a Swift 6 file with a protocol, an actor, Sendable input and output types and an error enum. | Creates a new `.swift` file |

Files are created in a folder named `ondevice-lab-output` inside your current project, or in the folder you name. The plugin never overwrites a file: if `model.mlpackage` exists, it writes `model-2.mlpackage`.

## What it runs

- A local server over standard input and output, written in Python. It writes no files by itself, except its own working environment inside the plugin data folder that Claude Code provides.
- The first time it starts, the Python tool manager downloads the server's dependencies (the official `mcp` package and what it needs) from the Python package index, pinned by a lock file. After that the server makes no network requests.
- `check_environment` runs the Python program you chose with a short fixed script that imports torch, coremltools, numpy and scikit-learn and prints their versions. It also asks Xcode and Swift for their versions.
- The other tools run a worker script with that same Python program. `convert_coreml` and `verify_numerics` execute your `build_model()` file there, so only use files you trust. None of the tools starts a shell or accepts commands.
- It never adds packages, never downloads models and never overwrites files.

## Limits

- The numeric check uses random inputs. It does not measure accuracy on your own data, so test a compressed variant on real samples before you ship it.
- Latencies are times on your Mac, not on an iPhone or iPad. Use them to compare variants with each other in one session.
- Models must take one fixed-shape Float32 tensor and return one tensor. Flexible shapes and image inputs are not supported yet.
- Tested with coremltools 9.0 on macOS 27 with torch 2.7.0 and 2.16.0. coremltools itself documents testing only up to torch 2.7.0.

## Privacy

The plugin collects and sends no data. See the [privacy policy](https://github.com/iostephano/ios-claude-plugins/blob/main/PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
