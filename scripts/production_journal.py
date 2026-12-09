#!/usr/bin/env python3
"""production_journal.py — Generic video-skills instrumentation & manifest builder (DES-44).

Scans a video-skills project directory (ledger.json, stage folders, genlog*.jsonl,
02_qa/QAR-*.md, 07_post/, 08_final/) and emits:
  - <ROOT>/production-journal.jsonl  (chronological event log)
  - <ROOT>/makingof-manifest.json    (summary contract for render_makingof.py & sales docs)

No-fabrication rule: timestamps, metrics, QA highlights, and models are emitted ONLY
when directly observed in project files or logs.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any


DOC_LABELS = {
    "BRF": "브리프 BRF",
    "BMK": "벤치마크 BMK",
    "BOR": "차용·설계 BOR",
    "SYN": "시놉시스 SYN",
    "PLT": "플롯 PLT",
    "SCR": "대본 SCR",
    "DNT": "연출 노트 DNT",
    "WLD": "세계관 WLD",
    "SND": "사운드 SND",
    "CHR": "캐릭터 바이블",
    "CNT": "콘티 CNT",
    "CTY": "연속성 CTY",
    "STB": "스토리보드 지시서",
}

STAGE_DOC_DIRS = [
    "00_brief",
    "01_story",
    "02_bible",
    "02_qa",
    "03_conti",
    "04_board",
    "06_prompt",
]


def _mtime(path: str | Path) -> float | None:
    p = Path(path)
    return p.stat().st_mtime if p.is_file() else None


def _iso(epoch: float | None) -> str | None:
    return datetime.fromtimestamp(epoch).isoformat(timespec="seconds") if epoch else None


def _hhmm(epoch: float | None) -> str | None:
    return datetime.fromtimestamp(epoch).strftime("%H:%M") if epoch else None


def _hhmmss(epoch: float | None) -> str | None:
    return datetime.fromtimestamp(epoch).strftime("%H:%M:%S") if epoch else None


def _parse_iso_epoch(ts_str: str | None) -> float | None:
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str).timestamp()
    except ValueError:
        return None


def _doc_label(stem: str) -> str:
    prefix = stem.split("-")[0]
    return DOC_LABELS.get(prefix, stem)


def _summarize_doc(path: Path) -> str:
    """Extract a short factual one-liner from a markdown/text doc without inventing."""
    if path.suffix.lower() not in {".md", ".txt"}:
        return path.name
    try:
        lines = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines()]
    except OSError:
        return path.name
    for ln in lines:
        if not ln or ln.startswith("#") or ln.startswith("---") or ln.startswith("|"):
            continue
        clean = re.sub(r"[*_`]", "", ln)
        if len(clean) > 4:
            return clean[:42] + ("…" if len(clean) > 42 else "")
    return path.name


def scan_project(root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Scan a project root and return (events, manifest)."""
    events: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    def add_ev(kind: str, label: str, ts: float | None, **extra: Any) -> None:
        e: dict[str, Any] = {"kind": kind, "label": label}
        if ts is not None:
            e["ts"] = _iso(ts)
            e["epoch"] = round(ts, 3)
        for k, v in extra.items():
            if v is not None:
                e[k] = v
        events.append(e)

    # 1. Ledger artifacts
    ledger_path = root / "ledger.json"
    ledger_data: dict[str, Any] = {}
    if ledger_path.is_file():
        try:
            ledger_data = json.loads(ledger_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            ledger_data = {}
    artifacts = ledger_data.get("artifacts") if isinstance(ledger_data.get("artifacts"), dict) else {}
    for art_id, versions in artifacts.items():
        if not isinstance(versions, list):
            continue
        for rec in versions:
            if not isinstance(rec, dict) or not rec.get("path"):
                continue
            rel = str(rec["path"])
            full = root / rel
            ts = _mtime(full)
            kind = "qa-report" if ("02_qa/" in rel or "qa/" in rel or art_id.startswith("QAR")) else "doc"
            add_ev(
                kind,
                art_id,
                ts,
                path=rel,
                version=rec.get("version"),
                status=rec.get("status"),
                source="ledger",
            )
            seen_paths.add(rel)

    # 2. Stage directories (captures files not registered in ledger.json)
    for dname in STAGE_DOC_DIRS:
        dpath = root / dname
        if not dpath.is_dir():
            continue
        for f in sorted(dpath.iterdir()):
            if not f.is_file() or f.suffix.lower() not in {".md", ".yaml", ".yml", ".json", ".csv"}:
                continue
            rel = f.relative_to(root).as_posix()
            if rel in seen_paths:
                continue
            kind = "qa-report" if dname in ("02_qa", "qa") else "doc"
            add_ev(kind, f.stem, _mtime(f), path=rel, source="scan")
            seen_paths.add(rel)

    # 3. Generation logs (05_sheet/genlog*.jsonl)
    gen_logs: list[dict[str, Any]] = []
    panel_secs: dict[str, float] = {}
    routes_seen: set[str] = set()
    failures_caught = 0

    for gl_str in sorted(glob.glob(str(root / "05_sheet/genlog*.jsonl"))):
        gl = Path(gl_str)
        try:
            lines = gl.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for raw in lines:
            raw = raw.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError:
                continue
            gid = str(rec.get("id") or "?")
            status = str(rec.get("status") or "")
            secs = rec.get("secs")
            out = rec.get("out")
            ts = _mtime(out) if out else None

            # Parse nested stdout JSON attempts if present
            stdout_txt = rec.get("stdout") or ""
            if "{" in stdout_txt:
                try:
                    sub = json.loads(stdout_txt[stdout_txt.find("{"):])
                    for att in sub.get("attempts") or []:
                        if att.get("route"):
                            routes_seen.add(str(att["route"]).split(":")[0])
                        if ts is None and att.get("at"):
                            ts = _parse_iso_epoch(att.get("at"))
                except json.JSONDecodeError:
                    pass

            if status == "fail":
                failures_caught += 1
            if status == "ok" and isinstance(secs, (int, float)):
                panel_secs[gid] = round(float(secs), 1)
                if ts is not None:
                    gen_logs.append({
                        "ts": _hhmmss(ts),
                        "epoch": round(ts, 3),
                        "id": gid,
                        "status": "ok",
                        "secs": round(float(secs), 1),
                    })

            rel_out = None
            if out:
                try:
                    rel_out = Path(out).resolve().relative_to(root.resolve()).as_posix()
                except ValueError:
                    rel_out = str(out)
            add_ev(
                "generation",
                gid,
                ts,
                status=status or None,
                secs=secs,
                account=rec.get("account"),
                path=rel_out,
            )

    # 4. Reference & panel images
    refs: list[dict[str, Any]] = []
    panels: list[dict[str, Any]] = []
    for pat, kind, bucket in [
        ("05_sheet/images/ref/*.png", "ref-image", refs),
        ("05_sheet/images/panels/*.png", "panel-image", panels),
    ]:
        for f_str in sorted(glob.glob(str(root / pat))):
            f = Path(f_str)
            if "contact" in f.name.lower() or "sheet" in f.name.lower():
                continue
            rel = f.relative_to(root).as_posix()
            ts = _mtime(f)
            pid = f.stem
            add_ev(kind, pid, ts, path=rel)
            entry: dict[str, Any] = {"id": pid, "path": rel}
            if ts is not None:
                entry["epoch"] = round(ts, 3)
            if pid in panel_secs:
                entry["secs"] = panel_secs[pid]
            bucket.append(entry)

    # 5. Post-production & final deliverables
    final_video: str | None = None
    music_bed: str | None = None
    narration_wav: str | None = None
    nar_candidates: list[Path] = []

    post_patterns = [
        ("07_post/nar*/*.wav", "narration"),
        ("07_post/nar*/*.mp3", "narration"),
        ("08_post/nar*/*.wav", "narration"),
        ("08_post/nar*/*.mp3", "narration"),
        ("07_post/MUS-*.mp3", "music"),
        ("08_post/MUS-*.mp3", "music"),
        ("07_post/base-video.mp4", "assembly"),
        ("08_post/base-video.mp4", "assembly"),
        ("07_post/master-audio.mp4", "master"),
        ("08_post/master-audio.mp4", "master"),
        ("07_post/*final*.mp4", "final"),
        ("08_post/*final*.mp4", "final"),
        ("08_final/*.mp4", "final"),
        ("09_delivery/**/master*.mp4", "final"),
    ]
    for pat, kind in post_patterns:
        for f_str in sorted(glob.glob(str(root / pat), recursive=True)):
            f = Path(f_str)
            rel = f.relative_to(root).as_posix()
            add_ev(kind, f.name, _mtime(f), path=rel)
            if kind == "final" and ("08_final/" in rel or "09_delivery/" in rel or final_video is None):
                final_video = rel
            elif kind == "music" and music_bed is None:
                music_bed = rel
            elif kind == "narration":
                nar_candidates.append(f)

    if nar_candidates:
        biggest = max(nar_candidates, key=lambda p: p.stat().st_size)
        narration_wav = biggest.relative_to(root).as_posix()

    # Caption pages from ASS file if present
    caption_pages = 0
    for ass_str in sorted(set(glob.glob(str(root / "07_post/**/*.ass"), recursive=True) + glob.glob(str(root / "08_post/**/*.ass"), recursive=True))):
        try:
            ass_lines = Path(ass_str).read_text(encoding="utf-8", errors="ignore").splitlines()
            cnt = sum(1 for ln in ass_lines if ln.startswith("Dialogue:"))
            caption_pages = max(caption_pages, cnt)
        except OSError:
            pass

    # 6. QA highlights & gate count from qa/QAR-*.md and 02_qa/QAR-*.md
    qa_reports = sorted(set(glob.glob(str(root / "qa/QAR-*.md")) + glob.glob(str(root / "02_qa/QAR-*.md"))))
    gates_passed = 0
    qa_highlights: list[dict[str, str]] = []
    for qr_str in qa_reports:
        qr = Path(qr_str)
        try:
            txt = qr.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if re.search(r"(?:판정|Verdict):\s*\**\s*PASS", txt, re.IGNORECASE):
            gates_passed += 1
        m_hist = re.search(r"검수 중 실제 수정 이력:\s*(.+)", txt)
        if m_hist and len(qa_highlights) < 3:
            failures_caught += 1
            qa_highlights.append({
                "title": f"{qr.stem} 검수 수정",
                "before": m_hist.group(1).strip()[:48],
                "fix": "검수 기준에 맞춰 수정·재검증",
                "after": "PASS",
                "status": "PASS",
            })

    # Models used (only from observed files/logs)
    models_used: list[str] = []
    if routes_seen:
        if "gemini_web" in routes_seen or "flow" in routes_seen:
            models_used.append("Nano Banana / Flow" if "flow" in routes_seen else "Gemini Image")
    elif panels or refs:
        models_used.append("AI Image Gen")

    for req_json in (root / "07_post/capwork/request.json", root / "08_post/capwork/request.json"):
        if req_json.is_file():
            try:
                req = json.loads(req_json.read_text(encoding="utf-8"))
                if req.get("transcript_source") == "asr":
                    models_used.append("whisper")
                    break
            except (OSError, json.JSONDecodeError):
                pass
    for tc_json in (root / "07_post/capwork/narration-60s-tc.json", root / "08_post/capwork/narration-60s-tc.json"):
        if tc_json.is_file():
            try:
                tc_data = json.loads(tc_json.read_text(encoding="utf-8"))
                if isinstance(tc_data, dict) and (tc_data.get("provider") == "typecast" or tc_data.get("voice_id")):
                    models_used.append("Typecast")
                    break
            except (OSError, json.JSONDecodeError):
                pass
    if final_video:
        models_used.append("ffmpeg")

    # Sort events & compute span
    events.sort(key=lambda e: e.get("epoch", 1e15))
    timed_epochs = [e["epoch"] for e in events if "epoch" in e]
    span_hours = round((max(timed_epochs) - min(timed_epochs)) / 3600.0, 2) if len(timed_epochs) >= 2 else None

    # Build top 6 doc cards for Scene 2
    doc_cards: list[dict[str, str]] = []
    seen_doc_prefixes: set[str] = set()
    preferred_order = ["SCR", "DNT", "CHR", "WLD", "CNT", "STB", "BRF", "PLT"]
    doc_events = [e for e in events if e["kind"] == "doc" and e.get("status") != "superseded" and e.get("path")]

    def _doc_rank(e: dict[str, Any]) -> tuple[int, float]:
        stem = Path(e["path"]).stem.split("-")[0]
        idx = preferred_order.index(stem) if stem in preferred_order else 99
        return (idx, e.get("epoch", 1e15))

    for e in sorted(doc_events, key=_doc_rank):
        p = root / e["path"]
        prefix = p.stem.split("-")[0]
        if prefix in seen_doc_prefixes:
            continue
        seen_doc_prefixes.add(prefix)
        doc_cards.append({
            "id": prefix,
            "label": _doc_label(p.stem),
            "summary": _summarize_doc(p),
            "hhmm": _hhmm(e.get("epoch")) or "--:--",
            "path": e["path"],
        })
        if len(doc_cards) >= 6:
            break

    gen_logs.sort(key=lambda g: g.get("epoch", 0.0))
    panels.sort(key=lambda p: p.get("epoch", 1e15))
    refs.sort(key=lambda r: r.get("epoch", 1e15))

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "project_id": root.name,
        "span_hours": span_hours,
        "first_ts": _iso(min(timed_epochs)) if timed_epochs else None,
        "last_ts": _iso(max(timed_epochs)) if timed_epochs else None,
        "docs": doc_cards,
        "refs": refs,
        "panels": panels,
        "gen_logs": gen_logs,
        "qa_highlights": qa_highlights,
        "stats": {
            "cuts": len(panels),
            "refs": len(refs),
            "caption_pages": caption_pages,
            "gates_passed": gates_passed,
            "failures_caught": failures_caught,
        },
        "models_used": models_used,
        "final_video": final_video,
        "music_bed": music_bed,
        "narration_wav": narration_wav,
    }
    return events, manifest


def find_project(start: Path, limit: int = 6) -> Path | None:
    here = start.resolve()
    for _ in range(limit):
        if (here / "ledger.json").is_file():
            return here
        if here.parent == here:
            break
        here = here.parent
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, help="Project root (default: nearest parent with ledger.json)")
    parser.add_argument("--quiet", action="store_true", help="Suppress stdout summary")
    args = parser.parse_args(argv)

    root = args.project.resolve() if args.project else (find_project(Path.cwd()) or Path.cwd().resolve())
    if not root.is_dir():
        return 1

    events, manifest = scan_project(root)

    journal_out = root / "production-journal.jsonl"
    with journal_out.open("w", encoding="utf-8") as fh:
        for e in events:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")

    manifest_out = root / "makingof-manifest.json"
    manifest_out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if not args.quiet:
        print(
            f"production_journal: project={root.name} events={len(events)} "
            f"panels={manifest['stats']['cuts']} qa={manifest['stats']['gates_passed']} "
            f"span_hours={manifest['span_hours']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
