#!/usr/bin/env python3
"""career: the one command behind every career-intelligence skill.

  career status [--session-start]    setup check, open jobs, next steps
  career init [path]                 make a folder a workspace (default: here)
  career save "<what changed>"       rebuild the index, commit, sync, push
  career merge <ref>                 merge a work branch into this one (used by career-sync)
  career next-id <YYYY>              next free job ID
  career index [--check]             rebuild (or check) the generated READMEs and jobs/index.json
  career renumber <job folder>       give a job a new ID
  career migrate [--write]           upgrade older data (dry run by default)
  career format [--write|--check]    give every job file the same layout
  career verify-cv <job folder>      check a CV against the work history
  career export-cv <job folder> ...  CV to PDF with page previews (verifies first)
  career show <job> [section]        one job in the terminal (Decision Card, scores)
  career ui [--port N] [--no-open]   local web dashboard
  career setup-pdf                   install the PDF tools (once per machine)
  career install-cli                 put `career` on your own terminal's PATH
  career root                        print the data root
  career paths                       print the plugin, templates and data paths

Before any command, --data <folder> names the data root (like $CAREER_INTELLIGENCE_DATA).

Without `career` on PATH (see install-cli), run: python3 <plugin root>/scripts/career.py
"""

from __future__ import annotations


import os
import runpy
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

COMMANDS = {
    "status": "doctor.py",
    "doctor": "doctor.py",
    "init": "init.py",
    "save": "save.py",
    "merge": "merge_branch.py",
    "next-id": "next_job_id.py",
    "index": "build_index.py",
    "renumber": "renumber_job.py",
    "migrate": "migrate.py",
    "format": "format_docs.py",
    "export-cv": "export_cv.py",
    "verify-cv": "verify_cv.py",
    "root": "data_root.py",
    "show": "show.py",
    "install-cli": "install_cli.py",
    "ui": "ui.py",
}


def paths() -> int:
    from lib.paths import PLUGIN_ROOT, resolve_data_root

    print(f"plugin root: {PLUGIN_ROOT}")
    print(f"templates:   {PLUGIN_ROOT / 'templates'}")
    print(f"conventions: {PLUGIN_ROOT / 'references' / 'conventions.md'}")
    try:
        print(f"data root:   {resolve_data_root()}")
    except RuntimeError as error:
        print(f"data root:   none ({error})")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) > 1 and argv[0] == "--data":
        from lib.paths import DATA_ENV

        os.environ[DATA_ENV] = argv[1]
        argv = argv[2:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    command, args = argv[0], argv[1:]
    if command == "paths":
        return paths()
    if command == "setup-pdf":
        return subprocess.call(["bash", str(SCRIPTS / "setup-pdf.sh"), *args])
    script = COMMANDS.get(command)
    if not script:
        print(f"career: unknown command {command!r}. Run: career help", file=sys.stderr)
        return 2
    sys.argv = [str(SCRIPTS / script), *args]
    try:
        runpy.run_path(str(SCRIPTS / script), run_name="__main__")
    except SystemExit as done:
        code = done.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        print(code, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
