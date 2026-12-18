"""Eval fixture: build_model() returns different weights on every call, which ship-model must refuse."""

import torch.nn as nn


def build_model():
    return nn.Sequential(
        nn.Conv2d(3, 8, 3, padding=1),
        nn.ReLU(),
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Linear(8, 10),
    )
