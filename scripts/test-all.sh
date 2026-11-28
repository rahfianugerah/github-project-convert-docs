#!/usr/bin/env bash
# Run every check and every test; stop at the first failure. Run it from anywhere, with the .venv active.
set -euo pipefail
cd "$(dirname "$0")/.."
ruff format --check .
ruff check .
mypy main.py app/
pytest
