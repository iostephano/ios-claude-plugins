iOS review of main (merge-base f78b84e) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer
Skipped: swiftui-performance-reviewer - the file does not import SwiftUI
Skipped: accessibility-reviewer - no UI or accessibility terms in the changed lines
Skipped: security-reviewer - no security-related APIs or file types in the changed lines
Removed files: none

Findings:
[blocker] Sources/PhotoSync/PhotoSync.swift:63-73 - The completion closure resumes the continuation twice when the client reports both an error and a status code. `LegacyUploadClient` does this for files over 50 MB (413 plus an error). `resume(throwing:)` has no `return`, so `resume(returning:)` runs next. A checked continuation resumed twice traps at runtime. - Add `return` after `resume(throwing:)`, or use `if let error {…} else if let statusCode {…} else {…}`. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:57-59 - `DispatchSemaphore.wait()` runs inside an async function and blocks a cooperative-pool thread. The `defer { signal() }` also spans an `await`. With one child task per photo, a batch larger than `maxConcurrentUploads` can park every cooperative thread. That can deadlock or stall all async work. - Replace it with an actor-based async limiter, or cap concurrency inside the task group by adding a task only when another finishes. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:118-141 - `SyncStatistics` is a non-isolated class with a mutable `uploadedCount`. Concurrent child tasks run `uploadedCount += 1`, which is a data race with lost updates. - Have each child task return a value and sum the results in the parent, or use an actor or lock-protected counter. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:160-177 - `SyncViewModel` is not `@MainActor`. `Task.detached` writes the `@Published` properties off the main thread, and `startSync` also writes `statusText` from any calling thread. The task is not stored or cancellable, and a second `startSync` races the first. - Mark the class `@MainActor`, use `Task { [weak self] in … }`, and store and cancel the previous task. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:106-113 - `ThumbnailCache.thumbnail(for:)` can be re-entered during `await render`. Concurrent calls for the same photo each render it and overwrite each other. - Cache in-flight `Task<Thumbnail, Never>` values per photo ID. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:131-142 - `uploadBatch` never checks for cancellation, and `try?` swallows upload errors and `CancellationError`. A cancelled batch keeps uploading and returns a plain count. - Check cancellation in each child task and surface failures. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:33, 122 - `PhotoSyncEngine` and `LegacyUploadClient` get `Sendable` only through their stored `let` properties, and `SyncStatistics` is not Sendable. Capturing it in `@Sendable` `addTask` closures will fail under Swift 6 mode. The package uses Swift 5 mode, so this is only a warning today. - Remove the shared `SyncStatistics` and keep every stored property Sendable. (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: the package was not compiled, and callers of `PhotoSyncEngine` and `SyncViewModel` outside this file were not checked.
