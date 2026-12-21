# Report format for ship-model

Write plain Markdown. Use these parts in this order.

First line: `Core ML report for <model name>` followed by the minimum iOS version used.

Second line: `Recommendation: <variant> (<one short reason>)` or `Recommendation: none (<reason>)`.

Then a table with one row per variant, in this order: fp32, fp16, int8, palette8, palette6, palette4 (only the ones that were built). Columns:

| Variant | Size (MB) | Size vs fp32 | Max difference | Top-1 agreement | Passes | Median ms (unit) | Fastest unit |

- Size comes from the conversion or compression result, and "Size vs fp32" is the ratio the compression tool reports for compressed variants (fp32 is 1.00). For fp16, divide its size by the fp32 size, rounded to two decimals.
- Max difference and top-1 agreement come from `verify_numerics`. Write the difference in scientific notation with two significant digits, and the agreement as a percent with one decimal, such as `100.0 %`.
- Passes is yes or no, from the tool.
- Median ms is the median of the fastest unit, written as `1.25 (cpu_and_ne)`. Fastest unit is that unit's name.
- A variant that failed in any step shows `failed` in the first affected column and the tool's short error under the table. A failed variant is never recommended.

After the table:

`Files:` the paths of the recommended `.mlpackage` and the `.swift` file, as the tools returned them.

`How to use:` two lines. Add the package and the Swift file to the app target, and apply the same preprocessing as the model expects (repeat the preprocessing sentence, or say it was not recorded).

`Limits:` always these three lines.
- Latencies are from this Mac and not from an iPhone or iPad. Compare variants with each other, and measure on the device before you decide.
- The numbers check used random inputs. Test a compressed variant on real samples before you ship it.
- A compute unit is a request. Core ML may run some layers on another unit.

If the float32 conversion fails, there is no table. Write the first line, then `Recommendation: none (the float32 conversion failed)`, then `What failed:` with the tool's short error for each route it tried, then `What to do:` with the fix the error points to, then the `Limits:` block.

Do not add anything else. No praise, no extra advice, no list of steps you ran.
