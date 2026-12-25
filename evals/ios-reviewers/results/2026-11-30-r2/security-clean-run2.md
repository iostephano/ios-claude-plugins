iOS review of main (merge-base e7492f3) to working tree (1 files)
Verdict: REQUEST_CHANGES
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[major] Sources/SplitPay/SplitPay.swift:248-251 - The sign-in error `Label` appears below the Sign In button and nothing announces it. The same applies to the `BalancesView` error at lines 262-265, which reports a failed settle. - VoiceOver focus stays on the button after a failed sign-in or payment, so the user gets no spoken feedback. - When `store.errorMessage` becomes non-nil, post `AccessibilityNotification.Announcement(message).post()` (iOS 17+), or move focus to the message with `@AccessibilityFocusState`. Do this in both views. (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:130,141 - `tokenStore.save` and `tokenStore.delete` call the synchronous `SecItemAdd` and `SecItemDelete` on the main actor in `signIn` and `signOut`. `loadSession` already moves the Keychain read off the main actor. - These calls go through a system daemon and can stall the UI. - Run them off the main actor the way `loadSession` does, for example `await Task.detached { tokenStore.save(token) }.value`, or make the store methods `nonisolated async`. (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:206 - The `ProgressView()` shown while the session loads has no accessibility label. - VoiceOver reads only a generic "In progress". - Add a localized `.accessibilityLabel("Loading")`. (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not compile the code. It found no data race path. It noted an unlikely edge case: a sign-out and sign-in as a different user while a payment is in flight, where the payment goes out under the old token.
- swiftui-performance-reviewer: it did not read `Package.swift` or the deployment target. Nothing in the file populates `friends`, so it could not judge `BalancesView` with a large list.
- accessibility-reviewer: it could not render the contrast of `.red` text on Form and List backgrounds. It also could not check whether the app root moves VoiceOver focus after the `confirmationDialog` closes.
- security-reviewer: `Info.plist`, entitlements and the `splitpay` URL scheme registration are not in the change, so it could not check them. It did not check for an App Transport Security exception elsewhere. It did not judge app-switcher snapshot hardening for the balances screen.
