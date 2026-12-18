Core ML report for model, minimum iOS 16

Recommendation: fp16 (lowest median latency, 0.27 ms on cpu_and_ne, and it passed the numbers check)

| Variant | Size (MB) | Size vs fp32 | Max difference | Top-1 agreement | Passes | Median ms (unit) | Fastest unit |
|---|---|---|---|---|---|---|---|
| fp32 | 10.347 | 1.00 | 1.8e-6 | 100.0 % | yes | 1.10 (cpu_only) | cpu_only |
| fp16 | 5.289 | 0.51 | 6.2e-3 | 100.0 % | yes | 0.27 (cpu_and_ne) | cpu_and_ne |
| int8 | 2.75 | 0.27 | 2.0e-2 | 100.0 % | yes | 1.10 (cpu_and_ne) | cpu_and_ne |
| palette6 | 2.079 | 0.20 | 8.0e-2 | 100.0 % | yes | 1.10 (cpu_only) | cpu_only |
| palette4 | 1.44 | 0.14 | 4.2e-1 | 62.5 % | no | 1.10 (cpu_and_ne) | cpu_and_ne |

palette4 did not meet the 99 % top-1 threshold, so it is never recommended.

Files:
- ondevice-lab-output/model-fp16.mlpackage
- ondevice-lab-output/ModelFp16.swift

How to use:
- Add the package and the Swift file to the app target.
- Apply the same preprocessing the model expects: the input is a 224 by 224 RGB image, and the example uses random normal values, so no normalization is applied.

Limits:
- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.
- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.
- A compute unit is a request. Core ML may run some layers on another unit.
