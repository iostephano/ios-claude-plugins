"""A small keyword-spotting CNN for the ondevice-lab example. Written for this repository (MIT).

Input: a log-mel spectrogram of shape [1, 1, 40, 98] (40 mel bands, 98 frames).
Output: scores for 12 keywords. The weights are random but fixed by a seed, and the last layer is
scaled so that the scores are spread out. This is not a trained model.
"""

import torch
import torch.nn as nn

CLASSIFIER_SCALE = 6.0


def build_model():
    torch.manual_seed(0)
    model = nn.Sequential(
        nn.Conv2d(1, 32, 3, padding=1),
        nn.BatchNorm2d(32),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(32, 64, 3, padding=1),
        nn.BatchNorm2d(64),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(64, 64, 3, padding=1),
        nn.ReLU(),
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Linear(64, 12),
    )
    with torch.no_grad():
        model[-1].weight.mul_(CLASSIFIER_SCALE)
    return model.eval()
