# TripNotes demo

TripNotes is a made-up SwiftUI travel journal used to try the `ios-reviewers` plugin.
It is not production code. `base/` is the app before the change; `feature/` adds sign in,
offline sync and sharing, with something for each of the four reviewers to report.

## Reproduce the review

Clone this repository, then from its root build a throwaway git repo with `base/` on `main`
and `feature/` on a `feature` branch:

```bash
REPO="$(pwd)"
WORK="$(mktemp -d)"
cd "$WORK"
git init -b main
git config user.name "Demo User"
git config user.email "demo@example.com"
cp -R "$REPO/examples/ios-reviewers/demo-app/base/." .
rm -rf .build .swiftpm
git add -A
git commit -m "feat: add trip notes app"
git switch -c feature
cp -R "$REPO/examples/ios-reviewers/demo-app/feature/." .
rm -rf .build .swiftpm
git add -A
git commit -m "feat: add sign in, offline sync and sharing"
```

If you installed the plugin, start Claude Code in that directory and run `/ios-reviewers:review-ios main`:

```bash
claude
```

To try it without installing, load the plugin from this repository instead:

```bash
claude --plugin-dir "$REPO/plugins/ios-reviewers"
```

Or run it once without the interactive UI. `--allowedTools` pre-approves the read-only git commands the review runs, because there is nobody to answer the permission prompts:

```bash
claude -p --plugin-dir "$REPO/plugins/ios-reviewers" \
  --allowedTools="Bash(git rev-parse *),Bash(git symbolic-ref *),Bash(git merge-base *),Bash(git diff *),Bash(git ls-files *)" \
  "/ios-reviewers:review-ios main" < /dev/null
```

When you are done, leave and delete the directory:

```bash
cd "$REPO"
rm -rf "$WORK"
```

[sample-output.md](sample-output.md) is run 2 of the eval batch
[evals/ios-reviewers/results/2026-11-30-r2](../../../evals/ios-reviewers/results/2026-11-30-r2). All three runs
are there, because model output varies between runs.

## What the change contains

- Concurrency: sync runs in `Task.detached` and writes properties of an `@Observable` model that views read.
- Performance: the synced notes list uses `ForEach(notes.indices, id: \.self)` on an array that supports delete.
- Accessibility: the share button is only `Image(systemName: "square.and.arrow.up")`, with no label.
- Security: the session token is stored in `UserDefaults`.
- Security: the session token is written to the log with `print`.
