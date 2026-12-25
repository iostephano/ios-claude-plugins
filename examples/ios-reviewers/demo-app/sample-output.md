iOS review of main (merge-base b791ed6) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[blocker] Sources/TripNotes/TripNotes.swift:123 - `print("Signed in with token ...")` writes the session bearer token to the console log - anyone with device logs or a debugger can read it and take over the account - delete the print, or log a non-sensitive message such as "Signed in" (security-reviewer)
[blocker] Sources/TripNotes/TripNotes.swift:136-157 - `SyncModel` is a non-isolated `@Observable` class marked `@unchecked Sendable` with no lock. `start` runs `Task.detached` and writes `notes`, `isSyncing`, `lastSync` and `errorMessage` off the main actor, while the views read them, and write `notes`, on the main actor - this is a data race on UI state, and `@unchecked` hides the compiler diagnostic - declare it `@MainActor @Observable final class SyncModel`, drop `@unchecked Sendable`, and use a plain `Task { ... }` (`NotesAPI` is `Sendable`, so the network call still runs off the main thread) (swift-concurrency-reviewer)
[major] Sources/TripNotes/TripNotes.swift:115,122,132 - the session token is stored in `UserDefaults`, which is an unencrypted plist with no data protection class and is included in backups - the token can be extracted from the device or a backup - store it in the Keychain (`SecItemAdd` with `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`, `SecItemCopyMatching`, `SecItemDelete`) (security-reviewer)
[major] Sources/TripNotes/TripNotes.swift:277-289 - `ForEach(sync.notes.indices, id: \.self)` uses position as row identity over an array that is mutated by `.onDelete` and replaced on sync - rows keep the wrong state and animations, rebuild below the change, and can read a stale index while the array shrinks. Delete also shifts indices under assistive technologies - use `ForEach(sync.notes) { note in ... }` with the `Identifiable` notes and read `note.place` and `note.text` directly (swiftui-performance-reviewer, accessibility-reviewer)
[major] Sources/TripNotes/TripNotes.swift:281-284 - the `ShareLink` label is a bare `Image(systemName:)` with no accessibility label, so VoiceOver and Voice Control users get a generic name and no hint which note it shares - use `Label("Share note", systemImage: "square.and.arrow.up").labelStyle(.iconOnly)` and add `.accessibilityLabel("Share \(place)")` (accessibility-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:130-133 - `signOut()` clears only the token, so `SyncModel.notes` and `lastSync` stay in memory and the next user on the device can see the previous user's notes - clear `sync.notes` and `lastSync` on sign-out (security-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:144-156 - the `Task.detached` handle is not stored or cancelled, so sync continues after sign-out or leaving the screen, `CancellationError` is reported as "Sync failed", and the detached task drops actor context for no reason - keep a `Task<Void, Never>?`, cancel it in `start` and `signOut`, and handle cancellation separately (swift-concurrency-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:293 - the "Syncing" `ProgressView` overlays the List, so VoiceOver can still reach the content underneath, and no announcement is made when syncing starts or ends - post an `AccessibilityNotification.Announcement` at start and end (accessibility-reviewer)
[minor] Sources/TripNotes/TripNotes.swift:320,336 - error messages are red text on a grouped Form background, which can have low contrast, and they are not announced when they appear, so VoiceOver users may miss a failed sign-in or sync - post an announcement when the message is set and use a higher-contrast style (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: assumed Swift 6 language mode from `swift-tools-version: 6.0` and did not check for an Xcode project override. It also did not find `@main` in the lines it read.
- swiftui-performance-reviewer: did not read the deployment target in `Package.swift`.
- accessibility-reviewer: did not check how the toolbar buttons at lines 201-210 render.
- security-reviewer: could not tell whether `https://api.example.com` is a placeholder. No Info.plist, ATS settings or entitlements were in the change.
