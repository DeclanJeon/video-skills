#!/bin/bash
cd "$(dirname "$0")"
before=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
gflow video edit plates/AN01.mp4 "2D Japanese anime style, cel shaded with bold black outlines and flat colors: a young ninja in a dark blue shinobi outfit with a forehead protector performs a fast evasive roll across a village rooftop training ground, then rises into a ready stance, dynamic action scene, static wide shot, daytime" --model omni-1.2-flash --resolution 720p --aspect 16:9 --out-file results/v2v_AN01_r1.mp4 --json --max-credits 50 > results/r1.json 2> results/r1.err
after=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
echo "{\"before\": $before, \"after\": $after, \"rc\": $?}" > results/r1_credits.json
echo "round1 done rc=$? credits $before -> $after"
