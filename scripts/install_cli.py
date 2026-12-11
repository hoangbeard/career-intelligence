#!/usr/bin/env python3
"""Put a `career` command on your own PATH, for a normal terminal.

  career install-cli [--dir <folder>] [--force]
  career install-cli --uninstall [--dir <folder>]

Agents run the plugin's scripts by path. This command makes `career` work in
your own terminal (`career ui`, `career show 1`, `career status`). It writes a
small launcher to
~/.local/bin/career (or --dir). The launcher finds the newest installed copy of
the plugin each time it runs, so plugin updates need no reinstall.

The launcher runs $CAREER_INTELLIGENCE_PLUGIN if it is set. Otherwise it takes
the newest copy it finds in the Claude Code plugin cache, the plugins synced from
claude.ai, the Codex, Cursor and Oh My Pi plugin folders, or the copy that ran
this install. Not for Windows: there, run `python <plugin>/scripts/career.py`.
"""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

from lib.paths import PLUGIN_ROOT

MARK = "# career-intelligence launcher"
DEFAULT_DIR = Path.home() / ".local" / "bin"

LAUNCHER = '''#!/usr/bin/env python3
{mark} (written by `career install-cli`; remove with `career install-cli --uninstall`).
# Runs the newest installed career-intelligence plugin, so updates need no reinstall.
import glob, json, os, sys

FALLBACK = {fallback!r}


def version(root):
    try:
        with open(os.path.join(root, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            raw = json.load(f)["version"]
        return tuple(int(p) for p in raw.split("-")[0].split("."))
    except (OSError, ValueError, KeyError):
        return (-1,)


def stamp(root):
    try:
        return os.path.getmtime(os.path.join(root, ".claude-plugin", "plugin.json"))
    except OSError:
        return 0.0


def candidates():
    home = os.path.expanduser("~")
    claude = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home, ".claude")
    patterns = [
        os.path.join(claude, "plugins", "cache", "*", "career-intelligence", "*"),
        os.path.join(claude, "plugins", "marketplaces", "career-intelligence"),
        # Added on claude.ai: synced/<account>/career-intelligence~<n>
        os.path.join(claude, "plugins", "synced", "*", "career-intelligence*"),
        os.path.join(home, ".codex", "plugins", "**", "career-intelligence*"),
        os.path.join(home, ".cursor", "plugins", "**", "career-intelligence*"),
        # Oh My Pi: <name>___<marketplace>___<version> under the default or a profile folder
        os.path.join(home, ".omp", "plugins", "cache", "plugins", "career-intelligence___*"),
        os.path.join(home, ".omp", "profiles", "*", "plugins", "cache", "plugins", "career-intelligence___*"),
    ]
    found = []
    for pattern in patterns:
        found += glob.glob(pattern, recursive=True)
    found.append(FALLBACK)
    return [p for p in found if os.path.isfile(os.path.join(p, "scripts", "career.py"))]


override = os.environ.get("CAREER_INTELLIGENCE_PLUGIN", "").strip()
if override:
    root = os.path.expanduser(override)
else:
    roots = candidates()
    if not roots:
        sys.exit("career: the career-intelligence plugin is not installed (or set CAREER_INTELLIGENCE_PLUGIN to its folder)")
    # Newest install first, not highest number: the public releases restart at 1.0.0,
    # so a leftover 3.x copy in a cache must not outrank a fresh 1.x one.
    root = max(roots, key=lambda p: (stamp(p), version(p)))
script = os.path.join(root, "scripts", "career.py")
os.execv(sys.executable, [sys.executable, script, *sys.argv[1:]])
'''


def option(argv: list[str], name: str) -> str | None:
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return None


def on_path(directory: Path) -> bool:
    entries = [Path(p).expanduser().resolve() for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    return directory.resolve() in entries


def main(argv: list[str]) -> int:
    if os.name == "nt":
        print(f"install-cli: not supported on Windows. Run: python {PLUGIN_ROOT / 'scripts' / 'career.py'} <command>", file=sys.stderr)
        return 1
    directory = Path(option(argv, "--dir") or DEFAULT_DIR).expanduser()
    target = directory / "career"
    ours = target.is_file() and MARK in target.read_text(encoding="utf-8", errors="replace")

    if "--uninstall" in argv:
        if not target.exists():
            print(f"Nothing to remove: {target} does not exist.")
            return 0
        if not ours:
            print(f"install-cli: {target} was not written by career-intelligence; left as is.", file=sys.stderr)
            return 1
        target.unlink()
        print(f"Removed {target}.")
        return 0

    if (target.exists() or target.is_symlink()) and not ours and "--force" not in argv:
        print(f"install-cli: {target} already exists and is not ours. Use --force to replace it, or --dir <folder>.", file=sys.stderr)
        return 1
    directory.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        target.unlink()
    target.write_text(LAUNCHER.format(mark=MARK, fallback=str(PLUGIN_ROOT)), encoding="utf-8")
    target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"{'Updated' if ours else 'Installed'} {target}")
    print("It runs the newest installed plugin, so plugin updates need no reinstall.")
    if on_path(directory):
        print("Try it in a new terminal, inside your workspace: career ui")
    else:
        shell = Path(os.environ.get("SHELL", "")).name
        rc = {"zsh": "~/.zshrc", "bash": "~/.bashrc", "fish": "~/.config/fish/config.fish"}.get(shell, "your shell's startup file")
        line = f"fish_add_path {directory}" if shell == "fish" else f'export PATH="{directory}:$PATH"'
        print(f"\n{directory} is not on your PATH. Add this line to {rc}, then open a new terminal:\n  {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
