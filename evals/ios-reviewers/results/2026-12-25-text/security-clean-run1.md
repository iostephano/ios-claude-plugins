iOS review of main (merge-base 1790507) to working tree (1 file)
Verdict: APPROVE
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[minor] Sources/SplitPay/SplitPay.swift:74-80,92-94 - The results of `SecItemAdd` and `SecItemDelete` are ignored - a failed save leaves the user shown as signed in but logged out on the next launch, and a failed delete at sign-out leaves the old token in the Keychain, so the next launch signs the user back in with it - check the `OSStatus` values, fail sign-in cleanly if the save fails, and handle or log a delete failure without logging the token (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:127-138 - `signIn` applies its result after `await api.login` without checking state. If `signOut()` runs while the request is in flight, the late response saves the token and sets `isSignedIn = true` again - this silently re-authenticates the user after sign-out - keep the sign-in task and cancel it in `signOut`, or compare a session generation counter after the `await` (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:130,141 - `signIn` and `signOut` run the synchronous Keychain calls `tokenStore.save` and `tokenStore.delete` on the main actor, while `loadSession` moves the read off it - a stalled Keychain, such as while the device is locked, freezes the UI - run them off the main actor as `loadSession` does, for example with `Task.detached` (swift-concurrency-reviewer, swiftui-performance-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:135-137,181-183 - The catch-all blocks also catch `CancellationError` and `URLError(.cancelled)` - a cancelled task shows "Sign in failed" or "The payment was not sent", although the payment may already have reached the server - handle `CancellationError` and `URLError.cancelled` before the generic catch and do not show an error for them (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:140-146,197 - `signOut()` never revokes the session token on the server, and `pending` in `SplitPayRootView` survives sign-out - a copied token stays valid until it expires, and a confirmation dialog left open across sign-out and a new sign-in could settle using the previous account's friend ID - call a server-side logout before deleting the token, and set `pending = nil` with `.onChange(of: store.isSignedIn)` (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:206 - The `ProgressView()` shown while the session loads has no label - VoiceOver reads only a generic "In progress" - add `.accessibilityLabel("Loading")` (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:248-251,262-265 - The sign-in and payment error messages are added to the view with no announcement - a VoiceOver user stays on the button and gets no sign that the action failed - post `AccessibilityNotification.Announcement(message).post()` when `errorMessage` changes (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:266-268 - The balance rows show no direction, such as owes or is owed, except through the sign of the number - the meaning is easy to miss when read aloud - add an `.accessibilityValue` that says "you owe" or "owes you" based on the sign of `friend.balance` (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not check whether a `settle` that is in flight across a sign-out and a sign-in as another user could change the wrong `friends` list. It also did not check whether the SDK infers `@MainActor` for the View structs.
- swiftui-performance-reviewer: `friends` is never filled in this file, so it could not check the list size or where it loads.
- accessibility-reviewer: it could not check the sign convention of `Friend.balance`. There is no in-app way to start a settlement, only the `splitpay://settle` URL, which is a product question.
- security-reviewer: Info.plist, entitlements and the URL scheme registration were not part of the change. It could not check ATS settings or other entry points for the `splitpay://` scheme.
