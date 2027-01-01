#!/bin/bash
# Renders the profile card and contribution graph. Locally it also commits and pushes them,
# like the daily workflow. Needs python3 with Pillow, and gh logged in when run locally.
# Usage: ./update.sh [--render-only]
set -e
cd "$(dirname "$0")"
export GITHUB_TOKEN="${GITHUB_TOKEN:-$(gh auth token)}"
python3 scripts/profile_card.py
python3 scripts/contrib_graph.py
python3 scripts/link_cards.py
[ "$1" = "--render-only" ] && exit 0

git add profile_*.svg graph_*.svg
git diff --cached --quiet && { echo "Cards unchanged."; exit 0; }
perl -pi -e 's/\?v=(\d+)/"?v=".($1+1)/ge' README.md
git add README.md
git commit -m "chore: update profile cards"
git push
