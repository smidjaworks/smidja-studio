#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  how many would survive?"
uv run pick-frames examples/input --unique --dry-run

step "2  one frame per run, the crispest of each"
uv run pick-frames examples/input --unique --pick sharpest -o examples/out/picked --force

step "3  group harder"
uv run pick-frames examples/input -t 10 --pick sharpest -o examples/out/loose --force

step "4  no grouping, just every fifth frame"
uv run pick-frames examples/input --every 5 -o examples/out/every --force

step "5  picking by hand"
# The page is a click-through, so the runner drives the HTTP endpoints it
# uses and keeps frames 0, 2, 3 and 15 by hand.
uv run pick-frames examples/input --ui --no-browser --port 31287 \
  -o examples/out/by-hand --force &
pid=$!
for _ in $(seq 1 100); do
  curl -sf http://127.0.0.1:31287/frames.json > /dev/null && break
  sleep 0.1
done
curl -sf -X POST http://127.0.0.1:31287/save \
  -H "Content-Type: application/json" -d '{"indices":[0,2,3,15]}'
echo
curl -sf -X POST http://127.0.0.1:31287/quit \
  -H "Content-Type: application/json" -d '{}' > /dev/null
wait $pid
