#!/bin/bash
cd "$(dirname "$0")"
# cooldown: WAF rejection at 05:57, wait until 06:40 (43 min) before resubmitting
now=$(date +%s); target=$(date -d "06:40" +%s)
if [ "$now" -lt "$target" ]; then sleep $((target - now)); fi
before=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
gflow video edit plates/D03.mp4 "2D Japanese anime style, cel shaded with bold black outlines and flat colors, dynamic low-angle action shot: a ninja in dark blue sprints in swinging his sword down in a powerful slash while a second ninja in dark gray narrowly dodges with a fast evasive roll, intense anime battle with speed lines and impact effects, sakuga animation quality, village training ground, daytime" --model omni-1.2-flash --resolution 720p --aspect 16:9 --out-file results/v2v_D03_r4.mp4 --json --max-credits 50 > results/r4.json 2> results/r4.err
after=$(gflow credits list --json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_credits',0))" 2>/dev/null)
echo "round4 done rc=$? credits $before -> $after at $(date +%H:%M)"
