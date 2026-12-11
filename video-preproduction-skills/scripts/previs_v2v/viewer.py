#!/usr/bin/env python3
"""Open the Three.js previs viewer for a cut (DES-50): scrub the plate scene, free-orbit around the shot camera.

  viewer.py --project ROOT --cut S01-C03            # uses the cut's CAM spec + extras sidecar
  viewer.py --spec CAM.json --shot SH01 [--extras CAM.extras.json]

Read-only for the project: the frame script is written to a temp dir, the server binds 127.0.0.1 only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from previs_v2v import frame_script, plate as plate_mod  # noqa: E402


def _cut_inputs(project: Path, cut: str) -> tuple[Path, str, Path | None]:
    import csv
    board = Path(project) / "04_board"
    with (board / "index.csv").open(newline="", encoding="utf-8-sig") as f:
        row = next((r for r in csv.DictReader(f) if r.get("cut") == cut), None)
    if row is None or not row.get("previs_ref"):
        raise SystemExit(f"{cut}: no previs_ref in 04_board/index.csv")
    spec = board / "previs" / "specs" / f"{row['previs_ref']}.json"
    extras = spec.with_name(f"{row['previs_ref']}.extras.json")
    return spec, cut, extras if extras.is_file() else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=Path)
    ap.add_argument("--cut")
    ap.add_argument("--spec", type=Path)
    ap.add_argument("--shot")
    ap.add_argument("--extras", type=Path)
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args(argv)
    if a.project and a.cut:
        spec, shot, extras = _cut_inputs(a.project, a.cut)
        shot = a.shot or shot
    elif a.spec and a.shot:
        spec, shot, extras = a.spec, a.shot, a.extras
    else:
        ap.error("give --project and --cut, or --spec and --shot")
    try:
        plate_mod.find_threejs()
        out = Path(tempfile.mkdtemp(prefix="previs-viewer-")) / "frame-script.json"
        script = frame_script.write_frame_script(spec, shot, out, extras)
    except (plate_mod.PlateRenderUnavailable, frame_script.FrameScriptError) as exc:
        print(json.dumps({"status": "BLOCKED", "message": str(exc)}), file=sys.stderr)
        return 3
    print(f"{shot}: {script['frames_n']} frames @ {script['fps']}fps  ->  http://127.0.0.1:{a.port}/   (Ctrl-C to stop)")
    return subprocess.call(["node", str(plate_mod._THREEJS / "server.mjs"), str(out), str(a.port)])


if __name__ == "__main__":
    sys.exit(main())
