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
