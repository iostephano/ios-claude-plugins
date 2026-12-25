iOS review of main (merge-base cf825dc) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer
Skipped:
- swiftui-performance-reviewer - the file does not import SwiftUI
- accessibility-reviewer - the changed lines have no UI view or control types or accessibility identifiers
- security-reviewer - the changed lines have no matching security APIs, config file types or sensitive identifiers
Removed files: none

Findings:
[blocker] Sources/PhotoSync/PhotoSync.swift:64-73 - The completion handler resumes the continuation twice when it gets both an error and a status code. The 413 case on line 39 passes `(413, error)`, and line 66 has no `return` after `resume(throwing:)`. - Resuming a continuation twice traps at runtime, so any upload over 50 MB crashes the process. - Add `return` after line 66, or use `if let error { ... } else if let statusCode { ... } else { ... }`. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:57-58 - `DispatchSemaphore.wait()` blocks a cooperative-pool thread inside an async function, and `signal()` only runs after an `await` that needs a pool thread to resume. - With more photos than `maxConcurrentUploads`, the waiting tasks can take every pool thread, so the running uploads can't resume to signal and the sync deadlocks. - Replace the semaphore with an async limiter (an actor that hands out slots through continuations), or bound concurrency in `uploadBatch` by adding a new task only after one finishes, using `group.next()`. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:132-141 - `SyncStatistics` is a non-Sendable class, and every child task mutates `uploadedCount` with no synchronization. - This is a data race that loses updates, and Swift 6 will reject it. - Have each child task return a `Bool` (`withTaskGroup(of: Bool.self)`) and count the `true` results, or make the counter an actor. (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:160-177 - `SyncViewModel` is not `@MainActor`, and `startSync` writes the `@Published` properties from a `Task.detached` on a background executor. The task also captures `self` strongly, and its handle isn't stored, so it can't be cancelled. - Publishing from a background thread is a data race and corrupts UI updates. - Mark the class `@MainActor`. Use `Task { [engine] in ... }`, keep the handle in a `private var syncTask: Task<Void, Never>?`, and cancel the previous one before a new sync. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:106-113 - `ThumbnailCache.thumbnail(for:)` checks the cache, awaits the render, then writes the result, and the actor can be re-entered during that await. - Concurrent requests for the same photo render it more than once. - Keep a `[UUID: Task<Thumbnail, Never>]` of in-flight work, store the task before awaiting it, and return `await task.value`. (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:131-142 - `uploadBatch` never checks for cancellation, and `try?` discards every error, including `CancellationError`. - A cancelled sync keeps starting uploads, and failures are silently skipped. - Call `try Task.checkCancellation()` before each upload, don't swallow `CancellationError`, and report failed uploads to the caller. (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: The project is in Swift 5 language mode, so the Sendable and isolation diagnostics only warn today and will fail under Swift 6. The blockers are runtime defects in either mode. It also could not check whether a UI layer consumes `SyncViewModel`.
