#!/usr/bin/env bash
set -euo pipefail

export GIT_INDEX_FILE="$(mktemp -d)/index"
export GIT_AUTHOR_NAME="github-actions[bot]"
export GIT_AUTHOR_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME"
export GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"

git --work-tree=assets add --all
card_commit="$(git commit-tree "$(git write-tree)" -m "Draw the card")"
git push --force origin "$card_commit:refs/heads/output"
