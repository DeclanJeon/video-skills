"""DES-46 B4: sequential V2V submission of the 4 experiment plates with credit logging."""
import json, subprocess, time
from pathlib import Path

B4 = Path(__file__).resolve().parent
MODEL = "omni-1.2-flash"
CUTS = [
    ("B4-WALK", "A man in a navy jacket and gray trousers walks steadily from left to right across an empty concrete plaza, overcast daylight, documentary style, static wide shot"),
    ("B4-JUMP", "A person in dark athletic wear jumps straight up into the air in the middle of an empty gym floor, knees tucking at the apex, then lands back on the floor, static wide shot, bright even lighting"),
    ("B4-FIGHT", "Two swordsmen in medieval training gear duel in a stone courtyard: the swordsman on the left raises his sword high and strikes down, the swordsman on the right recoils backward from the impact, static wide shot, daylight"),
    ("B4-WOLF", "A gray wolf trots from left to right across a snowy forest clearing, static wide shot, overcast winter daylight, realistic fur"),
]

def credits():
    try:
        out = subprocess.run(["gflow", "credits", "list", "--json"], capture_output=True, text=True, timeout=60)
        d = json.loads(out.stdout)
        return d.get("total_credits")
    except Exception:
        return None

def submit(cut, prompt):
    out_file = B4 / "results" / f"v2v_{cut}.mp4"
    cmd = ["gflow", "video", "edit", str(B4 / "plates" / f"{cut}.mp4"), prompt,
           "--model", MODEL, "--resolution", "720p", "--aspect", "16:9",
           "--out-file", str(out_file), "--json", "--max-credits", "50"]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    return {"rc": p.returncode, "stdout_tail": p.stdout[-600:], "stderr_tail": p.stderr[-600:],
            "elapsed_s": round(time.time() - t0, 1), "out_exists": out_file.is_file(),
            "out_bytes": out_file.stat().st_size if out_file.is_file() else 0}

log = {"model": MODEL, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "cuts": []}
for i, (cut, prompt) in enumerate(CUTS):
    entry = {"cut": cut, "prompt": prompt, "credits_before": credits()}
    r = submit(cut, prompt)
    entry.update(r)
    if r["rc"] != 0 and "Unexpected error" in (r["stdout_tail"] + r["stderr_tail"]):
        time.sleep(60)  # DES-35 §16: transient profile contention — one retry
        entry["retry"] = submit(cut, prompt)
    entry["credits_after"] = credits()
    log["cuts"].append(entry)
    (B4 / "results" / "b4_log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
    if i < len(CUTS) - 1:
        time.sleep(120)  # profile spacing (DES-35), shortened: single-session experiment
log["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
(B4 / "results" / "b4_log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
print("B4 done")
