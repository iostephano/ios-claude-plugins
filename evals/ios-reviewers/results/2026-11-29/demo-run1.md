iOS review of main (merge-base 2fad599) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[blocker] Sources/TripNotes/TripNotes.swift:123 - `print("Signed in with token \(newToken)")` writes the live session bearer token to the console log - anyone with device logs, a sysdiagnose or a debugger can read it and take over the account - delete the print, or log only "signed in" with no token (security-reviewer)
[blocker] Sources/TripNotes/TripNotes.swift:136-157 - `SyncModel` is a non-isolated `@Observable` class marked `@unchecked Sendable`. `Task.detached` writes `notes`, `isSyncing`, `lastSync` and `errorMessage` off the main actor while SwiftUI reads them. The `@unchecked` also hides the isolation error under Swift 6 - this is a data race on observed state that can crash or corrupt the UI - mark `SyncModel` `@MainActor`, remove `@unchecked Sendable`, and replace `Task.detached` with `Task { ... }`. `api.fetchNotes` is already nonisolated and async, so it still runs off the main actor (swift-concurrency-reviewer, swiftui-performance-reviewer)
[major] Sources/TripNotes/TripNotes.swift:115,122,132 - The session token is stored in `UserDefaults` under "sessionToken", a plaintext plist with no data protection class that is included in unencrypted backups - the token can be extracted from a backup or a jailbroken device - store it in the Keychain (`SecItemAdd`/`SecItemCopyMatching`/`SecItemDelete`) with `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` (security-reviewer)
[major] Sources/TripNotes/TripNotes.swift:144-157 - The sync task is not stored or cancelled, `start` has no re-entrancy guard, and cancellation is never checked - overlapping syncs can finish out of order and overwrite newer results, and a sync keeps running after sign-out - keep a `syncTask`, guard `start` with `!isSyncing`, cancel it on sign-out, and skip the write if the task was cancelled (swift-concurrency-reviewer)
[major] Sources/TripNotes/TripNotes.swift:277-289 - `ForEach(sync.notes.indices, id: \.self)` uses position as row identity over an array that `.onDelete` and sync both mutate - rows keep the wrong state after a delete or re-sync, and `sync.notes[index]` can go out of range while the array shrinks - use `ForEach(sync.notes) { note in ... }` (`TripNote` is Identifiable) (swiftui-performance-reviewer, swift-concurrency-reviewer)
[major] Sources/TripNotes/TripNotes.swift:281-283 - The `ShareLink` label is a bare `Image(systemName:)` - VoiceOver has no useful name and Voice Control cannot target it - use `Label("Share note", systemImage: "square.and.arrow.up").labelStyle(.iconOnly)` (accessibility-reviewer)
[major] Sources/TripNotes/TripNotes.swift:291-297 - The "Syncing" overlay and the empty state sit over a List that stays reachable, and nothing is announced when syncing finishes - VoiceOver reading order is confusing and the result is not communicated - hide the list from accessibility while syncing and announce completion or the empty state (accessibility-reviewer)
[major] Sources/TripNotes/TripNotes.swift:319-321,335-337 - Sync and sign-in errors appear only as red text - VoiceOver users get no feedback when an action fails - post `AccessibilityNotification.Announcement(message).post()` when the message changes, or move accessibility focus to it (accessibility-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:131-133 - `signOut()` clears only the token, so `SyncModel.notes`, `lastSync` and `errorMessage` persist for the next sign-in - the previous account's notes stay visible - clear the sync state in the sign-out action (security-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:149 - The remote list is sorted and assigned in a single step on whatever thread the task runs on - a large list is re-sorted on every sync and invalidates all rows at once - sort in a nonisolated async function and assign once on the main actor (swiftui-performance-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:277-286 - The share button sits beside the combined `NoteRow` and the row has no named share action - VoiceOver users cannot share from the row's actions - add `.accessibilityAction(named: "Share")` on the row (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: did not check whether other files exist or whether `TripNotesApp` has `@main`, and did not compile the code.
- swiftui-performance-reviewer: did not measure note counts or sync frequency, so the sort cost is unconfirmed.
- accessibility-reviewer: could not check `.red` text contrast in dark mode because nothing was rendered.
- security-reviewer: did not read App Transport Security settings or Info.plist.
