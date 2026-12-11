"""Shared path helpers.

Two places matter:

- the plugin root: this repository, installed by the agent harness (Claude
  Code, Codex, Cursor). It holds skills, templates and scripts, never data.
- the workspace: the user's own private git repository. The file
  `.career-intelligence.json` at its top marks it. Its `data` field names the
  data root inside it ("." by default, so the data sits at the top).

Data root lookup: $CAREER_INTELLIGENCE_DATA, else the nearest workspace marker
from the current directory upwards, else a legacy private instance
(`.career-intelligence-instance` next to a `data/` folder).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = PLUGIN_ROOT  # older name, kept for scripts and tests
WORKSPACE_MARKER = ".career-intelligence.json"
LEGACY_INSTANCE_MARKER = ".career-intelligence-instance"
INSTANCE_MARKER = LEGACY_INSTANCE_MARKER  # older name
# Environment variables are read by literal name below: the plugin directory
# refuses a read whose name it cannot see, because it could be a credential.
DATA_ENV = "CAREER_INTELLIGENCE_DATA"
HOME_ENV = "CAREER_INTELLIGENCE_HOME"
WORKSPACE_FORMAT = 1


def tools_home(env: dict | None = None) -> Path:
    """Per-user folder for installed tools (the PDF virtual environment).
    Outside the plugin, because a plugin update replaces the plugin folder."""
    env = os.environ if env is None else env
    raw = (env.get("CAREER_INTELLIGENCE_HOME") or "").strip()
    if raw:
        return Path(raw).expanduser()
    cache = (env.get("XDG_CACHE_HOME") or "").strip()
    return (Path(cache) if cache else Path.home() / ".cache") / "career-intelligence"


def start_dir(env: dict | None = None) -> Path:
    """Where to start looking for a workspace: the project folder the harness
    opened (when it says so), else the current directory."""
    env = os.environ if env is None else env
    for value in (env.get("CLAUDE_PROJECT_DIR"), env.get("CURSOR_PROJECT_DIR")):
        if (value or "").strip():
            return Path(value)
    return Path.cwd()


def read_workspace_config(top: Path) -> dict:
    path = top / WORKSPACE_MARKER
    try:
        config = json.loads(path.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError as error:
        raise RuntimeError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(config, dict):
        raise RuntimeError(f"{path} must hold a JSON object")
    return config


def find_workspace(start: Path | None = None) -> tuple[Path, Path] | None:
    """(workspace top, data root) for the nearest workspace at or above start."""
    here = (start or start_dir()).resolve()
    for directory in (here, *here.parents):
        if (directory / WORKSPACE_MARKER).is_file():
            data = str(read_workspace_config(directory).get("data") or ".")
            return directory, (directory / data).resolve()
        if (directory / LEGACY_INSTANCE_MARKER).is_file() and (directory / "data").is_dir():
            return directory, (directory / "data").resolve()
    return None


def is_workspace(top: Path) -> bool:
    return (top / WORKSPACE_MARKER).is_file() or (top / LEGACY_INSTANCE_MARKER).is_file()


def is_instance(root: Path = PLUGIN_ROOT) -> bool:
    """True when root holds personal data (a workspace or a legacy instance)."""
    return is_workspace(root)


def resolve_data_root(env: dict | None = None, start: Path | None = None) -> Path:
    env = os.environ if env is None else env
    raw = (env.get("CAREER_INTELLIGENCE_DATA") or "").strip()
    if raw:
        root = Path(raw).expanduser()
        if not root.is_absolute():
            root = Path.cwd() / root
        if not root.is_dir():
            raise RuntimeError(f"Data root not found ({DATA_ENV} points to {root}).")
        # Real path, so it compares equal to what git reports (macOS: /var -> /private/var).
        return root.resolve()
    found = find_workspace(start or start_dir(env))
    if found and found[1].is_dir():
        return found[1]
    raise RuntimeError(
        "No career-intelligence workspace here (no .career-intelligence.json in this folder or above). "
        'Open your private career repo, or ask the agent to "set me up" to create one here.'
    )
