# ondevice-lab examples

Two small models that show the whole flow of the [ondevice-lab plugin](../../plugins/ondevice-lab/README.md): convert to Core ML, compress, check the numbers against PyTorch, measure on your Mac, pick one variant and write the Swift wrapper.

| Folder | Model | Input | Why it is here |
|---|---|---|---|
| `mobilenet-v3-small/` | MobileNetV3-Small (architecture from torchvision) | `[1, 3, 224, 224]` image | Depthwise convolutions, squeeze-and-excite and hard-swish, a common mobile vision shape |
| `keyword-cnn/` | A small keyword-spotting CNN written for this repository | `[1, 1, 40, 98]` log-mel spectrogram | A small audio model with batch normalization |

Each folder holds `report.md`, the report the flow produced, and the generated Swift file. No model file is stored in this repository: the Core ML packages are built in a temporary folder and deleted.

## The weights are not trained

Both examples use random weights fixed by a seed, so that anyone gets the same model without downloading anything and without any license question about trained weights. The normalization statistics and the last layer are adjusted so that the scores are spread out and the top-1 comparison between variants is meaningful. The report therefore tells you about size, speed and numeric agreement. It says nothing about accuracy.

To try real weights for MobileNetV3-Small, run `prepare_pretrained.py` with the Python of your ML environment. It downloads the torchvision weights, which were learned from ImageNet and have terms of use that differ from the BSD-3-Clause license of the torchvision code. Check those terms before you use them in a product. The checkpoint is saved outside version control and is never committed.

## Run it yourself

Your ML environment needs torch, torchvision, coremltools, numpy and scikit-learn (Pillow comes with torchvision). Then, from the repository root:

```bash
python3 examples/ondevice-lab/run_example.py /path/to/ml/python mobilenet_v3_small /tmp/mobilenet-report
```

The script runs the same steps and writes the report in the same format as the `ship-model` skill, then prints where it wrote them. In Claude Code you can run the skill itself: `/ondevice-lab:ship-model examples/ondevice-lab/models/mobilenet_v3_small.py`, with the input shape `[1, 3, 224, 224]`.

## About the numbers

The saved reports were measured on one Apple silicon Mac and are only meant to show the format. Latencies are Mac latencies, not iPhone latencies, and the numeric check used random inputs.
