"""Documentation checks: READMEs, licenses and relative links."""

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIRS = sorted(path for path in (REPO_ROOT / "plugins").iterdir() if path.is_dir())
DOC_DIRS = [REPO_ROOT, *PLUGIN_DIRS]
README_FILES = sorted(
    path
    for path in REPO_ROOT.rglob("README.md")
    if not any(part.startswith(".") for part in path.relative_to(REPO_ROOT).parts)
)
FENCE_RE = re.compile(r"^```.*?^```[ \t]*$", re.MULTILINE | re.DOTALL)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
MIN_PLUGIN_README_WORDS = 40


def doc_id(path: Path) -> str:
    return str(path.relative_to(REPO_ROOT)) or "."


def prose(text: str) -> str:
    """Return the text outside fenced code blocks."""
    return FENCE_RE.sub("", text)


def test_readmes_are_discovered() -> None:
    assert README_FILES


@pytest.mark.parametrize("directory", DOC_DIRS, ids=doc_id)
def test_readme_and_license_exist(directory: Path) -> None:
    assert (directory / "README.md").is_file()
    assert (directory / "LICENSE").is_file()


@pytest.mark.parametrize("directory", PLUGIN_DIRS, ids=doc_id)
def test_plugin_readme_has_enough_words(directory: Path) -> None:
    words = prose((directory / "README.md").read_text(encoding="utf-8")).split()
    assert len(words) >= MIN_PLUGIN_README_WORDS, f"only {len(words)} words outside code blocks"


def test_licenses_are_identical_mit() -> None:
    root_license = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in root_license
    assert "Stephano Portella" in root_license
    for directory in PLUGIN_DIRS:
        assert (directory / "LICENSE").read_text(encoding="utf-8") == root_license, doc_id(directory)


@pytest.mark.parametrize("path", README_FILES, ids=doc_id)
def test_readme_has_no_unreplaced_markers(path: Path) -> None:
    assert "<<" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", README_FILES, ids=doc_id)
def test_readme_relative_links_exist(path: Path) -> None:
    broken = []
    for target in LINK_RE.findall(prose(path.read_text(encoding="utf-8"))):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE) or target.startswith("#"):
            continue
        relative = target.split("#", 1)[0]
        if relative and not (path.parent / relative).exists():
            broken.append(target)
    assert not broken, f"broken relative links: {broken}"


REPO_URL_PREFIX = "https://github.com/iostephano/ios-claude-plugins/blob/main/"


@pytest.mark.parametrize("plugin_dir", PLUGIN_DIRS, ids=doc_id)
def test_plugin_readme_links_work_outside_the_repo(plugin_dir: Path) -> None:
    """The directory shows the plugin README on its own, so links must not leave the plugin folder."""
    readme = plugin_dir / "README.md"
    bad = []
    for target in LINK_RE.findall(prose(readme.read_text(encoding="utf-8"))):
        if target.startswith(REPO_URL_PREFIX):
            if not (REPO_ROOT / target[len(REPO_URL_PREFIX):].split("#", 1)[0]).exists():
                bad.append(target)
        elif not re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE) and not target.startswith("#"):
            resolved = (plugin_dir / target.split("#", 1)[0]).resolve()
            if plugin_dir.resolve() not in (resolved, *resolved.parents):
                bad.append(target)
    assert not bad, f"links that break outside the repository: {bad}"


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_ICON_BYTES = 2 * 1024 * 1024


@pytest.mark.parametrize("plugin_dir", PLUGIN_DIRS, ids=doc_id)
def test_plugin_icon_meets_directory_rules(plugin_dir: Path) -> None:
    icon = plugin_dir / ".claude-plugin" / "icon.png"
    assert icon.is_file(), f"missing {doc_id(icon)}"
    data = icon.read_bytes()
    assert data[:8] == PNG_SIGNATURE, "icon is not a PNG file"
    assert data[12:16] == b"IHDR", "PNG has no IHDR chunk"
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    assert width == height, f"icon is not square: {width}x{height}"
    assert 512 <= width <= 2048, f"icon side {width}px is outside 512-2048"
    assert len(data) < MAX_ICON_BYTES, "icon is 2 MB or larger"
