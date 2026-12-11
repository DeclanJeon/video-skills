#!/bin/bash
cd "$(dirname "$0")"
before=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
gflow video edit plates/FIGHT.mp4 "2D Japanese anime style, cel shaded with bold black outlines and flat colors: two shinobi spar in a village training ground at daytime — the ninja on the left raises his sword high and strikes down, the ninja on the right recoils backward from the impact, dynamic anime action with speed lines, static wide shot" --model omni-1.2-flash --resolution 720p --aspect 16:9 --out-file results/v2v_FIGHT_r2.mp4 --json --max-credits 50 > results/r2.json 2> results/r2.err
after=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
echo "round2 done credits $before -> $after"
