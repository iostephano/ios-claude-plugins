iOS review of main (merge-base ec23f3b) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer
Skipped:
- swiftui-performance-reviewer - the file does not import SwiftUI
- accessibility-reviewer - the changed lines contain no UI types such as View, Button, Image or Text
- security-reviewer - no security-relevant APIs, identifiers or config files in the change
Removed files: none

Findings:
[blocker] Sources/PhotoSync/PhotoSync.swift:63-73 - The continuation can be resumed twice. After `resume(throwing:)` there is no `return`, and `LegacyUploadClient` passes `(413, error)` for oversized files, so `resume(returning:)` also runs - A checked continuation resumed twice traps, so any oversized upload crashes the app - Add `return` after `continuation.resume(throwing: error)`, or switch over `(statusCode, error)` (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:56-60 - `DispatchSemaphore.wait()` blocks inside an async function, and the `defer` signal only runs after an `await` - Waiting tasks fill the cooperative thread pool, so the tasks holding slots cannot resume and a large batch deadlocks - Replace the semaphore with an actor-based async limiter, or add a task to the group only after another one finishes (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:118-141 - `SyncStatistics` is a non-Sendable class, and every child task does `uploadedCount += 1` on it at the same time - This is a data race that loses increments or corrupts memory, and Swift 5 mode does not flag it - Return a `Bool` from each child task (`withTaskGroup(of: Bool.self)`) and count the `true` results in the parent, or use an actor (swift-concurrency-reviewer)
[blocker] Sources/PhotoSync/PhotoSync.swift:160-177 - `SyncViewModel` is not `@MainActor`, and `Task.detached` writes the `@Published` properties from a background executor - UI state changes off the main thread, which causes races and SwiftUI warnings or crashes, and the task handle cannot be cancelled - Mark the class `@MainActor`, use `Task { [engine] in ... }`, and store the handle so a new sync can cancel the previous one (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:106-113 - `ThumbnailCache.thumbnail(for:)` checks the cache, awaits the render, then writes the cache, and the actor can be re-entered during the await - Concurrent requests for the same photo each render it, which is duplicate work - Store in-flight `Task<Thumbnail, Never>` values in a dictionary and await the existing one (swift-concurrency-reviewer)
[minor] Sources/PhotoSync/PhotoSync.swift:131-141 - `try?` swallows every error, including `CancellationError`, and nothing checks for cancellation - A cancelled batch keeps starting uploads and reports a misleading count - Call `try Task.checkCancellation()` before each send, or check `Task.isCancelled` and handle errors explicitly (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: The package was not built, so compiler diagnostics are unconfirmed. `Package.swift` uses Swift 5 language mode. In Swift 6 mode the `SyncStatistics` capture and the `SyncViewModel` isolation would fail to compile. Callers of the view model were not checked, because none exist in the changed files.
