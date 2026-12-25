# review-ios eval summary

- Date (UTC): 2026-12-25 20:47
- Claude Code: 2.1.352 (Claude Code)
- Requested model: claude-sonnet-5-5
- Models reported: claude-sonnet-5-5
- Plugin version: 1.0.4
- Commit: 199a1e3

## Runs

| Case | Run | Detected | Severity OK | Clean pass | Selection OK | Verdict coherent | Extra | Duration (s) | Cost (USD) |
|------|-----|----------|-------------|------------|--------------|------------------|-------|--------------|------------|
| swift-concurrency-defects | 1 | 5/5 | 5/5 | - | yes | yes | 0 | 33.4 | 0.1737002 |
| swift-concurrency-clean | 1 | - | - | yes | yes | yes | 2 | 29.3 | 0.15194680000000002 |
| swiftui-performance-defects | 1 | 5/5 | 5/5 | - | yes | yes | 4 | 40.2 | 0.2640897 |
| swiftui-performance-clean | 1 | - | - | no | yes | yes | 6 | 40.0 | 0.2497105 |
| accessibility-defects | 1 | 5/5 | 5/5 | - | yes | yes | 2 | 32.0 | 0.22338220000000003 |
| accessibility-clean | 1 | - | - | yes | yes | yes | 0 | 22.1 | 0.19896360000000002 |
| security-defects | 1 | 5/5 | 5/5 | - | yes | yes | 2 | 39.3 | 0.2947261 |
| security-clean | 1 | - | - | yes | yes | yes | 8 | 38.0 | 0.2845676 |
| demo | 1 | 5/5 | 5/5 | - | yes | yes | 7 | 39.7 | 0.3042583 |
| selection-config-only | 1 | - | - | - | yes | yes | 0 | 18.5 | 0.12214299999999999 |
| selection-no-ios-changes | 1 | - | - | - | yes | yes | 0 | 10.5 | 0.0935448 |

## By case

| Case | Runs | Errors | Mean detected | Mean severity OK | Clean pass | Selection OK | Verdict coherent | Header OK | Mean extra | Format deviations | Mean duration (s) | Total cost (USD) |
|------|------|--------|---------------|------------------|------------|--------------|------------------|-----------|------------|-------------------|-------------------|------------------|
| swift-concurrency-defects | 1 | 0 | 5.0/5 | 5.0/5 | - | 1/1 | 1/1 | 1/1 | 0.0 | 0 | 33.4 | 0.1737 |
| swift-concurrency-clean | 1 | 0 | - | - | 1/1 | 1/1 | 1/1 | 1/1 | 2.0 | 0 | 29.3 | 0.1519 |
| swiftui-performance-defects | 1 | 0 | 5.0/5 | 5.0/5 | - | 1/1 | 1/1 | 1/1 | 4.0 | 0 | 40.2 | 0.2641 |
| swiftui-performance-clean | 1 | 0 | - | - | 0/1 | 1/1 | 1/1 | 1/1 | 6.0 | 1 | 40.0 | 0.2497 |
| accessibility-defects | 1 | 0 | 5.0/5 | 5.0/5 | - | 1/1 | 1/1 | 1/1 | 2.0 | 0 | 32.0 | 0.2234 |
| accessibility-clean | 1 | 0 | - | - | 1/1 | 1/1 | 1/1 | 1/1 | 0.0 | 0 | 22.1 | 0.199 |
| security-defects | 1 | 0 | 5.0/5 | 5.0/5 | - | 1/1 | 1/1 | 1/1 | 2.0 | 1 | 39.3 | 0.2947 |
| security-clean | 1 | 0 | - | - | 1/1 | 1/1 | 1/1 | 1/1 | 8.0 | 5 | 38.0 | 0.2846 |
| demo | 1 | 0 | 5.0/5 | 5.0/5 | - | 1/1 | 1/1 | 1/1 | 7.0 | 3 | 39.7 | 0.3043 |
| selection-config-only | 1 | 0 | - | - | - | 1/1 | 1/1 | 1/1 | 0.0 | 0 | 18.5 | 0.1221 |
| selection-no-ios-changes | 1 | 0 | - | - | - | 1/1 | 1/1 | 1/1 | 0.0 | 0 | 10.5 | 0.0935 |
