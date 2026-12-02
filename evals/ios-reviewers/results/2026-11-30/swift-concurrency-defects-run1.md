iOS review of main (merge-base c4151f7) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer
Skipped:
- swiftui-performance-reviewer - the file does not import SwiftUI
- accessibility-reviewer - no UI types or accessibility identifiers in the changed lines
- security-reviewer - no plist, xcconfig, xcprivacy or entitlements file, and no security-related APIs or identifiers in the changed lines

Removed files: none

Findings:
[blocker] Sources/PhotoSync/PhotoSync.swift:63-73 - The completion handler resumes the continuation twice when `error` and `statusCode` are both non-nil. `LegacyUploadClient` does this for 413, calling `completion(413, error)`. `resume(throwing:)` has no `return`, so `resume(returning:)` also runs. - A checked continuation resumed twice crashes at runtime, so every rejected upload crashes. - Add `return` after `continuation.resume(throwing: error)`. Better, switch on `(statusCode, error)` so exactly one resume happens on every path. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:56-60 - `DispatchSemaphore.wait()` runs in an async function called from task-group child tasks, and a slot is held across `await performUpload`. - Blocked tasks can use up the cooperative thread pool. The slot holders then cannot resume to call `signal()`, which deadlocks and starves other async work. - Replace the semaphore with an async limiter, such as an actor with a continuation-based waiter queue. Alternatively, cap concurrency in `uploadBatch` by adding a child task only after another finishes. Make the limiter cancellation-aware. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:118-141 - `SyncStatistics` is a non-Sendable class with a mutable `var`, and `uploadedCount += 1` runs concurrently from many child tasks with no lock. - This is a data race that loses increments. It is a warning in Swift 5 mode and an error in Swift 6. - Have each child task return a `Bool` or `Int` and sum the results with `for await`, or make the counter an actor. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:160-177 - `SyncViewModel` is not `@MainActor`. `Task.detached` writes the `@Published` properties `uploadedCount` and `statusText` from a background executor, and the `statusText` write on line 171 depends on the caller's thread. - Mutating UI-observed state off the main thread is a data race that causes UI corruption or crashes. - Mark the class `@MainActor` and replace `Task.detached` with `Task { ... }`. Keep the task in a property, and cancel it on a new sync and in `deinit`. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:131-142 - `uploadBatch` never checks cancellation, and `try?` swallows `CancellationError` along with every other error. - Cancelled syncs keep uploading. Failed and cancelled uploads look the same, so the caller cannot tell why the count is low. - Call `try Task.checkCancellation()` or check `Task.isCancelled` before each upload. Make `uploadBatch` throwing, or return the failures. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:106-113 - `ThumbnailCache.thumbnail(for:)` checks the cache, awaits `renderer.render`, then writes. `render` is nonisolated, so the actor is reentrant at that suspension. - Concurrent requests for the same photo render it more than once, and the later write overwrites the earlier one. - Keep an `[UUID: Task<Thumbnail, Never>]` of in-flight work and await the existing task for the same id. (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not build the package or check how callers use these types. `Package.swift` sets `swiftLanguageModes: [.v5]`, so the data-race and Sendable diagnostics are warnings today and become errors under Swift 6. The runtime defects apply in either mode.
