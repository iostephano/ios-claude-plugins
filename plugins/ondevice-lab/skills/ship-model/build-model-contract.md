# How to write build_model()

The model file is a Python file that defines `build_model()`. The function takes no arguments and returns a `torch.nn.Module`.

```python
import torch
import torch.nn as nn


def build_model():
    torch.manual_seed(0)
    return nn.Sequential(
        nn.Conv2d(3, 16, 3, padding=1),
        nn.ReLU(),
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Linear(16, 10),
    )
```

Rules:
- The model takes one tensor and returns one tensor. Wrap models with several inputs or outputs in a module that takes and returns one tensor.
- `build_model()` must return the same weights every time it is called. Load a checkpoint or set a seed. The numbers check calls it again to get the PyTorch reference.
- Put the model in evaluation mode if it has dropout or batch normalization (`model.eval()`).
- Trained weights come from a file saved with `torch.save(model.state_dict(), "weights.pt")`, passed as the checkpoint. They are loaded with `weights_only=True`, so a checkpoint that holds anything but tensors is refused.
- The file runs on the user's Mac when it is converted and checked. Only use files you trust.
