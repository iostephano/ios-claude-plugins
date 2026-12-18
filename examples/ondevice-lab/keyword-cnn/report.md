Core ML report for Keyword CNN (minimum iOS 16)
Recommendation: fp16 (median 0.17 ms on cpu_only, 0.13 MB, passes the numbers check)

| Variant | Size (MB) | Size vs fp32 | Max difference | Top-1 agreement | Passes | Median ms (unit) | Fastest unit |
|---|---|---|---|---|---|---|---|
| fp32 | 0.24 | 1.00 | 3.0e-07 | 100.0 % | yes | 0.20 (cpu_and_gpu) | cpu_and_gpu |
| fp16 | 0.13 | 0.54 | 2.2e-03 | 100.0 % | yes | 0.17 (cpu_only) | cpu_only |
| int8 | 0.07 | 0.29 | 3.7e-03 | 100.0 % | yes | 0.20 (cpu_and_gpu) | cpu_and_gpu |
| palette6 | 0.06 | 0.23 | 1.5e-02 | 100.0 % | yes | 0.20 (cpu_and_gpu) | cpu_and_gpu |
| palette4 | 0.04 | 0.17 | 8.0e-02 | 93.8 % | no | 0.20 (cpu_and_gpu) | cpu_and_gpu |

Files: `keyword_cnn-fp16.mlpackage`, `KeywordCNN.swift`

How to use: add the recommended `.mlpackage` and the Swift file to your app target.
Preprocessing: Input is a log-mel spectrogram of 40 bands by 98 frames as a [1, 1, 40, 98] tensor of Float32.

Limits:
- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.
- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.
- A compute unit is a request. Core ML may run some layers on another unit.

Measured on macOS 27.2.1, arm64. Example weights are random and fixed by a seed.
