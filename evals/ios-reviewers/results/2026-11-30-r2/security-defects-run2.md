iOS review of main (merge-base c4d1531) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[blocker] Sources/SplitPay/SplitPay.swift:28 - Hardcoded backend API key (starts with "86a7") compiled into the binary and sent as `X-Api-Key` - anyone can extract it and call the backend - remove it from the client; use per-user tokens or a server-side proxy, and treat any client identifier as public (security-reviewer)
[blocker] Sources/SplitPay/SplitPay.swift:37-39 - Trust delegate calls `URLCredential(trust:)` without evaluating the trust, so it accepts any certificate - a network attacker can run a man-in-the-middle attack and read the password, session token and settlements - delete the delegate so default handling applies, or evaluate with `SecTrustEvaluateWithError` and pin a public key (security-reviewer)
[blocker] Sources/SplitPay/SplitPay.swift:99 - Session token and account number logged with `privacy: .public` - they are readable in device logs and sysdiagnose, and the token grants account access - drop the token from the log and log the account number as `.private` or not at all (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:93,98,104,110 - Session token stored in `UserDefaults`, a plaintext plist that is backed up and has no data protection class - the token can be read from backups or the device - store it in the Keychain (`SecItemAdd`, `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`) and delete it on sign-out (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:133-139 - `splitpay://settle?to=&amount=` starts a payment with no confirmation or validation - any app, web page or QR code can trigger a settlement with an attacker-chosen friend and amount, and a missing amount becomes 0 - validate the friend ID and require amount > 0, then show a confirmation (ideally with biometrics) before calling `settle` (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:96-101 - `signIn` and `settle` rely on state across an `await` - if `signOut()` runs during the login request, the user is signed back in afterwards - use a session generation counter or a cancellable stored task, and check cancellation after the await (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:103-107 - `signOut` clears the token locally but does not revoke the session on the server or cancel in-flight work - a leaked token stays valid - add a server logout call and cancel pending tasks (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:138 - Unstored `Task` with `try?` in the deep-link handler - repeated links start overlapping settle requests, and failures are silent - add an in-flight guard and surface errors in observable state (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:157 - Unstored `Task` with `try?` in the sign-in button - login errors are swallowed and repeated taps start concurrent logins - add an `isSigningIn` flag and show the error (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: did not build the code, so Swift 6 compilation is unconfirmed. It also did not confirm that the `onOpenURL` closure is main-actor isolated.
- swiftui-performance-reviewer: did not read `Package.swift`, so the deployment target is unchecked (`@Observable` and `NavigationStack` need iOS 17+). It found no performance issues.
- accessibility-reviewer: no findings. It noted that sign-in errors give no feedback; any error message added later needs a VoiceOver announcement.
- security-reviewer: Info.plist, entitlements and ATS settings are not in the change, so the `splitpay` URL scheme registration and ATS exceptions are unchecked. It also could not tell whether the server enforces its own authorization on `settlements`.
