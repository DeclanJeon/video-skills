#!/usr/bin/env python3
"""DES-89 Movie & Anime Review Mode (`R-REVIEW`) end-to-end execution CLI.

Pure non-generative local editing engine for film/anime critique, summary, and review shorts.
Reuses canonical postproduction engines (`scripts/post_engine_bridge.py`, `caption_design`,
`speech_align`) and enforces `RFU01-RFU10` (`scripts/review_fairuse_lint.py`) before render.

Pipeline:
  intake       -> 00_review/review-intake-v1.json (probe, hash, scene index, rights metadata)
  script-lint  -> 01_script/script-lint.json (15s cold-open, anti-beg CTA, spoiler & pace check)
  align        -> 02_audio/narration-aligned.json (VOICE_LOCKED forced/energy-weighted alignment)
  match-beats  -> 03_edit/review-edl-v1.json (non-linear slice + intercuts + DX_QUOTE windows)
  approve      -> records explicit human approval on 03_edit/review-edl-v1.json
  fairuse-lint -> 04_qa/fairuse-report.json (RFU01-RFU10 gate)
  render       -> 05_out/master_1080p.mp4 + timeline.edl (+ timeline.otio) + 04_qa/contact_sheet.jpg
  package      -> 05_out/packaging-pack-v1.json + PACKAGING.md + thumbnail_preview.jpg
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
POST_ROOT = ROOT / "video-postproduction-skills"
CAP_SCRIPTS = POST_ROOT / "caption-direction" / "scripts"
CAP_ASSETS = POST_ROOT / "caption-direction" / "assets"
for _p in (SCRIPTS_DIR, POST_ROOT, CAP_SCRIPTS, CAP_ASSETS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import build_ass  # noqa: E402
from caption_design.profiles import load_profile  # noqa: E402
from post_engine_bridge import (  # noqa: E402
    PROFILES,
    check_non_silent,
    dialogue_chain,
    encode_delivery,
    normalize_loudness,
    render_contact_sheet,
)
from postproduction import speech_align  # noqa: E402
import review_fairuse_lint as rfu  # noqa: E402

REVIEW_PROFILE_DIR = ROOT / "references" / "review-caption-profiles"
DEFAULT_PROFILE_BY_SUBMODE = {
    "review_summary": "longform-ko-review-hud.json",
    "review_critique": "longform-ko-review-dual.json",
    "review_shorts": "shorts-ko-review-impact.json",
}
DEFAULT_CANVAS_BY_SUBMODE = {
    "review_summary": (1920, 1080),
    "review_critique": (1920, 1080),
    "review_shorts": (1080, 1920),
}
DEFAULT_LUFS_BY_SUBMODE = {
    "review_summary": -14.0,
    "review_critique": -16.0,
    "review_shorts": -14.0,
}

FONT_CANDS = (
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
BEG_CTA_RE = re.compile(r"(구독|좋아요|알림\s*설정|subscribe|smash\s+that\s+like|hit\s+the\s+bell)", re.I)
GREETING_RE = re.compile(r"^\s*(안녕하세요|반갑습니다|여러분\s*안녕|welcome\s+back|hey\s+guys)", re.I)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_json(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for cand in FONT_CANDS:
        if Path(cand).is_file():
            try:
                return ImageFont.truetype(cand, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_cjk(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    if not text.strip():
        return []
    lines: list[str] = []
    for para in text.splitlines():
        cur = ""
        for ch in para:
            cand = cur + ch
            box = draw.textbbox((0, 0), cand, font=font)
            if cur and (box[2] - box[0]) > max_w:
                lines.append(cur.rstrip())
                cur = ch.lstrip()
            else:
                cur = cand
        if cur:
            lines.append(cur.rstrip())
    return lines


def _probe(path: Path) -> dict[str, Any]:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, timeout=30, check=True,
    )
    d = json.loads(r.stdout)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), {})
    fr = str(v.get("r_frame_rate") or "30/1")
    num, den = (fr.split("/") + ["1"])[:2]
    fps = round(float(num) / max(1.0, float(den)), 3) if float(den or 1) else 30.0
    dur = float(d.get("format", {}).get("duration") or v.get("duration") or a.get("duration") or 0.0)
    return {
        "duration_s": round(dur, 3),
        "width": int(v.get("width") or 0),
        "height": int(v.get("height") or 0),
        "fps": fps,
        "has_video": bool(v),
        "has_audio": bool(a),
        "sample_rate": int(a.get("sample_rate") or 0),
        "channels": int(a.get("channels") or 0),
    }


def _detect_scenes(video: Path, duration_s: float, threshold: float = 0.28) -> list[dict[str, float]]:
    r = subprocess.run(
        [
            "ffmpeg", "-v", "info", "-i", str(video), "-an",
            "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, timeout=180,
    )
    pts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)]
    cuts = [0.0]
    for t in pts:
        if 0.25 <= t < max(0.3, duration_s - 0.25) and (t - cuts[-1]) >= 0.35:
            cuts.append(round(t, 3))
    cuts.append(round(duration_s, 3))
    scenes: list[dict[str, float]] = []
    for i in range(len(cuts) - 1):
        s0, s1 = cuts[i], cuts[i + 1]
        if s1 - s0 >= 0.4:
            scenes.append({"scene_id": f"SC-{i+1:03d}", "start_s": s0, "end_s": s1, "duration_s": round(s1 - s0, 3)})
    if not scenes and duration_s > 0.4:
        # Subdivide flat-color or static sources into 3s addressable windows
        t = 0.0
        idx = 1
        while t + 0.4 < duration_s:
            t1 = min(duration_s, round(t + 3.0, 3))
            scenes.append({"scene_id": f"SC-{idx:03d}", "start_s": round(t, 3), "end_s": round(t1, 3), "duration_s": round(t1 - t, 3)})
            t = t1
            idx += 1
    return scenes


def _default_fairuse_notice(work_title: str, holder: str, contact: str) -> str:
    return (
        f"본 영상은 『{work_title}』에 대한 비평·해석·리뷰 목적의 변형적 2차 창작물이며, "
        f"인용된 영상·이미지의 저작권은 원권리자({holder})에게 귀속됩니다. "
        f"권리자의 수정·삭제 요청 창구: {contact}. "
        "※ 공정 이용(Fair Use) 안내 문구는 법적 면책을 보장하지 않습니다."
    )


# ─────────────────────── 1. intake ───────────────────────

def intake(
    project: Path,
    sources: list[Path],
    *,
    stills: list[Path] | None = None,
    rights_status: str = "fair_use_critique",
    license_evidence: Path | None = None,
    submode: str = "review_critique",
    media_kind: str = "live_film",
    spoiler_policy: str = "partial_split",
    work_title: str = "Untitled Work",
    copyright_holder: str = "Original Rights Holder",
    director_or_studio: str = "",
    year: int = 0,
    ott_links: list[str] | None = None,
    takedown_contact: str = "contact@example.com",
) -> dict[str, Any]:
    if not sources:
        raise ValueError("at least one --source video is required")
    if submode not in DEFAULT_CANVAS_BY_SUBMODE:
        raise ValueError(f"invalid submode: {submode}")
    src_records: list[dict[str, Any]] = []
    for idx, src in enumerate(sources, 1):
        p = src.resolve()
        if not p.is_file():
            raise FileNotFoundError(f"source video not found: {p}")
        info = _probe(p)
        if not info["has_video"] or info["duration_s"] <= 0:
            raise ValueError(f"invalid video source: {p}")
        scenes = _detect_scenes(p, info["duration_s"])
        src_records.append({
            "source_id": f"SRC-{idx:02d}",
            "path": str(p),
            "sha256": _sha256(p),
            "probe": info,
            "scenes": scenes,
        })

    still_records: list[dict[str, Any]] = []
    for idx, st in enumerate(stills or [], 1):
        p = st.resolve()
        if not p.is_file():
            raise FileNotFoundError(f"still image not found: {p}")
        with Image.open(p) as im:
            sw, sh = im.size
        still_records.append({"still_id": f"STL-{idx:02d}", "path": str(p), "sha256": _sha256(p), "width": sw, "height": sh})

    lic_sha = _sha256(license_evidence.resolve()) if license_evidence and license_evidence.is_file() else None
    doc = {
        "version": 1,
        "route": "R-REVIEW",
        "created_at": _now(),
        "submode": submode,
        "media_kind": media_kind,
        "rights_status": rights_status,
        "license_evidence_path": str(license_evidence.resolve()) if lic_sha and license_evidence else None,
        "license_evidence_sha256": lic_sha,
        "spoiler_policy": spoiler_policy,
        "work_meta": {
            "title": work_title,
            "year": year,
            "director_or_studio": director_or_studio,
            "copyright_holder": copyright_holder,
            "ott_links": list(ott_links or []),
            "takedown_contact": takedown_contact,
        },
        "sources": src_records,
        "stills": still_records,
    }
    _write_json(project / "00_review" / "review-intake-v1.json", doc)
    return doc


# ─────────────────────── 2. script-lint ───────────────────────

def _hangul_count(text: str) -> int:
    return len(re.findall(r"[가-힣]", text))


def script_lint(project: Path, script_path: Path | None = None) -> dict[str, Any]:
    sp = script_path or (project / "01_script" / "review-script-v1.json")
    script = _read_json(sp)
    intake_p = project / "00_review" / "review-intake-v1.json"
    intake_doc = _read_json(intake_p) if intake_p.is_file() else {}
    submode = str(script.get("submode") or intake_doc.get("submode") or "review_critique")
    th = rfu.THRESHOLDS.get(submode, rfu.THRESHOLDS["review_critique"])

    segments = list(script.get("segments") or [])
    findings: list[dict[str, str]] = []
    if not segments:
        findings.append({"code": "RSL00", "severity": "BLOCK", "message": "script has no segments"})
        return _write_lint(project, {"ok": False, "submode": submode, "findings": findings})

    first = segments[0]
    first_text = str(first.get("text") or "")
    if GREETING_RE.search(first_text):
        findings.append({"code": "RSL01", "severity": "WARN", "message": "opening line starts with a greeting instead of a cold-open hook"})
    if BEG_CTA_RE.search(first_text):
        findings.append({"code": "RSL02", "severity": "BLOCK", "message": "subscribe/like/bell begging inside opening segment is forbidden"})

    dx_max = th["dx_quote_block_s"]
    for i, seg in enumerate(segments):
        sid = str(seg.get("id") or f"S{i+1:02d}")
        txt = str(seg.get("text") or "")
        est_s = float(seg.get("est_duration_s") or 0.0)
        if seg.get("kind") == "dx_quote" and est_s > dx_max:
            findings.append({"code": "RSL03", "severity": "BLOCK", "message": f"{sid}: dx_quote est_duration_s={est_s:.2f}s > {dx_max:.1f}s"})
        frac = i / max(1, len(segments))
        if frac < 0.15 and BEG_CTA_RE.search(txt):
            findings.append({"code": "RSL02", "severity": "BLOCK", "message": f"{sid}: early CTA begging ({frac*100:.0f}% into script)"})
        if seg.get("kind", "vo") == "vo" and est_s >= 1.5 and _hangul_count(txt) > 0:
            rate = _hangul_count(txt) / est_s
            if rate > 9.0:
                findings.append({"code": "RSL04", "severity": "WARN", "message": f"{sid}: KR pace {rate:.1f} syl/s is too rushed (>9.0)"})

    spoiler_policy = str(script.get("spoiler_policy") or intake_doc.get("spoiler_policy") or "partial_split")
    if spoiler_policy == "full_spoiler":
        joined = " ".join(str(s.get("text") or "") for s in segments[:3])
        if not re.search(r"스포|결말|spoiler", joined, re.I):
            findings.append({"code": "RSL05", "severity": "WARN", "message": "full_spoiler script should warn viewers in first 3 segments"})

    block_n = sum(1 for f in findings if f["severity"] == "BLOCK")
    rep = {"ok": block_n == 0, "submode": submode, "block_count": block_n, "findings": findings, "segment_count": len(segments)}
    return _write_lint(project, rep)


def _write_lint(project: Path, rep: dict[str, Any]) -> dict[str, Any]:
    _write_json(project / "01_script" / "script-lint.json", rep)
    return rep


# ─────────────────────── 3. align ───────────────────────

def align_narration(
    project: Path,
    vo_path: Path,
    *,
    script_path: Path | None = None,
    words_json: Path | None = None,
) -> dict[str, Any]:
    vo = vo_path.resolve()
    if not vo.is_file():
        raise FileNotFoundError(f"voiceover audio not found: {vo}")
    nsv = check_non_silent(vo)
    if not nsv.get("ok"):
        raise ValueError(f"voiceover failed non-silent check (DES-76): {nsv}")

    sp = script_path or (project / "01_script" / "review-script-v1.json")
    script = _read_json(sp)
    segments = list(script.get("segments") or [])
    if not segments:
        raise ValueError("script has no segments to align")

    total_dur = float(_probe(vo)["duration_s"])
    if total_dur <= 0.2:
        raise ValueError(f"voiceover too short: {total_dur}s")

    # Separate VO narration lines from explicit DX_QUOTE pauses.
    vo_segs = [s for s in segments if s.get("kind", "vo") == "vo"]
    aligned_segments: list[dict[str, Any]] = []

    # Optional forced-alignment via canonical speech_align.align_script_to_speech (0% ASR typo).
    alignment_method = "char_weighted_measured_duration"
    vo_map: dict[int, tuple[float, float]] = {}
    if vo_segs:
        script_lines = tuple(str(s.get("text") or "").strip() or "..." for s in vo_segs)
        if words_json and words_json.is_file():
            # Word-timestamp proportional window allocation preserving exact script text.
            words = list((_read_json(words_json)).get("words") or [])
            if words:
                char_counts = [max(1, len(re.sub(r"\s+", "", t))) for t in script_lines]
                w_idx = 0
                for i, cc in enumerate(char_counts):
                    if w_idx >= len(words):
                        break
                    start_t = float(words[w_idx].get("start", 0.0))
                    acc = 0
                    end_t = start_t + 0.5
                    while w_idx < len(words) and (acc < cc or i == len(char_counts) - 1):
                        wtxt = str(words[w_idx].get("word") or words[w_idx].get("text") or "")
                        acc += max(1, len(re.sub(r"\s+", "", wtxt)))
                        end_t = float(words[w_idx].get("end", start_t + 0.5))
                        w_idx += 1
                    vo_map[i] = (round(start_t, 3), round(max(start_t + 0.4, end_t), 3))
                if len(vo_map) == len(vo_segs):
                    alignment_method = "words_json_script_locked"
                else:
                    vo_map.clear()
        if not vo_map:
            try:
                cues = speech_align.align_script_to_speech(vo, script_lines, fps=30)
                if len(cues) == len(vo_segs):
                    for i, cue in enumerate(cues):
                        s0 = round(float(cue.start_frame) / 30.0, 3)
                        s1 = round(float(cue.end_frame) / 30.0, 3)
                        vo_map[i] = (s0, max(s0 + 0.4, s1))
                    alignment_method = "speech_align_silence_locked"
            except Exception:
                vo_map.clear()
        if not vo_map:
            weights = [max(4.0, float(len(re.sub(r"\s+", "", t)))) for t in script_lines]
            w_sum = sum(weights) or 1.0
            cur = 0.0
            for i, w in enumerate(weights):
                dur = total_dur * (w / w_sum)
                s0 = round(cur, 3)
                s1 = round(total_dur if i == len(weights) - 1 else cur + dur, 3)
                vo_map[i] = (s0, max(s0 + 0.4, s1))
                cur = s1

    vo_cursor = 0
    tl_offset = 0.0
    for idx, seg in enumerate(segments):
        sid = str(seg.get("id") or f"S{idx+1:02d}")
        kind = str(seg.get("kind") or "vo")
        if kind == "dx_quote":
            qdur = min(3.5, max(0.8, float(seg.get("est_duration_s") or 1.8)))
            aligned_segments.append({
                "id": sid,
                "kind": "dx_quote",
                "start_s": round(tl_offset, 3),
                "end_s": round(tl_offset + qdur, 3),
                "text": str(seg.get("text") or ""),
                "chapter": seg.get("chapter"),
                "emph": list(seg.get("emph") or []),
                "source_id": seg.get("source_id"),
                "src_in_s": seg.get("src_in_s"),
                "src_out_s": seg.get("src_out_s"),
            })
            tl_offset += qdur
        else:
            raw_s0, raw_s1 = vo_map[vo_cursor]
            dur = max(0.5, raw_s1 - raw_s0)
            aligned_segments.append({
                "id": sid,
                "kind": "vo",
                "vo_in_s": raw_s0,
                "vo_out_s": raw_s1,
                "start_s": round(tl_offset, 3),
                "end_s": round(tl_offset + dur, 3),
                "text": str(seg.get("text") or ""),
                "chapter": seg.get("chapter"),
                "emph": list(seg.get("emph") or []),
                "preferred_intercut": seg.get("intercut"),
            })
            tl_offset += dur
            vo_cursor += 1

    out = {
        "version": 1,
        "status": "VOICE_LOCKED",
        "aligned_at": _now(),
        "alignment_method": alignment_method,
        "vo_path": str(vo),
        "vo_sha256": _sha256(vo),
        "vo_duration_s": round(total_dur, 3),
        "timeline_duration_s": round(tl_offset, 3),
        "segments": aligned_segments,
    }
    _write_json(project / "02_audio" / "narration-aligned.json", out)
    return out


# ─────────────────────── 4. match-beats ───────────────────────

def match_beats(
    project: Path,
    *,
    bgm_path: Path | None = None,
    caption_profile: str | None = None,
    approve_by: str | None = None,
) -> dict[str, Any]:
    intake_doc = _read_json(project / "00_review" / "review-intake-v1.json")
    aligned = _read_json(project / "02_audio" / "narration-aligned.json")
    if aligned.get("status") != "VOICE_LOCKED":
        raise ValueError("match-beats requires VOICE_LOCKED narration-aligned.json")

    submode = str(intake_doc.get("submode") or "review_critique")
    media_kind = str(intake_doc.get("media_kind") or "live_film")
    th = rfu.THRESHOLDS[submode]
    soft_clip_s = float(th["clip_warn_s"])
    dx_cap_s = float(th["dx_quote_block_s"])
    w, h = DEFAULT_CANVAS_BY_SUBMODE[submode]
    sources = list(intake_doc.get("sources") or [])
    stills = list(intake_doc.get("stills") or [])
    if not sources:
        raise ValueError("intake has no source videos")

    # Build non-linear scene pool (interleave scenes across sources / jump non-chronologically).
    pool: list[dict[str, Any]] = []
    for src in sources:
        for sc in src.get("scenes") or []:
            pool.append({
                "source_id": src["source_id"],
                "path": src["path"],
                "start_s": float(sc["start_s"]),
                "end_s": float(sc["end_s"]),
                "duration_s": float(sc["duration_s"]),
            })
    # Deterministic non-linear reorder (odds reversed + evens forward) to avoid linear cloning (RFU08)
    evens = [p for i, p in enumerate(pool) if i % 2 == 0]
    odds = list(reversed([p for i, p in enumerate(pool) if i % 2 == 1]))
    scene_pool = [item for pair in zip(evens, odds) for item in pair] + (evens[len(odds):] or odds[len(evens):])
    if not scene_pool:
        src0 = sources[0]
        scene_pool = [{"source_id": src0["source_id"], "path": src0["path"], "start_s": 0.0, "end_s": float(src0["probe"]["duration_s"]), "duration_s": float(src0["probe"]["duration_s"])}]

    events: list[dict[str, Any]] = []
    ev_idx = 1
    sc_idx = 0
    shot_counter = 1
    last_chapter: str | None = None
    intercut_cycle = ["freeze_callout", "chapter_card", "citation_card", "grid_montage"]
    if stills:
        intercut_cycle = ["blur_poster", "still_ken_burns", "freeze_callout", "grid_montage"]
    ic_cursor = 0
    consec_raw = 0
    work_title = str(intake_doc.get("work_meta", {}).get("title") or "Untitled")
    holder = str(intake_doc.get("work_meta", {}).get("copyright_holder") or "Rights Holder")
    contact = str(intake_doc.get("work_meta", {}).get("takedown_contact") or "contact@example.com")

    def _next_scene(need_dur: float) -> dict[str, Any]:
        nonlocal sc_idx
        sc = scene_pool[sc_idx % len(scene_pool)]
        sc_idx += 1
        max_avail = max(0.5, sc["duration_s"])
        use_d = min(need_dur, max_avail)
        s0 = round(sc["start_s"], 3)
        s1 = round(s0 + use_d, 3)
        return {"source_id": sc["source_id"], "path": sc["path"], "src_in_s": s0, "src_out_s": s1}

    for seg in aligned.get("segments") or []:
        tl_s = float(seg["start_s"])
        tl_e = float(seg["end_s"])
        chap = seg.get("chapter")
        kind = seg.get("kind", "vo")

        if kind == "dx_quote":
            qdur = min(dx_cap_s, max(0.6, tl_e - tl_s))
            if seg.get("source_id") and seg.get("src_in_s") is not None:
                src_match = next((s for s in sources if s["source_id"] == seg["source_id"]), sources[0])
                s_in = float(seg["src_in_s"])
                s_out = min(float(src_match["probe"]["duration_s"]), s_in + qdur)
                picked = {"source_id": src_match["source_id"], "path": src_match["path"], "src_in_s": round(s_in, 3), "src_out_s": round(s_out, 3)}
            else:
                picked = _next_scene(qdur)
            events.append({
                "event_id": f"EV-{ev_idx:03d}",
                "kind": "dx_quote",
                "tl_start_s": round(tl_s, 3),
                "tl_end_s": round(tl_s + qdur, 3),
                **picked,
                "mute_source_audio": False,
                "vocal_band_filter": True,
                "vo_paused": True,
                "quote_text": str(seg.get("text") or ""),
                "chapter": chap or last_chapter,
                "shot_number": shot_counter,
            })
            ev_idx += 1
            shot_counter += 1
            consec_raw = 0
            continue

        # Slice VO segment into short safe chunks with automatic intercuts (RFU01, RFU02, RFU07, RFU08).
        cur = tl_s
        first_chunk_in_seg = True
        while cur + 0.25 < tl_e:
            rem = tl_e - cur
            chunk_cap = min(soft_clip_s, 2.8 if submode == "review_critique" else soft_clip_s)
            dur = min(rem, chunk_cap)
            # Avoid tiny tail slices
            if 0.0 < rem - dur < 0.7:
                dur = rem if rem <= th["clip_block_s"] else rem / 2.0

            pref = seg.get("preferred_intercut") if first_chunk_in_seg else None
            use_intercut: str | None = None
            if pref in rfu.INTERCUT_KINDS:
                use_intercut = pref
            elif first_chunk_in_seg and chap and chap != last_chapter:
                use_intercut = "chapter_card"
                last_chapter = chap
            elif consec_raw >= 1:
                use_intercut = intercut_cycle[ic_cursor % len(intercut_cycle)]
                ic_cursor += 1

            first_chunk_in_seg = False
            if use_intercut:
                src_ref = _next_scene(min(dur, 1.5))
                ev: dict[str, Any] = {
                    "event_id": f"EV-{ev_idx:03d}",
                    "kind": use_intercut,
                    "tl_start_s": round(cur, 3),
                    "tl_end_s": round(cur + dur, 3),
                    "chapter": chap or last_chapter,
                    "label": chap or work_title,
                    "body_text": str(seg.get("text") or "")[:90],
                    "shot_number": shot_counter,
                }
                if use_intercut in ("still_ken_burns", "blur_poster") and stills:
                    st = stills[(ic_cursor + ev_idx) % len(stills)]
                    ev["still_path"] = st["path"]
                elif use_intercut == "grid_montage":
                    ev["grid_paths"] = [s["path"] for s in sources[:4]]
                    ev["source_path"] = src_ref["path"]
                    ev["src_in_s"] = src_ref["src_in_s"]
                elif use_intercut == "citation_card":
                    ev["label"] = f"* 비평·해석 인용 | {work_title}"
                    ev["body_text"] = f"© {holder} — {str(seg.get('text') or '')[:70]}"
                else:
                    # freeze_callout / chapter_card fallback
                    ev["source_id"] = src_ref["source_id"]
                    ev["source_path"] = src_ref["path"]
                    ev["src_in_s"] = src_ref["src_in_s"]
                    ev["callout_note"] = str(seg.get("text") or "")[:44]
                events.append(ev)
                consec_raw = 0
            else:
                picked = _next_scene(dur)
                events.append({
                    "event_id": f"EV-{ev_idx:03d}",
                    "kind": "source_clip",
                    "tl_start_s": round(cur, 3),
                    "tl_end_s": round(cur + dur, 3),
                    **picked,
                    "mute_source_audio": True,
                    "mirror_flip": False,
                    "crop_loss_pct": 0.0,
                    "speed": 1.0,
                    "chapter": chap or last_chapter,
                    "shot_number": shot_counter,
                })
                consec_raw += 1

            cur += dur
            ev_idx += 1
            shot_counter += 1

    prof_file = caption_profile or str(REVIEW_PROFILE_DIR / DEFAULT_PROFILE_BY_SUBMODE[submode])
    edl = {
        "version": 1,
        "route": "R-REVIEW",
        "submode": submode,
        "media_kind": media_kind,
        "rights_status": intake_doc.get("rights_status", "fair_use_critique"),
        "license_evidence_sha256": intake_doc.get("license_evidence_sha256"),
        "spoiler_policy": intake_doc.get("spoiler_policy", "partial_split"),
        "approval_state": "approved" if approve_by else "proposal",
        "approved_by": approve_by,
        "approved_at": _now() if approve_by else None,
        "canvas": [w, h],
        "fps": 30.0,
        "duration_s": round(float(aligned["timeline_duration_s"]), 3),
        "vo_locked": True,
        "vo_sha256": aligned.get("vo_sha256"),
        "vo_segments": aligned.get("segments", []),
        "audio_plan": {
            "vo_path": aligned.get("vo_path"),
            "bgm_path": str(bgm_path.resolve()) if bgm_path and bgm_path.is_file() else None,
            "target_lufs": DEFAULT_LUFS_BY_SUBMODE[submode],
            "true_peak_dbtp": -1.0,
            "bgm_duck_db": -12.0,
            "bgm_pause_db": -6.0,
            "lra_target_lu": 5.5,
        },
        "caption_profile": prof_file,
        "hud": {
            "work_label": work_title,
            "show_chapter": submode != "review_shorts",
            "show_shot_counter": submode == "review_critique",
            "letterbox_hud": submode == "review_summary",
        },
        "attribution": {
            "copyright_holder": holder,
            "onscreen_credit": f"© {holder}" if intake_doc.get("rights_status") != "licensed" else None,
            "description_notice": _default_fairuse_notice(work_title, holder, contact),
            "takedown_contact": contact,
        },
        "events": events,
    }
    _write_json(project / "03_edit" / "review-edl-v1.json", edl)
    return edl


def approve_edl(project: Path, approved_by: str) -> dict[str, Any]:
    edl_path = project / "03_edit" / "review-edl-v1.json"
    edl = _read_json(edl_path)
    edl["approval_state"] = "approved"
    edl["approved_by"] = approved_by.strip()
    edl["approved_at"] = _now()
    _write_json(edl_path, edl)
    return edl


# ─────────────────────── 5. intercut & caption rendering ───────────────────────

def _extract_frame(video: Path, ts_s: float, out_png: Path) -> bool:
    r = subprocess.run(
        ["ffmpeg", "-y", "-ss", f"{max(0.0, ts_s):.3f}", "-i", str(video), "-frames:v", "1", str(out_png)],
        capture_output=True, text=True, timeout=30,
    )
    return r.returncode == 0 and out_png.is_file()


def _make_card_image(ev: dict[str, Any], w: int, h: int, out_png: Path, tmp: Path) -> None:
    kind = str(ev.get("kind"))
    canvas = Image.new("RGB", (w, h), (12, 14, 20))
    draw = ImageDraw.Draw(canvas)
    f_title = _font(max(36, int(h * 0.062)))
    f_body = _font(max(24, int(h * 0.032)))
    f_small = _font(max(18, int(h * 0.022)))

    if kind == "chapter_card":
        label = str(ev.get("label") or ev.get("chapter") or "CHAPTER")
        body = str(ev.get("body_text") or "")
        lines = _wrap_cjk(draw, label, f_title, int(w * 0.80))
        y = int(h * 0.38)
        draw.rectangle((int(w * 0.44), y - 28, int(w * 0.56), y - 22), fill=(255, 216, 59))
        for ln in lines[:2]:
            bb = draw.textbbox((0, 0), ln, font=f_title)
            draw.text(((w - (bb[2] - bb[0])) // 2, y), ln, fill=(255, 255, 255), font=f_title)
            y += int((bb[3] - bb[1]) * 1.35)
        if body:
            for ln in _wrap_cjk(draw, body, f_small, int(w * 0.72))[:2]:
                bb = draw.textbbox((0, 0), ln, font=f_small)
                draw.text(((w - (bb[2] - bb[0])) // 2, y + 18), ln, fill=(190, 196, 210), font=f_small)
                y += int((bb[3] - bb[1]) * 1.4)

    elif kind == "citation_card":
        canvas = Image.new("RGB", (w, h), (22, 20, 18))
        draw = ImageDraw.Draw(canvas)
        pad = int(w * 0.08)
        draw.rectangle((pad, int(h * 0.24), pad + 10, int(h * 0.70)), fill=(255, 196, 80))
        draw.text((pad + 34, int(h * 0.26)), str(ev.get("label") or "인용 · 출처"), fill=(255, 216, 120), font=f_small)
        y = int(h * 0.36)
        for ln in _wrap_cjk(draw, str(ev.get("body_text") or ""), f_body, int(w * 0.76))[:5]:
            draw.text((pad + 34, y), ln, fill=(242, 240, 234), font=f_body)
            y += int(h * 0.065)

    elif kind in ("blur_poster", "still_ken_burns"):
        st_path = ev.get("still_path")
        src_img: Image.Image | None = None
        if st_path and Path(st_path).is_file():
            src_img = Image.open(st_path).convert("RGB")
        elif ev.get("source_path") and Path(ev["source_path"]).is_file():
            fp = tmp / f"{ev['event_id']}_base.png"
            if _extract_frame(Path(ev["source_path"]), float(ev.get("src_in_s") or 0.0), fp):
                src_img = Image.open(fp).convert("RGB")
        if src_img is not None:
            # Blur enlarged backdrop (REF-11 덕양소 style)
            bg = src_img.resize((w, h), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=28))
            overlay = Image.new("RGB", (w, h), (10, 12, 18))
            canvas = Image.blend(bg, overlay, 0.38)
            scale = min((w * 0.80) / max(1, src_img.width), (h * 0.76) / max(1, src_img.height))
            nw, nh = max(1, int(src_img.width * scale)), max(1, int(src_img.height * scale))
            fg = src_img.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas.paste(fg, ((w - nw) // 2, (h - nh) // 2 - int(h * 0.03)))
            draw = ImageDraw.Draw(canvas)

    elif kind == "freeze_callout":
        if ev.get("source_path") and Path(ev["source_path"]).is_file():
            fp = tmp / f"{ev['event_id']}_frz.png"
            if _extract_frame(Path(ev["source_path"]), float(ev.get("src_in_s") or 0.0), fp):
                im = Image.open(fp).convert("RGB").resize((w, h), Image.Resampling.LANCZOS).convert("L").convert("RGB")
                canvas = Image.blend(im, Image.new("RGB", (w, h), (14, 18, 28)), 0.32)
                draw = ImageDraw.Draw(canvas)
        note = str(ev.get("callout_note") or ev.get("label") or "")
        if note:
            box_w = int(w * 0.76)
            bx, by = (w - box_w) // 2, int(h * 0.14)
            draw.rounded_rectangle((bx, by, bx + box_w, by + int(h * 0.11)), radius=14, fill=(10, 12, 18), outline=(255, 216, 59), width=3)
            bb = draw.textbbox((0, 0), note[:34], font=f_small)
            draw.text(((w - (bb[2] - bb[0])) // 2, by + int(h * 0.035)), note[:34], fill=(255, 232, 120), font=f_small)

    elif kind == "grid_montage":
        # 2x2 numbered analytical grid inspired by REF-17 Nerdwriter1
        canvas = Image.new("RGB", (w, h), (8, 9, 12))
        draw = ImageDraw.Draw(canvas)
        cw, ch = (w - 90) // 2, (h - 140) // 2
        src_p = ev.get("source_path")
        base_ts = float(ev.get("src_in_s") or 0.0)
        for idx in range(4):
            rr, cc = divmod(idx, 2)
            x, y = 30 + cc * (cw + 30), 60 + rr * (ch + 30)
            tile: Image.Image | None = None
            gpaths = ev.get("grid_paths") or []
            cand = gpaths[idx % len(gpaths)] if gpaths else src_p
            if cand and Path(cand).is_file():
                fp = tmp / f"{ev['event_id']}_g{idx}.png"
                if _extract_frame(Path(cand), max(0.0, base_ts + idx * 0.8), fp):
                    tile = Image.open(fp).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
            if tile is not None:
                canvas.paste(tile, (x, y))
            else:
                draw.rectangle((x, y, x + cw, y + ch), fill=(30, 34, 42))
            draw.rectangle((x, y, x + 56, y + 40), fill=(0, 0, 0))
            draw.text((x + 14, y + 8), f"#{idx+1}", fill=(255, 216, 59), font=f_small)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)


def _render_video_segment(ev: dict[str, Any], w: int, h: int, fps: float, out_mp4: Path, tmp: Path) -> None:
    dur = max(0.25, float(ev["tl_end_s"]) - float(ev["tl_start_s"]))
    kind = str(ev["kind"])
    n_frames = max(1, round(dur * fps))

    if kind in ("source_clip", "dx_quote") and ev.get("source_path") and Path(ev["source_path"]).is_file():
        s_in = max(0.0, float(ev.get("src_in_s") or 0.0))
        vf = (
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={fps}"
        )
        cmd = [
            "ffmpeg", "-y", "-ss", f"{s_in:.3f}", "-t", f"{dur:.3f}", "-i", str(ev["source_path"]),
            "-an", "-vf", vf, "-frames:v", str(n_frames),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out_mp4),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode != 0 or not out_mp4.is_file():
            raise RuntimeError(f"ffmpeg clip render failed for {ev['event_id']}: {r.stderr[-300:]}")
        return

    card_png = tmp / f"{ev['event_id']}_card.png"
    _make_card_image(ev, w, h, card_png, tmp)
    if kind == "still_ken_burns":
        # Gentle 1.00 -> 1.07 zoom motion (no mirror/destructive crop)
        vf = (
            f"scale={w*2}:{h*2},zoompan=z='min(zoom+0.0008,1.07)':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n_frames}:s={w}x{h}:fps={fps},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(card_png), "-vf", vf,
            "-frames:v", str(n_frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out_mp4),
        ]
    else:
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-framerate", str(fps), "-i", str(card_png),
            "-frames:v", str(n_frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out_mp4),
        ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"ffmpeg card render failed for {ev['event_id']}: {r.stderr[-300:]}")


def _build_review_ass(edl: dict[str, Any], out_ass: Path) -> Path:
    prof = load_profile(edl["caption_profile"])
    w, h = int(edl["canvas"][0]), int(edl["canvas"][1])
    if tuple(prof.canvas) != (w, h):
        prof = prof.model_copy(update={"canvas": (w, h)})

    vo_pages: list[dict[str, Any]] = []
    dx_events: list[dict[str, Any]] = []
    for seg in edl.get("vo_segments") or []:
        s0, s1 = float(seg["start_s"]), float(seg["end_s"])
        if s1 <= s0:
            continue
        txt = str(seg.get("text") or "").strip()
        if not txt:
            continue
        if seg.get("kind") == "dx_quote":
            dx_events.append({"start": s0, "end": s1, "text": txt})
        else:
            # Wrap into <= max_chars_per_line lines (max 2 lines)
            mc = prof.max_chars_per_line
            chunks = [txt[i:i + mc] for i in range(0, len(txt), mc)][:2]
            vo_pages.append({"start": s0, "end": s1, "lines": chunks, "emph": list(seg.get("emph") or [])[:prof.max_emphasis_per_page]})

    if vo_pages:
        ass_text, _ = build_ass.build_ass_text({"pages": vo_pages}, prof, mode="vo")
    else:
        ass_text = (
            f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 2\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: {prof.name},NanumGothic,42,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,80,80,40,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )

    # Append DES-89 Layer-2 styles: DX_QUOTE in-frame dialogue + top-left HUD + top-right IP attribution.
    extra_styles = (
        "Style: DX_QUOTE,NanumGothic,48,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,2,2,120,120,160,1\n"
        "Style: REVIEW_HUD,NanumGothic,24,&H00F2F4F8,&H00F2F4F8,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,3,6,0,7,36,36,28,1\n"
        "Style: IP_CREDIT,NanumGothic,20,&H20FFFFFF,&H20FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,1,1,9,36,36,28,1\n"
    )
    ass_text = ass_text.replace("[Events]", extra_styles + "\n[Events]", 1)

    extra_events: list[str] = []
    dur_s = float(edl["duration_s"])
    for dq in dx_events:
        extra_events.append(
            f"Dialogue: 2,{build_ass.ass_time(dq['start'])},{build_ass.ass_time(dq['end'])},DX_QUOTE,,0,0,0,,“{dq['text']}”"
        )

    hud = edl.get("hud") or {}
    work_label = str(hud.get("work_label") or "").strip()
    if work_label and hud.get("show_chapter"):
        for ev in edl.get("events") or []:
            ch = str(ev.get("chapter") or "").strip()
            tag = f"{work_label} | {ch}" if ch else work_label
            if hud.get("show_shot_counter") and ev.get("shot_number"):
                tag = f"{tag}  #{ev['shot_number']:02d}"
            extra_events.append(
                f"Dialogue: 3,{build_ass.ass_time(float(ev['tl_start_s']))},{build_ass.ass_time(float(ev['tl_end_s']))},REVIEW_HUD,,0,0,0,,{tag}"
            )

    credit = str((edl.get("attribution") or {}).get("onscreen_credit") or "").strip()
    if credit:
        extra_events.append(f"Dialogue: 3,{build_ass.ass_time(0.0)},{build_ass.ass_time(dur_s)},IP_CREDIT,,0,0,0,,{credit}")

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(ass_text + "\n".join(extra_events) + ("\n" if extra_events else ""), encoding="utf-8")
    return out_ass


def _build_master_audio(edl: dict[str, Any], out_wav: Path, tmp: Path) -> Path:
    total_dur = float(edl["duration_s"])
    ap = edl.get("audio_plan") or {}
    vo_path = ap.get("vo_path")
    bgm_path = ap.get("bgm_path")
    target_lufs = float(ap.get("target_lufs") or -14.0)
    duck_db = float(ap.get("bgm_duck_db") or -12.0)

    # 1) Build timeline-aligned VO track (with silence inserted during dx_quote windows)
    vo_clean = tmp / "vo_clean.wav"
    if vo_path and Path(vo_path).is_file():
        dialogue_chain(Path(vo_path), vo_clean)
    else:
        raise ValueError("audio_plan.vo_path missing or unreadable")

    vo_parts: list[Path] = []
    for i, seg in enumerate(edl.get("vo_segments") or []):
        seg_dur = max(0.2, float(seg["end_s"]) - float(seg["start_s"]))
        pw = tmp / f"aud_seg_{i:03d}.wav"
        if seg.get("kind") == "dx_quote":
            # Pull brief quote from source clip audio with vocal-band filter (RFU04) + 80ms fades
            ev = next((e for e in edl.get("events") or [] if e.get("kind") == "dx_quote" and abs(float(e["tl_start_s"]) - float(seg["start_s"])) < 0.08), None)
            src_p = Path(str(ev["source_path"])) if ev and ev.get("source_path") else None
            if src_p and src_p.is_file() and _probe(src_p)["has_audio"]:
                s_in = max(0.0, float(ev.get("src_in_s") or 0.0))
                fade_out = max(0.01, seg_dur - 0.08)
                af = f"highpass=f=120,lowpass=f=7500,afade=t=in:st=0:d=0.08,afade=t=out:st={fade_out:.3f}:d=0.08,aresample=48000"
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", f"{s_in:.3f}", "-t", f"{seg_dur:.3f}", "-i", str(src_p),
                     "-vn", "-af", af, "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(pw)],
                    capture_output=True, text=True, check=True, timeout=60,
                )
            else:
                subprocess.run(
                    ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{seg_dur:.3f}",
                     "-c:a", "pcm_s24le", str(pw)],
                    capture_output=True, text=True, check=True, timeout=30,
                )
        else:
            v0 = float(seg.get("vo_in_s") or 0.0)
            v1 = float(seg.get("vo_out_s") or (v0 + seg_dur))
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{v0:.3f}", "-t", f"{max(0.1, v1 - v0):.3f}", "-i", str(vo_clean),
                 "-vn", "-af", "aresample=48000", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(pw)],
                capture_output=True, text=True, check=True, timeout=60,
            )
        vo_parts.append(pw)

    concat_txt = tmp / "audio_concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in vo_parts) + "\n", encoding="utf-8")
    vo_tl = tmp / "vo_timeline.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "pcm_s24le", str(vo_tl)],
        capture_output=True, text=True, check=True, timeout=60,
    )

    # 2) Mix optional BGM with timed ducking under VO
    pre_norm = vo_tl
    if bgm_path and Path(bgm_path).is_file():
        mixed = tmp / "vo_plus_bgm.wav"
        duck_gain = round(10.0 ** (duck_db / 20.0), 4)
        # Sidechain compress BGM under VO + baseline duck attenuation
        fc = (
            f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={duck_gain}[bgm_base];"
            f"[bgm_base][0:a]sidechaincompress=threshold=0.04:ratio=6:attack=25:release=250[bgm_duck];"
            f"[0:a][bgm_duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=-1.0dB:level=false[aout]"
        )
        r = subprocess.run(
            ["ffmpeg", "-y", "-i", str(vo_tl), "-stream_loop", "-1", "-i", str(bgm_path),
             "-t", f"{total_dur:.3f}", "-filter_complex", fc, "-map", "[aout]",
             "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(mixed)],
            capture_output=True, text=True, timeout=90,
        )
        if r.returncode == 0 and mixed.is_file():
            pre_norm = mixed

    # 3) 2-pass loudness normalization + hard -1.0 dBTP true-peak ceiling
    norm_wav = tmp / "master_norm.wav"
    normalize_loudness(pre_norm, norm_wav, target_lufs=target_lufs, true_peak=-1.0)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(norm_wav), "-af", "alimiter=limit=-1.0dB:level=false",
         "-t", f"{total_dur:.3f}", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(out_wav)],
        capture_output=True, text=True, check=True, timeout=60,
    )
    return out_wav


def _tc_edl(sec: float, fps: float) -> str:
    fi = max(0, round(sec * fps))
    ifps = max(1, round(fps))
    ff = fi % ifps
    ss = (fi // ifps) % 60
    mm = (fi // (ifps * 60)) % 60
    hh = fi // (ifps * 3600)
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"


def _write_cmx_edl(edl: dict[str, Any], out_path: Path) -> Path:
    fps = float(edl.get("fps") or 30.0)
    lines = ["TITLE: R_REVIEW_MASTER", "FCM: NON-DROP FRAME", ""]
    for i, ev in enumerate(edl.get("events") or [], 1):
        src_name = Path(str(ev.get("source_path") or ev.get("still_path") or f"{ev['kind']}.card")).name
        s_in = float(ev.get("src_in_s") or 0.0)
        dur = max(0.1, float(ev["tl_end_s"]) - float(ev["tl_start_s"]))
        r_in = float(ev["tl_start_s"])
        r_out = float(ev["tl_end_s"])
        reel = f"{ev.get('source_id') or ev['kind'][:6]}".upper()[:8].ljust(8)
        lines.append(f"{i:03d}  {reel} V     C        {_tc_edl(s_in, fps)} {_tc_edl(s_in + dur, fps)} {_tc_edl(r_in, fps)} {_tc_edl(r_out, fps)}")
        lines.append(f"* FROM CLIP NAME: {src_name} ({ev['kind']})")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def _write_otio_timeline(edl: dict[str, Any], out_path: Path) -> Path | None:
    try:
        import opentimelineio as otio  # noqa: PLC0415
    except ImportError:
        return None
    fps = float(edl.get("fps") or 30.0)
    tl = otio.schema.Timeline(name="R_REVIEW_MASTER")
    vtrack = otio.schema.Track(name="V1_Review", kind=otio.schema.TrackKind.Video)
    for ev in edl.get("events") or []:
        dur_s = max(0.1, float(ev["tl_end_s"]) - float(ev["tl_start_s"]))
        src_in = float(ev.get("src_in_s") or 0.0)
        target = str(ev.get("source_path") or ev.get("still_path") or f"{ev['kind']}.card")
        clip = otio.schema.Clip(
            name=f"{ev['event_id']}_{ev['kind']}",
            media_reference=otio.schema.ExternalReference(target_url=Path(target).as_uri() if Path(target).is_absolute() else target),
            source_range=otio.opentime.TimeRange(
                start_time=otio.opentime.RationalTime(round(src_in * fps), fps),
                duration=otio.opentime.RationalTime(max(1, round(dur_s * fps)), fps),
            ),
        )
        vtrack.append(clip)
    tl.tracks.append(vtrack)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    otio.adapters.write_to_file(tl, str(out_path))
    return out_path


# ─────────────────────── 6. render ───────────────────────

def render(project: Path) -> dict[str, Any]:
    edl_path = project / "03_edit" / "review-edl-v1.json"
    intake_path = project / "00_review" / "review-intake-v1.json"
    edl = _read_json(edl_path)
    intake_doc = _read_json(intake_path) if intake_path.is_file() else None

    if edl.get("approval_state") != "approved" or not str(edl.get("approved_by") or "").strip():
        raise PermissionError("render refused: EDL requires approval_state='approved' and non-empty approved_by")

    report = rfu.lint_review_edl(edl, intake=intake_doc)
    _write_json(project / "04_qa" / "fairuse-report.json", report)
    if not report["ok"]:
        raise PermissionError(f"render refused: RFU gate blocked ({report['block_count']} BLOCK findings)")

    w, h = int(edl["canvas"][0]), int(edl["canvas"][1])
    fps = float(edl.get("fps") or 30.0)
    out_dir = project / "05_out"
    out_dir.mkdir(parents=True, exist_ok=True)
    master_mp4 = out_dir / "master_1080p.mp4"

    with tempfile.TemporaryDirectory(prefix="review_render_") as tdir:
        tmp = Path(tdir)
        seg_files: list[Path] = []
        for ev in edl["events"]:
            sp = tmp / f"{ev['event_id']}.mp4"
            _render_video_segment(ev, w, h, fps, sp, tmp)
            seg_files.append(sp)

        vconcat = tmp / "video_concat.txt"
        vconcat.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files) + "\n", encoding="utf-8")
        raw_video = tmp / "video_joined.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(vconcat), "-c", "copy", str(raw_video)],
            capture_output=True, text=True, check=True, timeout=180,
        )

        master_wav = _build_master_audio(edl, tmp / "master_48k.wav", tmp)
        ass_path = _build_review_ass(edl, out_dir / "captions.ass")

        muxed = tmp / "muxed_1080p.mp4"
        ass_esc = str(ass_path).replace("\\", "/").replace(":", "\\:")
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_video), "-i", str(master_wav),
                "-vf", f"ass={ass_esc}",
                "-map", "0:v:0", "-map", "1:a:0", "-shortest",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(muxed),
            ],
            capture_output=True, text=True, check=True, timeout=240,
        )

        profile_key = "shorts_vertical" if (h > w) else "youtube_1080p"
        encode_ev = encode_delivery(muxed, master_mp4, PROFILES[profile_key], allow_upscale=False)

    nsv = check_non_silent(master_mp4)
    if not nsv.get("ok"):
        master_mp4.unlink(missing_ok=True)
        raise RuntimeError(f"render refused: silent master detected (DES-76 NSV01-04): {nsv}")

    cs_path = project / "04_qa" / "contact_sheet.png"
    cs_path.parent.mkdir(parents=True, exist_ok=True)
    render_contact_sheet(master_mp4, cs_path, cols=4, rows=3, safe_zone="shorts_9x16" if h > w else "title_safe_16x9")
    # Also export CMX 3600 EDL + optional OTIO timeline if opentimelineio is installed.
    edl_nle = _write_cmx_edl(edl, out_dir / "timeline.edl")
    otio_path = _write_otio_timeline(edl, out_dir / "timeline.otio")

    probe_out = _probe(master_mp4)
    receipt = {
        "version": 1,
        "route": "R-REVIEW",
        "rendered_at": _now(),
        "submode": edl["submode"],
        "approved_by": edl["approved_by"],
        "master_mp4": str(master_mp4),
        "master_sha256": _sha256(master_mp4),
        "probe": probe_out,
        "non_silent": nsv,
        "fairuse_ok": report["ok"],
        "fairuse_metrics": report["metrics"],
        "captions_ass": str(ass_path),
        "timeline_edl": str(edl_nle),
        "timeline_otio": str(otio_path) if otio_path else None,
        "contact_sheet": str(cs_path),
        "encode_measurements": encode_ev.measurements,
    }
    _write_json(out_dir / "render-receipt.json", receipt)
    return receipt


# ─────────────────────── 7. package ───────────────────────

def _fmt_mmss(sec: float) -> str:
    s = max(0, int(sec))
    return f"{s // 60:02d}:{s % 60:02d}"


def _build_thumbnail_preview(master_mp4: Path | None, title_line: str, sub_line: str, out_jpg: Path) -> bool:
    base = Image.new("RGB", (1280, 720), (16, 18, 26))
    if master_mp4 and master_mp4.is_file():
        with tempfile.TemporaryDirectory() as td:
            fp = Path(td) / "thumb_src.png"
            if _extract_frame(master_mp4, 1.0, fp):
                base = Image.open(fp).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    # Dark bottom vignette for crisp 2-line KR hook legibility
    grad = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(360, 720):
        alpha = int(220 * ((y - 360) / 360.0))
        gd.line((0, y, 1280, y), fill=(0, 0, 0, alpha))
    comp = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
    draw = ImageDraw.Draw(comp)
    f1 = _font(66)
    f2 = _font(54)
    draw.text((64, 522), title_line[:18], fill=(255, 255, 255), font=f1, stroke_width=4, stroke_fill=(0, 0, 0))
    draw.text((64, 608), sub_line[:18], fill=(255, 216, 59), font=f2, stroke_width=4, stroke_fill=(0, 0, 0))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    comp.save(out_jpg, quality=88)
    return out_jpg.is_file()


def package(project: Path) -> dict[str, Any]:
    intake_doc = _read_json(project / "00_review" / "review-intake-v1.json")
    edl = _read_json(project / "03_edit" / "review-edl-v1.json")
    work = intake_doc.get("work_meta") or {}
    title = str(work.get("title") or "Untitled")
    year = work.get("year") or ""
    creator = str(work.get("director_or_studio") or "")
    holder = str(work.get("copyright_holder") or "Original Rights Holder")
    ott_links = list(work.get("ott_links") or [])
    contact = str(work.get("takedown_contact") or "contact@example.com")
    submode = str(edl.get("submode") or "review_critique")
    spoiler = str(edl.get("spoiler_policy") or "partial_split")

    # Auto-derive chapters from EDL events
    chapters: list[dict[str, str]] = []
    seen_ch: set[str] = set()
    for ev in edl.get("events") or []:
        ch = str(ev.get("chapter") or "").strip() or "도입"
        if ch not in seen_ch:
            seen_ch.add(ch)
            chapters.append({"time": _fmt_mmss(float(ev["tl_start_s"])), "title": ch})
    if not chapters:
        chapters = [{"time": "00:00", "title": "오프닝"}]

    titles = [
        {"formula": "thesis_with_name", "text": f"결말의 숨은 의미는 무엇이었나 | [{title}] 리뷰·해석"},
        {"formula": "curiosity_withheld", "text": "아무도 눈치채지 못한 첫 장면의 복선, 마지막에 모든 게 뒤집힌다"},
        {"formula": "numeric_detail", "text": f"[{title}] 놓치면 안 되는 핵심 연출 포인트 {max(3, len(chapters))}가지"},
    ]
    spoiler_text = {
        "none": "※ 본 영상은 스포일러 없는 리뷰입니다.",
        "partial_split": "※ 전반부는 스포일러 없이, 후반부는 결말 스포일러를 포함합니다(챕터 확인).",
        "full_spoiler": "※ 본 영상은 결말까지의 스포일러를 포함합니다.",
    }.get(spoiler, "※ 스포일러를 포함할 수 있습니다.")

    notice = str((edl.get("attribution") or {}).get("description_notice") or _default_fairuse_notice(title, holder, contact))
    master_mp4 = project / "05_out" / "master_1080p.mp4"
    thumb_jpg = project / "05_out" / "thumbnail_preview.jpg"
    _build_thumbnail_preview(master_mp4 if master_mp4.is_file() else None, f"『{title}』 핵심 해석", "첫 장면이 곧 결말이었다", thumb_jpg)

    ott_str = ", ".join(ott_links) if ott_links else "(합법 시청 링크 입력)"
    pack = {
        "version": 1,
        "route": "R-REVIEW",
        "submode": submode,
        "generated_at": _now(),
        "work_meta": work,
        "spoiler_policy": spoiler,
        "rights_status": edl.get("rights_status"),
        "titles": titles,
        "thumbnail_spec": {
            "style": "kr_2line_hook" if submode != "review_shorts" else "shorts_impact_frame",
            "frame_ts_s": 1.0,
            "lines": [f"『{title}』 핵심 해석", "첫 장면이 곧 결말이었다"],
            "accent_color": "#FFD83B",
            "preview_path": str(thumb_jpg),
            "badge": None,
        },
        "description": {
            "hook": f"{title} ({year}) — 연출·복선·서사 구조 핵심 해석 리뷰",
            "chapters": chapters,
            "work_info": f"작품: {title} ({year}) / 감독·제작: {creator or '미기재'} / 권리자: {holder}",
            "spoiler_notice": spoiler_text,
            "fair_use_and_contact": notice,
            "bgm_credits": "사용 음악: 자체/라이선스 프리 스템 (상세 내역은 CueSheet 참조)",
            "hashtags": [f"#{re.sub(r'[ ]+', '', title)}", "#리뷰", "#해석", "#영화리뷰" if edl.get("media_kind") == "live_film" else "#애니리뷰"],
        },
        "pinned_comments": {
            "title_ott_reveal": f"작품명: 『{title}』 | 합법 시청처: {ott_str}",
            "discussion_prompt": f"여러분은 『{title}』의 결말/핵심 장면을 어떻게 해석하셨나요? 가장 기억에 남는 복선을 댓글로 남겨주세요!",
            "series_funnel": "다음 편에서도 놓치기 쉬운 연출·복선 분석으로 이어집니다. 구독·알림으로 빠르게 받아보세요.",
        },
        "cta_plan": {
            "intro_first_30s": "none",
            "mid_or_end": "end_next_ep",
            "lines": [
                "오늘 분석한 복선이 다음 장면과 어떻게 이어지는지 다음 편에서 계속 다룹니다.",
                "여러분의 해석도 댓글로 자유롭게 남겨주세요.",
            ],
        },
    }
    _write_json(project / "05_out" / "packaging-pack-v1.json", pack)

    md_lines = [
        f"# 패키징 키트 — 『{title}』 (`{submode}`)",
        "",
        "## 제목 후보 3안",
        *[f"- `{t['formula']}`: {t['text']}" for t in titles],
        "",
        "## 설명글",
        pack["description"]["hook"],
        "",
        pack["description"]["spoiler_notice"],
        "",
        "### 챕터",
        *[f"- `{c['time']}` {c['title']}" for c in chapters],
        "",
        pack["description"]["work_info"],
        notice,
        " ".join(pack["description"]["hashtags"]),
        "",
        "## 고정댓글 3종",
        f"- **작품명·OTT 공개**: {pack['pinned_comments']['title_ott_reveal']}",
        f"- **토론 질문**: {pack['pinned_comments']['discussion_prompt']}",
        f"- **시리즈 퍼널**: {pack['pinned_comments']['series_funnel']}",
        "",
        "## CTA 배치",
        "- 초반 0–30초: 없음 (이탈 방지)",
        *[f"- 엔딩: {ln}" for ln in pack["cta_plan"]["lines"]],
    ]
    (project / "05_out" / "PACKAGING.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return pack


# ─────────────────────── CLI ───────────────────────

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="DES-89 Movie & Anime Review Mode (R-REVIEW)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_in = sub.add_parser("intake", help="Probe and hash source video(s)/stills")
    p_in.add_argument("--project", type=Path, required=True)
    p_in.add_argument("--source", type=Path, action="append", required=True)
    p_in.add_argument("--still", type=Path, action="append", default=[])
    p_in.add_argument("--rights-status", choices=("licensed", "press_kit", "fair_use_critique", "unverified"), default="fair_use_critique")
    p_in.add_argument("--license-evidence", type=Path, default=None)
    p_in.add_argument("--submode", choices=tuple(DEFAULT_CANVAS_BY_SUBMODE), default="review_critique")
    p_in.add_argument("--media-kind", choices=("live_film", "anime", "mixed"), default="live_film")
    p_in.add_argument("--spoiler-policy", choices=("none", "partial_split", "full_spoiler"), default="partial_split")
    p_in.add_argument("--work-title", default="Untitled Work")
    p_in.add_argument("--copyright-holder", default="Original Rights Holder")
    p_in.add_argument("--director", default="")
    p_in.add_argument("--year", type=int, default=0)
    p_in.add_argument("--ott-link", action="append", default=[])
    p_in.add_argument("--takedown-contact", default="contact@example.com")

    p_sl = sub.add_parser("script-lint", help="Check cold-open hook, anti-beg CTA, pacing")
    p_sl.add_argument("--project", type=Path, required=True)
    p_sl.add_argument("--script", type=Path, default=None)

    p_al = sub.add_parser("align", help="Align script to measured VO audio (VOICE_LOCKED)")
    p_al.add_argument("--project", type=Path, required=True)
    p_al.add_argument("--vo", type=Path, required=True)
    p_al.add_argument("--script", type=Path, default=None)
    p_al.add_argument("--words", type=Path, default=None)

    p_mb = sub.add_parser("match-beats", help="Build non-linear review-edl-v1.json with intercuts")
    p_mb.add_argument("--project", type=Path, required=True)
    p_mb.add_argument("--bgm", type=Path, default=None)
    p_mb.add_argument("--caption-profile", default=None)
    p_mb.add_argument("--approve-by", default=None)

    p_ap = sub.add_parser("approve", help="Record explicit human approval on EDL")
    p_ap.add_argument("--project", type=Path, required=True)
    p_ap.add_argument("--approved-by", required=True)

    p_fl = sub.add_parser("fairuse-lint", help="Run RFU01-RFU10 gate")
    p_fl.add_argument("--project", type=Path, required=True)

    p_rd = sub.add_parser("render", help="Render 1080p MP4, ASS captions, contact sheet and EDL")
    p_rd.add_argument("--project", type=Path, required=True)

    p_pk = sub.add_parser("package", help="Emit packaging-pack-v1.json, PACKAGING.md and thumbnail preview")
    p_pk.add_argument("--project", type=Path, required=True)

    args = ap.parse_args(argv)
    try:
        if args.cmd == "intake":
            res = intake(
                args.project, args.source, stills=args.still, rights_status=args.rights_status,
                license_evidence=args.license_evidence, submode=args.submode, media_kind=args.media_kind,
                spoiler_policy=args.spoiler_policy, work_title=args.work_title, copyright_holder=args.copyright_holder,
                director_or_studio=args.director, year=args.year, ott_links=args.ott_link, takedown_contact=args.takedown_contact,
            )
            print(json.dumps({"ok": True, "sources": len(res["sources"]), "stills": len(res["stills"]), "submode": res["submode"]}, ensure_ascii=False))
            return 0
        if args.cmd == "script-lint":
            res = script_lint(args.project, args.script)
            print(json.dumps(res, ensure_ascii=False))
            return 0 if res["ok"] else 2
        if args.cmd == "align":
            res = align_narration(args.project, args.vo, script_path=args.script, words_json=args.words)
            print(json.dumps({"ok": True, "status": res["status"], "timeline_duration_s": res["timeline_duration_s"]}, ensure_ascii=False))
            return 0
        if args.cmd == "match-beats":
            res = match_beats(args.project, bgm_path=args.bgm, caption_profile=args.caption_profile, approve_by=args.approve_by)
            print(json.dumps({"ok": True, "events": len(res["events"]), "approval_state": res["approval_state"]}, ensure_ascii=False))
            return 0
        if args.cmd == "approve":
            res = approve_edl(args.project, args.approved_by)
            print(json.dumps({"ok": True, "approval_state": res["approval_state"], "approved_by": res["approved_by"]}, ensure_ascii=False))
            return 0
        if args.cmd == "fairuse-lint":
            edl = _read_json(args.project / "03_edit" / "review-edl-v1.json")
            ip = args.project / "00_review" / "review-intake-v1.json"
            intake_doc = _read_json(ip) if ip.is_file() else None
            rep = rfu.lint_review_edl(edl, intake=intake_doc)
            _write_json(args.project / "04_qa" / "fairuse-report.json", rep)
            print(json.dumps(rep, ensure_ascii=False))
            return 0 if rep["ok"] else 2
        if args.cmd == "render":
            res = render(args.project)
            print(json.dumps({"ok": True, "master_mp4": res["master_mp4"], "probe": res["probe"], "non_silent_ok": res["non_silent"]["ok"]}, ensure_ascii=False))
            return 0
        if args.cmd == "package":
            res = package(args.project)
            print(json.dumps({"ok": True, "titles": len(res["titles"]), "chapters": len(res["description"]["chapters"])}, ensure_ascii=False))
            return 0
    except PermissionError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
