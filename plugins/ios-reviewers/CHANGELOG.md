# Changelog

## 1.0.5 - 2026-12-25

- The review skill describes how to find the change in plain words, with the same read-only rules, instead of listing exact git command lines. This meets the plugin directory text rules. The review itself is unchanged.

## 1.0.4 - 2026-12-22

- The plugin now lives in its own repository, iostephano/ios-reviewers. The marketplace is named ios-reviewers, so the plugin installs as ios-reviewers@ios-reviewers. The review itself is unchanged.

## 1.0.3 - 2026-12-10

- Shorter README and plainer wording in the reviewers, to meet the plugin directory text rules. The review itself is unchanged.

## 1.0.2 - 2026-12-02

- The display name in the directory is now "iOS Reviewers by Stephano Portella", so it is clear that the plugin is not made by Apple.

## 1.0.1 - 2026-12-02

- The review skill now asks for permission before it reads the repository history.
- Display name and listing links for the plugin directory.

## 1.0.0 - 2026-12-02

- First public release.
- Four read-only reviewers: Swift concurrency, SwiftUI performance, accessibility and security.
- `review-ios` skill: selects reviewers from the change, runs them in parallel and merges one report with a verdict computed from the findings.
- Shared review contract: severity levels, verdict rule, scope, line format and handling of untrusted input.
