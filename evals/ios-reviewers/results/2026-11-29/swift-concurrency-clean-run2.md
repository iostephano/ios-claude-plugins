iOS review of main (merge-base c1cd33b) to working tree (1 files)
Verdict: REQUEST_CHANGES
Reviewers run: swift-concurrency-reviewer, accessibility-reviewer
Skipped: swiftui-performance-reviewer - the file does not import SwiftUI; security-reviewer - no security-related APIs, identifiers or config files in the changed lines
Removed files: none

Findings:
[major] Sources/PhotoSync/PhotoSync.swift:194-202 - The `Task` in `startSync` never checks `Task.isCancelled` after `await engine.uploadBatch`. A cancelled task still writes `uploadedCount` and `statusText`. `cancelSync` also leaves `statusText` at "Uploading…". - After a restart or cancel, the old task overwrites the state with a stale "Uploaded X of N" while a newer sync runs or after the user cancelled. - Add `guard !Task.isCancelled else { return }` before the assignments, and set an explicit cancelled or idle status in `cancelSync`. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:143-158 - `uploadBatch` starts the first `maxConcurrentUploads` uploads without checking cancellation. `uploadSucceeded` has no cancellation point, and the continuation in `performUpload` (lines 58-72) is not cancellation-aware. - A cancelled batch still sends up to 3 photos and returns a partial count that looks like a result. - Check `Task.isCancelled` before each `addTask`, call `try Task.checkCancellation()` in the upload path, and wrap the continuation in `withTaskCancellationHandler` if the client can cancel. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:116-119 - In `ThumbnailCache`, the render `Task` is unstructured, so cancelling the awaiting caller does not cancel the render. The first caller is the one that writes `.ready`. - Cancelled callers still waste work, and the cached result depends on the first awaiter. - Accept this deliberately for a shared cache, or have the task itself write the `.ready` entry. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:162 - `try?` discards every error from `uploader.send`, including `CancellationError`. - A 413 rejection and other failures all become an indistinguishable `false`, so callers cannot report or retry them. - Return a result type that carries the error, and rethrow cancellation. (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: the code was not compiled, so Swift 6 strict-concurrency compilation is unconfirmed. By reading, the Sendable conformances and the single-resume continuation look valid.
- accessibility-reviewer: no view code is in this change, so it could not check how `SyncViewModel.statusText` is shown or announced.
