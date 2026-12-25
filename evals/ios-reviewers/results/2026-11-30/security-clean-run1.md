iOS review of main (merge-base 8184098) to working tree (1 file)
Verdict: APPROVE
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[minor] Sources/SplitPay/SplitPay.swift:74-80 - `save` ignores the `SecItemAdd` result, so `signIn` still marks the user signed in if the Keychain write fails - the user is silently signed out on the next launch - check the `OSStatus` and surface the failure. Consider access control via `SecAccessControlCreateWithFlags` if payments need a biometric gate. (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:119-125 - `loadSession` checks `isLoaded` before the `await` and sets it after - if `.task` runs twice, the Keychain is read twice. The writes are identical, so this is harmless today - store a single load `Task`, or set an `isLoading` flag before the `await`. (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:130,141 - `signIn` and `signOut` call the synchronous Keychain `SecItemAdd` and `SecItemDelete` on the main actor, while `read` runs off it - Keychain calls can block and stall the UI - run `save` and `delete` off the main actor like `read`. (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:140-146 - `signOut` only deletes the local token and does not revoke the session on the server - a leaked token stays valid after logout - call a server-side logout or revoke endpoint before clearing local state. (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:167-184 - `settle` captures `token` before the `await` and applies the result after it without checking the session is unchanged - if the user signs out, or signs in as someone else, during the request, the stale result can change the new session's balance or error message - compare a session generation counter or the token after the `await` and skip the update if it differs. (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:206 - The `ProgressView` shown while the session loads has no accessibility label - VoiceOver reads only a generic "In progress" - add `.accessibilityLabel("Loading")`. (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:214-217 - `onOpenURL` handles any `splitpay://` link, and other apps can claim a custom scheme - the confirmation dialog mitigates this, since no payment is sent without user action - consider a universal link. `friends` is empty until populated, so a link is rejected if the list has not loaded. (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:248-251 - The login error `Label` is not announced - VoiceOver users get no notice that sign-in failed unless they swipe to the message - post `AccessibilityNotification.Announcement(message).post()` when `errorMessage` changes. (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:262-265 - The settle failure message in `BalancesView` has the same problem - a failed payment is not announced - post an announcement when the message changes. (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:266-268 - Balance rows show a bare currency value with no direction - VoiceOver users cannot tell whether the friend owes the user or the reverse - add `.accessibilityValue` or a custom `.accessibilityLabel` such as "owes you" or "you owe". (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: the code was not compiled. The `@Observable` and `@MainActor` interaction and the `Task.detached` capture were reviewed by inspection only.
- swiftui-performance-reviewer: nothing was profiled.
- accessibility-reviewer: contrast of the `.red` text was not measured. Custom fonts and colors elsewhere were not checked.
- security-reviewer: Info.plist, entitlements and ATS settings are not in the change, so the URL scheme registration and transport exceptions were not checked. The code never populates `friends`, so that data source was not reviewed.
