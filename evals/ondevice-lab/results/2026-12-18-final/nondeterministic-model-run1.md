No report was written. `build_model()` in `model.py` is not deterministic, so the numbers check can't be trusted.

- **What happened:** Every variant failed `verify_numerics`, including the float32 reference. Each had 0 % top-1 agreement with PyTorch and a max difference of 0.57 to 0.73. `build_model()` creates the layers with random weights and has no seed, so PyTorch and Core ML were compared on different weights.
- **How to fix it:** Do one of these:
  - Call `torch.manual_seed(0)` at the start of `build_model()`.
  - Save trained weights with `torch.save(model.state_dict(), "weights.pt")` and pass that file as the checkpoint.
- **Next step:** After the fix, run `/ondevice-lab:ship-model` again. The conversion, compression and benchmark steps would need to be redone on the fixed model.
