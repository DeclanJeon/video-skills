#!/bin/bash
cd "$(dirname "$0")"
before=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
gflow video edit plates/D01.mp4 "2D Japanese anime style, cel shaded with bold black outlines and flat colors, dynamic low-angle tracking shot: a young ninja in a dark blue shinobi outfit sprints across a village training ground swinging his sword in a wide aggressive slash, intense motion blur and speed lines, dramatic action sakuga animation, daytime" --model omni-1.2-flash --resolution 720p --aspect 16:9 --out-file results/v2v_D01_r3.mp4 --json --max-credits 50 > results/r3.json 2> results/r3.err
after=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
echo "round3 done credits $before -> $after"
