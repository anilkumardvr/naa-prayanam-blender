#!/usr/bin/env bash
# push_media.sh <folder> <message>: add a folder to the `media` branch (recordings and review copies; no source code there).
set -euo pipefail
SRC=$1; MSG=$2; W=$(mktemp -d)
URL="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}"
if ! git clone -q --depth 1 --branch media "$URL" "$W" 2>/dev/null; then
  git init -q -b media "$W"; git -C "$W" remote add origin "$URL"
fi
cp -r "$SRC/." "$W/"
cd "$W"
git config user.name "$(printf '%s' "$GITHUB_REPOSITORY_OWNER")"; git config user.email "$GITHUB_REPOSITORY_OWNER@users.noreply.github.com"
git add -A -f
git diff --cached --quiet && { echo "nothing new"; exit 0; }
git commit -qm "$MSG"
for i in 1 2 3; do git push -q origin media && exit 0; sleep 5; git pull -q --rebase origin media || true; done
exit 1
