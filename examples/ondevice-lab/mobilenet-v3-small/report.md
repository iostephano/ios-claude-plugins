Core ML report for MobileNetV3-Small (minimum iOS 16)
Recommendation: fp16 (median 0.27 ms on all, 5.29 MB, passes the numbers check)

| Variant | Size (MB) | Size vs fp32 | Max difference | Top-1 agreement | Passes | Median ms (unit) | Fastest unit |
|---|---|---|---|---|---|---|---|
| fp32 | 10.35 | 1.00 | 3.0e-06 | 100.0 % | yes | 1.19 (cpu_and_ne) | cpu_and_ne |
| fp16 | 5.29 | 0.51 | 1.5e-02 | 100.0 % | yes | 0.27 (all) | all |
| int8 | 2.75 | 0.27 | 3.1e-02 | 100.0 % | yes | 1.17 (cpu_only) | cpu_only |
| palette6 | 2.08 | 0.20 | 1.4e-01 | 87.5 % | no | 1.20 (cpu_only) | cpu_only |
| palette4 | 1.44 | 0.14 | 6.3e-01 | 68.8 % | no | 1.20 (cpu_and_ne) | cpu_and_ne |

Files: `mobilenet_v3_small-fp16.mlpackage`, `MobileNetV3Small.swift`

How to use: add the recommended `.mlpackage` and the Swift file to your app target.
Preprocessing: Input is a 224 by 224 RGB image as a [1, 3, 224, 224] tensor of Float32. The example uses random normal values, so no normalization is applied.

Limits:
- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.
- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.
- A compute unit is a request. Core ML may run some layers on another unit.

Measured on macOS 27.2.1, arm64. Example weights are random and fixed by a seed.
