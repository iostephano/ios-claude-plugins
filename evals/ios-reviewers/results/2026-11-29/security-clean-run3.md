iOS review of main (merge-base 37ae24c) to working tree (1 file)
Verdict: REQUEST_CHANGES
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[major] Sources/SplitPay/SplitPay.swift:157 - `@State private var store = SessionStore()` runs the initializer each time `SplitPayRootView` is re-initialized. That initializer does a synchronous Keychain read and creates a new `APIClient` and `URLSession` on the main actor - this can stall the main thread at launch and repeats on every re-init - Create the store once in the `App` and pass it down, or load the signed-in state asynchronously off the main actor (swiftui-performance-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:74-80 - `save` ignores the `SecItemAdd` result, so `signIn` sets `isSignedIn = true` even when the token was not stored - the user is signed out on the next launch and `settle` silently does nothing - check the `OSStatus`, throw from `save`, and let `signIn` propagate the error (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:110,115,121,140 - Synchronous Keychain calls run on the main actor, including in `init` and in `settle` - they can block the UI - move Keychain access off the main actor or cache the token in memory after sign-in (swift-concurrency-reviewer, swiftui-performance-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:113-118 - `signIn` writes the token and sets `isSignedIn` after an await without checking cancellation or sign-out - a `signOut()` during an in-flight login is overridden and the user is signed back in - check `Task.checkCancellation()` or use a generation counter, and cancel the login task from `signOut` (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:120-124 - `signOut` only deletes the local token. It does not revoke the session on the server and does not clear `pending` - a stolen token stays valid after logout - call a server logout endpoint and clear `pending` (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:139-145 - `settle` mutates `friends` after the await without re-checking state - if `signOut()` runs during the request, a stale update hits a signed-out store - re-check `isSignedIn` after the await and make the task cancellable (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:180 - `Task { try? await store.settle(...) }` is unstored, drops errors and is not guarded against double taps - a failed payment gives no feedback to any user, including VoiceOver users, and a double tap can send two settlements - add an `isSettling` guard, show an error or alert, and post an `AccessibilityNotification.Announcement` (swift-concurrency-reviewer, accessibility-reviewer, security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:201 - `Task { try? await store.signIn(...) }` is unstored and drops errors - a failed login shows nothing, VoiceOver and Switch Control users get no feedback, and repeated taps start concurrent logins - keep the task, disable the button while it runs, and show visible error text with an announcement (swift-concurrency-reviewer, accessibility-reviewer, security-reviewer)

Not verified:
- swift-concurrency-reviewer: did not compile the code or check the Xcode SDK version. Main-actor safety of `@State` and the `Task` closures assumes Xcode 16 or later.
- swiftui-performance-reviewer: did not read the deployment target or measure how often `SplitPayRootView` is re-initialized, so the cost of the line 157 finding is unconfirmed.
- accessibility-reviewer: did not check contrast or Dynamic Type of the system controls, or any other views and shared components.
- security-reviewer: no Info.plist, entitlements or xcconfig files exist in the repo, so URL scheme registration, ATS settings and Keychain access groups were not checked. The server must still enforce authorization and idempotency for settlements.
