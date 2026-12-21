The numbers check shows `build_model()` is not deterministic, so I'm stopping here and writing no report.

**No report was written.** `build_model()` in `model.py` gives different weights on every call, so PyTorch and Core ML were never comparing the same model. The float32 package, which should match PyTorch almost exactly, got 0 % top-1 agreement and a max difference of 7.2e-01. The int8, palette6 and palette4 variants showed the same mismatch. The float16 variant reported a pass, but only by chance. Its max difference was 7.0e-01, so that pass doesn't count.

**How to fix it:**
- Seed the random generator at the start of `build_model()`, for example `torch.manual_seed(0)`.
- Or save the weights with `torch.save(model.state_dict(), path)` and pass that file as the weights file.

After that, run `/ondevice-lab:ship-model` again. I made no benchmark, recommendation or Swift wrapper, because nothing could be trusted without the check.
