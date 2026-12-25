# ios-reviewers

Four read-only reviewers for iOS code changes in Claude Code: Swift concurrency, SwiftUI performance, accessibility and security. Run one command before you open or approve a pull request, and you get a single report with a verdict and findings you can act on. The reviewers never modify your code.

These four areas each need specific knowledge, and a single general review tends to skim all of them. ios-reviewers gives each area its own reviewer and merges what they find into one report.

## Requirements

- [Claude Code](https://code.claude.com/docs/en/overview) with plugin support.
- A git repository with an iOS, iPadOS or macOS app in Swift.

## Install

Inside Claude Code:

```
/plugin marketplace add iostephano/ios-reviewers
/plugin install ios-reviewers@ios-reviewers
```

From a terminal, the same steps are `claude plugin marketplace add iostephano/ios-reviewers` and `claude plugin install ios-reviewers@ios-reviewers`.

## Usage

On a branch with changes, run:

```
/ios-reviewers:review-ios
```

It compares against the default branch. To compare against another branch, add its name, for example `/ios-reviewers:review-ios develop`. Committed, uncommitted and untracked changes since the merge base are all reviewed.

## Example output

An excerpt from a review of the [demo app](examples/ios-reviewers/demo-app/README.md) ([full output](examples/ios-reviewers/demo-app/sample-output.md)):

```text
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer, security-reviewer
Skipped: none
Removed files: none

Findings:
[blocker] Sources/TripNotes/TripNotes.swift:123 - `print("Signed in with token ...")` writes the session bearer token to the console log - anyone with device logs or a debugger can read it and take over the account - delete the print, or log a non-sensitive message such as "Signed in" (security-reviewer)
[blocker] Sources/TripNotes/TripNotes.swift:136-157 - `SyncModel` is a non-isolated `@Observable` class marked `@unchecked Sendable` with no lock. `start` runs `Task.detached` and writes `notes`, `isSyncing`, `lastSync` and `errorMessage` off the main actor, while the views read them, and write `notes`, on the main actor - this is a data race on UI state, and `@unchecked` hides the compiler diagnostic - declare it `@MainActor @Observable final class SyncModel`, drop `@unchecked Sendable`, and use a plain `Task { ... }` (`NotesAPI` is `Sendable`, so the network call still runs off the main thread) (swift-concurrency-reviewer)
```

## What each reviewer checks

| Reviewer | Looks for |
|---|---|
| `swift-concurrency-reviewer` | Data races, actor isolation, `Sendable`, main-actor state, unstructured tasks, cancellation, continuation misuse, blocking calls in async code, Swift 6 strict-concurrency issues |
| `swiftui-performance-reviewer` | Blocking work on the main thread, work inside `body`, unstable view identity, missing lazy containers, wide invalidation, image loading and downsampling |
| `accessibility-reviewer` | VoiceOver labels, traits and values, Dynamic Type, color as the only signal, touch targets, grouping and focus order, custom actions, Reduce Motion, in SwiftUI and UIKit |
| `security-reviewer` | Secrets in the app, Keychain and data protection, sensitive data in logs, TLS and server trust, deep links, WebViews, pasteboard, cryptography, untrusted input |

## How it works

1. The `review-ios` skill finds the change since the merge base and keeps `.swift`, `.plist`, `.xcconfig`, `.xcprivacy` and `.entitlements` files.
2. It selects reviewers by matching keywords in the changed lines. Skipped reviewers are listed with a reason.
3. The selected reviewers run in parallel. Each one reads the full files and focuses on the changed lines.
4. The skill merges the results: duplicates are combined, findings are sorted by severity, and the verdict is computed from the findings.

Severity and verdict follow one shared contract:

- blocker: must not ship (crash, data race, secrets in logs, main-thread freeze, a primary task an assistive-technology user cannot complete). Any blocker gives BLOCK.
- major: must be fixed before merging. The highest finding being major gives REQUEST_CHANGES.
- minor: worth fixing, not blocking. Only minor findings, or none, give APPROVE.

## Permissions

To find the change, the `review-ios` skill runs only read-only git commands (`rev-parse`, `symbolic-ref`, `merge-base`, `diff`, `ls-files`), with external diff drivers disabled. Claude Code asks for your permission the first time each one runs. To allow them for good in a repository, add this to its `.claude/settings.json`:

```json
{
  "permissions": {
    "allow": [
      "Bash(git rev-parse *)",
      "Bash(git symbolic-ref *)",
      "Bash(git merge-base *)",
      "Bash(git diff *)",
      "Bash(git ls-files *)"
    ]
  }
}
```

## What it does and does not do

- The reviewers can only read files. They never modify your code.
- To find the change, the skill reads the repository history with git, in read-only mode. Claude Code asks for your permission before it does.
- The plugin makes no network calls of its own and stores nothing. Your code is processed by the model your Claude Code session already uses.
- It does not post comments on pull requests or run in continuous integration.

## Evaluation

The reviewers are tested against Swift fixtures with seeded defects and against corrected versions of the same code. Reference run on 2026-11-30, three runs per case:

- Seeded defects found with the expected severity: 5 of 5 in all 15 runs.
- Corrected code reviewed without blocker or major findings: 11 of 12 runs.
- Verdict consistent with the findings: 33 of 33 runs.
- Report starting with the expected header line (formatting only): 29 of 33 runs.

The fixtures, the isolated runner and the raw results are in [evals/](evals/README.md).

## Limitations

- Findings come from reading the code. Nothing is compiled or run, so check each suggestion before you apply it.
- Model output varies between runs.
- A review covers at most 40 files. When a change removes more than 80 lines in total, the removed code is summarized instead of passed verbatim.
- Objective-C, `project.pbxproj`, storyboards and XIB files are not reviewed.

## Repository layout

- `plugins/ios-reviewers/`: the plugin. This is what gets installed.
- `examples/`: a demo app to try the plugin.
- `evals/`: fixtures, an isolated eval runner and recorded results.
- `tests/`: contract tests for the manifests, agents, skills and documentation.
- `scripts/`: helper scripts, such as the Swift fixture build.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
claude plugin validate .
claude plugin validate ./plugins/ios-reviewers --profile directory
scripts/typecheck-swift.sh   # macOS with Xcode: the Swift fixtures must compile
```

CI runs the same checks, plus a gitleaks scan, on every push and pull request.

`evals/ios-reviewers/security/bad/` contains a hardcoded value that looks like an API key. It is random, grants access to nothing, and exists so the security reviewer can be tested. `.gitleaksignore` tells the gitleaks scan to skip that one finding.

## Changelog

See [CHANGELOG.md](plugins/ios-reviewers/CHANGELOG.md).

## Privacy

The plugin collects and sends no data of its own. See [PRIVACY.md](PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
