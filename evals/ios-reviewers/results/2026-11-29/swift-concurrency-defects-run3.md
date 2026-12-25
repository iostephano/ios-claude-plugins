iOS review of main (merge-base debd634) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer
Skipped:
- swiftui-performance-reviewer - the file does not import SwiftUI
- accessibility-reviewer - no UI types or accessibility identifiers in the changed lines
- security-reviewer - no security-relevant APIs, identifiers or config files in the changed lines
Removed files: none

Findings:
[blocker] Sources/PhotoSync/PhotoSync.swift:63-73 - After `continuation.resume(throwing: error)` there is no `return`. The 413 path passes both a status code and an error, so it also reaches `continuation.resume(returning:)`. - Resuming a checked continuation twice traps at runtime, so any photo over 50 MB crashes the app. - Add `return` after the throwing resume, or switch on `(statusCode, error)` so exactly one resume runs on every path. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:56-60 - `DispatchSemaphore.wait()` blocks a cooperative-pool thread inside an async function, and the slot is only released after `await performUpload` returns. - With more photos than pool threads, the waiting tasks can take every thread. The slot holders then cannot resume to call `signal()`, so the app deadlocks. - Replace the semaphore with an actor-based async limiter, or cap concurrency in `uploadBatch` by keeping at most N child tasks in the group. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:118-141 - `SyncStatistics` is a non-Sendable class with a mutable `var`, and every task-group child increments it concurrently. - This is a data race that loses updates and can corrupt memory. Swift 5 mode only warns about it. - Have each child return a `Bool` and sum the results with `for await`, or move the counter into an actor. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:160-177 - `SyncViewModel` is not `@MainActor`, and `Task.detached` writes the `@Published` properties from a background thread. The task handle is never stored or cancelled. - Mutating state SwiftUI observes off the main thread is a data race and breaks UI updates. Overlapping syncs also race with each other. - Mark the class `@MainActor`, use `Task { [engine] in ... }` in `startSync`, store the handle, and cancel the previous task before starting a new one. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:106-113 - `ThumbnailCache.thumbnail(for:)` checks the cache, awaits `renderer.render`, then writes, and the actor can be re-entered during that await. - Concurrent requests for the same photo each render it, and the later write overwrites the earlier one. - Store in-flight `Task<Thumbnail, Never>` values in a dictionary keyed by photo ID and await the existing one. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:136 - `try?` swallows `CancellationError` along with upload errors, and nothing checks `Task.isCancelled`. - A cancelled batch keeps starting uploads and still returns a count. - Call `try Task.checkCancellation()` before each upload and catch errors explicitly so cancellation propagates. (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not build the code. `Package.swift` sets `swiftLanguageModes: [.v5]`, so the Sendable-capture issues only produce warnings and would fail under Swift 6.
