# Changelog

## 1.0.2 - 2026-12-02

- The display name in the directory is now "iOS Reviewers by Stephano Portella", so it is clear that the plugin is not made by Apple.

## 1.0.1 - 2026-12-02

- The `review-ios` skill no longer pre-approves its git commands through `allowed-tools`, which the plugin directory accepts only from Verified organizations. Claude Code now asks before each read-only git command runs; the README shows how to allow them for good.
- `plugin.json` adds the display name and links to the documentation, support and privacy policy shown in the directory listing.

## 1.0.0 - 2026-12-02

- First public release.
- Four read-only reviewers: Swift concurrency, SwiftUI performance, accessibility and security.
- `review-ios` skill: selects reviewers from the change, runs them in parallel and merges one report with a verdict computed from the findings.
- Shared review contract: severity levels, verdict rule, scope, line format and handling of untrusted input.
