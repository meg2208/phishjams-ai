#!/usr/bin/env bash
# Installs the repo's git hooks by pointing core.hooksPath at scripts/git-hooks.
# Run once after cloning: ./scripts/install-hooks.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
git config core.hooksPath scripts/git-hooks
chmod +x scripts/git-hooks/* scripts/check.sh
echo "Git hooks installed (core.hooksPath=scripts/git-hooks)."
