import torch
import torch.nn as nn


class Odd(nn.Module):
    """Uses a symmetric eigendecomposition, which Core ML has no operation for."""

    def __init__(self):
        super().__init__()
        self.proj = nn.Linear(16, 16)

    def forward(self, x):
        h = self.proj(x)
        gram = h.transpose(1, 2) @ h
        values = torch.linalg.eigvalsh(gram)
        return values


def build_model():
    torch.manual_seed(3)
    return Odd().eval()
