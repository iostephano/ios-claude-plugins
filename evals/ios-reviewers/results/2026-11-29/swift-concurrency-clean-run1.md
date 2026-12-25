iOS review of main (merge-base 4e7896d) to working tree (1 files)
Verdict: REQUEST_CHANGES
Reviewers run: swift-concurrency-reviewer
Skipped: swiftui-performance-reviewer - the file does not import SwiftUI
Skipped: accessibility-reviewer - no UI code in the changed lines
Skipped: security-reviewer - no security-relevant APIs or config files in the changed lines
Removed files: none

Findings:
[major] Sources/PhotoSync/PhotoSync.swift:194-202 - The task started in `startSync` writes `uploadedCount` and `statusText` after `await engine.uploadBatch` without checking `Task.isCancelled` - A second `startSync` or a `cancelSync` only cancels the old task. That task still finishes and overwrites the state with its partial count, and it can overwrite the newer sync's status. After `cancelSync`, the status stays "Uploading…" until that stale write lands - After the await, add `guard !Task.isCancelled else { return }`, and set `statusText = "Cancelled"` in `cancelSync`. A generation token that is checked before applying results also works. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:58-72,161-163 - Cancellation does not reach in-flight uploads. `withCheckedThrowingContinuation` has no `withTaskCancellationHandler`, the legacy client has no cancel hook, and `try?` in `uploadSucceeded` discards every error, including `CancellationError` - After a cancel, up to `maxConcurrentUploads` uploads still run to completion, and cancelled and failed uploads both count as `false` - Add `withTaskCancellationHandler` and a cancellable client, call `Task.checkCancellation()` before sending, and handle errors explicitly instead of using `try?`. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:116-119 - The render `Task` in `ThumbnailCache` is unstructured, so it is not cancelled and not tied to its callers - If the first caller is cancelled, the render still runs and its result is cached. That is acceptable for a cache, but the task can't be observed or cancelled - Document this as intentional, or cancel the task when no waiters remain. (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: The code was not compiled. The Swift 6 `Sendable` conformances of `PhotoSyncEngine` and `LegacyUploadClient` and the task-group closures were checked by reading only. No violations were found there.
