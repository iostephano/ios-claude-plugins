# ondevice-lab guide

Details for the [ondevice-lab plugin](../plugins/ondevice-lab/README.md): how to describe a model, how the checks work and what each tool writes.

## Set up

### Install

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

Start the whole flow for one model with `/ondevice-lab:ship-model path/to/model.py`.

## Asking for the tools

You can ask for them in plain words, for example "check my Core ML environment" or "convert the model in model.py, input shape 1, 3, 224, 224".

## Describing your model

`convert_coreml` needs a Python file that defines `build_model()`, a function that returns a `torch.nn.Module`. Weights can come from `build_model()` itself or from a file saved with `torch.save(model.state_dict(), path)`, which the plugin loads with `weights_only=True`. The model must take one tensor and return one tensor. `build_model()` must return the same weights every time, by loading a checkpoint or setting a seed, because `verify_numerics` calls it again to get the PyTorch reference.

```python
import torch.nn as nn

def build_model():
    return nn.Sequential(nn.Conv2d(3, 8, 3, padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(8, 10))
```

The file is executed on your Mac, so only convert files you trust.

## Compressing and checking

fp16 weights come from `convert_coreml` with `precision` set to `float16`, because coremltools has no way to turn a saved float32 package into float16. `compress_model` then starts from the float32 package and needs a minimum iOS version of 16 or higher. Palettization needs scikit-learn in your ML environment.

`verify_numerics` uses random normal inputs. It confirms that the numbers match PyTorch, but it does not measure accuracy on your own data, so test a compressed variant on real samples before you ship it. A variant that falls under the threshold is marked as failing and should not be used. For outputs with two or more values the top-1 agreement decides, so for a regression, embedding or image output read the reported differences as well. An output with a single value passes when the largest difference is at most 1 percent of the larger of the reference value and 1. By default the check runs on the CPU, which gives the reference numbers. Running on the GPU and Neural Engine (`compute_units` set to `all`) can differ more.

## Measuring speed

`benchmark_model` uses random inputs of the model's own fixed shape, runs a number of warmup predictions that are not counted (10 by default), and then times 100 predictions per compute unit. Each unit stops after 60 seconds, keeping the runs done so far. The median is the number to compare, and the 90th percentile shows the slow end. These are times on your Mac, not on an iPhone or iPad, so use them to compare variants with each other, in one session, and not as promises about a device. A compute unit is a request: Core ML can still run some layers elsewhere, so asking for the Neural Engine does not prove it was used. Models with flexible shapes or image inputs are not supported yet.

## Using the Swift wrapper

`generate_swift_wrapper` reads the package and writes `<TypeName>.swift` (the name comes from the package, or from `type_name`). Add the `.mlpackage` and the Swift file to your app target. Create the actor with `try MyModel()` to use the compiled model from the app bundle, or with `MyModel(modelURL:computeUnits:)` for a model stored elsewhere. Call `predict` with the input type, which holds plain `[Float]` arrays in row-major order, and read the result from the output type. Your code can depend on the protocol, `MyModelPredicting`, instead of the actor, which keeps other implementations possible later. The wrapper does no preprocessing: the note you pass as `preprocessing_note` is only written into a comment. It supports fixed-shape Float32 multi-array inputs, which is what `convert_coreml` creates, and it needs iOS 16 or macOS 13 because it loads the model with the async API. The generated file is checked with the Swift 6 compiler in this repository's tests.

## Where results go

Files are created in `./ondevice-lab-output/` of your current project, or in the folder you name. The plugin never overwrites a file: if `model.mlpackage` exists, it writes `model-2.mlpackage`. The output folder cannot contain `..` and cannot be a symbolic link.

## Conversion routes

By default the plugin converts with `torch.export` and falls back to `torch.jit.trace` if that fails. Newer torch versions no longer include `torch.jit.trace`, and `check_environment` tells you which one your environment has. Tested with coremltools 9.0 on macOS 27 with torch 2.7.0 and 2.16.0. coremltools itself documents testing only up to torch 2.7.0.
