#!/bin/bash
# One-time local Git configuration for a clone of trading-encyclopedia.
# Safe to re-run: it never overwrites repository files (including .gitignore)
# and never handles tokens/passwords. Authentication is via your credential
# helper / `gh auth login` (see https://cli.github.com/).
set -euo pipefail
cd "$(dirname "$0")"
if ! git rev-parse --git-dir >/dev/null 2>&1; then
  git init
fi
git remote remove origin 2>/dev/null || true
git remote add origin https://github.com/sinamoosazadeh/trading-encyclopedia.git
echo "Origin set to https://github.com/sinamoosazadeh/trading-encyclopedia.git"
echo "Authenticate with: gh auth login   (never paste tokens into scripts)"
