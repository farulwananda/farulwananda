#!/bin/bash
# Renders the cards, puts the islands of this season on top, and commits and pushes what changed, as
# the daily workflow does. Needs python3 with the packages of scripts/requirements.txt, and gh logged
# in when run locally. The islands themselves come from scripts/hero.ts, by hand.
# Usage: ./update.sh [--render-only]
set -e
cd "$(dirname "$0")"
export GITHUB_TOKEN="${GITHUB_TOKEN:-$(gh auth token)}"
python3 scripts/profile_card.py
python3 scripts/contrib_graph.py
python3 scripts/link_cards.py
SEASON=$(cd scripts && python3 -c "from common import season, today; print(season(today()))")
perl -pi -e "s/hero-[a-z]+-/hero-$SEASON-/g" README.md
[ "$1" = "--render-only" ] && exit 0

git add profile_*.svg graph_*.svg assets/card-*.svg README.md
git diff --cached --quiet && { echo "Cards unchanged."; exit 0; }
# GitHub's image proxy caches by URL, so a new ?v= makes it fetch the new cards.
perl -pi -e 's/\?v=(\d+)/"?v=".($1+1)/ge' README.md
git add README.md
git commit -m "chore: update profile cards"
git push
