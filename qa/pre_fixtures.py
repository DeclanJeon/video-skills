"""Build synthetic preproduction projects for DES-36 stage-gate tests."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
if str(PRE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PRE_SCRIPTS))

from cp2 import stage_gate  # noqa: E402

ORDER = stage_gate.PRE_STAGES


def _w(path: Path, text: str = "x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_qar_a(root: Path, qar: str) -> None:
    """Write qa/QAR-A.md pinned to the fixture animatic build + review hashes."""
    from cp2 import animatic_gate as ag  # noqa: PLC0415

    lb = ag.latest_build(root)
    review_path = root / "06_animatic/review.json"
    if lb is None or not review_path.is_file():
        _w(root / "qa/QAR-A.md", f"# QAR-A\nverdict: {qar}\nround: 1\nreviewer_mode: subagent\n")
        return
    _, _, build = lb
    _w(root / "qa/QAR-A.md", (
        "# QAR-A\n"
        f"verdict: {qar}\n"
        "round: 1\n"
        "reviewer_mode: subagent\n"
        f"build_sha256: {build.get('build_sha256')}\n"
        f"review_sha256: {ag.sha256_file(review_path)}\n"
        "residual_risk: none\n"
    ))


def write_animatic_fixture(root: Path) -> None:
    """Create hash-consistent synthetic 06_animatic artifacts that pass animatic_gate.evaluate."""
    from cp2 import animatic_gate as ag  # noqa: PLC0415
    from cp2 import ids as cp2_ids  # noqa: F401,PLC0415

    index_path = root / "04_board/index.csv"
    header_path = root / "04_board/index-header.json"
    header = json.loads(header_path.read_text(encoding="utf-8")) if header_path.is_file() else {}
    fps = 24
    rows = []
    if index_path.is_file():
        with index_path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
    base = root / "06_animatic/v01"
    frames_dir = base / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    video = base / "animatic.mp4"
    video.write_bytes(b"fixture-animatic-mp4")
    sheet_png = base / "review-sheet.png"
    sheet_png.write_bytes(b"fixture-review-sheet")
    cuts = []
    for row in rows:
        t_start = float(row.get("t_start") or 0)
        t_end = float(row.get("t_end") or 0)
        frame_in = round(t_start * fps)
        frame_out = round(t_end * fps)
        input_fields = {"row": {k: row.get(k, "") for k in sorted(row.keys())}, "panels": {},
                        "frame_in": frame_in, "frame_out": frame_out, "motion": {"source": "static", "text": ""}}
        cut = {
            "cut": row.get("cut", ""), "t_start_s": t_start, "t_end_s": t_end,
            "frames": max(1, frame_out - frame_in), "frame_in": frame_in, "frame_out": frame_out,
            "panel_ids": [], "multi_panel": False, "scene": "", "episode": "",
            "camera": row.get("camera", ""), "motion_source": "static", "transition_out": "",
            "emotion_id": "", "arc_shape": "", "beat_ref": "",
            "rendered_start_s": t_start, "rendered_end_s": t_end, "boundary_delta_ms": 0.0,
            "input_sha256": ag.cut_input_sha(input_fields), "input_fields": input_fields,
        }
        cuts.append(cut)
        (frames_dir / f"{cut['cut']}.png").write_bytes(b"fixture-frame-" + cut["cut"].encode())
    inputs = {
        "index_csv_sha256": ag.sha256_file(index_path) if index_path.is_file() else "",
        "index_header_sha256": ag.sha256_file(header_path) if header_path.is_file() else "",
        "panels": {}, "cam_artifacts": {}, "story_docs": {}, "sheets": {},
    }
    params = {"fps": str(fps), "width": 1920, "height": 1080, "aspect": "16:9", "audio_mode": "silent"}
    build = {
        "schema": ag.SCHEMA_BUILD, "version": 1, "created_at": "fixture",
        "fps": str(fps), "width": 1920, "height": 1080, "aspect": "16:9",
        "duration_s": sum(float(r.get("t_end") or 0) for r in rows),
        "audio_mode": "silent", "build_key": ag.compute_build_key(inputs, params),
        "video_sha256": ag.sha256_file(video), "inputs": inputs, "cuts": cuts,
        "sheet_refs": [], "findings": [],
    }
    build["build_sha256"] = ag.build_sha(build)
    (base / "build.json").write_text(json.dumps(build, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    frames_map = {c["cut"]: {"path": f"06_animatic/v01/frames/{c['cut']}.png",
                             "sha256": ag.sha256_file(frames_dir / f"{c['cut']}.png")} for c in cuts}
    sheet_data = {
        "schema": ag.SCHEMA_SHEET, "build_id": ag.build_id(1, build["build_sha256"]), "version": 1,
        "images": {
            "video": {"path": "06_animatic/v01/animatic.mp4", "sha256": ag.sha256_file(video)},
            "sheet": {"path": "06_animatic/v01/review-sheet.png", "sha256": ag.sha256_file(sheet_png)},
            "frames": frames_map,
        },
        "cells": [], "cuts": {c["cut"]: {"input_sha256": c["input_sha256"], "panel_ids": []} for c in cuts},
        "machine_checks": {},
    }
    (base / "review-sheet.json").write_text(json.dumps(sheet_data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    review = {
        "schema": ag.SCHEMA_REVIEW, "build_id": sheet_data["build_id"], "round": 1,
        "reviewer_mode": "subagent", "verdict": "PASS", "carry_unchanged": False,
        "silent_narrative_watched": True,
        "evidence": {"watched_video": True, "video_sha256": build["video_sha256"],
                     "sheet_sha256": ag.sha256_file(sheet_png),
                     "opened_frames": [c["cut"] for c in cuts]},
        "cuts": [
            {"cut": c["cut"], "input_sha256": c["input_sha256"], "verdict": "pass", "issue_target": "",
             "checks": {a: {"verdict": "pass", "note": "fixture"} for a in ag.AXES}}
            for c in cuts
        ],
    }
    (root / "06_animatic/review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_stage(root: Path, stage: str, *, runtime: float = 6.0, qar: str = "PASS", audio_path: str = "native") -> None:
    if stage == "P0":
        _w(root / "00_brief/index.json", json.dumps({"ready": True, "genre": "story"}))
        _w(root / "00_brief/BRF.md", "# BRF\n")
        _w(root / "00_brief/BOR.md", "# BOR\n")
        for i in (1, 2, 3):
            _w(root / f"00_brief/BMK-0{i}.md", "# BMK\n")
    elif stage == "P1":
        _w(root / "01_story/SYN.md", "# SYN\n\n## 로그라인\n\n세탁소 주인이 보증금 인상에 맞선다.\n")
        _w(root / "01_story/PLT.md", "# PLT\n\n## B01\n\nS01 / 도입 / 0-3 / 위기\n\n## B02\n\nS02 / 대치 / 3-6 / 결의\n")
        _w(root / "01_story/SCR.md", "# SCR\n\n## S01\n\n지문\n\n- D001: 못 버틴다니까.\n\n## S02\n\n지문\n\n- D002: 버틴 건 나야.\n\n"
           "```speech-timing\n" + json.dumps([{"ids": ["D001"], "start": 0, "end": 3, "text": "못 버틴다니까.", "lang": "ko"},
                                               {"ids": ["D002"], "start": 3, "end": 6, "text": "버틴 건 나야.", "lang": "ko"}], ensure_ascii=False) + "\n```\n")
    elif stage == "QA1":
        _w(root / "qa/QAR-1.md", f"# QAR-1\nverdict: {qar}\n")
    elif stage == "P2":
        _w(root / "02_bible/WLD.md", "# WLD\n")
        _w(root / "02_bible/CHR-01.md", "# CHR\n")
        _w(root / "02_bible/SND.md", "# SND\n")
        _w(root / "02_bible/bible-inventory.json", json.dumps({"screenplay": "SCR@v1", "entries": [{"entity": "주인", "kind": "CHR", "ref": "CHR-01@v1"}]}))
    elif stage == "DNT":
        body = "# DNT\n"
        for s in ("S01", "S02"):
            body += f"\n## {s}\n\n1. 장면 목표: 위기\n2. 서브텍스트: 체념\n3. 톤: 건조\n4. 블로킹: 정면\n5. 카메라 철학: 거리\n"
        _w(root / "03_conti/DNT.md", body)
    elif stage == "P3":
        _w(root / "03_conti/CNT.md", "# CNT\n")
        _w(root / "03_conti/CTY.md", "# CTY\n")
    elif stage == "P4":
        _w(root / "04_board/STB.md", "# STB\n")
        _w(root / "04_board/index-header.json", json.dumps({"runtime_s": runtime, "audio_path": audio_path, "production_tier": "studio_full"}))
        with (root / "04_board/index.csv").open("w", newline="", encoding="utf-8") as handle:
            w = csv.DictWriter(handle, fieldnames=["cut", "t_start", "t_end", "dialogue", "speakers_onscreen", "speakers_offscreen"])
            w.writeheader()
            w.writerow({"cut": "S01-C01", "t_start": "0", "t_end": str(runtime / 2), "dialogue": "D001", "speakers_onscreen": "CHR-01@v1", "speakers_offscreen": "none"})
            w.writerow({"cut": "S02-C01", "t_start": str(runtime / 2), "t_end": str(runtime), "dialogue": "D002", "speakers_onscreen": "CHR-01@v1", "speakers_offscreen": "none"})
    elif stage == "QA2":
        _w(root / "qa/QAR-2.md", f"# QAR-2\nverdict: {qar}\n")
    elif stage == "P5":
        _w(root / "05_sheet/SHT-01.png", "png")
    elif stage == "QA3":
        _w(root / "qa/QAR-3.md", f"# QAR-3\nverdict: {qar}\n")
    elif stage == "P5B_VOICE":
        _w(root / "04_board/voice-manifest.json", "{}")
    elif stage == "ANIM":
        write_animatic_fixture(root)
    elif stage == "QA-A":
        _write_qar_a(root, qar)
    elif stage == "P6":
        _w(root / "06_prompt/GEN.md", "# GEN\n")
        _w(root / "06_prompt/VPR-01.md", "# VPR\n")
    elif stage == "QA4":
        _w(root / "qa/QAR-4.md", f"# QAR-4\nverdict: {qar}\n")


def build(root: Path, upto: str, *, skip: tuple[str, ...] = (), register: bool = False, **kw) -> Path:
    """Create all stage artifacts through ``upto`` inclusive, except stages in ``skip``."""
    root.mkdir(parents=True, exist_ok=True)
    for stage in ORDER[: ORDER.index(upto) + 1]:
        if stage not in skip:
            write_stage(root, stage, **kw)
    if register:
        register_all(root)
    return root


def register_all(root: Path) -> None:
    """Register every ledger-addressable artifact file (stage lock bypassed)."""
    from cp2.ids import RefError, parse_ref  # noqa: PLC0415
    from cp2.ledger import Ledger  # noqa: PLC0415

    old = os.environ.get("CP2_STAGE_LOCK")
    os.environ["CP2_STAGE_LOCK"] = "off"
    try:
        book = Ledger.load(root)
        for sub in ("00_brief", "01_story", "02_bible", "03_conti", "04_board", "06_prompt"):
            d = root / sub
            if not d.is_dir():
                continue
            for p in sorted(d.glob("*.md")):
                try:
                    parse_ref(p.stem)
                except RefError:
                    continue
                if book.status(p.stem) == "missing":
                    book.register(p.stem, p.relative_to(root), 1, [])
    finally:
        if old is None:
            os.environ.pop("CP2_STAGE_LOCK", None)
        else:
            os.environ["CP2_STAGE_LOCK"] = old
