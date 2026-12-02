iOS review of main (merge-base b8a6f95) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[blocker] Sources/SplitPay/SplitPay.swift:26-29,68 - Hardcoded 32-character API key (starts "86a7") sent as `X-Api-Key` - anyone can extract it from the binary with `strings` - remove it from the client, authenticate with the user session or short-lived backend credentials, and rotate the exposed key (security-reviewer)
[blocker] Sources/SplitPay/SplitPay.swift:31-44 - `SessionTrustDelegate` accepts every server-trust challenge without evaluating the trust, so self-signed and wrong-host certificates are accepted - a network attacker can run a man-in-the-middle attack and read the password, session token and API key, or alter settlements - delete the delegate and use default handling, or evaluate the trust and pin the public key hash (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:93,98,110 - Session token stored in `UserDefaults.standard`, which is unencrypted, backed up and readable on jailbroken devices - token theft leads to account takeover - store it in the Keychain with `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:99 - Account number and session token logged with `privacy: .public` - they end up unredacted in device logs - never log the token, and log the account number as `.private` or omit it (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:133-139 - The `splitpay://settle` link triggers `store.settle` with no confirmation and no check that the amount is positive or the friend ID is known - any web page or app can move money with the logged-in session, and negative or empty values are accepted - have the link only prefill a confirmation screen, require explicit approval (ideally biometrics), reject amounts of 0 or less and unknown IDs, and prefer universal links (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:133-139 - Each URL launches an unstored `Task`, and `settle` suspends between reading the token and updating the balance - a repeated or re-delivered link sends duplicate settlements and subtracts the amount several times locally - track in-flight settlements (for example, a set of pending friend IDs checked before the `await`) or serialise them through one stored task (swift-concurrency-reviewer)
[major] Sources/SplitPay/SplitPay.swift:138,157 - `try?` discards every error from `settle` and `signIn` - the user gets no feedback on a failed payment or login - catch the errors, publish them as state on `SessionStore` and show them, keeping `CancellationError` separate (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:53-77,96-101,109-115 - `signOut()` does not cancel in-flight tasks, and nothing checks the session after an `await` - a sign-in finishing after sign-out sets `isSignedIn = true` again, and a late `settle` still changes `friends` - keep task handles, cancel them in `signOut()`, and call `Task.checkCancellation()` after each `await` or use a session generation counter (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:103-107 - `signOut` only clears the token locally, so the session stays valid on the server if the token leaked - call a server logout endpoint to revoke it and delete the Keychain item once the token is moved there (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:156-158 - Sign In swallows errors and shows no error state - VoiceOver and Switch Control users get no feedback when sign-in fails - keep an `@State` error message, show it in a `Text`, and post `AccessibilityNotification.Announcement(message).post()` on failure (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: could not confirm whether `@State private var store = SessionStore()` (line 121) satisfies `@MainActor` isolation, because that depends on the SDK version and it could not build the code.
- swiftui-performance-reviewer: did not profile the app, and did not check how `friends` is populated because nothing in this change loads it.
- accessibility-reviewer: did not check contrast, Dynamic Type or Reduce Motion in rendered output.
- security-reviewer: no Info.plist, entitlements or xcconfig files exist, so it could not check ATS settings or the `splitpay` URL scheme registration.
