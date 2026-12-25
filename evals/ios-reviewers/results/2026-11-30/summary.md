# review-ios eval summary

- Date (UTC): 2026-11-30 15:20
- Claude Code: 2.1.332 (Claude Code)
- Requested model: claude-sonnet-5-5
- Models reported: claude-sonnet-5-5
- Plugin version: 0.1.0
- Commit: d266f3b

## Runs

| Case | Run | Detected | Severity OK | Clean pass | Selection OK | Verdict coherent | Extra | Duration (s) | Cost (USD) |
|------|-----|----------|-------------|------------|--------------|------------------|-------|--------------|------------|
| swift-concurrency-defects | 1 | 5/5 | 5/5 | - | yes | yes | 0 | 39.7 | 0.14047489999999999 |
| swift-concurrency-defects | 2 | 5/5 | 5/5 | - | yes | yes | 2 | 35.5 | 0.1255616 |
| swift-concurrency-defects | 3 | 5/5 | 5/5 | - | yes | yes | 0 | 39.3 | 0.13997349999999997 |
| swift-concurrency-clean | 1 | - | - | yes | yes | yes | 1 | 31.6 | 0.11448939999999999 |
| swift-concurrency-clean | 2 | - | - | yes | yes | yes | 0 | 29.3 | 0.11064950000000003 |
| swift-concurrency-clean | 3 | - | - | yes | yes | yes | 1 | 33.3 | 0.155586 |
| swiftui-performance-defects | 1 | 5/5 | 5/5 | - | yes | yes | 2 | 37.7 | 0.18847620000000004 |
| swiftui-performance-defects | 2 | 5/5 | 5/5 | - | yes | yes | 4 | 36.4 | 0.18297720000000003 |
| swiftui-performance-defects | 3 | 5/5 | 5/5 | - | yes | yes | 4 | 43.3 | 0.189174 |
| swiftui-performance-clean | 1 | - | - | yes | yes | yes | 6 | 39.4 | 0.1928452 |
| swiftui-performance-clean | 2 | - | - | yes | yes | yes | 4 | 34.2 | 0.18121020000000002 |
| swiftui-performance-clean | 3 | - | - | yes | yes | yes | 5 | 30.1 | 0.1727939 |
| accessibility-defects | 1 | 5/5 | 5/5 | - | yes | yes | 1 | 37.1 | 0.17879830000000002 |
| accessibility-defects | 2 | 5/5 | 5/5 | - | yes | yes | 0 | 28.8 | 0.1587298 |
| accessibility-defects | 3 | 5/5 | 5/5 | - | yes | yes | 2 | 33.8 | 0.1751124 |
| accessibility-clean | 1 | - | - | yes | yes | yes | 0 | 24.9 | 0.1486973 |
| accessibility-clean | 2 | - | - | yes | yes | yes | 1 | 28.0 | 0.15757030000000002 |
| accessibility-clean | 3 | - | - | yes | yes | yes | 0 | 27.2 | 0.1640149 |
| security-defects | 1 | 5/5 | 5/5 | - | yes | yes | 1 | 40.3 | 0.2137505 |
| security-defects | 2 | 5/5 | 5/5 | - | yes | yes | 2 | 47.4 | 0.21383799999999997 |
| security-defects | 3 | 5/5 | 5/5 | - | yes | yes | 4 | 41.7 | 0.20520139999999998 |
| security-clean | 1 | - | - | yes | yes | yes | 10 | 39.9 | 0.21750770000000003 |
| security-clean | 2 | - | - | no | yes | yes | 7 | 35.3 | 0.21214850000000002 |
| security-clean | 3 | - | - | yes | yes | yes | 10 | 35.0 | 0.2065495 |
| demo | 1 | 5/5 | 5/5 | - | yes | yes | 5 | 39.7 | 0.23430079999999998 |
| demo | 2 | 5/5 | 5/5 | - | yes | yes | 7 | 38.0 | 0.2336287 |
| demo | 3 | 5/5 | 5/5 | - | yes | yes | 7 | 41.6 | 0.2503864 |
| selection-config-only | 1 | - | - | - | yes | yes | 0 | 16.4 | 0.0712831 |
| selection-config-only | 2 | - | - | - | yes | yes | 0 | 17.7 | 0.0732593 |
| selection-config-only | 3 | - | - | - | yes | yes | 0 | 20.0 | 0.0745781 |
| selection-no-ios-changes | 1 | - | - | - | yes | yes | 0 | 8.1 | 0.05410399999999999 |
| selection-no-ios-changes | 2 | - | - | - | yes | yes | 0 | 6.1 | 0.0509148 |
| selection-no-ios-changes | 3 | - | - | - | yes | yes | 0 | 6.5 | 0.052344800000000004 |

## By case

| Case | Runs | Errors | Mean detected | Mean severity OK | Clean pass | Selection OK | Verdict coherent | Mean extra | Format deviations | Mean duration (s) | Total cost (USD) |
|------|------|--------|---------------|------------------|------------|--------------|------------------|------------|-------------------|-------------------|------------------|
| swift-concurrency-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 0.67 | 0 | 38.17 | 0.406 |
| swift-concurrency-clean | 3 | 0 | - | - | 3/3 | 3/3 | 3/3 | 0.67 | 0 | 31.4 | 0.3807 |
| swiftui-performance-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 3.33 | 4 | 39.13 | 0.5606 |
| swiftui-performance-clean | 3 | 0 | - | - | 3/3 | 3/3 | 3/3 | 5.0 | 0 | 34.57 | 0.5468 |
| accessibility-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 1.0 | 1 | 33.23 | 0.5126 |
| accessibility-clean | 3 | 0 | - | - | 3/3 | 3/3 | 3/3 | 0.33 | 0 | 26.7 | 0.4703 |
| security-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 2.33 | 9 | 43.13 | 0.6328 |
| security-clean | 3 | 0 | - | - | 2/3 | 3/3 | 3/3 | 9.0 | 5 | 36.73 | 0.6362 |
| demo | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 6.33 | 2 | 39.77 | 0.7183 |
| selection-config-only | 3 | 0 | - | - | - | 3/3 | 3/3 | 0.0 | 0 | 18.03 | 0.2191 |
| selection-no-ios-changes | 3 | 0 | - | - | - | 3/3 | 3/3 | 0.0 | 0 | 6.9 | 0.1574 |
