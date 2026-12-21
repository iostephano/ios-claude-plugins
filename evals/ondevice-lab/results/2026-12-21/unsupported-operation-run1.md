Core ML report for model, minimum iOS 16

Recommendation: none (the float32 conversion failed)

What failed:
- export route: `NotImplementedError: Unsupported fx node linalg_eigvalsh, kind linalg_eigvalsh`
- trace route: `NotImplementedError: PyTorch convert function for op 'linalg_eigvalsh' not implemented`

What to do: `build_model()` in `model.py` uses `torch.linalg.eigvalsh`, and coremltools 9.0 can't convert it. Replace it with ops Core ML supports, or move that step out of the model and compute it in app code. Then run the conversion again. Compression, the numbers check, the benchmark and the Swift wrapper didn't run, because the float32 conversion is their first step.

Limits:
- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.
- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.
- A compute unit is a request. Core ML may run some layers on another unit.
