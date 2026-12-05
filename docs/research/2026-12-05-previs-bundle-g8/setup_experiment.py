import csv, json, os, sys
from pathlib import Path
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parents[3]          # repository root
sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
os.environ["CP2_STAGE_LOCK"] = "off"
from cp2.ledger import Ledger

P = Path("/tmp/g8-exp/proj"); P.mkdir(parents=True)   # scratch project, outside the repository
TEAL, WOOD, ORANGE, JEANS, SKIN, HAIR, WIN = (38, 140, 140), (150, 105, 60), (235, 110, 20), (40, 70, 140), (235, 190, 160), (30, 25, 25), (200, 225, 245)

def room(w, h, person=None):
    im = Image.new("RGB", (w, h), TEAL); d = ImageDraw.Draw(im)
    d.rectangle([0, int(h * .62), w, h], fill=WOOD)
    for x in range(0, w, int(w / 10)): d.line([x, int(h * .62), x - int(w * .08), h], fill=(120, 80, 45), width=3)
    d.rectangle([int(w * .62), int(h * .12), int(w * .86), int(h * .46)], fill=WIN, outline=(240, 240, 240), width=8)
    d.rectangle([int(w * .08), int(h * .30), int(w * .22), int(h * .62)], fill=(110, 70, 40))
    if person: figure(d, *person)
    return im

def figure(d, cx, base, s):
    d.ellipse([cx - s * .09, base - s * .98, cx + s * .09, base - s * .78], fill=SKIN)
    d.pieslice([cx - s * .095, base - s * 1.0, cx + s * .095, base - s * .84], 180, 360, fill=HAIR)
    d.rectangle([cx - s * .12, base - s * .78, cx + s * .12, base - s * .42], fill=ORANGE)
    d.rectangle([cx - s * .20, base - s * .76, cx - s * .12, base - s * .44], fill=ORANGE)
    d.rectangle([cx + s * .12, base - s * .76, cx + s * .20, base - s * .44], fill=ORANGE)
    d.rectangle([cx - s * .11, base - s * .42, cx - s * .01, base], fill=JEANS)
    d.rectangle([cx + s * .01, base - s * .42, cx + s * .11, base], fill=JEANS)

(P / "05_sheet").mkdir()
room(1280, 720, person=(300, 560, 520)).save(P / "05_sheet/REF-S01-C01-panel.png")
loc = room(1280, 720); loc.save(P / "05_sheet/REF-LOC-01-view-front.png")
chr_im = Image.new("RGB", (768, 1024), (220, 220, 225)); figure(ImageDraw.Draw(chr_im), 384, 980, 900); chr_im.save(P / "05_sheet/REF-CHR-01-front.png")

board = P / "04_board"; (board / "previs/specs").mkdir(parents=True)
(board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9", "runtime_s": 10.0, "audio_path": "separate"}))
with (board / "index.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["cut", "render_mode", "previs_ref"]); w.writeheader()
    for cut in ("S01-C01", "S01-C02"): w.writerow({"cut": cut, "render_mode": "previs_v2v", "previs_ref": "CAM-01@v1"})
def shot(cid):
    return {"id": cid, "scene_id": "S01", "purpose": "g8 experiment", "duration_frames": 120, "subject_ids": ["CH01"], "motion_reason": "walk across the room",
            "subject_tracks": [{"subject_id": "CH01", "interpolation": "linear",
                                "keyframes": [{"frame": 0, "position": [-2.2, 0, 0]}, {"frame": 119, "position": [2.2, 0, 0]}]}],
            "camera": {"sensor_width_mm": 36, "lens_mm": 35, "clip_start_m": 0.1, "clip_end_m": 100, "roll_deg": 0, "clearance_radius_m": 0.2,
                       "interpolation": "linear", "keyframes": [{"frame": 0, "position": [0, -6, 1.5], "target": [0, 0, 1.0]},
                                                                {"frame": 119, "position": [0, -4.6, 1.5], "target": [0, 0, 1.0]}]}}
spec = {"schema_version": "camera-spatial-1.0", "version": "1.0", "artifact_id": "CAM01", "project_id": "g8", "fps": 24, "resolution": [1280, 720],
        "subjects": [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [-2.2, 0, 0], "color_rgba": [0.8, 0.8, 0.8, 1]}], "obstacles": [],
        "shots": [shot("S01-C01"), shot("S01-C02")]}
(board / "previs/specs/CAM-01@v1.json").write_text(json.dumps(spec))
(board / "previs/specs/CAM-01@v1.extras.json").write_text(json.dumps({"mannequins": {"CH01": {"facing_deg": "auto", "gait": True}}}))

book = Ledger.load(P)
elements = []
for ident, role, design in (("REF-S01-C01-panel", "start_continuity", "LOC-01@v1"), ("REF-CHR-01-front", "identity_ref", "CHR-01@v1"), ("REF-LOC-01-view-front", "location_ref", "LOC-01@v1")):
    book.register(ident, f"05_sheet/{ident}.png", 1, [])
    elements.append({"element": ident, "design": design, "delivery": "reference", "asset": f"{ident}@v1", "role": role,
                     "imports": {"start_continuity": ["pose"], "identity_ref": ["identity", "costume"], "location_ref": ["material"]}[role],
                     "excludes": {"start_continuity": [], "identity_ref": ["background"], "location_ref": []}[role]})
(P / "06_prompt").mkdir()
(P / "06_prompt/VPR-01.refplan.json").write_text(json.dumps({"gen": "GEN-01", "vpr": "VPR-01@v1", "elements": elements}))
cd = board / "previs/S01-C01"; cd.mkdir(parents=True)
(cd / "bundle-input.json").write_text(json.dumps({
    "cut": "S01-C01", "gen": "GEN-01", "refplan": "06_prompt/VPR-01.refplan.json",
    "subjects": [{"id": "CHR-01", "name": "the man in the orange jacket", "facing": "to the right of the frame", "action": "walks steadily from the left of the room to the right"}],
    "appearance": "a small teal room with a wooden floor and a bright window, soft daylight, flat illustrated look", "risk": [], "accepted_risk": None}))
(board / "previs/S01-C02").mkdir(parents=True)
(board / "previs/S01-C02/v2v_prompt.txt").write_text("keep camera exactly as in the source video, keep the walking figure's direction and position, no cuts, no added people")
print("ok", sorted(str(p.relative_to(P)) for p in P.rglob("*") if p.is_file())[:30])
