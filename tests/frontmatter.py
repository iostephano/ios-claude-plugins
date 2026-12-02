"""Frontmatter parser shared by the agent and skill contract tests."""

from pathlib import Path
from typing import Any

import yaml


def parse_frontmatter(path: Path) -> tuple[dict[str, Any], str]:
    """Split a Markdown file into its frontmatter keys and its body.

    The frontmatter must start on line 1 with `---` and end with a line `---`.
    The block in between is parsed with `yaml.safe_load` and must be a mapping.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        raise ValueError(f"{path.name}: frontmatter must start on line 1 with ---")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError(f"{path.name}: frontmatter is not closed with ---") from exc

    fields = yaml.safe_load("\n".join(lines[1:end]))
    if not isinstance(fields, dict):
        raise ValueError(f"{path.name}: frontmatter is not a YAML mapping")
    body = "\n".join(lines[end + 1 :])
    return fields, body
