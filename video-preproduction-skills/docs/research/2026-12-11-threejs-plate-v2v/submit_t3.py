"""DES-50 §5: V2V transfer comparison of a Three.js plate vs the BoneDry B4-WALK control.

Same spec, same prompt, same model as B4-WALK (docs/research/2026-12-08-b4-motion-transfer).
2 runs approved by the user 2026-12-11 (camera reproduction is unstable, so 1 run would be luck).
"""
import json, subprocess, time
from pathlib import Path

R = Path(__file__).resolve().parent
MODEL = "omni-1.2-flash"
PLATE = R / "plate_threejs_B4-WALK.mp4"
PROMPT = ("A man in a navy jacket and gray trousers walks steadily from left to right across an empty "
          "concrete plaza, overcast daylight, documentary style, static wide shot")

def credits():
    try:
        out = subprocess.run(["gflow", "credits", "list", "--json"], capture_output=True, text=True, timeout=60)
        return json.loads(out.stdout).get("total_credits")
    except Exception:
        return None

def submit(tag):
    out_file = R / "results" / f"v2v_{tag}.mp4"
    cmd = ["gflow", "video", "edit", str(PLATE), PROMPT, "--model", MODEL, "--resolution", "720p",
           "--aspect", "16:9", "--out-file", str(out_file), "--json", "--max-credits", "30"]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    return {"rc": p.returncode, "stdout_tail": p.stdout[-600:], "stderr_tail": p.stderr[-600:],
            "elapsed_s": round(time.time() - t0, 1), "out_exists": out_file.is_file(),
            "out_bytes": out_file.stat().st_size if out_file.is_file() else 0}

log = {"model": MODEL, "plate": PLATE.name, "engine": "THREEJS", "control": "B4-WALK (BONEDRY, PASS, 15cr)",
       "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}
for i in (1, 2):
    entry = {"run": f"t{i}", "credits_before": credits()}
    r = submit(f"t{i}")
    entry.update(r)
    if r["rc"] != 0 and "Unexpected error" in (r["stdout_tail"] + r["stderr_tail"]):
        time.sleep(60)  # DES-35 §16: transient profile contention — one retry
        entry["retry"] = submit(f"t{i}")
    entry["credits_after"] = credits()
    log["runs"].append(entry)
    (R / "results" / "t3_log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
    print(f"t{i}: rc={r['rc']} bytes={r['out_bytes']} credits {entry['credits_before']} -> {entry['credits_after']}", flush=True)
    time.sleep(120)  # profile spacing (DES-35)
log["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
(R / "results" / "t3_log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
print("done")
