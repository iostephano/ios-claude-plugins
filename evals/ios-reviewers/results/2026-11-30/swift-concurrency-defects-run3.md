iOS review of main (merge-base 89edcd5) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer
Skipped: swiftui-performance-reviewer - file does not import SwiftUI
Skipped: accessibility-reviewer - no UI code (no View, Button, Image, Text or UIKit control) in the changed lines
Skipped: security-reviewer - no networking, storage, logging, secrets or config in the changed lines (the upload client is a stub)
Removed files: none

Findings:
[blocker] Sources/PhotoSync/PhotoSync.swift:63-73 - The completion closure resumes the continuation twice when `error` is non-nil. The `if let error` branch has no `return`, so it falls through to the `guard`. The client calls `completion(413, error)` for files over 50 MB, so `resume(returning:)` runs after `resume(throwing:)` - A double resume traps at runtime - Add `return` after `continuation.resume(throwing: error)` (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:56-60 - `uploadSlots.wait()` is a blocking `DispatchSemaphore.wait` inside an async function on the cooperative pool - Tasks beyond `maxConcurrentUploads` block pool threads, and the slot holders need a pool thread to resume after their `await`. With enough photos (more than about the core count plus 3) the batch deadlocks and other async work starves - Remove the semaphore. Use an actor-based async limiter, or add at most N tasks to the group and add the next one as each finishes (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:118-141 - `SyncStatistics` is a non-Sendable class whose `uploadedCount` is mutated with `+= 1` by every group child task at once - This is a data race that loses increments, so the returned count is wrong - Have each child return a `Bool` (`withTaskGroup(of: Bool.self)`) and count the results in the `for await` loop. Alternatively, use an actor or a lock (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:160-177 - `SyncViewModel` is not `@MainActor`, and `startSync` uses `Task.detached` to write `@Published` properties from a background thread. The task also captures non-Sendable `self` - SwiftUI-observed state is mutated off the main thread, which is a data race and causes UI update warnings or crashes - Mark the class `@MainActor` and use `Task { [engine] in ... }`. Keep the `Task` handle and cancel it on a new `startSync` or on deinit (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:106-113 - `ThumbnailCache.thumbnail(for:)` checks the cache, awaits `renderer.render`, then writes, and the actor can re-enter during the await - Concurrent requests for the same photo render it more than once, and the last write wins - Store an in-flight `Task<Thumbnail, Never>` in a `[UUID: Task]` dictionary before awaiting, and reuse it (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:131-142 - `uploadBatch` and its child tasks never check `Task.isCancelled`, and `try?` discards `CancellationError` along with every other error - A cancelled sync keeps adding and running uploads, and cancellation looks like an ordinary failure - Check `Task.isCancelled` or call `try Task.checkCancellation()` before `addTask`, and handle `CancellationError` separately (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: The package is in Swift 5 mode (`swiftLanguageModes: [.v5]`), so the non-Sendable captures at lines 137 and 172-175 are warnings now and become errors under Swift 6. It did not compile the package or check whether other files use `SyncViewModel` from the main actor.
