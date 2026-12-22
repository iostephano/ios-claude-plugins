# ios-reviewers

A Claude Code plugin by Stephano Portella with four read-only reviewers for iOS changes: Swift concurrency, SwiftUI performance, accessibility and security. They review the diff against your base branch, change nothing, and merge their findings into one report with a verdict. See the [plugin README](plugins/ios-reviewers/README.md).

## Install

```
/plugin marketplace add iostephano/ios-reviewers
/plugin install ios-reviewers@ios-reviewers
```

Then run `/ios-reviewers:review-ios main` in an iOS repository.

## Permissions, demo and evaluation

The `review-ios` skill runs only read-only git commands (`rev-parse`, `symbolic-ref`, `merge-base`, `diff`, `ls-files`), with external diff drivers disabled. Claude Code asks for your permission the first time each one runs. To allow them for good in a repository, add this to its `.claude/settings.json`:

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

- Try it on a sample app: [demo instructions](examples/ios-reviewers/demo-app/README.md) and [sample output](examples/ios-reviewers/demo-app/sample-output.md).
- Evaluation fixtures, runner and raw results: [evals/](evals/README.md).

## Repository layout

- `plugins/ios-reviewers/`: the plugin. This is what gets installed.
- `examples/`: demo projects to try the plugins.
- `evals/`: fixtures, an isolated eval runner and recorded results.
- `tests/`: contract tests for manifests, agents, skills and documentation.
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

See [evals/README.md](evals/README.md) to run the evaluations.

## A note on the security fixtures

`evals/ios-reviewers/security/bad/` contains a hardcoded value that looks like an API key. It is random, grants access to nothing, and exists so the security reviewer can be tested. `.gitleaks.toml` allowlists that file.

## Privacy

The plugin collects and sends no data of its own. See [PRIVACY.md](PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
