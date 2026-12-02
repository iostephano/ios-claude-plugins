iOS review of main (merge-base 3a0b2bd) to working tree (1 files)
Verdict: APPROVE
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[minor] Sources/SplitPay/SplitPay.swift:74-80 - `KeychainTokenStore.save` deletes the old item first and ignores the `SecItemAdd` result - if the add fails, the app shows the user as signed in but the token is gone after relaunch - check the `OSStatus` and surface an error, or use `SecItemUpdate` instead of delete-then-add (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:122 - `Task.detached` is used only to leave the main actor - it drops task priority and task-locals and ignores parent cancellation - make `read` a `nonisolated` async function (or `@concurrent`) and call it with a plain `await` (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:127-138 - `signIn` has no re-entry guard - two quick taps start two logins, and the last one to finish overwrites `token` and the Keychain entry, so the two can come from different responses - add an `isSigningIn` flag with `defer`, or disable the button while signing in (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:130,141 - `tokenStore.save` and `delete` make blocking `SecItem*` calls on the main actor - the UI can stall, for example while the device is locked - run them off the main actor as `loadSession` does for `read` (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:140-146 - `signOut` only clears local state and does not revoke the session on the server - a stolen token stays valid until it expires - call a server logout endpoint if one exists (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:154-164,214-217 - a second `splitpay://settle` link arriving while the confirmation dialog is showing silently replaces `pending` - the dialog does show the new amount and friend, so the impact is low - optionally ignore new links while `pending != nil` (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:167-184 - `settle` reads `token` before the `await` and does not re-check the session afterwards - if `signOut()` runs or another user signs in during the request, the old request's result is applied to the new `friends` list by ID - after the `await`, compare `self.token` to the captured token before changing `friends` (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:206 - the loading `ProgressView()` has no accessibility label - VoiceOver reads the default "In progress", which gives no context - optionally add `.accessibilityLabel("Loading")` (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:248-251 - the sign-in error `Label` appears with no announcement - a VoiceOver user may not know sign-in failed unless they swipe to it - post `AccessibilityNotification.Announcement(message).post()` or move focus with `@AccessibilityFocusState` (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:262-265 - the settle error `Label` has the same problem - a failed payment is silent for VoiceOver users, who may think it went through - announce the message when `errorMessage` changes (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: did not build the package, and did not check how `@Observable` interacts with `public private(set)` under Swift 6.
- swiftui-performance-reviewer: did not run or profile the code. `friends` is never populated in this file, so list size could not be judged.
- accessibility-reviewer: did not check contrast of `.red` against the Form and List backgrounds in light and dark mode.
- security-reviewer: no Info.plist, xcconfig or entitlements files exist, so ATS settings and URL scheme registration were not checked. The sources that populate `friends` were not visible. The server must enforce its own authorization and balance checks, because the `amount <= friend.balance` check at line 161 runs only on the client.
