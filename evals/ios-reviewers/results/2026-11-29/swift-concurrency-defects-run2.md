iOS review of main (merge-base 5e7ed66) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer
Skipped: swiftui-performance-reviewer - file does not import SwiftUI
Skipped: accessibility-reviewer - no view, control or text UI code in the changed lines
Skipped: security-reviewer - no security-relevant APIs, secrets or config file types in the changed lines
Removed files: none

Findings:
[blocker] Sources/PhotoSync/PhotoSync.swift:63-73 - The completion handler resumes the continuation twice when `error` is non-nil, because it does not `return` after `resume(throwing:)`. `LegacyUploadClient` passes `(413, error)` for oversized photos. - A checked continuation resumed twice traps at runtime. - Add `return` after `continuation.resume(throwing: error)`, or use a `switch` so that exactly one resume runs on every path. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:56-60 - `send` calls `DispatchSemaphore.wait()` in an async function and signals only after the awaited upload completes. - With more than 3 photos, waiting tasks block cooperative-pool threads. This can deadlock the sync and starve other async work. - Replace the semaphore with an async limiter, such as an actor that hands out slots with continuations. Alternatively, add at most N tasks to the group in `uploadBatch` and add the next one each time `group.next()` returns. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:118-141 - `SyncStatistics` is a non-Sendable class whose `uploadedCount` is incremented with `+=` from many concurrent child tasks and read afterwards. - This is a data race that loses updates and can crash. - Have each child task return a `Bool` (`TaskGroup<Bool>`) and count the `true` results in the `for await` loop, or protect the counter with an actor. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:160-177 - `SyncViewModel` is not `@MainActor`. `startSync` uses `Task.detached` to write the `@Published` properties from a background executor. The task handle is not stored, so it can't be cancelled, and `self` is captured strongly. - Publishing off the main thread is a race and can crash the UI. The task also outlives the view model. - Mark the class `@MainActor`. Use a stored `Task<Void, Never>?`, cancel the previous one, and start `Task { [weak self] in ... }` instead of `Task.detached`. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:106-113 - `ThumbnailCache.thumbnail(for:)` checks the cache, awaits the render, then writes the result. Actor reentrancy lets concurrent calls for the same photo all miss. - Thumbnails are rendered more than once and cache entries are overwritten. - Store in-flight `Task<Thumbnail, Never>` values in a `[UUID: Task]` dictionary before awaiting them. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:131-142 - `try?` swallows `CancellationError`, and nothing checks `Task.isCancelled`. - A cancelled batch keeps running and returns a count as if it had finished. - Use `do/catch` and rethrow cancellation, or call `try Task.checkCancellation()` and make `uploadBatch` throwing. (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: The code was not compiled. The reviewer assumed `DispatchSemaphore` conforms to `Sendable` in the SDK. The package builds in Swift 5 language mode, so the `SyncStatistics` capture and the `self` capture in `Task.detached` would also fail to compile under Swift 6 mode.
