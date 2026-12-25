iOS review of main (merge-base 9900ec1) to working tree (1 file)
Verdict: APPROVE
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[minor] Sources/SplitPay/SplitPay.swift:130,141 - `signIn` and `signOut` call `tokenStore.save` and `tokenStore.delete` on the main actor, and these make synchronous `SecItemAdd` and `SecItemDelete` calls - a Keychain call can block and cause a UI hitch, and `loadSession` already moves its read off the main actor - run the writes with `await Task.detached { ... }.value`, or move Keychain access into an actor (swift-concurrency-reviewer, swiftui-performance-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:206 - The loading `ProgressView()` has no label, so VoiceOver reads only a generic "In progress" - users get no context for the wait - use `ProgressView("Loading")` or add `.accessibilityLabel("Loading")` (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:223-226 - After a settle, the only feedback is a silent balance change, so VoiceOver and Switch Control users get no confirmation that the payment went through - post `AccessibilityNotification.Announcement("Payment sent to <name>").post()` on success (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:248-251 - The sign-in error `Label` appears with no VoiceOver announcement or focus move, and the balances error at 262-265 and settle failures behave the same way - a VoiceOver user may not learn that sign-in or payment failed - announce changes to `store.errorMessage` with `.onChange` and `AccessibilityNotification.Announcement`, or use `@AccessibilityFocusState` (accessibility-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:250,264 - Error text uses `.foregroundStyle(.red)`, which is about 4:1 against white and below the 4.5:1 minimum for body text - low-vision users may struggle to read it - use `.primary` for the text and keep the icon red (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not compile the file. Overlapping `loadSession` calls could race, but it found no realistic path to that. A `settle` still in flight after `signOut` is a product question, not a concurrency defect.
- swiftui-performance-reviewer: it did not read the deployment target in `Package.swift`. `store.friends` is never populated in this file, so it could not check list size or update frequency.
- accessibility-reviewer: contrast values are estimates and were not measured on a render.
- security-reviewer: it found no issues. It could not check `Info.plist`, entitlements or the `splitpay://` scheme registration, because they are not in the change. It also could not tell whether `signOut()` needs a server-side token revoke, or whether the server enforces the settle amount cap.
