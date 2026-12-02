iOS review of main (merge-base c97231b) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer
Skipped:
- swiftui-performance-reviewer - the file does not import SwiftUI
- accessibility-reviewer - the changed lines contain no UI types or accessibility identifiers
- security-reviewer - the changed lines contain no security-relevant APIs, and no plist, xcconfig, xcprivacy or entitlements file changed
Removed files: none

Findings:
[blocker] Sources/PhotoSync/PhotoSync.swift:56-60 - `DispatchSemaphore.wait()` blocks a cooperative-pool thread inside an async function, and the slot is held across an `await` - tasks waiting on the semaphore can starve other async work and deadlock if the pool is exhausted - replace the semaphore with an actor-based limiter that suspends, or add tasks to the group incrementally as others finish (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:63-73 - the completion handler calls `continuation.resume(throwing:)` without a `return`, then reaches `resume(returning:)`. The 413 path passes both a status code and an error, so the continuation resumes twice - a double resume of a checked continuation traps at runtime, so any upload over 50 MB crashes - add `return` after the throwing resume, or switch on `(statusCode, error)` so exactly one resume happens (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:118-141 - `SyncStatistics` is a non-Sendable class, and `uploadedCount += 1` runs from many concurrent child tasks without synchronization - this is a data race that loses updates and returns a wrong count - use `withTaskGroup(of: Bool.self)` and count the `true` results in the `for await` loop, or make the counter an actor (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:170-177 - `Task.detached` mutates `@Published` properties off the main actor, and `SyncViewModel` is not `@MainActor` - publishing from a background thread races with SwiftUI observers and has undefined behavior - mark `SyncViewModel` `@MainActor` and use `Task { ... }` (swift-concurrency-reviewer)
[major] Sources/PhotoSync/PhotoSync.swift:106-113 - `ThumbnailCache.thumbnail(for:)` checks the cache, awaits the render, then writes. Actor reentrancy lets concurrent calls for the same photo all miss the cache - renders are duplicated and later writes overwrite earlier ones - store an in-flight `Task<Thumbnail, Never>` per photo ID and await that (swift-concurrency-reviewer)
[major] Sources/PhotoSync/PhotoSync.swift:170-177 - the sync task is unstructured and its handle is not stored, so it cannot be cancelled, and the task group has no cancellation checks. Calling `startSync` again starts overlapping syncs - work continues after the owner goes away, and an older run can overwrite newer status - keep a `Task?` property, cancel the previous task before starting a new one, and check `Task.isCancelled` after the batch (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:33 - `LegacyUploadClient` is `final class: Sendable` with no stored state - it is safe today, but a mutable property added later would be caught only by the compiler - no action needed now (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:136 - `try?` discards upload errors, including `CancellationError` - failures look the same as non-200 statuses and cancellation is swallowed - return a result from each child task and handle or report the errors (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:160 - under Swift 6 mode, the non-isolated `ObservableObject` mutation and the `SyncStatistics` capture in `@Sendable` closures will fail to compile - the package is in Swift 5 mode, so this is silent today - fixing the findings above also resolves it (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: did not build the package or run the code
