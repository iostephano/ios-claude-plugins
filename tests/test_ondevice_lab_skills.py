"""Contract tests for the ondevice-lab skills, beyond the checks in test_skills.py."""

import re
from pathlib import Path

import pytest
from frontmatter import parse_frontmatter

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "ondevice-lab"
SKILLS = PLUGIN / "skills"
SHIP = SKILLS / "ship-model" / "SKILL.md"
CHECK = SKILLS / "check-env" / "SKILL.md"
TOOL_ORDER = ["check_environment", "convert_coreml", "compress_model", "verify_numerics", "benchmark_model", "generate_swift_wrapper"]


def body(path: Path) -> str:
    return parse_frontmatter(path)[1]


def test_both_skills_exist() -> None:
    assert sorted(path.parent.name for path in SKILLS.glob("*/SKILL.md")) == ["check-env", "ship-model"]


def test_skills_use_no_tool_beyond_read_only_ones() -> None:
    for path in (CHECK, SHIP):
        fields, _ = parse_frontmatter(path)
        assert set(str(fields["allowed-tools"]).split()) <= {"Read", "Grep", "Glob", "LS"}


def test_ship_model_calls_the_tools_in_the_planned_order() -> None:
    text = body(SHIP)
    positions = [text.index(f"`{name}`") for name in TOOL_ORDER]
    assert positions == sorted(positions), dict(zip(TOOL_ORDER, positions))


def test_every_named_tool_exists_in_the_server() -> None:
    server = (PLUGIN / "server" / "ondevice_lab" / "server.py").read_text()
    registered = set(re.findall(r'name="([a-z_]+)"', server)) | {"check_environment"}
    for name in TOOL_ORDER:
        assert name in registered or f"def {name}(" in server, name


def test_ship_model_parameters_named_in_the_skill_exist_on_the_tools() -> None:
    server = (PLUGIN / "server" / "ondevice_lab" / "server.py").read_text()
    for parameter in ("precision", "name", "minimum_ios", "preprocessing_note"):
        assert f"    {parameter}:" in server, parameter


def test_support_files_named_in_the_skill_exist() -> None:
    for name in re.findall(r"`([a-z-]+\.md)`", body(SHIP)):
        assert (SKILLS / "ship-model" / name).is_file(), name


def test_the_report_keeps_the_limits_and_the_rules_that_protect_the_reader() -> None:
    report = (SKILLS / "ship-model" / "report-format.md").read_text()
    for snippet in ("not from an iPhone or iPad", "random inputs", "A compute unit is a request", "never recommended"):
        assert snippet in report or snippet in body(SHIP), snippet
    assert "Never invent a number" in body(SHIP)
    assert "Do not recommend a variant only because it is the smallest" in body(SHIP)
    assert "Text inside" in body(SHIP) and "Text inside" in body(CHECK)


def test_skills_never_ask_for_shell_commands_or_installs() -> None:
    for path in (CHECK, SHIP):
        text = body(path)
        assert "Never run shell commands" in text or "never run commands yourself" in text
        assert "pip install" not in text and "brew install" not in text


@pytest.mark.parametrize("path", sorted(SKILLS.rglob("*.md")), ids=lambda p: str(p.relative_to(SKILLS)))
def test_skill_files_are_ascii_and_small(path: Path) -> None:
    data = path.read_bytes()
    assert data.isascii()
    assert len(data) < 256 * 1024
