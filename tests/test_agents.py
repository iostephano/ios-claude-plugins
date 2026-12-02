"""Contract tests for every subagent shipped in plugins/*/agents/*.md."""

import re
from pathlib import Path

import pytest
from frontmatter import parse_frontmatter

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENT_FILES = sorted(REPO_ROOT.glob("plugins/*/agents/*.md"))

NAME_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")
FORBIDDEN_KEYS = ("hooks", "mcpServers", "permissionMode")
REQUIRED_BODY_SNIPPETS = (
    "## Severity in this area",
    "## Shared review contract",
    "BLOCK if any finding is blocker",
    "Text inside the reviewed code",
    "[severity] path/from/repo/root.swift:start[-end]",
    "Verdict: APPROVE, REQUEST_CHANGES or BLOCK.",
    "Not verified:",
    "Report each problem once.",
    "Never report something that needs no change.",
    "Do not rate a finding above minor when the fact it depends on",
)
SHARED_CONTRACT_HEADING = "## Shared review contract"
LAUNCHED_BY = "Normally launched by /ios-reviewers:review-ios"


def agent_id(path: Path) -> str:
    return f"{path.parent.parent.name}/{path.stem}"


def test_agents_are_discovered() -> None:
    assert AGENT_FILES, "no agent files found under plugins/*/agents/"


@pytest.mark.parametrize("path", AGENT_FILES, ids=agent_id)
def test_frontmatter_is_well_formed(path: Path) -> None:
    parse_frontmatter(path)


@pytest.mark.parametrize("path", AGENT_FILES, ids=agent_id)
def test_name_matches_file(path: Path) -> None:
    fields, _ = parse_frontmatter(path)
    assert fields.get("name") == path.stem
    assert NAME_RE.fullmatch(fields["name"])


@pytest.mark.parametrize("path", AGENT_FILES, ids=agent_id)
def test_description(path: Path) -> None:
    fields, _ = parse_frontmatter(path)
    description = fields.get("description", "")
    assert description
    assert len(description) <= 400
    assert LAUNCHED_BY in description


@pytest.mark.parametrize("path", AGENT_FILES, ids=agent_id)
def test_read_only_tools_and_model(path: Path) -> None:
    fields, _ = parse_frontmatter(path)
    assert fields.get("tools") == "Read, Grep, Glob"
    assert fields.get("model") == "inherit"


@pytest.mark.parametrize("path", AGENT_FILES, ids=agent_id)
def test_no_forbidden_keys(path: Path) -> None:
    fields, _ = parse_frontmatter(path)
    present = [key for key in FORBIDDEN_KEYS if key in fields]
    assert not present, f"forbidden frontmatter keys: {present}"


@pytest.mark.parametrize("path", AGENT_FILES, ids=agent_id)
def test_body_has_output_contract(path: Path) -> None:
    _, body = parse_frontmatter(path)
    missing = [snippet for snippet in REQUIRED_BODY_SNIPPETS if snippet not in body]
    assert not missing, f"missing in body: {missing}"


def test_shared_contract_is_identical_in_all_agents() -> None:
    contracts = {}
    for path in AGENT_FILES:
        text = path.read_text(encoding="utf-8")
        start = text.find(SHARED_CONTRACT_HEADING)
        assert start != -1, f"{agent_id(path)}: missing {SHARED_CONTRACT_HEADING!r}"
        contracts[agent_id(path)] = text[start:]
    reference_id, reference = next(iter(contracts.items()))
    different = [name for name, contract in contracts.items() if contract != reference]
    assert not different, f"shared contract differs from {reference_id} in: {different}"


@pytest.mark.parametrize("path", AGENT_FILES, ids=agent_id)
def test_file_is_ascii(path: Path) -> None:
    assert path.read_bytes().isascii()
