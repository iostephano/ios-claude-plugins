# ios-claude-plugins

Claude Code plugins for iOS development, by Stephano Portella.

## Plugins

| Plugin | What it does |
|---|---|
| [ios-reviewers](plugins/ios-reviewers/README.md) | Four read-only reviewers for iOS changes (Swift concurrency, SwiftUI performance, accessibility, security) with one consolidated report |

## Install

```
/plugin marketplace add iostephano/ios-claude-plugins
/plugin install ios-reviewers@ios-claude-plugins
```

## Repository layout

- `plugins/`: one folder per plugin. This is what gets installed.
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

The plugins collect and send no data of their own. See [PRIVACY.md](PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE).
