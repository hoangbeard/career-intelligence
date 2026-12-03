#!/usr/bin/env bash
# Installs the optional tools for `career export-cv`: a virtual environment
# with the locked packages from requirements-pdf.txt, and the Chromium build
# that Playwright uses to print the PDF.
#
# The environment goes to $CAREER_INTELLIGENCE_HOME/pdf-venv (default
# ~/.cache/career-intelligence/pdf-venv), outside the plugin folder, so plugin
# updates keep it. Set CAREER_INTELLIGENCE_VENV to choose another folder.
#
# Run once per machine (or cloud environment). Safe to run again.
# Needs Python 3.10+ and internet access (PyPI and the Playwright CDN).
set -euo pipefail

plugin="$(cd "$(dirname "$0")/.." && pwd)"
home="${CAREER_INTELLIGENCE_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/career-intelligence}"
venv="${CAREER_INTELLIGENCE_VENV:-$home/pdf-venv}"

if [[ ! -x "$venv/bin/python" ]]; then
  echo "==> creating $venv"
  mkdir -p "$(dirname "$venv")"
  python3 -m venv "$venv"
fi

echo "==> installing locked packages"
"$venv/bin/python" -m pip install --quiet --disable-pip-version-check --require-hashes -r "$plugin/requirements-pdf.txt"

echo "==> installing Chromium for Playwright"
if [[ "$(uname -s)" == "Linux" ]] && { [[ $(id -u) -eq 0 ]] || sudo -n true 2>/dev/null; }; then
  # Fresh Linux machines (cloud agents) also need Chromium's system libraries.
  "$venv/bin/python" -m playwright install --with-deps chromium
else
  "$venv/bin/python" -m playwright install chromium
fi

echo "Done. Export a CV with: career export-cv <job folder>"
