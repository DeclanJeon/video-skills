#!/bin/bash
cd "$(dirname "$0")"
before=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
gflow video edit plates/D05.mp4 "2D Japanese anime style, cel shaded with bold black outlines and flat colors, dynamic low-angle tracking shot: a ninja in dark blue does a fast evasive roll then sprints forward and slashes down his sword at a ninja in dark gray who reels back from the hit, while a third ninja in dark red charges in from the right side, intense anime melee battle with speed lines and impact flash, sakuga animation quality, village training ground, daytime" --model omni-1.2-flash --resolution 720p --aspect 16:9 --out-file results/v2v_D05_r6.mp4 --json --max-credits 50 > results/r6.json 2> results/r6.err
after=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
echo "round6 done rc=$? credits $before -> $after at $(date +%H:%M)"
