Core ML report for model, minimum iOS 16

Recommendation: fp16 (lowest median latency, 0.17 ms on cpu_only, and passed the numbers check)

| Variant | Size (MB) | Size vs fp32 | Max difference | Top-1 agreement | Passes | Median ms (unit) | Fastest unit |
|---|---|---|---|---|---|---|---|
| fp32 | 0.242 | 1.00 | 3.0e-7 | 100.0 % | yes | 0.2040 (cpu_and_gpu) | cpu_and_gpu |
| fp16 | 0.13 | 0.54 | 2.1e-3 | 100.0 % | yes | 0.1703 (cpu_only) | cpu_only |
| int8 | 0.07 | 0.29 | 3.7e-3 | 100.0 % | yes | 0.2036 (cpu_only) | cpu_only |
| palette6 | 0.056 | 0.23 | 1.5e-2 | 100.0 % | yes | 0.2026 (cpu_and_gpu) | cpu_and_gpu |
| palette4 | 0.042 | 0.17 | 8.0e-2 | 87.5 % | no | 0.2029 (cpu_only) | cpu_only |

palette4 did not meet the 99 percent top-1 threshold, so it is not recommended.

Files: `ondevice-lab-output/model-fp16.mlpackage`, `ondevice-lab-output/ModelFp16.swift`

How to use:
Add model-fp16.mlpackage and ModelFp16.swift to the app target.
Apply the preprocessing the model expects: the input is a log-mel spectrogram of 40 bands by 98 frames.

Limits:
- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.
- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.
- A compute unit is a request. Core ML may run some layers on another unit.
