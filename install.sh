#!/usr/bin/env bash
# Install xici4399 + register this repo as a Mavis skill.
# Usage: ./install.sh

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> Installing xici4399 (editable mode) ..."
cd "$REPO_ROOT"
pip install -e .

echo "==> Running test suite ..."
python -m unittest discover -s tests 2>&1 | tail -5

echo "==> Registering as a Mavis skill ..."
mavis skill install "$REPO_ROOT"

echo ""
echo "✓ Done. xici4399 is now importable and the 4399 Mavis skill is active."
echo ""
echo "Quick test:"
echo "  python -c \"import xici4399; print('xici4399', xici4399.__version__)\""
echo "  python -m xici4399 version"
