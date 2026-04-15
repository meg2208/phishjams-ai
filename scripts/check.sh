#!/usr/bin/env bash
# Runs the exact same checks as .github/workflows/ci.yml.
# If this script passes, CI should pass. If it fails, CI will fail.
# Run this before every commit/push. CI is not the place to find out you broke something.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

bold()  { printf "\033[1m%s\033[0m\n" "$*"; }
green() { printf "\033[32m%s\033[0m\n" "$*"; }
red()   { printf "\033[31m%s\033[0m\n" "$*"; }

# CI uses Node 20. Auto-load nvm and switch if available so pre-push hooks
# (which run in a clean shell) don't fail on whatever the system Node is.
if [ -s "${NVM_DIR:-$HOME/.nvm}/nvm.sh" ]; then
  # shellcheck disable=SC1091
  . "${NVM_DIR:-$HOME/.nvm}/nvm.sh"
  nvm use 20 >/dev/null 2>&1 || true
fi
NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
if [ "${NODE_MAJOR:-0}" -lt 20 ]; then
  red "Node >= 20 required (detected: $(node -v 2>/dev/null || echo none)). CI uses Node 20."
  red "Install with: nvm install 20 && nvm use 20"
  exit 1
fi

bold "=== backend: ruff check ==="
(cd backend && uv run ruff check .)

bold "=== backend: ruff format --check ==="
(cd backend && uv run ruff format --check .)

bold "=== backend: mypy ==="
(cd backend && uv run mypy phishjams)

bold "=== backend: pytest ==="
(cd backend && uv run pytest)

bold "=== frontend: lint ==="
(cd frontend && npm run lint -- --max-warnings 10)

bold "=== frontend: type check ==="
(cd frontend && npx tsc --noEmit)

bold "=== frontend: test ==="
(cd frontend && npm run test -- --run --passWithNoTests)

green "All checks passed."
