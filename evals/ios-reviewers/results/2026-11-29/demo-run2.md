iOS review of main (merge-base 99f1bae) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[blocker] Sources/TripNotes/TripNotes.swift:122 - The session token is stored in `UserDefaults` (read at line 115) - `UserDefaults` is an unencrypted plist that backups and file-extraction tools can read, so anyone who gets the token can use the account - Store it in the Keychain (`kSecClassGenericPassword`, `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`) and remove any token already in `UserDefaults` (security-reviewer)
[blocker] Sources/TripNotes/TripNotes.swift:123 - `print("Signed in with token …")` writes the full bearer token to the log - Device logs, the Xcode console and sysdiagnose can expose it - Delete the line, or log only that sign-in succeeded (security-reviewer)
[blocker] Sources/TripNotes/TripNotes.swift:136-157 - `SyncModel` is a non-isolated `@Observable` class, and `Task.detached` writes `notes`, `isSyncing`, `lastSync` and `errorMessage` off the main actor while views read and mutate them - This is a data race, and Observation fires UI updates from a background thread, which can crash or corrupt state - Mark `SyncModel` `@MainActor`, drop `@unchecked Sendable`, and use `Task { }` instead of `Task.detached`. The network call still runs off the main actor. (swift-concurrency-reviewer, swiftui-performance-reviewer)
[major] Sources/TripNotes/TripNotes.swift:137 - `@unchecked Sendable` on a class with unprotected mutable state - It hides the Swift 6 diagnostics for the race above - Remove it and use `@MainActor` isolation (swift-concurrency-reviewer)
[major] Sources/TripNotes/TripNotes.swift:144-156 - The sync task is never stored or cancelled, and `start` has no `isSyncing` guard - Syncs can overlap and an older result can overwrite a newer one. Stale notes can also land after sign-out. - Add `guard !isSyncing`, keep the `Task`, cancel it on sign-out, and handle `CancellationError` separately (swift-concurrency-reviewer)
[major] Sources/TripNotes/TripNotes.swift:130-133 - `signOut()` clears only the token - Synced notes and `lastSync` stay in memory and visible after sign-out, and the token is never revoked on the server - Clear `sync.notes` and `lastSync` on sign-out and call a logout endpoint (security-reviewer)
[major] Sources/TripNotes/TripNotes.swift:277-286 - `ForEach(sync.notes.indices, id: \.self)` with `.onDelete` and replacement on each sync - Row identity follows position, so rows keep the wrong state and animate wrongly, and indexing can go out of range as the array shrinks - Use `ForEach(sync.notes)` since `TripNote` is `Identifiable` (swiftui-performance-reviewer)
[major] Sources/TripNotes/TripNotes.swift:281-283 - The icon-only `ShareLink` image has no accessibility label - VoiceOver and Voice Control users get an ambiguous control repeated on every row - Use `Label("Share note", systemImage: …).labelStyle(.iconOnly)`, ideally including the place name (accessibility-reviewer)
[major] Sources/TripNotes/TripNotes.swift:319-321, 335-337 - Errors are shown only with `.foregroundStyle(.red)` - Users with color-vision deficiency may miss them, and VoiceOver does not announce failures - Add an icon or "Error" prefix and post an `AccessibilityNotification.Announcement` (accessibility-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:153 - The `catch` swallows `CancellationError` and reports "Sync failed" - A cancelled sync would show a false error once cancellation is added - Add `catch is CancellationError {}` first (swift-concurrency-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:272-300 - `SyncedNotesView` reads `isSyncing`, `notes` and `isEmpty` in one `body` - Every `isSyncing` change re-evaluates the whole list - Move the overlay into a small subview (swiftui-performance-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:292-293 - The "Syncing" overlay leaves the rows reachable, and sync completion is not announced - VoiceOver focus order and state announcements are unreliable - Announce sync start and finish (accessibility-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:287-289 - Swipe-to-delete is the only delete path - Switch Control users must go through the actions menu - Add `.accessibilityAction(named: "Delete")` or a context-menu delete (accessibility-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:73 - `baseURL` is a mutable `var` String joined to paths by concatenation - If it becomes configurable, credentials could go out over `http` or to another host - Make it a `let` `URL` constant (security-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not build the project. Swift 6 behavior is inferred from reading the code. It also did not look for another app entry point.
- swiftui-performance-reviewer: it could not tell whether the synced list gets large enough for the cost to show.
- accessibility-reviewer: it did not render `.red` contrast in light and dark mode, or check how `NoteRow`'s `.combine` behaves next to the `ShareLink` on a device.
- security-reviewer: it did not check Info.plist, ATS configuration or entitlements, because none were in the change.
