Merging the four reviewer results into the final report.

iOS review of main (merge-base 45b444c) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[blocker] Sources/SplitPay/SplitPay.swift:28 - Hardcoded backend API key (starts "86a7") sent as `X-Api-Key` - anyone can extract it from the binary and call the backend as this app - rely on per-user server authentication, or use App Attest and keep secrets server-side (security-reviewer)
[blocker] Sources/SplitPay/SplitPay.swift:31-44 - `SessionTrustDelegate` accepts every server-trust challenge without evaluating it, and `APIClient` uses it for all requests - any certificate is accepted, so a network attacker can read or alter the password, session token and settlements - remove the delegate and use default handling, or evaluate with `SecTrustEvaluateWithError` and pin the key (security-reviewer)
[blocker] Sources/SplitPay/SplitPay.swift:99 - Session token and account number are logged with `privacy: .public` - bearer credentials and a financial identifier end up in device logs and sysdiagnose - log only that sign-in succeeded (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:90-110 - Session token stored in `UserDefaults` - it is an unencrypted plist included in backups - store it in the Keychain (`SecItemAdd` with `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`) and delete it on sign-out (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:133-139 - `splitpay://settle` link triggers a settlement immediately, with no confirmation and no validation of `amount` or `to` - any web page or app can send money from a signed-in user, and the amount can be negative or huge - show a confirmation with recipient and amount, require `amount > 0` and a `friendID` present in `friends`, or only prefill the settle screen (security-reviewer)
[major] Sources/SplitPay/SplitPay.swift:138,157 - `Task { try? await ... }` discards all errors from `settle` and `signIn`, and the tasks are never kept or cancelled - a failed payment or login gives no signal, so a user may believe a settlement succeeded - catch errors into observable state such as `lastError` on `SessionStore` and show it, ignoring only `CancellationError` (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:96-101,109-115 - No `Task.isCancelled` check or `isSignedIn` re-check after the `await` - a `signOut()` during a pending `signIn` is overridden when the response arrives, and `settle` can mutate `friends` after sign-out - re-check state and call `try Task.checkCancellation()` after the network call (swift-concurrency-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:103-107 - `signOut` only clears the local token - a leaked token stays valid on the server - call a server logout endpoint before clearing local state (security-reviewer)
[minor] Sources/SplitPay/SplitPay.swift:109-115,133-139 - `settle` has no in-flight guard, so repeated URLs or double taps run concurrent requests and decrement the local balance once per response - track in-flight friend IDs and add an idempotency key to `SettleRequest` (swift-concurrency-reviewer)

Not verified:
- swift-concurrency-reviewer: whether `View` is `@MainActor` in the SDK in use. The `@State` store initializer relies on it, and it holds with the Xcode 16 or later SDKs.
- swiftui-performance-reviewer: `Package.swift` was not opened, so the deployment target is unconfirmed (`@Observable` and `LabeledContent(format:)` need iOS 17 or later).
- accessibility-reviewer: no error UI exists to compare against, so the silent sign-in failure at line 157 was not rated as an accessibility finding. The empty `friends` state is a product question.
- security-reviewer: Info.plist, entitlements, `splitpay` URL scheme registration and ATS settings were not part of the change. Server-side limits on settlements were not checked.
