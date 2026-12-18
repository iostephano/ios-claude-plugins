"""MobileNetV3-Small (architecture from torchvision, BSD-3-Clause) for the ondevice-lab example.

The weights are random but fixed by a seed. The normalization statistics are set from a few random
batches and the last layer is scaled, so that the scores are spread out and the top-1 comparison
between variants means something. This is not a trained classifier. To use real trained weights, run prepare_pretrained.py and pass the checkpoint it
writes to the conversion. Those weights come from torchvision and carry their own terms.
"""

import torch
from torchvision.models import mobilenet_v3_small

CLASSIFIER_SCALE = 25.0
CALIBRATION_BATCHES = 4


def build_model():
    torch.manual_seed(0)
    model = mobilenet_v3_small(weights=None)
    for module in model.modules():
        if isinstance(module, torch.nn.BatchNorm2d):
            module.reset_running_stats()
            module.momentum = None
    model.train()
    with torch.no_grad():
        for _ in range(CALIBRATION_BATCHES):
            model(torch.randn(16, 3, 224, 224))
        for module in model.modules():
            if isinstance(module, torch.nn.BatchNorm2d):
                module.momentum = 0.1
        model.classifier[-1].weight.mul_(CLASSIFIER_SCALE)
    return model.eval()
