# ios-reviewers

Claude Code plugin with read-only reviewers for iOS changes, by Stephano Portella.

## Layout
- `.claude-plugin/marketplace.json`: marketplace that lists the plugin in this repository.
- `plugins/<name>/`: one plugin per folder, each with its own `.claude-plugin/plugin.json`, README and LICENSE.
- `tests/`: pytest checks for the manifests, agents and skills.
- `scripts/`: helper scripts, such as the Swift fixture build.
- `evals/`: evaluation fixtures and results for the reviewers.
- `examples/`: demo projects for trying the plugins.

Tests, evals and examples live outside the plugin folders, so they are not shipped to users.

## Conventions
- Small commits in English, following Conventional Commits.
- Python 3.12+ for tests and tooling; Swift 6 for Apple code.
- Every agent and skill is covered by contract tests. A change is not done until `pytest` passes.
- Never commit secrets, tokens, keys (.p8, .pem) or personal paths.
- Eval fixtures under `evals/` may contain fake, randomly generated values that look like secrets, so the security reviewer can be tested. They never grant access to anything. Never put a real secret there.
- Bump `version` in a plugin's `plugin.json` with every release.
- README text is clear and direct, without marketing language.

## Checks
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
claude plugin validate .
claude plugin validate ./plugins/ios-reviewers --profile directory
scripts/typecheck-swift.sh
```
