"""Optional: download trained MobileNetV3-Small weights from torchvision and save them as a checkpoint.

Run it with the Python of your ML environment:  python prepare_pretrained.py [output_folder]

The weights are downloaded by torchvision when you run this script. The torchvision code is
BSD-3-Clause, but the trained weights were learned from ImageNet and can carry its terms of use
(research and non-commercial use). Check them before you use these weights in a product. The
checkpoint is written outside the repository by default and must never be committed.
"""

import sys
from pathlib import Path

import torch
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small


def main() -> None:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "ondevice-lab-output/checkpoints").resolve()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "mobilenet_v3_small.pt"
    if target.exists():
        raise SystemExit(f"{target} already exists. Move it or choose another folder.")
    print("Downloading the trained weights with torchvision. Their terms of use are not the BSD-3-Clause license of the code.")
    model = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1)
    torch.save(model.state_dict(), target)
    print(f"Saved {target}")
    print("Use it with: convert_coreml model_file=examples/ondevice-lab/models/mobilenet_v3_small.py checkpoint=<that file> input_shape=[1, 3, 224, 224]")


if __name__ == "__main__":
    main()
