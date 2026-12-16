#!/usr/bin/env bash
set -euo pipefail

git add assets
if git diff --cached --quiet; then
  exit 0
fi
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git commit -m "Update the card"
git push
