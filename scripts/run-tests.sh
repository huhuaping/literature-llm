#!/usr/bin/env bash
# Run all literature-llm unit tests
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$REPO_ROOT/.uv-cache}"
exec uv run python -m unittest discover -s tests -v
