import csv, json, os, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]          # repository root
sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
os.environ["CP2_STAGE_LOCK"] = "off"
from cp2.ledger import Ledger
P = Path("/tmp/g8-exp/proj_x"); board = P / "board" if False else P / "04_board"
shutil.rmtree(board / "previs/S01-C01", ignore_errors=True)
for f in ("credit-estimate-v1.json",): (P / f).unlink(missing_ok=True)
for rul in (P / "00_brief").glob("RUL-*.md"): rul.unlink()
led = json.loads((P / "ledger.json").read_text()); led["artifacts"] = {k: v for k, v in led["artifacts"].items() if not k.startswith("RUL")}
(P / "ledger.json").write_text(json.dumps(led, indent=2))
CUTS = {"S01-C11": ("V1", "flat", 1.0), "S01-C12": ("V2", "flat", 1.0), "S01-C13": ("V3", "flat", 1.0), "S01-C14": ("M", "flat", 1.5), "S01-C15": ("D", "3d", 1.0)}
spec_path = board / "previs/specs/CAM-01@v1.json"; spec = json.loads(spec_path.read_text())
base = spec["shots"][0]; spec["shots"] = []
for cid in CUTS:
    s = json.loads(json.dumps(base)); s["id"] = cid; spec["shots"].append(s)
spec_path.write_text(json.dumps(spec))
with (board / "index.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["cut", "render_mode", "previs_ref"]); w.writeheader()
    for cid in CUTS: w.writerow({"cut": cid, "render_mode": "previs_v2v", "previs_ref": "CAM-01@v1"})
book = Ledger.load(P)
for name in ("REF-S01-C01-panel3d", "REF-LOC-01-view-front3d", "REF-CHR-01-front3d"):
    shutil.copy(f"/tmp/g8-exp/refs3d/{name}.png", P / "05_sheet" / f"{name}.png")
    book.register(name, f"05_sheet/{name}.png", 1, [])
def plan(kind):
    sfx = "3d" if kind == "3d" else ""
    els = []
    for ident, role, design, imp, exc in (("REF-S01-C01-panel", "start_continuity", "LOC-01@v1", ["pose"], []), ("REF-CHR-01-front", "identity_ref", "CHR-01@v1", ["identity", "costume"], ["background"]), ("REF-LOC-01-view-front", "location_ref", "LOC-01@v1", ["material"], [])):
        els.append({"element": ident, "design": design, "delivery": "reference", "asset": f"{ident}{sfx}@v1", "role": role, "imports": imp, "excludes": exc})
    return {"gen": "GEN-X", "elements": els}
(P / "06_prompt/VPR-flat.refplan.json").write_text(json.dumps(plan("flat")))
(P / "06_prompt/VPR-3d.refplan.json").write_text(json.dumps(plan("3d")))
inp_base = json.loads((Path("/tmp/g8-exp/proj/04_board/previs/S01-C01/bundle-input.json")).read_text())
for cid, (label, kind, gain) in CUTS.items():
    d = board / "previs" / cid; d.mkdir(parents=True)
    inp = dict(inp_base, cut=cid, refplan=f"06_prompt/VPR-{kind}.refplan.json", gen=f"GEN-{label}")
    if gain != 1.0: inp["magnitude_gain"] = gain
    (d / "bundle-input.json").write_text(json.dumps(inp))
print("cuts", list(CUTS))
