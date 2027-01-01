#!/usr/bin/env bash
# Opens a "ready for approval" issue for a draft release, such as ep01-r9. GitHub then notifies the owner.
set -euo pipefail
TAG="$1"; R="$GITHUB_REPOSITORY"
[[ "$TAG" =~ ^([a-z][a-z0-9_]{1,40})-r[0-9]+$ ]] || { echo "bad release tag"; exit 1; }
ID="${BASH_REMATCH[1]}"; T=$(mktemp -d)
gh release download "$TAG" --repo "$R" --dir "$T" --pattern final.mp4 --pattern quality.json
if [ "$(jq -r .ok "$T/quality.json")" != true ]; then echo "::warning::$TAG failed its quality checks, so approval was not requested"; exit 0; fi
if [ ! -f "episodes/$ID.meta.yaml" ]; then echo "::error::episodes/$ID.meta.yaml (title and description) is missing"; exit 1; fi
CODE=$(sha256sum "$T/final.mp4" | cut -c1-12)
{
  echo "@${GITHUB_REPOSITORY_OWNER} this episode is ready."
  echo; echo "**1. Watch it:** [small copy, plays in the browser](https://github.com/$R/blob/media/$ID/review_final.mp4) or the full video in [Releases](https://github.com/$R/releases) under \`$TAG\`"
  if [ -f "episodes/thumbnails/$ID.jpg" ]; then echo; echo "<img src=\"https://raw.githubusercontent.com/$R/main/episodes/thumbnails/$ID.jpg\" width=\"220\" alt=\"Thumbnail\">"; fi
  echo; echo "**2. Check the text that goes with it**"; echo; echo '```yaml'; cat "episodes/$ID.meta.yaml"; echo '```'
  echo; echo "**3. Happy with everything? Copy this line into a comment:**"; echo; echo '```'; echo "APPROVE $ID $CODE"; echo '```'
  echo; echo "It is then uploaded by itself and goes public on YouTube and Instagram at the next free evening slot (\`config/publishing.yaml\`). Without that comment, nothing is published. To change something, write what in a comment instead."
} > "$T/body.md"
gh label create episode-approval --repo "$R" --color F7893F --description "Waiting for the owner's approval" 2>/dev/null || true
for n in $(gh issue list --repo "$R" --label episode-approval --state open --json number,title --jq ".[] | select(.title | startswith(\"$ID \")) | .number"); do
  gh issue close "$n" --repo "$R" --comment "Replaced by a newer version, \`$TAG\`."
done
gh issue create --repo "$R" --title "$ID is ready for your approval ($TAG)" --label episode-approval --body-file "$T/body.md"
