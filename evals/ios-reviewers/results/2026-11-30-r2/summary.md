# review-ios eval summary

- Date (UTC): 2026-11-30 16:43
- Claude Code: 2.1.332 (Claude Code)
- Requested model: claude-sonnet-5-5
- Models reported: claude-sonnet-5-5
- Plugin version: 0.1.0
- Commit: 128e4fe
- Rescored (UTC): 2026-11-30 17:59 at commit 5ce13c3

## Runs

| Case | Run | Detected | Severity OK | Clean pass | Selection OK | Verdict coherent | Extra | Duration (s) | Cost (USD) |
|------|-----|----------|-------------|------------|--------------|------------------|-------|--------------|------------|
| swift-concurrency-defects | 1 | 5/5 | 5/5 | - | yes | yes | 0 | 39.6 | 0.14578950000000002 |
| swift-concurrency-defects | 2 | 5/5 | 5/5 | - | yes | yes | 0 | 39.0 | 0.1330846 |
| swift-concurrency-defects | 3 | 5/5 | 5/5 | - | yes | yes | 1 | 38.3 | 0.12727929999999998 |
| swift-concurrency-clean | 1 | - | - | yes | yes | yes | 2 | 33.3 | 0.1166214 |
| swift-concurrency-clean | 2 | - | - | yes | yes | yes | 0 | 29.4 | 0.11039759999999998 |
| swift-concurrency-clean | 3 | - | - | yes | yes | yes | 1 | 34.2 | 0.12424269999999998 |
| swiftui-performance-defects | 1 | 5/5 | 5/5 | - | yes | yes | 3 | 40.9 | 0.208205 |
| swiftui-performance-defects | 2 | 5/5 | 5/5 | - | yes | yes | 2 | 34.5 | 0.17879540000000005 |
| swiftui-performance-defects | 3 | 5/5 | 5/5 | - | yes | yes | 2 | 35.4 | 0.17678930000000004 |
| swiftui-performance-clean | 1 | - | - | yes | yes | yes | 4 | 34.9 | 0.19102639999999999 |
| swiftui-performance-clean | 2 | - | - | yes | yes | yes | 3 | 31.9 | 0.17304909999999998 |
| swiftui-performance-clean | 3 | - | - | yes | yes | yes | 4 | 32.8 | 0.17065160000000001 |
| accessibility-defects | 1 | 5/5 | 5/5 | - | yes | yes | 0 | 36.8 | 0.17894680000000002 |
| accessibility-defects | 2 | 5/5 | 5/5 | - | yes | yes | 0 | 34.9 | 0.1725193 |
| accessibility-defects | 3 | 5/5 | 5/5 | - | yes | yes | 0 | 35.4 | 0.16947420000000002 |
| accessibility-clean | 1 | - | - | yes | yes | yes | 0 | 30.7 | 0.1728101 |
| accessibility-clean | 2 | - | - | yes | yes | yes | 1 | 27.6 | 0.1536162 |
| accessibility-clean | 3 | - | - | yes | yes | yes | 0 | 25.7 | 0.14579010000000003 |
| security-defects | 1 | 5/5 | 5/5 | - | yes | yes | 1 | 43.1 | 0.2132163 |
| security-defects | 2 | 5/5 | 5/5 | - | yes | yes | 2 | 41.5 | 0.2200724 |
| security-defects | 3 | 5/5 | 5/5 | - | yes | yes | 3 | 38.0 | 0.21656300000000003 |
| security-clean | 1 | - | - | yes | yes | yes | 6 | 40.0 | 0.2137909 |
| security-clean | 2 | - | - | no | yes | yes | 3 | 31.7 | 0.2041814 |
| security-clean | 3 | - | - | yes | yes | yes | 5 | 35.7 | 0.2149236 |
| demo | 1 | 5/5 | 5/5 | - | yes | yes | 4 | 37.0 | 0.22323120000000002 |
| demo | 2 | 5/5 | 5/5 | - | yes | yes | 3 | 35.2 | 0.21900869999999997 |
| demo | 3 | 5/5 | 5/5 | - | yes | yes | 5 | 37.0 | 0.22262320000000002 |
| selection-config-only | 1 | - | - | - | yes | yes | 0 | 20.2 | 0.0791359 |
| selection-config-only | 2 | - | - | - | yes | yes | 0 | 18.2 | 0.07629029999999999 |
| selection-config-only | 3 | - | - | - | yes | yes | 0 | 19.2 | 0.0753521 |
| selection-no-ios-changes | 1 | - | - | - | yes | yes | 0 | 8.3 | 0.056131099999999996 |
| selection-no-ios-changes | 2 | - | - | - | yes | yes | 0 | 7.1 | 0.0530956 |
| selection-no-ios-changes | 3 | - | - | - | yes | yes | 0 | 7.5 | 0.053016299999999995 |

## By case

| Case | Runs | Errors | Mean detected | Mean severity OK | Clean pass | Selection OK | Verdict coherent | Header OK | Mean extra | Format deviations | Mean duration (s) | Total cost (USD) |
|------|------|--------|---------------|------------------|------------|--------------|------------------|-----------|------------|-------------------|-------------------|------------------|
| swift-concurrency-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 3/3 | 0.33 | 2 | 38.97 | 0.4062 |
| swift-concurrency-clean | 3 | 0 | - | - | 3/3 | 3/3 | 3/3 | 3/3 | 1.0 | 0 | 32.3 | 0.3513 |
| swiftui-performance-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 1/3 | 2.33 | 2 | 36.93 | 0.5638 |
| swiftui-performance-clean | 3 | 0 | - | - | 3/3 | 3/3 | 3/3 | 3/3 | 3.67 | 1 | 33.2 | 0.5347 |
| accessibility-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 3/3 | 0.0 | 0 | 35.7 | 0.5209 |
| accessibility-clean | 3 | 0 | - | - | 3/3 | 3/3 | 3/3 | 3/3 | 0.33 | 0 | 28.0 | 0.4722 |
| security-defects | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 2/3 | 2.0 | 7 | 40.87 | 0.6499 |
| security-clean | 3 | 0 | - | - | 2/3 | 3/3 | 3/3 | 3/3 | 4.67 | 4 | 35.8 | 0.6329 |
| demo | 3 | 0 | 5.0/5 | 5.0/5 | - | 3/3 | 3/3 | 2/3 | 4.0 | 5 | 36.4 | 0.6649 |
| selection-config-only | 3 | 0 | - | - | - | 3/3 | 3/3 | 3/3 | 0.0 | 2 | 19.2 | 0.2308 |
| selection-no-ios-changes | 3 | 0 | - | - | - | 3/3 | 3/3 | 3/3 | 0.0 | 0 | 7.63 | 0.1622 |
