"""Contract tests for the ondevice-lab plugin: manifest settings and MCP declaration."""

import json
import re
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent.parent / "plugins" / "ondevice-lab"
MANIFEST = json.loads((PLUGIN_DIR / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
MCP = json.loads((PLUGIN_DIR / ".mcp.json").read_text(encoding="utf-8"))
SERVERS = MCP["mcpServers"]
PERSONAL_PATH_RE = re.compile(r"/Users/|/home/|C:\\\\Users")


def test_public_name_is_ondevice_lab() -> None:
    assert MANIFEST["name"] == "ondevice-lab"
    assert PLUGIN_DIR.name == "ondevice-lab"


def test_display_name_names_the_author() -> None:
    assert "Stephano Portella" in MANIFEST["displayName"]


def test_ml_python_setting_is_declared_and_optional() -> None:
    setting = MANIFEST["userConfig"]["ml_python"]
    assert setting["type"] == "file"
    assert setting["title"].strip()
    assert setting["description"].strip()
    assert setting.get("required") is False


def test_one_server_named_after_the_plugin() -> None:
    assert list(SERVERS) == ["ondevice-lab"]


def test_server_starts_through_uv_with_plugin_root() -> None:
    server = SERVERS["ondevice-lab"]
    assert server["command"] == "uv"
    assert any("${CLAUDE_PLUGIN_ROOT}" in arg for arg in server["args"])
    assert "--frozen" in server["args"], "the locked dependencies must be used as they are"


def test_server_environment_lives_outside_the_plugin_folder() -> None:
    env = SERVERS["ondevice-lab"]["env"]
    assert env["UV_PROJECT_ENVIRONMENT"].startswith("${CLAUDE_PLUGIN_DATA}/")
    assert env["PYTHONPATH"] == "${CLAUDE_PLUGIN_ROOT}/server"


def test_server_receives_the_ml_python_setting() -> None:
    env = SERVERS["ondevice-lab"]["env"]
    assert env["ONDEVICE_LAB_ML_PYTHON"] == "${user_config.ml_python}"


def test_mcp_file_has_no_personal_paths_or_secrets() -> None:
    text = json.dumps(MCP)
    assert not PERSONAL_PATH_RE.search(text)
    assert not re.search(r"(?i)(token|secret|password|api[_-]?key)", text)
