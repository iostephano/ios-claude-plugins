Merging the four reviewer results into the final report now.

iOS review of main (merge-base eabaf9a) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[blocker] Sources/TripNotes/TripNotes.swift:123 - The session token is printed with `print("Signed in with token ...")` - the bearer token lands in device logs, Xcode output and sysdiagnose, so anyone with a log dump can use it to access the account - delete the line and never log tokens or credentials (security-reviewer)
[blocker] Sources/TripNotes/TripNotes.swift:136-157 - `SyncModel` is an `@Observable` class marked `@unchecked Sendable` with no lock or isolation, and `Task.detached` writes `notes`, `isSyncing`, `lastSync` and `errorMessage` off the main actor - this races with main-actor reads and with the `onDelete` mutation, and it publishes Observation changes from a background thread, which can crash during `List` diffing; under Swift 6 mode it is likely also a compile error - declare it `@MainActor @Observable final class SyncModel`, drop `@unchecked Sendable`, and use a plain `Task { ... }` in `start` (the `Sendable` `NotesAPI` call still runs off the main actor) (swift-concurrency-reviewer)
[major] Sources/TripNotes/TripNotes.swift:115,122,132 - The session token is stored in `UserDefaults`, an unencrypted plist that is included in backups and has no access control - use a Keychain generic-password item with `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` (`SecItemAdd`, `SecItemCopyMatching`, `SecItemDelete`) and remove the old key (security-reviewer)
[major] Sources/TripNotes/TripNotes.swift:277-286 - `ForEach(sync.notes.indices, id: \.self)` iterates an array that changes on swipe-to-delete and on re-sync - row identity is the position, so rows keep the wrong state, and reading `sync.notes[index]` for a removed index can crash out of range - use `ForEach(sync.notes) { note in ... }` (`TripNote` is `Identifiable`) and use `note` directly in `NoteRow` and `ShareLink` (swiftui-performance-reviewer)
[major] Sources/TripNotes/TripNotes.swift:281-284 - The `ShareLink` label is only an unlabeled `Image(systemName:)` - VoiceOver reads a generic or unnamed button, and Voice Control users cannot tell the identical per-row buttons apart - use `Label("Share note", systemImage: "square.and.arrow.up").labelStyle(.iconOnly)` or `.accessibilityLabel("Share \(note.place)")` (accessibility-reviewer)
[major] Sources/TripNotes/TripNotes.swift:319-321,335-337 - Sync and sign-in errors appear only as red text and nothing announces them - VoiceOver focus stays on the button, so the failure is easy to miss, and red on the default background may have low contrast - post `AccessibilityNotification.Announcement(message).post()` when the error is set (accessibility-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:131-133 - `signOut()` clears only the token, so the previous user's `SyncModel.notes`, `lastSync` and `errorMessage` stay in memory - the next account on the device can see them - clear those fields on sign-out (security-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:144-157 - The sync task is neither stored nor cancelled, `start` has no `isSyncing` guard, and the result is not checked for cancellation - a second call, or a fetch still in flight at sign-out, can write the old token's notes into `notes` - keep a `Task?`, cancel it from `signOut`, guard `start` with `guard !isSyncing`, check cancellation after the `await`, and don't treat `CancellationError` as a sync failure (swift-concurrency-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:292-293 - The `ProgressView` overlay covers the `List`, rows behind it stay reachable, and sync completion is not announced - post an announcement when syncing finishes and consider `.accessibilityElement(children: .combine)` on the overlay (accessibility-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:201-210 - The "Account" and "Add note" toolbar buttons have no explicit `ToolbarItem` placement, so the system decides their order and grouping - set `placement: .topBarTrailing` on each (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not check the target's Swift language mode, so it could not confirm the Swift 6 compile error.
- swiftui-performance-reviewer: it did not read `Package.swift`, so it assumed an iOS 17 or later deployment target. It did not review main-actor sorting cost.
- accessibility-reviewer: it did not check whether the `.onDelete` swipe action is reachable with VoiceOver, or the contrast of the red text in dark mode.
- security-reviewer: `Info.plist`, entitlements and ATS settings are not in the change. The base URL is HTTPS, and it found no transport issue in the code it read.
