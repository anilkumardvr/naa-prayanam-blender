#!/usr/bin/env bash
# Saves what this run changed in the publication history. YouTube and Instagram runs can overlap, so only the changed entries are
# written into the newest file: neither run can wipe out what the other one recorded.
set -euo pipefail
NEW="$NP_PRIVATE_DIR/publications.json"; F=episodes/publications.json
[ -f "$NEW" ] || exit 0
OLD=$(mktemp); cp "$F" "$OLD" 2>/dev/null || echo '{}' > "$OLD"   # as it was when this run started
gh auth setup-git
git config user.name "$GITHUB_REPOSITORY_OWNER"; git config user.email "$GITHUB_REPOSITORY_OWNER@users.noreply.github.com"
for i in 1 2 3 4 5; do
  git fetch -q origin main && git reset -q --hard origin/main
  python scripts/merge_history.py "$OLD" "$NEW" "$F"
  git add "$F"
  if git diff --cached --quiet; then exit 0; fi
  git commit -qm "Update publication history"
  if git push -q origin HEAD:main; then exit 0; fi
  sleep $((i * 3))
done
echo "::error::The publication history could not be saved. Check the channel before this runs again."; exit 1
