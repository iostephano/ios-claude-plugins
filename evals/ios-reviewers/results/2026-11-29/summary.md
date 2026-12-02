# review-ios eval summary

- Date (UTC): 2026-11-29 22:56
- Claude Code: 2.1.332 (Claude Code)
- Requested model: claude-sonnet-5-5
- Models reported: claude-sonnet-5-5
- Plugin version: 0.1.0
- Commit: ef5e37d
- Rescored (UTC): 2026-11-30 15:18 at commit ea1d7d4

## Runs

| Case | Run | Detected | Severity OK | Clean pass | Selection OK | Verdict coherent | Extra | Duration (s) | Cost (USD) |
|------|-----|----------|-------------|------------|--------------|------------------|-------|--------------|------------|
| swift-concurrency-defects | 1 | 5/5 | 5/5 | - | yes | yes | 0 | 41.6 | 0.1528007 |
| swift-concurrency-defects | 2 | 5/5 | 5/5 | - | yes | yes | 0 | 38.8 | 0.12872619999999999 |
| swift-concurrency-defects | 3 | 5/5 | 5/5 | - | yes | yes | 0 | 39.0 | 0.1368804 |
| swift-concurrency-clean | 1 | - | - | no | yes | yes | 3 | 31.6 | 0.11754319999999999 |
| swift-concurrency-clean | 2 | - | - | no | yes | yes | 4 | 40.4 | 0.1494138 |
| swift-concurrency-clean | 3 | - | - | no | yes | yes | 4 | 37.6 | 0.1260647 |
| swiftui-performance-defects | 1 | 5/5 | 5/5 | - | yes | yes | 4 | 35.7 | 0.17749960000000004 |
| swiftui-performance-defects | 2 | 5/5 | 5/5 | - | yes | yes | 4 | 34.7 | 0.1757781 |
| swiftui-performance-defects | 3 | 5/5 | 5/5 | - | yes | yes | 4 | 40.0 | 0.18418240000000002 |
| swiftui-performance-clean | 1 | - | - | yes | yes | yes | 6 | 40.4 | 0.18842370000000003 |
| swiftui-performance-clean | 2 | - | - | yes | yes | yes | 5 | 34.9 | 0.1770013 |
| swiftui-performance-clean | 3 | - | - | yes | yes | yes | 6 | 36.0 | 0.1865406 |
| accessibility-defects | 1 | 5/5 | 5/5 | - | yes | yes | 2 | 32.6 | 0.1725319 |
| accessibility-defects | 2 | 5/5 | 5/5 | - | yes | yes | 2 | 35.7 | 0.1810198 |
| accessibility-defects | 3 | 5/5 | 5/5 | - | yes | yes | 1 | 38.2 | 0.1719118 |
| accessibility-clean | 1 | - | - | yes | yes | yes | 1 | 31.1 | 0.16049619999999998 |
| accessibility-clean | 2 | - | - | yes | yes | yes | 1 | 29.0 | 0.1622829 |
| accessibility-clean | 3 | - | - | yes | yes | yes | 0 | 29.1 | 0.15479089999999998 |
| security-defects | 1 | 5/5 | 5/5 | - | yes | yes | 2 | 37.9 | 0.2060894 |
| security-defects | 2 | 5/5 | 5/5 | - | yes | yes | 4 | 41.2 | 0.2092694 |
| security-defects | 3 | 5/5 | 5/5 | - | yes | yes | 3 | 45.1 | 0.2118879 |
| security-clean | 1 | - | - | no | yes | yes | 8 | 42.0 | 0.2183302 |
| security-clean | 2 | - | - | no | yes | yes | 5 | 40.0 | 0.21072430000000003 |
| security-clean | 3 | - | - | no | yes | yes | 8 | 36.8 | 0.209104 |
| demo | 1 | 5/5 | 5/5 | - | yes | yes | 3 | 37.9 | 0.2300143 |
| demo | 2 | 5/5 | 5/5 | - | yes | yes | 7 | 35.6 | 0.23696830000000002 |
| demo | 3 | 5/5 | 5/5 | - | yes | yes | 6 | 40.1 | 0.2379081 |
| selection-config-only | 1 | - | - | - | yes | yes | 0 | 18.5 | 0.07393559999999999 |
| selection-config-only | 2 | - | - | - | yes | yes | 0 | 17.0 | 0.07162299999999999 |
| selection-config-only | 3 | - | - | - | yes | yes | 0 | 20.0 | 0.0773478 |
| selection-no-ios-changes | 1 | - | - | - | no | yes | 0 | 8.8 | 0.0541499 |
| selection-no-ios-changes | 2 | error: claude reported an error: You've hit your 5-hour limit · resets 8:50pm (America/Lima) · out of usage credits | | | | | | 5.5 | |
| selection-no-ios-changes | 3 | error: claude reported an error: You've hit your 5-hour limit · resets 8:50pm (America/Lima) · out of usage credits | | | | | | 1.4 | |

## By case

| Case | Runs | Errors | Mean detected | Mean severity OK | Clean pass | Selection OK | Verdict coherent | Mean extra | Format deviations | Mean duration (s) | Total cost (USD) |
|------|------|--------|---------------|------------------|------------|--------------|------------------|------------|-------------------|-------------------|------------------|
| swift-concurrency-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 0.0 | 2 | 39.8 | 0.4184 |
| swift-concurrency-clean | 3 | 0 | - | - | 0/3 | 3/3 | 3/3 | 3.67 | 1 | 36.53 | 0.393 |
| swiftui-performance-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 4.0 | 2 | 36.8 | 0.5375 |
| swiftui-performance-clean | 3 | 0 | - | - | 3/3 | 3/3 | 3/3 | 5.67 | 1 | 37.1 | 0.552 |
| accessibility-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 1.67 | 0 | 35.5 | 0.5255 |
| accessibility-clean | 3 | 0 | - | - | 3/3 | 3/3 | 3/3 | 0.67 | 0 | 29.73 | 0.4776 |
| security-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 3.0 | 6 | 41.4 | 0.6272 |
| security-clean | 3 | 0 | - | - | 0/3 | 3/3 | 3/3 | 7.0 | 4 | 39.6 | 0.6382 |
| demo | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 5.33 | 4 | 37.87 | 0.7049 |
| selection-config-only | 3 | 0 | - | - | - | 3/3 | 3/3 | 0.0 | 0 | 18.5 | 0.2229 |
| selection-no-ios-changes | 3 | 2 | - | - | - | 0/1 | 1/1 | 0.0 | 0 | 8.8 | 0.0541 |
