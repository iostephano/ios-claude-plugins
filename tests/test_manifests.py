"""Tests for the marketplace manifest and every plugin manifest it lists."""

import json
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
MARKETPLACE_PATH = REPO_ROOT / ".claude-plugin" / "marketplace.json"

NAME_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,62}[a-z0-9])?$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


MARKETPLACE = load_json(MARKETPLACE_PATH)
ENTRIES = MARKETPLACE.get("plugins") or []


def entry_id(entry: dict) -> str:
    return entry.get("name", "<unnamed>")


def plugin_manifest_path(entry: dict) -> Path:
    return REPO_ROOT / entry["source"] / ".claude-plugin" / "plugin.json"


def test_marketplace_top_level_fields() -> None:
    assert MARKETPLACE.get("name")
    assert MARKETPLACE.get("owner", {}).get("name")
    assert isinstance(MARKETPLACE.get("plugins"), list)
    assert MARKETPLACE["plugins"], "marketplace lists no plugins"


@pytest.mark.parametrize("entry", ENTRIES, ids=entry_id)
def test_entry_source_is_local_and_exists(entry: dict) -> None:
    source = entry["source"]
    assert source.startswith("./")
    assert ".." not in source
    assert (REPO_ROOT / source).is_dir()
    assert plugin_manifest_path(entry).is_file()


@pytest.mark.parametrize("entry", ENTRIES, ids=entry_id)
def test_entry_matches_plugin_manifest(entry: dict) -> None:
    plugin = load_json(plugin_manifest_path(entry))
    assert entry["name"] == plugin["name"]
    assert entry["description"] == plugin["description"]


@pytest.mark.parametrize("entry", ENTRIES, ids=entry_id)
def test_plugin_manifest_fields(entry: dict) -> None:
    plugin = load_json(plugin_manifest_path(entry))
    assert NAME_RE.fullmatch(plugin.get("name", ""))
    assert VERSION_RE.fullmatch(plugin.get("version", ""))
    assert plugin.get("description", "").strip()
    assert plugin.get("author", {}).get("name")
    assert plugin.get("license")
