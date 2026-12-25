"""The directory's automatic text check refuses plugin text with shell commands, variables or web addresses."""

import re
from pathlib import Path

import pytest

PLUGIN_DIR = Path(__file__).resolve().parent.parent / "plugins" / "ios-reviewers"
TEXT_FILES = sorted(p for p in PLUGIN_DIR.rglob("*.md") if p.name != "CHANGELOG.md")
PATTERNS = {
    "shell command": re.compile(r"`(git|npm|npx|pip|uv|uvx|brew|curl|claude) "),
    "variable": re.compile(r"\$[A-Z_]{2,}|\$\{"),
    "web address": re.compile(r"\b(https?|wss?)://"),
    "install wording": re.compile(r"\binstall", re.IGNORECASE),
    "settings file name": re.compile(r"settings\.json|\.mcp\.json|CLAUDE\.md|AGENTS\.md|hooks\.json"),
    "command-line option": re.compile(r"(?<![\w-])--[a-z][a-z-]+"),
}


@pytest.mark.parametrize("path", TEXT_FILES, ids=lambda p: str(p.relative_to(PLUGIN_DIR)))
def test_plugin_text_meets_directory_text_rules(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    found = {name: rx.findall(text) for name, rx in PATTERNS.items() if rx.search(text)}
    assert not found, f"text the directory check refuses: {found}"
