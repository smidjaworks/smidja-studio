#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

# The later stages follow the pick stage's output, so a leftover run would
# change what the state shows. Start from nothing, every time.
rm -rf examples/out

step "one workbench session, four stages, driven over HTTP"
# The pages are a click-through, so the runner drives the HTTP endpoints
# they use: regroup the pick page, save a hand-picked set, key the
# background out of it, lay out and save a sheet, plan and save an
# animation.
uv run sprite-workbench examples/input --no-browser --port 31290 \
  -o examples/out --force &
pid=$!
for _ in $(seq 1 100); do
  curl -sf http://127.0.0.1:31290/state.json > /dev/null && break
  sleep 0.1
done

step "the chain, as the page first sees it"
curl -sf http://127.0.0.1:31290/state.json |
  python -c 'import json,sys
stages = json.load(sys.stdin)["stages"]
for name, info in stages.items():
    print("%-8s %3d frames  %s" % (name, info["count"], info["input"]))'

step "the pick page, regrouped at -t 10"
curl -sf -X POST http://127.0.0.1:31290/pick/group \
  -H "Content-Type: application/json" \
  -d '{"unique":true,"threshold":10,"compare":"last","scenes":false,"scene_threshold":0.25,"pick":"first"}' |
  python -c 'import json,sys
frames = json.load(sys.stdin)["frames"]
print("the 16 frames fall into %d runs" % (frames[-1]["group"] + 1))'

step "saving picks by hand: frames 0, 2, 3 and 15"
curl -sf -X POST http://127.0.0.1:31290/pick/save \
  -H "Content-Type: application/json" -d '{"indices":[0,2,3,15]}'
echo

step "the process page: white sampled off the border, soft 40, despill"
curl -sf "http://127.0.0.1:31290/process/thumb/0?w=64&soft=40&despill=true" \
  -D - -o /dev/null |
  python -c 'import sys
headers = dict(line.strip().split(": ", 1) for line in sys.stdin.read().splitlines() if ": " in line)
print("frame 0 keyed on %s, %d%% cleared" % (
    headers["x-key-color"], round(float(headers["x-cleared"]) * 100)))'
curl -sf -X POST http://127.0.0.1:31290/process/save \
  -H "Content-Type: application/json" -d '{"soft":40,"despill":true}' |
  python -c 'import json,sys
saved = json.load(sys.stdin)
print("saved %d cutouts, %d%% cleared overall" % (saved["written"], round(saved["cleared"] * 100)))'

step "the pack page: grid of two columns, 2px padding, trimmed"
knobs='{"mode":"grid","columns":2,"padding":2,"trim":true}'
curl -sf -X POST http://127.0.0.1:31290/pack/layout \
  -H "Content-Type: application/json" -d "$knobs" |
  python -c 'import json,sys
atlas = json.load(sys.stdin)
print("%d sprites, %dx%d, %d%% used" % (
    atlas["source"]["count"], atlas["sheet"]["width"],
    atlas["sheet"]["height"], round(atlas["occupancy"] * 100)))'
curl -sf -X POST http://127.0.0.1:31290/pack/save \
  -H "Content-Type: application/json" -d "$knobs" > /dev/null

step "the animate page: 8fps, the last frame held 400ms, frame 1 twice"
knobs='{"format":"gif","fps":8,"holds":["last=400"],"repeats":["1=2"]}'
curl -sf -X POST http://127.0.0.1:31290/animate/plan \
  -H "Content-Type: application/json" -d "$knobs" |
  python -c 'import json,sys
plan = json.load(sys.stdin)
print("%d frames, %dms" % (plan["played"], plan["total_ms"]))
for note in plan["notes"]:
    print(note)'
curl -sf -X POST http://127.0.0.1:31290/animate/save \
  -H "Content-Type: application/json" -d "$knobs" > /dev/null

curl -sf -X POST http://127.0.0.1:31290/quit \
  -H "Content-Type: application/json" -d '{}' > /dev/null
wait $pid
