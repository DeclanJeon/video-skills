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

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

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
KR_TURN_CONNECTORS_RE = re.compile(
    r"(그런데|하지만|문제는|사실|반면|결국|바로\s*그\s*순간|여기서|왜냐하면|이유는|한편|그제야|오히려|\?)"
)
ENDING_LEAK_RE = re.compile(
    r"(결국\s*범인은|최종\s*결말은|사망하며\s*영화는\s*끝|해피엔딩으로\s*막을\s*내|모두\s*죽고\s*끝)"
)
KR_CLAUSE_END_RE = re.compile(r"(는데|지만|순간|결국|이유는|때문에|그리고|하지만|그런데|오히려|반면|그러자)$")

PHASE_ORDER = ("hook", "setup", "escalation", "climax", "outro")
PHASE_RHYTHM_PROFILE: dict[str, dict[str, float]] = {
    "hook": {"target_cut_s": 1.6, "shorts_cut_s": 1.3, "pause_before_s": 0.0, "pause_after_s": 0.06},
    "setup": {"target_cut_s": 2.5, "shorts_cut_s": 1.8, "pause_before_s": 0.06, "pause_after_s": 0.14},
    "escalation": {"target_cut_s": 2.1, "shorts_cut_s": 1.6, "pause_before_s": 0.05, "pause_after_s": 0.10},
    "climax": {"target_cut_s": 3.1, "shorts_cut_s": 2.1, "pause_before_s": 0.26, "pause_after_s": 0.16},
    "outro": {"target_cut_s": 2.7, "shorts_cut_s": 1.8, "pause_before_s": 0.12, "pause_after_s": 0.18},
}
STORY_LONGFORM_RHYTHM_PROFILE: dict[str, dict[str, float]] = {
    "hook": {"target_cut_s": 3.2, "pause_before_s": 0.0, "pause_after_s": 0.45},
    "setup": {"target_cut_s": 3.8, "pause_before_s": 0.08, "pause_after_s": 0.55},
    "escalation": {"target_cut_s": 3.6, "pause_before_s": 0.08, "pause_after_s": 0.50},
    "climax": {"target_cut_s": 4.4, "pause_before_s": 0.35, "pause_after_s": 0.75},
    "outro": {"target_cut_s": 4.2, "pause_before_s": 0.15, "pause_after_s": 1.00},
}
ANTI_METRONOME_MULT = (0.78, 1.06, 1.24)
REFRAME_CYCLE = (("full", 0.0), ("push_in", 6.0), ("tight_cu", 11.0))

STORY_ARCHETYPES: dict[str, dict[str, Any]] = {
    "kr_story_walkthrough": {
        "label": "영화 스토리텔링 리뷰 — 줄거리·인물·사건 몰입 + 100% 영화 클립 매칭 (지무비·고몽·달빛뮤즈)",
        "submode": "review_summary",
        "spoiler_policy": "full_spoiler",
        "ending_withheld": False,
        "clip_only_story": True,
        "rights_default": "press_kit",
        "phases": ("hook", "setup", "escalation", "climax", "outro"),
    },
    "kr_ending_thesis": {
        "label": "결말·복선 역전 해석형 (은막의 사유·기묘한 케이지)",
        "submode": "review_critique",
        "spoiler_policy": "partial_split",
        "ending_withheld": False,
        "clip_only_story": False,
        "rights_default": "fair_use_critique",
        "phases": ("hook", "setup", "escalation", "climax", "outro"),
    },
    "kr_promo_cliffhanger": {
        "label": "무결말 홍보 유도형 클리프행어 (김시선·지무비)",
        "submode": "review_summary",
        "spoiler_policy": "none",
        "ending_withheld": True,
        "clip_only_story": True,
        "rights_default": "promo_cliffhanger",
        "phases": ("hook", "setup", "escalation", "climax", "outro"),
    },
    "kr_concept_explainer": {
        "label": "현실 개념·배경지식 해설형 (리뷰엉이·천재이승국)",
        "submode": "review_critique",
        "spoiler_policy": "none",
        "ending_withheld": False,
        "clip_only_story": False,
        "rights_default": "fair_use_critique",
        "phases": ("hook", "setup", "escalation", "climax", "outro"),
    },
    "kr_shorts_hook_loop": {
        "label": "쇼츠 45~60초 반전 루프형",
        "submode": "review_shorts",
        "spoiler_policy": "partial_split",
        "ending_withheld": False,
        "clip_only_story": True,
        "rights_default": "fair_use_critique",
        "phases": ("hook", "escalation", "climax", "outro"),
    },
}


def _infer_phase(index: int, total: int) -> str:
    if total <= 1:
        return "hook"
    r = index / max(1, total - 1)
    if r <= 0.12:
        return "hook"
    if r <= 0.28:
        return "setup"
    if r <= 0.72:
        return "escalation"
    if r <= 0.89:
        return "climax"
    return "outro"


def _act_zone_for(start_s: float, end_s: float, total_dur_s: float) -> str:
    if total_dur_s <= 0.0:
        return "setup"
    mid_ratio = ((start_s + end_s) * 0.5) / total_dur_s
    if mid_ratio < 0.20:
        return "opening"
    if mid_ratio < 0.45:
        return "setup"
    if mid_ratio < 0.85:
        return "escalation"
    return "climax_tail"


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
            scenes.append({
                "scene_id": f"SC-{i+1:03d}",
                "start_s": s0,
                "end_s": s1,
                "duration_s": round(s1 - s0, 3),
                "act_zone": _act_zone_for(s0, s1, duration_s),
            })
    if not scenes and duration_s > 0.4:
        # Subdivide flat-color or static sources into 3s addressable windows
        t = 0.0
        idx = 1
        while t + 0.4 < duration_s:
            t1 = min(duration_s, round(t + 3.0, 3))
            scenes.append({
                "scene_id": f"SC-{idx:03d}",
                "start_s": round(t, 3),
                "end_s": round(t1, 3),
                "duration_s": round(t1 - t, 3),
                "act_zone": _act_zone_for(t, t1, duration_s),
            })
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
    archetype: str | None = None,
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
        "archetype": archetype,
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


# ─────────────────────── 1.2 catalog-scenes ───────────────────────

def catalog_scenes(
    project: Path,
    *,
    cols: int = 4,
    rows: int = 4,
    reset: bool = False,
) -> dict[str, Any]:
    """Extract midpoint frames, auto-flag dark/flat title slates, and emit visual contact sheet(s)."""
    intake_doc = _read_json(project / "00_review" / "review-intake-v1.json")
    out_dir = project / "00_review"
    cat_path = out_dir / "scene-catalog-v1.json"

    prev_by_key: dict[str, dict[str, Any]] = {}
    if not reset and cat_path.is_file():
        try:
            old_doc = _read_json(cat_path)
            for item in old_doc.get("scenes") or []:
                k = str(item.get("key") or "")
                if k:
                    prev_by_key[k] = item
        except Exception:
            prev_by_key = {}

    entries: list[dict[str, Any]] = []
    thumb_w, thumb_h, pad_top = 384, 216, 20
    per_sheet = max(1, cols * rows)
    f_lbl = _font(14)

    for old_sheet in out_dir.glob("scene_catalog_sheet_*.jpg"):
        old_sheet.unlink(missing_ok=True)

    with tempfile.TemporaryDirectory(prefix="scene_cat_") as td:
        tmp = Path(td)
        thumbs: list[tuple[dict[str, Any], Image.Image]] = []
        for src in intake_doc.get("sources") or []:
            source_id = str(src["source_id"])
            source_path = Path(str(src["path"]))
            for sc in src.get("scenes") or []:
                scene_id = str(sc["scene_id"])
                key = f"{source_id}#{scene_id}"
                s0 = round(float(sc["start_s"]), 3)
                s1 = round(float(sc["end_s"]), 3)
                dur = round(max(0.0, s1 - s0), 3)
                mid_s = round((s0 + s1) * 0.5, 3)
                fp = tmp / f"{source_id}_{scene_id}.png"
                mean_luma = 0.0
                std_luma = 0.0
                if source_path.is_file() and _extract_frame(source_path, mid_s, fp):
                    with Image.open(fp) as im:
                        rgb = im.convert("RGB")
                        gray = rgb.convert("L")
                        stat = ImageStat.Stat(gray)
                        mean_luma = float(stat.mean[0])
                        std_luma = float(stat.stddev[0])
                        thumb = rgb.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
                else:
                    thumb = Image.new("RGB", (thumb_w, thumb_h), (0, 0, 0))

                auto_usable = (dur >= 0.85) and (mean_luma >= 14.0) and (std_luma >= 7.0)
                prev = prev_by_key.get(key, {})
                usable = bool(prev["usable_story_footage"]) if "usable_story_footage" in prev else auto_usable
                entry = {
                    "key": key,
                    "source_id": source_id,
                    "source_path": str(source_path),
                    "scene_id": scene_id,
                    "start_s": s0,
                    "end_s": s1,
                    "duration_s": dur,
                    "act_zone": str(sc.get("act_zone") or "any"),
                    "mean_luma": round(mean_luma, 1),
                    "std_luma": round(std_luma, 1),
                    "usable_story_footage": usable,
                    "has_baked_text": bool(prev.get("has_baked_text", False)),
                    "tags": list(prev.get("tags") or []),
                    "summary": str(prev.get("summary") or ""),
                }
                entries.append(entry)
                thumbs.append((entry, thumb))

        sheets: list[str] = []
        cell_h = thumb_h + pad_top
        for s_idx in range(0, len(thumbs), per_sheet):
            chunk = thumbs[s_idx:s_idx + per_sheet]
            sheet_num = (s_idx // per_sheet) + 1
            sheet_img = Image.new("RGB", (cols * thumb_w, rows * cell_h), (12, 14, 18))
            draw = ImageDraw.Draw(sheet_img)
            for c_idx, (ent, th_im) in enumerate(chunk):
                rr, cc = divmod(c_idx, cols)
                x, y = cc * thumb_w, rr * cell_h
                border_col = (46, 204, 113) if ent["usable_story_footage"] else (231, 76, 60)
                draw.rectangle((x, y, x + thumb_w - 1, y + pad_top - 1), fill=(18, 22, 28))
                lbl = f"{ent['key']} [{ent['start_s']:.1f}-{ent['end_s']:.1f}s] L={ent['mean_luma']:.0f}"
                draw.text((x + 6, y + 3), lbl, fill=(235, 240, 245), font=f_lbl)
                sheet_img.paste(th_im, (x, y + pad_top))
                draw.rectangle((x, y + pad_top, x + thumb_w - 1, y + cell_h - 1), outline=border_col, width=3)
            sp = out_dir / f"scene_catalog_sheet_{sheet_num:02d}.jpg"
            sheet_img.save(sp, quality=86)
            sheets.append(str(sp))

    usable_n = sum(1 for e in entries if e["usable_story_footage"])
    doc = {
        "version": 1,
        "generated_at": _now(),
        "total_scenes": len(entries),
        "usable_scenes": usable_n,
        "sheets": sheets,
        "scenes": entries,
    }
    _write_json(cat_path, doc)
    return {"total_scenes": len(entries), "usable_scenes": usable_n, "sheets": sheets, "catalog_path": str(cat_path)}


# ─────────────────────── 1.5 plan-story ───────────────────────

def parse_flucto_md_quotes(md_path: Path) -> list[dict[str, Any]]:
    """Extract timestamped candidate quote lines (`>>` dialogue or short sentences) from Flucto .md."""
    text = md_path.read_text(encoding="utf-8")
    quotes: list[dict[str, Any]] = []
    cur_label = "00:00"
    cur_s = 0.0
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        mh = re.match(r"^##\s*\[(\d{1,2}):(\d{2})(?::(\d{2}))?\]", line)
        if mh:
            if mh.group(3) is not None:
                cur_s = int(mh.group(1)) * 3600 + int(mh.group(2)) * 60 + int(mh.group(3))
                cur_label = f"{int(mh.group(1)):02d}:{int(mh.group(2)):02d}:{int(mh.group(3)):02d}"
            else:
                cur_s = int(mh.group(1)) * 60 + int(mh.group(2))
                cur_label = f"{int(mh.group(1)):02d}:{int(mh.group(2)):02d}"
            continue
        if line.startswith(("> ", "#", "![", "---")):
            continue
        # Extract explicit `>>` quote cues (YouTube auto-captions mark speaker turns with `>>`).
        for seg in re.findall(r">>\s*([^>\n]{4,70})", line):
            cleaned = re.sub(r"\[[^\]]+\]", "", seg).strip(" .,\"'“”")
            if 4 <= len(cleaned) <= 50:
                quotes.append({"time_s": round(cur_s, 1), "time_label": cur_label, "quote": cleaned, "speaker": None})
        if len(quotes) >= 12:
            break
    return quotes[:12]


def plan_story(
    project: Path,
    *,
    archetype: str = "kr_story_walkthrough",
    thesis: str = "",
    work_title: str | None = None,
    transcript_md: Path | None = None,
) -> dict[str, Any]:
    """Generate a Korean movie review script scaffold (`01_script/review-script-v1.json`)."""
    if archetype not in STORY_ARCHETYPES:
        raise ValueError(f"unknown archetype: {archetype!r} (valid: {sorted(STORY_ARCHETYPES)})")
    intake_p = project / "00_review" / "review-intake-v1.json"
    intake_doc = _read_json(intake_p) if intake_p.is_file() else {}
    meta = STORY_ARCHETYPES[archetype]
    title = work_title or str((intake_doc.get("work_meta") or {}).get("title") or "Untitled Work")
    submode = str(meta["submode"])
    spoiler_policy = str(meta["spoiler_policy"])
    ending_withheld = bool(meta["ending_withheld"])
    clip_only_story = bool(meta.get("clip_only_story", False))
    rights_status = str(intake_doc.get("rights_status") or meta["rights_default"])
    if archetype == "kr_promo_cliffhanger":
        spoiler_policy = "none"
        ending_withheld = True

    cand_quotes = parse_flucto_md_quotes(transcript_md) if transcript_md and transcript_md.is_file() else []
    q_sample = cand_quotes[0]["quote"] if cand_quotes else "우리가 알고 있던 사실은 전부 틀렸어"
    q_speaker = cand_quotes[0]["speaker"] if cand_quotes else "주인공"
    thesis_line = thesis.strip() or f"『{title}』의 평범한 사건 하나가 모든 인물의 운명을 뒤집는 시작이 됩니다."

    if archetype == "kr_story_walkthrough":
        segments: list[dict[str, Any]] = [
            {
                "id": "S01", "kind": "vo", "phase": "hook", "chapter": "사건 발단",
                "text": f"고요하던 『{title}』의 현장에 정체 모를 흔적이 발견됩니다. 이 영상은 결말까지의 이야기를 담고 있습니다.",
                "emph": ["정체 모를 흔적"], "est_duration_s": 4.4, "act_zone": "opening",
                "scene_tags": ["opening_setting", "inciting_incident"],
                "reframe_mode": "push_in", "transition_in": "hard_cut",
            },
            {
                "id": "S02", "kind": "vo", "phase": "setup", "chapter": "인물과 배경",
                "text": "주인공은 단순한 사고라 여기고 현장을 확인하지만, 곧 연락이 끊기고 주변 상황이 급변하기 시작합니다.",
                "emph": ["연락이 끊기고"], "est_duration_s": 4.4, "act_zone": "setup",
                "scene_tags": ["protagonist", "setting"],
                "reframe_mode": "full", "transition_in": "hard_cut",
            },
            {
                "id": "S03", "kind": "dx_quote", "phase": "escalation", "chapter": "결정적 대사",
                "text": q_sample, "speaker": q_speaker, "est_duration_s": 1.8,
                "act_zone": "escalation", "transition_in": "j_cut",
            },
            {
                "id": "S04", "kind": "vo", "phase": "escalation", "chapter": "위기 고조",
                "text": "그런데 바로 그 순간, 예상치 못한 위협이 덮치며 주인공과 사람들은 살아남기 위한 사투에 휘말립니다.",
                "emph": ["예상치 못한 위협"], "est_duration_s": 4.4, "act_zone": "escalation",
                "scene_tags": ["action", "crisis"],
                "reframe_mode": "tight_cu", "transition_in": "l_cut",
            },
            {
                "id": "S05", "kind": "vo", "phase": "climax", "chapter": "진실과 반전",
                "text": "결국 사건의 진짜 원인이 드러나고, 처음부터 오해했던 모든 단서가 한꺼번에 맞물리기 시작합니다.",
                "emph": ["진짜 원인"], "est_duration_s": 4.5, "act_zone": "climax_tail",
                "scene_tags": ["twist", "climax"],
                "spoiler_zone": True, "reframe_mode": "push_in", "transition_in": "dip_to_black",
            },
            {
                "id": "S06", "kind": "vo", "phase": "outro", "chapter": "결말",
                "text": f"모든 소동이 지나간 뒤 살아남은 이들은 다시 앞을 향해 걸음을 내딛으며 『{title}』은 막을 내립니다.",
                "emph": ["살아남은"], "est_duration_s": 4.4, "act_zone": "climax_tail",
                "scene_tags": ["ending", "aftermath"],
                "spoiler_zone": True, "reframe_mode": "full", "transition_in": "hard_cut",
            },
        ]
    elif archetype == "kr_promo_cliffhanger":
        segments = [
            {
                "id": "S01", "kind": "vo", "phase": "hook", "chapter": "도입 위기",
                "text": f"평범해 보이던 『{title}』의 이 순간, 모든 전제가 단숨에 무너집니다.",
                "emph": ["단숨에"], "est_duration_s": 3.5, "act_zone": "escalation",
                "reframe_mode": "push_in", "transition_in": "hard_cut",
            },
            {
                "id": "S02", "kind": "vo", "phase": "setup", "chapter": "사건 발단",
                "text": "주인공은 단순한 오해라 믿었지만, 주변 인물들의 시선은 이미 달라져 있었습니다.",
                "emph": ["오해라"], "est_duration_s": 4.2, "act_zone": "setup",
                "reframe_mode": "full", "transition_in": "hard_cut",
            },
            {
                "id": "S03", "kind": "dx_quote", "phase": "escalation", "chapter": "핵심 대사",
                "text": q_sample, "speaker": q_speaker, "est_duration_s": 1.8,
                "act_zone": "escalation", "transition_in": "j_cut",
            },
            {
                "id": "S04", "kind": "vo", "phase": "escalation", "chapter": "긴장 고조",
                "text": "그런데 바로 그 순간, 아무도 예상하지 못한 두 번째 단서가 드러나기 시작합니다.",
                "emph": ["두 번째 단서"], "est_duration_s": 4.0, "act_zone": "escalation",
                "reframe_mode": "tight_cu", "transition_in": "l_cut",
            },
            {
                "id": "S05", "kind": "vo", "phase": "climax", "chapter": "클라이맥스 직전",
                "text": "과연 이 인물은 왜 먼저 움직였을까요? 진짜 진실은 본편 후반부에서 직접 확인하실 수 있습니다.",
                "emph": ["진짜 진실"], "est_duration_s": 4.5, "act_zone": "escalation",
                "reframe_mode": "push_in", "transition_in": "dip_to_black",
            },
            {
                "id": "S06", "kind": "vo", "phase": "outro", "chapter": "안내 및 질문",
                "text": f"여러분은 이 장면에서 누구의 말을 먼저 믿으셨나요? 『{title}』은 합법 플랫폼에서 감상할 수 있습니다.",
                "emph": ["누구의 말"], "est_duration_s": 4.5, "act_zone": "opening",
                "reframe_mode": "full", "transition_in": "hard_cut",
            },
        ]
    elif archetype == "kr_concept_explainer":
        segments = [
            {
                "id": "S01", "kind": "vo", "phase": "hook", "chapter": "질문 도입",
                "text": f"현실에서 이 원리를 모르면 『{title}』의 핵심 장면을 절반도 이해하기 어렵습니다.",
                "emph": ["절반도"], "est_duration_s": 4.0, "act_zone": "opening",
                "reframe_mode": "full", "transition_in": "hard_cut",
            },
            {
                "id": "S02", "kind": "vo", "phase": "setup", "chapter": "쉬운 비유",
                "text": "쉽게 말해 우리가 매일 내리는 선택 하나가, 영화 속에서는 거대한 구조로 확대됩니다.",
                "emph": ["거대한 구조"], "est_duration_s": 4.2, "act_zone": "setup",
                "intercut": "citation_card", "transition_in": "hard_cut",
            },
            {
                "id": "S03", "kind": "dx_quote", "phase": "escalation", "chapter": "작품 속 증거",
                "text": q_sample, "speaker": q_speaker, "est_duration_s": 1.8,
                "act_zone": "escalation", "transition_in": "j_cut",
            },
            {
                "id": "S04", "kind": "vo", "phase": "escalation", "chapter": "개념 연결",
                "text": "하지만 감독이 진짜 겨냥한 지점은 겉으로 보이는 사건이 아니라, 그 뒤의 심리였습니다.",
                "emph": ["심리"], "est_duration_s": 4.3, "act_zone": "escalation",
                "reframe_mode": "tight_cu", "transition_in": "l_cut", "intercut": "spotlight_freeze",
            },
            {
                "id": "S05", "kind": "vo", "phase": "climax", "chapter": "통찰 회수",
                "text": thesis_line,
                "emph": ["운명을 뒤집"], "est_duration_s": 4.0, "act_zone": "escalation",
                "reframe_mode": "push_in", "transition_in": "dip_to_black",
            },
            {
                "id": "S06", "kind": "vo", "phase": "outro", "chapter": "마무리",
                "text": "같은 장면을 현실의 기준으로 다시 보면 어떤 차이가 느껴지시나요? 댓글로 생각을 남겨주세요.",
                "emph": ["어떤 차이"], "est_duration_s": 4.2, "act_zone": "setup",
                "reframe_mode": "full", "transition_in": "hard_cut",
            },
        ]
    elif archetype == "kr_shorts_hook_loop":
        segments = [
            {
                "id": "S01", "kind": "vo", "phase": "hook", "chapter": "3초 훅",
                "text": f"『{title}』에서 이 장면 하나만 놓쳐도, 진짜 의미가 통째로 바뀝니다.",
                "emph": ["통째로"], "est_duration_s": 2.8, "act_zone": "opening",
                "reframe_mode": "tight_cu", "transition_in": "hard_cut",
            },
            {
                "id": "S02", "kind": "vo", "phase": "escalation", "chapter": "단서 역추적",
                "text": "그런데 초반에 스쳐 간 소품 하나가, 바로 후반부 반전과 맞물립니다.",
                "emph": ["반전과"], "est_duration_s": 3.0, "act_zone": "setup",
                "reframe_mode": "push_in", "transition_in": "hard_cut",
            },
            {
                "id": "S03", "kind": "dx_quote", "phase": "escalation", "chapter": "결정적 대사",
                "text": q_sample, "speaker": q_speaker, "est_duration_s": 1.5,
                "act_zone": "escalation", "transition_in": "j_cut",
            },
            {
                "id": "S04", "kind": "vo", "phase": "climax", "chapter": "반전 회수",
                "text": thesis_line,
                "emph": ["운명"], "est_duration_s": 3.2, "act_zone": "escalation",
                "spoiler_zone": True, "reframe_mode": "push_in", "transition_in": "dip_to_black",
            },
            {
                "id": "S05", "kind": "vo", "phase": "outro", "chapter": "루프 연결",
                "text": f"이래서 『{title}』은 결국 첫 장면부터 다시 보게 만드는 겁니다.",
                "emph": ["첫 장면"], "est_duration_s": 2.8, "act_zone": "opening",
                "reframe_mode": "full", "transition_in": "l_cut",
            },
        ]
    else:  # kr_ending_thesis
        segments = [
            {
                "id": "S01", "kind": "vo", "phase": "hook", "chapter": "테제 선언",
                "text": thesis_line,
                "emph": ["운명을 뒤집"], "est_duration_s": 3.8, "act_zone": "opening",
                "reframe_mode": "push_in", "transition_in": "hard_cut",
            },
            {
                "id": "S02", "kind": "vo", "phase": "setup", "chapter": "배경과 스포 경계",
                "text": f"『{title}』의 초반 설정을 짚어보고, 후반부에서는 결말 스포일러를 포함해 단서를 대조하겠습니다.",
                "emph": ["결말 스포일러"], "est_duration_s": 4.4, "act_zone": "setup",
                "reframe_mode": "full", "transition_in": "hard_cut",
            },
            {
                "id": "S03", "kind": "dx_quote", "phase": "escalation", "chapter": "단서 1",
                "text": q_sample, "speaker": q_speaker, "est_duration_s": 1.8,
                "act_zone": "escalation", "transition_in": "j_cut",
            },
            {
                "id": "S04", "kind": "vo", "phase": "escalation", "chapter": "단서 2 교차",
                "text": "하지만 이 대사를 초반 장면과 나란히 놓아보면, 전혀 다른 의도가 선명하게 보입니다.",
                "emph": ["전혀 다른 의도"], "est_duration_s": 4.3, "act_zone": "opening",
                "reframe_mode": "tight_cu", "transition_in": "l_cut", "intercut": "spotlight_freeze",
            },
            {
                "id": "S05", "kind": "vo", "phase": "climax", "chapter": "의미 역전",
                "text": "결국 감독이 끝까지 감춘 것은 사건의 범인이 아니라, 먼저 의심하고 판단한 우리의 시선이었습니다.",
                "emph": ["우리의 시선"], "est_duration_s": 4.6, "act_zone": "climax_tail",
                "spoiler_zone": True, "reframe_mode": "push_in", "transition_in": "dip_to_black",
            },
            {
                "id": "S06", "kind": "vo", "phase": "outro", "chapter": "평결과 질문",
                "text": "여러분은 어느 장면에서 인물의 진짜 의도를 눈치채셨나요? 댓글로 해석을 들려주세요.",
                "emph": ["진짜 의도"], "est_duration_s": 4.0, "act_zone": "setup",
                "reframe_mode": "full", "transition_in": "hard_cut",
            },
        ]

    doc: dict[str, Any] = {
        "version": 1,
        "route": "R-REVIEW",
        "archetype": archetype,
        "submode": submode,
        "spoiler_policy": spoiler_policy,
        "ending_withheld": ending_withheld,
        "clip_only_story": clip_only_story,
        "rights_status": rights_status,
        "work_title": title,
        "thesis": thesis_line,
        "created_at": _now(),
        "candidate_quotes": cand_quotes,
        "segments": segments,
    }
    _write_json(project / "01_script" / "review-script-v1.json", doc)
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

    spoiler_policy = str(script.get("spoiler_policy") or intake_doc.get("spoiler_policy") or "partial_split")
    archetype = str(script.get("archetype") or intake_doc.get("archetype") or "")
    clip_only_story = bool(script.get("clip_only_story")) or archetype in ("kr_story_walkthrough", "kr_promo_cliffhanger", "kr_shorts_hook_loop")
    dx_max = (5.5 if submode != "review_shorts" else max(th["dx_quote_block_s"], 4.5)) if clip_only_story else th["dx_quote_block_s"]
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

    rights_status = str(script.get("rights_status") or intake_doc.get("rights_status") or "")
    ending_withheld = bool(script.get("ending_withheld")) or archetype == "kr_promo_cliffhanger" or rights_status == "promo_cliffhanger"

    if spoiler_policy == "full_spoiler":
        joined = " ".join(str(s.get("text") or "") for s in segments[:3])
        if not re.search(r"스포|결말|spoiler", joined, re.I):
            findings.append({"code": "RSL05", "severity": "WARN", "message": "full_spoiler script should warn viewers in first 3 segments"})

    # RSL06: Overlong single VO segment (>180 Hangul syllables)
    for i, seg in enumerate(segments):
        sid = str(seg.get("id") or f"S{i+1:02d}")
        if seg.get("kind", "vo") == "vo" and _hangul_count(str(seg.get("text") or "")) > 180:
            findings.append({"code": "RSL06", "severity": "WARN", "message": f"{sid}: VO segment exceeds 180 Hangul syllables; split into shorter breath beats"})

    # RSL07: Ending leak guard for promo_cliffhanger / ending_withheld scripts
    if ending_withheld:
        if spoiler_policy == "full_spoiler":
            findings.append({"code": "RSL07", "severity": "BLOCK", "message": "ending_withheld / promo_cliffhanger script forbids spoiler_policy='full_spoiler'"})
        for i, seg in enumerate(segments):
            sid = str(seg.get("id") or f"S{i+1:02d}")
            if ENDING_LEAK_RE.search(str(seg.get("text") or "")):
                findings.append({"code": "RSL07", "severity": "BLOCK", "message": f"{sid}: ending-reveal phrasing forbidden when ending_withheld=true"})

    # RSL08: Flat linear plot dump check (no Korean causal/turn connectors or questions)
    if len(segments) >= 6:
        all_text = " ".join(str(s.get("text") or "") for s in segments)
        if not KR_TURN_CONNECTORS_RE.search(all_text):
            findings.append({"code": "RSL08", "severity": "WARN", "message": "no causal/turn connectors (그런데/하지만/문제는/?) found across script; avoid flat chronology"})

    # RSL09: Longform audiobook warning (no dx_quote AND no intercut/scene_binding across >=8 segments)
    clip_only_story = bool(script.get("clip_only_story")) or archetype in ("kr_story_walkthrough", "kr_promo_cliffhanger")
    if submode != "review_shorts" and len(segments) >= 8:
        has_dx = any(s.get("kind") == "dx_quote" for s in segments)
        if clip_only_story:
            has_scene_binding = any(bool(s.get("matched_scenes") or s.get("scene_tags")) for s in segments)
            if not has_dx and not has_scene_binding:
                findings.append({"code": "RSL09", "severity": "WARN", "message": "story script (>=8 segments) has zero dx_quote or matched_scenes/scene_tags bindings"})
        else:
            has_ic = any(bool(s.get("intercut")) for s in segments)
            if not has_dx and not has_ic:
                findings.append({"code": "RSL09", "severity": "WARN", "message": "longform script (>=8 segments) has zero dx_quote or intercut cues; add ping-pong rhythm"})

    block_n = sum(1 for f in findings if f["severity"] == "BLOCK")
    rep = {"ok": block_n == 0, "submode": submode, "archetype": archetype or None, "block_count": block_n, "findings": findings, "segment_count": len(segments)}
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
            wdoc = _read_json(words_json)
            seg_durs = list(wdoc.get("segment_durations_s") or [])
            if seg_durs and len(seg_durs) == len(vo_segs):
                cur_t = 0.0
                for i, d_raw in enumerate(seg_durs):
                    d_val = max(0.3, float(d_raw))
                    vo_map[i] = (round(cur_t, 3), round(cur_t + d_val, 3))
                    cur_t += d_val
                alignment_method = "exact_segment_durations_locked"
            else:
                # Word-timestamp proportional window allocation preserving exact script text.
                words = list(wdoc.get("words") or [])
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
    total_segs = len(segments)
    compact_fixture = total_dur < 15.0
    archetype_al = str(script.get("archetype") or "")
    submode_al = str(script.get("submode") or "review_summary")
    clip_only_al = bool(script.get("clip_only_story")) or archetype_al in ("kr_story_walkthrough", "kr_promo_cliffhanger", "kr_shorts_hook_loop")
    story_longform_al = clip_only_al and not compact_fixture and submode_al != "review_shorts"
    dx_cap_al = (5.5 if submode_al != "review_shorts" else 4.5) if clip_only_al else 3.5
    for idx, seg in enumerate(segments):
        sid = str(seg.get("id") or f"S{idx+1:02d}")
        kind = str(seg.get("kind") or "vo")
        phase = str(seg.get("phase") or _infer_phase(idx, total_segs))
        rhythm = (
            STORY_LONGFORM_RHYTHM_PROFILE.get(phase, STORY_LONGFORM_RHYTHM_PROFILE["setup"])
            if story_longform_al
            else PHASE_RHYTHM_PROFILE.get(phase, PHASE_RHYTHM_PROFILE["setup"])
        )

        if kind == "dx_quote":
            def_q_pad = 0.04 if compact_fixture else (0.12 if story_longform_al else (0.05 if clip_only_al else 0.12))
            def_q_after = 0.04 if compact_fixture else (0.35 if story_longform_al else (0.05 if clip_only_al else 0.10))
            p_before = float(seg.get("pause_before_s") if seg.get("pause_before_s") is not None else def_q_pad)
            p_after = float(seg.get("pause_after_s") if seg.get("pause_after_s") is not None else def_q_after)
            if seg.get("src_in_s") is not None and seg.get("src_out_s") is not None and float(seg["src_out_s"]) > float(seg["src_in_s"]):
                raw_qdur = float(seg["src_out_s"]) - float(seg["src_in_s"])
            else:
                raw_qdur = float(seg.get("est_duration_s") or 1.8)
            qdur = min(dx_cap_al, max(0.8, raw_qdur))
            q_start = tl_offset + p_before
            q_end = q_start + qdur
            aligned_segments.append({
                "id": sid,
                "kind": "dx_quote",
                "phase": phase,
                "start_s": round(q_start, 3),
                "end_s": round(q_end, 3),
                "pause_before_s": round(p_before, 3),
                "pause_after_s": round(p_after, 3),
                "text": str(seg.get("text") or ""),
                "speaker": seg.get("speaker"),
                "chapter": seg.get("chapter"),
                "emph": list(seg.get("emph") or []),
                "act_zone": seg.get("act_zone"),
                "scene_tags": list(seg.get("scene_tags") or []),
                "matched_scenes": list(seg.get("matched_scenes") or []),
                "transition_in": seg.get("transition_in") or "j_cut",
                "spoiler_zone": bool(seg.get("spoiler_zone")),
                "overlay": seg.get("overlay"),
                "source_id": seg.get("source_id"),
                "src_in_s": seg.get("src_in_s"),
                "src_out_s": seg.get("src_out_s"),
            })
            tl_offset = q_end + p_after
        else:
            raw_s0, raw_s1 = vo_map[vo_cursor]
            dur = max(0.5, raw_s1 - raw_s0)
            def_pb = min(0.04, rhythm["pause_before_s"]) if compact_fixture else rhythm["pause_before_s"]
            def_pa = min(0.04, rhythm["pause_after_s"]) if compact_fixture else rhythm["pause_after_s"]
            p_before = float(seg.get("pause_before_s") if seg.get("pause_before_s") is not None else def_pb)
            p_after = float(seg.get("pause_after_s") if seg.get("pause_after_s") is not None else def_pa)
            s_start = tl_offset + p_before
            s_end = s_start + dur
            aligned_segments.append({
                "id": sid,
                "kind": "vo",
                "phase": phase,
                "vo_in_s": raw_s0,
                "vo_out_s": raw_s1,
                "start_s": round(s_start, 3),
                "end_s": round(s_end, 3),
                "pause_before_s": round(p_before, 3),
                "pause_after_s": round(p_after, 3),
                "text": str(seg.get("text") or ""),
                "speaker": seg.get("speaker"),
                "chapter": seg.get("chapter"),
                "emph": list(seg.get("emph") or []),
                "act_zone": seg.get("act_zone"),
                "scene_tags": list(seg.get("scene_tags") or []),
                "matched_scenes": list(seg.get("matched_scenes") or []),
                "reframe_mode": seg.get("reframe_mode") or "auto",
                "transition_in": seg.get("transition_in"),
                "spoiler_zone": bool(seg.get("spoiler_zone")),
                "overlay": seg.get("overlay"),
                "preferred_intercut": seg.get("intercut"),
            })
            tl_offset = s_end + p_after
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
    script_p = project / "01_script" / "review-script-v1.json"
    script_doc = _read_json(script_p) if script_p.is_file() else {}
    default_arch = (
        "kr_shorts_hook_loop"
        if submode == "review_shorts"
        else ("kr_story_walkthrough" if submode == "review_summary" else "kr_ending_thesis")
    )
    archetype = str(intake_doc.get("archetype") or script_doc.get("archetype") or default_arch)
    if "clip_only_story" in script_doc:
        clip_only_story = bool(script_doc["clip_only_story"])
    else:
        clip_only_story = bool(STORY_ARCHETYPES.get(archetype, {}).get("clip_only_story", False))
    rights_status = str(intake_doc.get("rights_status") or "fair_use_critique")
    spoiler_policy = str(intake_doc.get("spoiler_policy") or script_doc.get("spoiler_policy") or "partial_split")
    promo_mode = (rights_status == "promo_cliffhanger") or (archetype == "kr_promo_cliffhanger")
    media_kind = str(intake_doc.get("media_kind") or "live_film")
    th = rfu.THRESHOLDS[submode]
    story_longform = clip_only_story and submode != "review_shorts"
    soft_clip_s = 9.5 if story_longform else float(th["clip_warn_s"])
    block_clip_s = 12.0 if story_longform else float(th["clip_block_s"])
    dx_cap_s = (5.5 if story_longform else max(float(th["dx_quote_block_s"]), 4.5)) if clip_only_story else float(th["dx_quote_block_s"])
    w, h = DEFAULT_CANVAS_BY_SUBMODE[submode]
    sources = list(intake_doc.get("sources") or [])
    src_by_id = {str(s["source_id"]): s for s in sources}
    stills = list(intake_doc.get("stills") or [])
    if not sources:
        raise ValueError("intake has no source videos")

    # Optional visual scene catalog (excludes black slates / BTS / credit cards & enables tag matching)
    cat_path = project / "00_review" / "scene-catalog-v1.json"
    cat_by_key: dict[str, dict[str, Any]] = {}
    if cat_path.is_file():
        try:
            cat_doc = _read_json(cat_path)
            for item in cat_doc.get("scenes") or []:
                k = str(item.get("key") or f"{item.get('source_id')}#{item.get('scene_id')}")
                cat_by_key[k] = item
        except Exception:
            cat_by_key = {}

    # Build non-linear act-zone scene pool; exclude >85% climax_tail on feature sources when promo/no-spoiler.
    raw_pool: list[dict[str, Any]] = []
    for src in sources:
        sid = str(src["source_id"])
        src_dur = float((src.get("probe") or {}).get("duration_s") or 0.0)
        for sc in src.get("scenes") or []:
            scene_id = str(sc.get("scene_id") or "")
            key = f"{sid}#{scene_id}"
            cat = cat_by_key.get(key, {})
            s0, s1 = float(sc["start_s"]), float(sc["end_s"])
            dur = float(sc["duration_s"])
            if dur >= 0.9:
                s0 = round(s0 + 0.06, 3)
                s1 = round(s1 - 0.06, 3)
                dur = round(max(0.45, s1 - s0), 3)
            az = str(sc.get("act_zone") or _act_zone_for(s0, s1, src_dur))
            if (promo_mode or spoiler_policy == "none") and src_dur > 240.0 and az == "climax_tail":
                continue
            raw_pool.append({
                "key": key,
                "source_id": sid,
                "scene_id": scene_id or None,
                "path": src["path"],
                "start_s": s0,
                "end_s": s1,
                "duration_s": dur,
                "act_zone": az,
                "usable_story_footage": bool(cat.get("usable_story_footage", True)),
                "has_baked_text": bool(cat.get("has_baked_text", False)),
                "tags": {str(t).strip() for t in (cat.get("tags") or []) if str(t).strip()},
            })
    usable_pool = [p for p in raw_pool if p["usable_story_footage"]]
    pool = usable_pool if usable_pool else raw_pool
    # Deterministic non-linear reorder (odds reversed + evens forward) to avoid linear cloning (RFU08)
    evens = [p for i, p in enumerate(pool) if i % 2 == 0]
    odds = list(reversed([p for i, p in enumerate(pool) if i % 2 == 1]))
    scene_pool = [item for pair in zip(evens, odds) for item in pair] + (evens[len(odds):] or odds[len(evens):])
    if not scene_pool:
        src0 = sources[0]
        dur0 = float(src0["probe"]["duration_s"])
        scene_pool = [{
            "key": f"{src0['source_id']}#SC-001",
            "source_id": src0["source_id"],
            "scene_id": "SC-001",
            "path": src0["path"],
            "start_s": 0.0,
            "end_s": dur0,
            "duration_s": dur0,
            "act_zone": "opening",
            "usable_story_footage": True,
            "has_baked_text": False,
            "tags": set(),
        }]

    events: list[dict[str, Any]] = []
    ev_idx = 1
    sc_idx = 0
    shot_counter = 1
    last_chapter: str | None = None
    last_raw_src: tuple[str, float] | None = None
    recent_keys: list[str] = []
    used_counts: dict[str, int] = {}
    last_was_dx = False
    spoiler_badge_emitted = False
    # Visual-first intercut rotation (only used when clip_only_story is False)
    intercut_cycle = ["spotlight_freeze", "grid_montage", "citation_card", "freeze_callout"]
    if stills:
        intercut_cycle = ["spotlight_freeze", "blur_poster", "still_ken_burns", "grid_montage", "citation_card"]
    ic_cursor = 0
    rf_cursor = 0
    chunk_global_idx = 0
    consec_raw = 0
    work_title = str(intake_doc.get("work_meta", {}).get("title") or "Untitled")
    holder = str(intake_doc.get("work_meta", {}).get("copyright_holder") or "Rights Holder")
    contact = str(intake_doc.get("work_meta", {}).get("takedown_contact") or "contact@example.com")

    def _record_used(key: str, source_id: str, s1: float) -> None:
        nonlocal last_raw_src
        last_raw_src = (source_id, s1)
        used_counts[key] = used_counts.get(key, 0) + 1
        recent_keys.append(key)
        if len(recent_keys) > 3:
            del recent_keys[0]

    def _next_scene(
        need_dur: float,
        prefer_zone: str | None = None,
        prefer_tags: set[str] | None = None,
        clamp_to_shot: bool = False,
    ) -> dict[str, Any]:
        nonlocal sc_idx
        chosen: dict[str, Any] | None = None

        if prefer_tags:
            best_score: float | None = None
            for cand in scene_pool:
                overlap = len(cand["tags"] & prefer_tags)
                if overlap <= 0:
                    continue
                if last_raw_src and cand["source_id"] == last_raw_src[0]:
                    gap = cand["start_s"] - last_raw_src[1]
                    if 0.0 <= gap < 5.0 and len(scene_pool) > 1:
                        continue
                penalty = 20.0 if cand["key"] in recent_keys[-2:] else 0.0
                score = (
                    overlap * 10.0
                    - (4.0 if cand["has_baked_text"] else 0.0)
                    - used_counts.get(cand["key"], 0) * 7.0
                    + (2.0 if (prefer_zone and prefer_zone != "any" and cand.get("act_zone") == prefer_zone) else 0.0)
                    - penalty
                )
                if best_score is None or score > best_score:
                    best_score = score
                    chosen = cand

        if chosen is None:
            for pass_idx in range(2):
                for offset in range(len(scene_pool)):
                    cand = scene_pool[(sc_idx + offset) % len(scene_pool)]
                    if pass_idx == 0 and prefer_zone and prefer_zone != "any" and cand.get("act_zone") != prefer_zone:
                        continue
                    if last_raw_src and cand["source_id"] == last_raw_src[0]:
                        gap = cand["start_s"] - last_raw_src[1]
                        if 0.0 <= gap < 5.0 and len(scene_pool) > 1:
                            continue
                    if pass_idx == 0 and cand["key"] in recent_keys[-2:] and len(scene_pool) > 3:
                        continue
                    chosen = cand
                    sc_idx = (sc_idx + offset + 1) % len(scene_pool)
                    break
                if chosen is not None:
                    break
        if chosen is None:
            chosen = scene_pool[sc_idx % len(scene_pool)]
            sc_idx = (sc_idx + 1) % len(scene_pool)

        max_avail = max(0.45, float(chosen["duration_s"]))
        use_d = min(need_dur, max_avail) if clamp_to_shot else min(need_dur, max_avail)
        s0 = round(float(chosen["start_s"]), 3)
        s1 = round(s0 + use_d, 3)
        _record_used(chosen["key"], chosen["source_id"], s1)
        out_sc: dict[str, Any] = {
            "source_id": chosen["source_id"],
            "scene_id": chosen.get("scene_id"),
            "source_path": chosen["path"],
            "src_in_s": s0,
            "src_out_s": s1,
            "_avail_dur": max_avail,
        }
        if prefer_tags and chosen.get("tags"):
            mt = sorted(chosen["tags"] & prefer_tags)
            if mt:
                out_sc["matched_tags"] = mt
        return out_sc

    tl_cursor = 0.0
    total_timeline = float(aligned["timeline_duration_s"])
    aligned_segs = list(aligned.get("segments") or [])
    for s_idx, seg in enumerate(aligned_segs):
        # Extend each event span smoothly across silence pads so video never has black gaps between cues.
        tl_s = tl_cursor
        seg_end = float(seg["end_s"])
        next_start = float(aligned_segs[s_idx + 1]["start_s"]) if s_idx + 1 < len(aligned_segs) else total_timeline
        tl_e = max(seg_end, min(total_timeline, seg_end + float(seg.get("pause_after_s") or 0.0)))
        if s_idx == len(aligned_segs) - 1:
            tl_e = total_timeline
        elif tl_e < next_start - 0.01:
            tl_e = next_start
        chap = seg.get("chapter")
        kind = seg.get("kind", "vo")
        phase = str(seg.get("phase") or _infer_phase(s_idx, len(aligned_segs)))
        prefer_zone = seg.get("act_zone")
        seg_spoiler = bool(seg.get("spoiler_zone")) or phase == "climax"
        emit_spoiler_badge = False
        if not clip_only_story and spoiler_policy == "partial_split" and seg_spoiler and not spoiler_badge_emitted:
            emit_spoiler_badge = True
            spoiler_badge_emitted = True

        seg_tags = {str(t).strip() for t in (seg.get("scene_tags") or []) if str(t).strip()}
        seg_matched = list(seg.get("matched_scenes") or [])

        if kind == "dx_quote":
            raw_q_s = float(seg["start_s"])
            if raw_q_s > tl_cursor + 0.05:
                bridge_dur = raw_q_s - tl_cursor
                if bridge_dur <= 0.30 and events and events[-1].get("kind") == "source_clip":
                    # Absorb tiny rounding gap into previous source_clip instead of inserting a flash frame.
                    prev = events[-1]
                    prev["tl_end_s"] = round(raw_q_s, 3)
                    if prev.get("src_out_s") is not None:
                        prev["src_out_s"] = round(float(prev["src_out_s"]) + bridge_dur, 3)
                    tl_cursor = raw_q_s
                else:
                    # Bridge pre-quote pause with short silent visual hold so dx_quote itself stays tight.
                    b_sc = _next_scene(bridge_dur, prefer_zone=prefer_zone, prefer_tags=seg_tags, clamp_to_shot=True)
                    b_avail = float(b_sc.pop("_avail_dur", bridge_dur))
                    b_use = min(bridge_dur, b_avail) if (clip_only_story and b_avail >= 0.45 and bridge_dur > b_avail) else bridge_dur
                    if bridge_dur - b_use > 0.35:
                        b_sc["src_out_s"] = round(float(b_sc["src_in_s"]) + b_use, 3)
                    events.append({
                        "event_id": f"EV-{ev_idx:03d}",
                        "kind": "source_clip",
                        "phase": phase,
                        "tl_start_s": round(tl_cursor, 3),
                        "tl_end_s": round(raw_q_s, 3),
                        **b_sc,
                        "mute_source_audio": True,
                        "reframe_mode": "full" if story_longform else "push_in",
                        "mirror_flip": False,
                        "crop_loss_pct": 0.0 if story_longform else 6.0,
                        "speed": 1.0,
                        "transition_in": "hard_cut",
                        "chapter": chap or last_chapter,
                        "shot_number": shot_counter,
                    })
                    ev_idx += 1
                    shot_counter += 1
                    tl_cursor = raw_q_s

            qdur = min(dx_cap_s, max(0.6, seg_end - float(seg["start_s"])))
            if seg.get("source_id") and seg.get("src_in_s") is not None:
                src_match = src_by_id.get(str(seg["source_id"]), sources[0])
                s_in = float(seg["src_in_s"])
                s_out = min(float(src_match["probe"]["duration_s"]), s_in + qdur)
                picked = {"source_id": src_match["source_id"], "source_path": src_match["path"], "src_in_s": round(s_in, 3), "src_out_s": round(s_out, 3)}
                _record_used(f"{src_match['source_id']}#DX", src_match["source_id"], s_out)
            else:
                picked = _next_scene(qdur, prefer_zone=prefer_zone, prefer_tags=seg_tags)
                picked.pop("_avail_dur", None)
            events.append({
                "event_id": f"EV-{ev_idx:03d}",
                "kind": "dx_quote",
                "phase": phase,
                "tl_start_s": round(tl_cursor, 3),
                "tl_end_s": round(tl_cursor + qdur, 3),
                **picked,
                "mute_source_audio": False,
                "vocal_band_filter": True,
                "vo_paused": True,
                "speaker": seg.get("speaker"),
                "quote_text": str(seg.get("text") or ""),
                "transition_in": "j_cut",
                "audio_lead_s": 0.14,
                "spoiler_badge": emit_spoiler_badge,
                "chapter": chap or last_chapter,
                "shot_number": shot_counter,
            })
            ev_idx += 1
            shot_counter += 1
            tl_cursor = round(tl_cursor + qdur, 3)
            last_was_dx = True
            consec_raw = 0
            continue

        # Slice VO segment using variable phase rhythm + scene-complete pacing in longform story mode.
        rhythm = (
            STORY_LONGFORM_RHYTHM_PROFILE.get(phase, STORY_LONGFORM_RHYTHM_PROFILE["setup"])
            if story_longform
            else PHASE_RHYTHM_PROFILE.get(phase, PHASE_RHYTHM_PROFILE["setup"])
        )
        base_target = rhythm["shorts_cut_s"] if submode == "review_shorts" else rhythm["target_cut_s"]
        cur = tl_s
        first_chunk_in_seg = True
        seg_cut_idx = 0
        phase_changed_to_climax = (phase == "climax")
        while cur + 0.25 < tl_e:
            rem = tl_e - cur
            if story_longform and seg_matched:
                rem_slots = max(1, len(seg_matched) - seg_cut_idx)
                desired_dur = rem / rem_slots
                dur = min(rem, block_clip_s, desired_dur if rem_slots > 1 else rem)
            elif story_longform:
                mult = (0.90, 1.04, 1.14)[chunk_global_idx % 3]
                target = min(soft_clip_s, max(3.6, round(base_target * mult, 2)))
                dur = min(rem, target)
                if 0.0 < rem - dur < 1.8:
                    dur = rem if rem <= block_clip_s else rem / 2.0
            else:
                mult = ANTI_METRONOME_MULT[chunk_global_idx % len(ANTI_METRONOME_MULT)]
                target = min(soft_clip_s, max(1.0, round(base_target * mult, 2)))
                dur = min(rem, target)
                if 0.0 < rem - dur < 0.7:
                    dur = rem if rem <= block_clip_s else rem / 2.0

            pref = seg.get("preferred_intercut") if first_chunk_in_seg else None
            use_intercut: str | None = None
            if clip_only_story:
                use_intercut = pref if pref in rfu.INTERCUT_KINDS else None
                if first_chunk_in_seg and chap and chap != last_chapter:
                    last_chapter = chap
            elif pref in rfu.INTERCUT_KINDS:
                use_intercut = pref
            elif first_chunk_in_seg and chap and chap != last_chapter:
                use_intercut = "chapter_card"
                last_chapter = chap
            elif consec_raw >= 2:
                # Visual intercut every ~3 raw clips to keep cinema feel while clearing RFU02/06/07 & RFU13.
                use_intercut = intercut_cycle[ic_cursor % len(intercut_cycle)]
                ic_cursor += 1

            trans_in = "hard_cut"
            audio_trail = 0.0
            if use_intercut == "chapter_card" or (first_chunk_in_seg and phase_changed_to_climax):
                trans_in = "dip_to_black"
            elif first_chunk_in_seg and last_was_dx:
                trans_in = "l_cut"
                audio_trail = 0.12
            elif seg.get("transition_in"):
                trans_in = str(seg["transition_in"])

            last_was_dx = False
            badge_here = emit_spoiler_badge and first_chunk_in_seg
            first_chunk_in_seg = False
            chunk_global_idx += 1

            if use_intercut:
                src_ref = _next_scene(min(dur, 1.5), prefer_zone=prefer_zone, prefer_tags=seg_tags)
                src_ref.pop("_avail_dur", None)
                ev: dict[str, Any] = {
                    "event_id": f"EV-{ev_idx:03d}",
                    "kind": use_intercut,
                    "phase": phase,
                    "tl_start_s": round(cur, 3),
                    "tl_end_s": round(cur + dur, 3),
                    "chapter": chap or last_chapter,
                    "label": chap or work_title,
                    "body_text": str(seg.get("text") or "")[:90],
                    "transition_in": trans_in,
                    "audio_trail_s": audio_trail,
                    "spoiler_badge": badge_here,
                    "shot_number": shot_counter,
                }
                if use_intercut in ("still_ken_burns", "blur_poster") and stills:
                    st = stills[(ic_cursor + ev_idx) % len(stills)]
                    ev["still_path"] = st["path"]
                elif use_intercut == "grid_montage":
                    ev["grid_paths"] = [s["path"] for s in sources[:4]]
                    ev["source_path"] = src_ref["source_path"]
                    ev["src_in_s"] = src_ref["src_in_s"]
                elif use_intercut == "citation_card":
                    ev["label"] = f"* 비평·해석 인용 | {work_title}"
                    cite_txt = f"© {holder} — {str(seg.get('text') or '').strip()}"
                    ev["body_text"] = cite_txt if len(cite_txt) <= 130 else (cite_txt[:130].rsplit(" ", 1)[0] + "…")
                else:
                    # spotlight_freeze / freeze_callout / chapter_card fallback
                    ev["source_id"] = src_ref["source_id"]
                    ev["source_path"] = src_ref["source_path"]
                    ev["src_in_s"] = src_ref["src_in_s"]
                    emph_list = seg.get("emph") or []
                    raw_note = str(chap or (emph_list[0] if emph_list else seg.get("text") or "")).strip()
                    ev["callout_note"] = raw_note if len(raw_note) <= 28 else (raw_note[:28].rsplit(" ", 1)[0] or raw_note[:28])
                events.append(ev)
                consec_raw = 0
            else:
                explicit_rf: str | None = None
                if seg_matched:
                    ms = seg_matched[seg_cut_idx % len(seg_matched)]
                    src_obj = src_by_id.get(str(ms["source_id"]), sources[0])
                    ms_in = max(0.0, float(ms["src_in_s"]))
                    ms_out = min(float(src_obj["probe"]["duration_s"]), float(ms["src_out_s"]))
                    avail_dur = max(0.45, ms_out - ms_in)
                    use_d = min(rem, avail_dur, block_clip_s) if (story_longform and seg_cut_idx >= len(seg_matched) - 1) else min(dur, avail_dur)
                    if 0.0 < rem - use_d < 0.55 and rem <= avail_dur and rem <= block_clip_s:
                        use_d = rem
                    dur = use_d
                    picked = {
                        "source_id": str(src_obj["source_id"]),
                        "scene_id": ms.get("scene_id"),
                        "source_path": str(src_obj["path"]),
                        "src_in_s": round(ms_in, 3),
                        "src_out_s": round(ms_in + dur, 3),
                    }
                    if seg_tags:
                        picked["matched_tags"] = sorted(seg_tags)
                    _record_used(f"{src_obj['source_id']}#{ms.get('scene_id') or f'{ms_in:.2f}'}", str(src_obj["source_id"]), ms_in + dur)
                    if ms.get("reframe_mode") in ("full", "push_in", "tight_cu"):
                        explicit_rf = str(ms["reframe_mode"])
                else:
                    picked = _next_scene(dur, prefer_zone=prefer_zone, prefer_tags=seg_tags, clamp_to_shot=True)
                    avail_dur = float(picked.pop("_avail_dur", dur))
                    if clip_only_story and avail_dur >= 0.45 and dur > avail_dur:
                        dur = avail_dur
                        if 0.0 < rem - dur < 0.55 and rem <= avail_dur and rem <= block_clip_s:
                            dur = rem
                        picked["src_out_s"] = round(float(picked["src_in_s"]) + dur, 3)

                seg_cut_idx += 1
                seg_rf = explicit_rf or str(seg.get("reframe_mode") or "auto")
                if seg_rf in ("full", "push_in", "tight_cu"):
                    rf_mode = seg_rf
                    crop_pct = {"full": 0.0, "push_in": 6.0, "tight_cu": 11.0}[seg_rf]
                elif story_longform:
                    rf_mode, crop_pct = "full", 0.0
                else:
                    rf_mode, crop_pct = REFRAME_CYCLE[rf_cursor % len(REFRAME_CYCLE)]
                    rf_cursor += 1
                events.append({
                    "event_id": f"EV-{ev_idx:03d}",
                    "kind": "source_clip",
                    "phase": phase,
                    "tl_start_s": round(cur, 3),
                    "tl_end_s": round(cur + dur, 3),
                    **picked,
                    "mute_source_audio": True,
                    "reframe_mode": rf_mode,
                    "mirror_flip": False,
                    "crop_loss_pct": crop_pct,
                    "speed": 1.0,
                    "transition_in": trans_in,
                    "audio_trail_s": audio_trail,
                    "spoiler_badge": badge_here,
                    "chapter": chap or last_chapter,
                    "shot_number": shot_counter,
                })
                consec_raw += 1

            cur += dur
            ev_idx += 1
            shot_counter += 1
        tl_cursor = round(cur, 3)

    # Optional per-segment graphics (G Movie style): attach to first source_clip overlapping the segment.
    for seg in aligned.get("segments", []):
        ov = seg.get("overlay")
        if not ov:
            continue
        ss0, ss1 = float(seg.get("start_s", 0.0)), float(seg.get("end_s", 0.0))
        for ev in events:
            if ev.get("kind") == "source_clip" and float(ev["tl_start_s"]) >= ss0 - 0.01 and float(ev["tl_start_s"]) < ss1:
                ev["overlay"] = ov
                break
    prof_file = caption_profile or str(REVIEW_PROFILE_DIR / DEFAULT_PROFILE_BY_SUBMODE[submode])
    edl = {
        "version": 1,
        "route": "R-REVIEW",
        "submode": submode,
        "archetype": archetype,
        "clip_only_story": clip_only_story,
        "media_kind": media_kind,
        "rights_status": rights_status,
        "license_evidence_sha256": intake_doc.get("license_evidence_sha256"),
        "spoiler_policy": spoiler_policy,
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
            "show_chapter": False if clip_only_story else (submode != "review_shorts"),
            "show_shot_counter": (submode == "review_critique" and not clip_only_story),
            "letterbox_hud": submode == "review_summary",
        },
        "attribution": {
            "copyright_holder": holder,
            "onscreen_credit": None if (clip_only_story or intake_doc.get("rights_status") == "licensed") else f"© {holder}",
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

    elif kind == "title_card":
        # G Movie style end title: title, release/tagline, copyright -- on deep black with gold rule.
        canvas = Image.new("RGB", (w, h), (8, 9, 13))
        draw = ImageDraw.Draw(canvas)
        title = str(ev.get("title") or ev.get("label") or "")
        sub = str(ev.get("subtitle") or ev.get("body_text") or "")
        foot = str(ev.get("footer") or "")
        f_big = _font(max(54, int(h * 0.115)))
        f_mid = _font(max(30, int(h * 0.048)))
        f_foot = _font(max(20, int(h * 0.026)))
        y = int(h * 0.36)
        draw.rectangle((int(w * 0.44), y - 46, int(w * 0.56), y - 40), fill=(245, 190, 56))
        for ln in _wrap_cjk(draw, title, f_big, int(w * 0.86))[:2]:
            bb = draw.textbbox((0, 0), ln, font=f_big)
            draw.text(((w - (bb[2] - bb[0])) // 2, y), ln, fill=(255, 255, 255), font=f_big)
            y += int((bb[3] - bb[1]) * 1.25)
        if sub:
            bb = draw.textbbox((0, 0), sub, font=f_mid)
            draw.text(((w - (bb[2] - bb[0])) // 2, y + int(h * 0.04)), sub, fill=(255, 216, 78), font=f_mid)
            y += int(h * 0.12)
        if foot:
            bb = draw.textbbox((0, 0), foot, font=f_foot)
            draw.text(((w - (bb[2] - bb[0])) // 2, int(h * 0.88)), foot, fill=(170, 176, 190), font=f_foot)

    elif kind == "citation_card":
        canvas = Image.new("RGB", (w, h), (22, 20, 18))
        draw = ImageDraw.Draw(canvas)
        pad = int(w * 0.11)
        draw.rectangle((pad, int(h * 0.24), pad + 10, int(h * 0.70)), fill=(255, 196, 80))
        draw.text((pad + 34, int(h * 0.26)), str(ev.get("label") or "인용 · 출처"), fill=(255, 216, 120), font=f_small)
        y = int(h * 0.36)
        for ln in _wrap_cjk(draw, str(ev.get("body_text") or ""), f_body, int(w * 0.72))[:5]:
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

    elif kind == "spotlight_freeze":
        # Preserve original color center while dimming edges with a radial vignette + gold pill callout.
        if ev.get("source_path") and Path(ev["source_path"]).is_file():
            fp = tmp / f"{ev['event_id']}_spot.png"
            if _extract_frame(Path(ev["source_path"]), float(ev.get("src_in_s") or 0.0), fp):
                im = Image.open(fp).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
                mask = Image.new("L", (w, h), 0)
                md = ImageDraw.Draw(mask)
                cx, cy = w // 2, int(h * 0.48)
                rx, ry = int(w * 0.36), int(h * 0.36)
                md.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=255)
                mask = mask.filter(ImageFilter.GaussianBlur(radius=max(18, int(min(w, h) * 0.06))))
                dimmed = Image.blend(im, Image.new("RGB", (w, h), (8, 10, 16)), 0.52)
                canvas = Image.composite(im, dimmed, mask)
                draw = ImageDraw.Draw(canvas)
        note = str(ev.get("callout_note") or ev.get("label") or "")
        if note:
            box_w = int(w * 0.72)
            bx, by = (w - box_w) // 2, int(h * 0.11)
            box_h = max(48, int(h * 0.085))
            draw.rounded_rectangle((bx, by, bx + box_w, by + box_h), radius=box_h // 2, fill=(10, 12, 18), outline=(255, 216, 59), width=3)
            label_txt = note[:34]
            bb = draw.textbbox((0, 0), label_txt, font=f_small)
            draw.text(((w - (bb[2] - bb[0])) // 2, by + (box_h - (bb[3] - bb[1])) // 2 - 2), label_txt, fill=(255, 232, 120), font=f_small)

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
                try:
                    c_dur = float(_probe(Path(cand))["duration_s"])
                except Exception:
                    c_dur = 0.0
                ts_try = max(0.0, base_ts + idx * 0.8)
                if c_dur > 0.5 and ts_try >= c_dur - 0.2:
                    ts_try = max(0.0, round(c_dur * 0.45, 2))
                if _extract_frame(Path(cand), ts_try, fp) or _extract_frame(Path(cand), 0.5, fp):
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

    if kind in ("source_clip", "dx_quote"):
        src_file = ev.get("source_path") or ev.get("path")
        if not src_file or not Path(src_file).is_file():
            raise RuntimeError(f"missing source_path for {kind} event {ev.get('event_id')}: {src_file!r}")
        s_in = max(0.0, float(ev.get("src_in_s") or 0.0))
        rf_mode = str(ev.get("reframe_mode") or "full")
        if rf_mode == "push_in":
            # ~6% centered crop / zoom (RFU10 <=20% safe)
            cw_expr = "trunc(iw*0.94/2)*2"
            ch_expr = "trunc(ih*0.94/2)*2"
            reframe_vf = f"crop={cw_expr}:{ch_expr}:(iw-{cw_expr})/2:(ih-{ch_expr})/2,"
        elif rf_mode == "tight_cu":
            # ~11% upper-face-weighted tight crop (RFU10 <=20% safe)
            cw_expr = "trunc(iw*0.89/2)*2"
            ch_expr = "trunc(ih*0.89/2)*2"
            reframe_vf = f"crop={cw_expr}:{ch_expr}:(iw-{cw_expr})/2:trunc((ih-{ch_expr})*0.30),"
        else:
            reframe_vf = ""
        fade_vf = ",fade=t=in:st=0:d=0.22" if ev.get("transition_in") == "dip_to_black" else ""
        vf = (
            f"{reframe_vf}scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={fps}{fade_vf}"
        )
        cmd = [
            "ffmpeg", "-y", "-ss", f"{s_in:.3f}", "-t", f"{dur:.3f}", "-i", str(src_file),
            "-an", "-vf", vf, "-frames:v", str(n_frames),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out_mp4),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode != 0 or not out_mp4.is_file():
            raise RuntimeError(f"ffmpeg clip render failed for {ev['event_id']}: {r.stderr[-300:]}")
        return

    card_png = tmp / f"{ev['event_id']}_card.png"
    _make_card_image(ev, w, h, card_png, tmp)
    card_fade = ",fade=t=in:st=0:d=0.22" if ev.get("transition_in") == "dip_to_black" else ""
    if kind == "still_ken_burns":
        # Gentle 1.00 -> 1.07 zoom motion (no mirror/destructive crop)
        vf = (
            f"scale={w*2}:{h*2},zoompan=z='min(zoom+0.0008,1.07)':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n_frames}:s={w}x{h}:fps={fps}{card_fade},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(card_png), "-vf", vf,
            "-frames:v", str(n_frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out_mp4),
        ]
    else:
        base_args = ["ffmpeg", "-y", "-loop", "1", "-framerate", str(fps), "-i", str(card_png)]
        if card_fade:
            base_args += ["-vf", card_fade.lstrip(",")]
        cmd = [
            *base_args,
            "-frames:v", str(n_frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out_mp4),
        ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"ffmpeg card render failed for {ev['event_id']}: {r.stderr[-300:]}")


def chunk_korean_caption_phrases(text: str, target_chars: int = 18, max_chars: int = 24) -> list[str]:
    """Split Korean narration into natural single-line breath cues (0% word split, 0% truncation)."""
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0

    for raw_w in words:
        # Handle pathological single spaceless token longer than max_chars.
        if len(raw_w) > max_chars:
            if cur:
                chunks.append(" ".join(cur))
                cur, cur_len = [], 0
            for idx in range(0, len(raw_w), max_chars):
                chunks.append(raw_w[idx:idx + max_chars])
            continue

        cand_len = len(raw_w) if not cur else cur_len + 1 + len(raw_w)
        if cur and cand_len > max_chars:
            chunks.append(" ".join(cur))
            cur, cur_len = [raw_w], len(raw_w)
        else:
            cur.append(raw_w)
            cur_len = cand_len

        stripped = raw_w.rstrip("\"'”’)")
        has_punct = bool(re.search(r"[,.?!:;—…]$", raw_w))
        has_clause = bool(KR_CLAUSE_END_RE.search(stripped))
        if cur_len >= 10 and (has_punct or (has_clause and cur_len >= max(10, target_chars - 5))):
            chunks.append(" ".join(cur))
            cur, cur_len = [], 0
        elif cur_len >= target_chars and has_punct:
            chunks.append(" ".join(cur))
            cur, cur_len = [], 0

    if cur:
        chunks.append(" ".join(cur))
    return chunks


def _build_review_ass(edl: dict[str, Any], out_ass: Path) -> Path:
    prof = load_profile(edl["caption_profile"])
    w, h = int(edl["canvas"][0]), int(edl["canvas"][1])
    if tuple(prof.canvas) != (w, h):
        prof = prof.model_copy(update={"canvas": (w, h)})

    vo_pages: list[dict[str, Any]] = []
    dx_events: list[dict[str, Any]] = []
    is_vertical = h > w
    target_chars = 14 if is_vertical else 18
    max_chars = 18 if is_vertical else 24

    for seg in edl.get("vo_segments") or []:
        s0, s1 = float(seg["start_s"]), float(seg["end_s"])
        if s1 <= s0:
            continue
        txt = str(seg.get("text") or "").strip()
        if not txt:
            continue
        if seg.get("kind") == "dx_quote":
            dx_events.append({"start": s0, "end": s1, "text": txt, "speaker": seg.get("speaker")})
        else:
            phrases = chunk_korean_caption_phrases(txt, target_chars=target_chars, max_chars=max_chars)
            weights = [
                max(1.0, len(re.sub(r"\s+", "", ph)) + 1.5 * len(re.findall(r"[,.?!:;—…]", ph)))
                for ph in phrases
            ]
            w_sum = sum(weights) or 1.0
            span = s1 - s0
            cur_t = s0
            seg_emph = list(seg.get("emph") or [])
            for p_idx, (ph, wt) in enumerate(zip(phrases, weights)):
                end_t = s1 if p_idx == len(phrases) - 1 else cur_t + span * (wt / w_sum)
                ph_emph = [e for e in seg_emph if e and e in ph][:prof.max_emphasis_per_page]
                vo_pages.append({
                    "start": round(cur_t, 3),
                    "end": round(max(cur_t + 0.12, end_t), 3),
                    "lines": [ph],
                    "emph": ph_emph,
                })
                cur_t = end_t

    if vo_pages:
        ass_text, _ = build_ass.build_ass_text({"pages": vo_pages}, prof, mode="vo")
    else:
        ass_text = (
            f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 2\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: {prof.name},NanumGothic,42,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,80,80,40,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )

    # Append DES-89 v2.0 Layer-2 styles: DX_QUOTE, REVIEW_HUD, IP_CREDIT, SPOILER_BADGE.
    extra_styles = (
        "Style: DX_QUOTE,NanumGothic,48,&H00E8F4FF,&H00E8F4FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,3,10,0,2,120,120,190,1\n"
        "Style: REVIEW_HUD,NanumGothic,24,&H00F2F4F8,&H00F2F4F8,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,3,6,0,7,36,36,28,1\n"
        "Style: IP_CREDIT,NanumGothic,20,&H10FFFFFF,&H10FFFFFF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,3,5,0,9,36,36,28,1\n"
        "Style: SPOILER_BADGE,NanumGothic,26,&H003BD8FF,&H003BD8FF,&H00000000,&HBA000000,-1,0,0,0,100,100,0,0,3,8,0,8,40,40,34,1\n"
        "Style: DATE_STAMP,NanumGothic,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H99000000,-1,0,0,0,100,100,1,0,3,5,0,8,40,40,74,1\n"
        "Style: LOCATION_STAMP,NanumGothic,36,&H00F2F4FF,&H00F2F4FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,3,5,0,7,60,40,64,1\n"
        "Style: EMPHASIS_BIG,NanumGothic,78,&H00FFFFFF,&H00FFFFFF,&H10000000,&H99000000,-1,0,0,0,100,100,0,0,1,5,2,2,120,120,150,1\n"
    )
    ass_text = ass_text.replace("[Events]", extra_styles + "\n[Events]", 1)

    extra_events: list[str] = []
    dur_s = float(edl["duration_s"])
    for dq in dx_events:
        spk = str(dq.get("speaker") or "").strip()
        qline = f"[{spk}] “{dq['text']}”" if spk else f"“{dq['text']}”"
        extra_events.append(
            f"Dialogue: 2,{build_ass.ass_time(dq['start'])},{build_ass.ass_time(dq['end'])},DX_QUOTE,,0,0,0,,{qline}"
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

    for ev in edl.get("events") or []:
        ov = ev.get("overlay")
        if isinstance(ov, dict) and str(ov.get("text") or "").strip():
            okind = str(ov.get("kind") or "emphasis")
            style = {"date_stamp": "DATE_STAMP", "location_stamp": "LOCATION_STAMP"}.get(okind, "EMPHASIS_BIG")
            txt = str(ov["text"]).strip().replace("\n", "\\N")
            hl = str(ov.get("highlight") or "")
            if hl and hl in txt:
                txt = txt.replace(hl, "{\\c&H3B3BFF&}" + hl + "{\\c&HFFFFFF&}", 1)
            if okind == "emphasis":
                txt = "{\\fad(180,220)}" + txt
            bs = float(ov.get("start_s", ev["tl_start_s"]))
            be = float(ov.get("end_s", ev["tl_end_s"]))
            extra_events.append(
                f"Dialogue: 5,{build_ass.ass_time(bs)},{build_ass.ass_time(be)},{style},,0,0,0,,{txt}"
            )

    for ev in edl.get("events") or []:
        if ev.get("spoiler_badge") is True:
            bs = float(ev["tl_start_s"])
            be = min(dur_s, bs + 3.5)
            extra_events.append(
                f"Dialogue: 4,{build_ass.ass_time(bs)},{build_ass.ass_time(be)},SPOILER_BADGE,,0,0,0,,⚠ 여기서부터 결말 스포일러 주의"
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

    def _append_silence(tag: str, dur_s: float) -> None:
        if dur_s <= 0.02:
            return
        sp = tmp / f"pad_{tag}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{dur_s:.3f}",
             "-c:a", "pcm_s24le", str(sp)],
            capture_output=True, text=True, check=True, timeout=30,
        )
        vo_parts.append(sp)

    for i, seg in enumerate(edl.get("vo_segments") or []):
        _append_silence(f"pre_{i:03d}", float(seg.get("pause_before_s") or 0.0))
        seg_dur = max(0.2, float(seg["end_s"]) - float(seg["start_s"]))
        pw = tmp / f"aud_seg_{i:03d}.wav"
        if seg.get("kind") == "dx_quote":
            # Vocal-focus filter chain suppressing source OST bands (RFU04) + 80ms crossfades
            ev = next((e for e in edl.get("events") or [] if e.get("kind") == "dx_quote" and abs(float(e["tl_start_s"]) - float(seg["start_s"])) < 0.08), None)
            src_p = Path(str(ev.get("source_path") or ev.get("path") or "")) if ev and (ev.get("source_path") or ev.get("path")) else None
            if src_p and src_p.is_file() and _probe(src_p)["has_audio"]:
                s_in = max(0.0, float(ev.get("src_in_s") or 0.0))
                fade_out = max(0.01, seg_dur - 0.08)
                pw_raw = tmp / f"aud_seg_{i:03d}_raw.wav"
                af = (
                    "highpass=f=160,lowpass=f=4200,afftdn=nf=-22,"
                    "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180,"
                    f"afade=t=in:st=0:d=0.08,afade=t=out:st={fade_out:.3f}:d=0.08,aresample=48000"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", f"{s_in:.3f}", "-t", f"{seg_dur:.3f}", "-i", str(src_p),
                     "-vn", "-af", af, "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(pw_raw)],
                    capture_output=True, text=True, check=True, timeout=60,
                )
                try:
                    normalize_loudness(pw_raw, pw, target_lufs=target_lufs, true_peak=-1.5)
                except Exception:
                    subprocess.run(
                        ["ffmpeg", "-y", "-i", str(pw_raw), "-af", "volume=2.5,alimiter=limit=-1.5dB:level=false",
                         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(pw)],
                        capture_output=True, text=True, check=True, timeout=30,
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
        _append_silence(f"post_{i:03d}", float(seg.get("pause_after_s") or 0.0))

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
        ["ffmpeg", "-y", "-i", str(norm_wav), "-af", "alimiter=limit=-1.0dB:level=false,apad",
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


def _build_thumbnail_preview(source: Path | None, title_line: str, sub_line: str, out_jpg: Path, *, ts_s: float = 1.0) -> bool:
    base = Image.new("RGB", (1280, 720), (16, 18, 26))
    if source and source.is_file():
        if source.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            base = Image.open(source).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        else:
            with tempfile.TemporaryDirectory() as td:
                fp = Path(td) / "thumb_src.png"
                if _extract_frame(source, ts_s, fp):
                    base = Image.open(fp).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    # Dark bottom vignette for crisp 2-line KR hook legibility
    grad = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(340, 720):
        alpha = int(235 * ((y - 340) / 380.0))
        gd.line((0, y, 1280, y), fill=(0, 0, 0, alpha))
    comp = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
    draw = ImageDraw.Draw(comp)
    f1 = _font(64)
    f2 = _font(54)
    draw.text((64, 496), title_line[:18], fill=(255, 255, 255), font=f1, stroke_width=4, stroke_fill=(0, 0, 0))
    draw.text((64, 594), sub_line[:18], fill=(255, 216, 59), font=f2, stroke_width=4, stroke_fill=(0, 0, 0))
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

    arch = str(edl.get("archetype") or "")
    if arch in ("kr_story_walkthrough", "kr_promo_cliffhanger"):
        titles = [
            {"formula": "story_incident_hook", "text": f"고립된 마을에 정체 모를 존재가 나타났다… 충격적인 전개 | [{title}] 스토리 리뷰"},
            {"formula": "character_crisis_mystery", "text": f"절대 먼저 방아쇠를 당기면 안 됐던 밤, [{title}] 결말까지 한눈에"},
            {"formula": "title_story_walkthrough", "text": f"[{title}] 처음부터 결말까지 핵심 사건 총정리 ({max(3, len(chapters))}장면)"},
        ]
        thumb_line1, thumb_line2 = f"『{title}』 충격 전개", "절대 먼저 쏘지 마라"
    else:
        titles = [
            {"formula": "thesis_with_name", "text": f"결말의 숨은 의미는 무엇이었나 | [{title}] 리뷰·해석"},
            {"formula": "curiosity_withheld", "text": "아무도 눈치채지 못한 첫 장면의 복선, 마지막에 모든 게 뒤집힌다"},
            {"formula": "numeric_detail", "text": f"[{title}] 놓치면 안 되는 핵심 연출 포인트 {max(3, len(chapters))}가지"},
        ]
        thumb_line1, thumb_line2 = f"『{title}』 핵심 해석", "첫 장면이 곧 결말이었다"
    spoiler_text = {
        "none": "※ 본 영상은 스포일러 없는 리뷰입니다.",
        "partial_split": "※ 전반부는 스포일러 없이, 후반부는 결말 스포일러를 포함합니다(챕터 확인).",
        "full_spoiler": "※ 본 영상은 결말까지의 스포일러를 포함합니다.",
    }.get(spoiler, "※ 스포일러를 포함할 수 있습니다.")

    notice = str((edl.get("attribution") or {}).get("description_notice") or _default_fairuse_notice(title, holder, contact))
    master_mp4 = project / "05_out" / "master_1080p.mp4"
    thumb_jpg = project / "05_out" / "thumbnail_preview.jpg"
    # Prefer a CLEAN raw source frame/still (zero baked-in HUD/IP/subtitles) over master_mp4.
    thumb_src: Path | None = None
    thumb_ts = 1.0
    for st in intake_doc.get("stills") or []:
        cand = Path(str(st.get("path") or ""))
        if cand.is_file():
            thumb_src = cand
            break
    if thumb_src is None:
        for src in intake_doc.get("sources") or []:
            cand = Path(str(src.get("path") or ""))
            dur = float((src.get("probe") or {}).get("duration_s") or 0.0)
            if cand.is_file() and dur > 10.0:
                thumb_src = cand
                thumb_ts = round(dur * 0.35, 2)
                break
    _build_thumbnail_preview(thumb_src or (master_mp4 if master_mp4.is_file() else None), thumb_line1, thumb_line2, thumb_jpg, ts_s=thumb_ts)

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
            "lines": [thumb_line1, thumb_line2],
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
    p_in.add_argument("--rights-status", choices=("licensed", "press_kit", "promo_cliffhanger", "fair_use_critique", "unverified"), default="fair_use_critique")
    p_in.add_argument("--license-evidence", type=Path, default=None)
    p_in.add_argument("--submode", choices=tuple(DEFAULT_CANVAS_BY_SUBMODE), default="review_critique")
    p_in.add_argument("--archetype", choices=tuple(STORY_ARCHETYPES), default=None)
    p_in.add_argument("--media-kind", choices=("live_film", "anime", "mixed"), default="live_film")
    p_in.add_argument("--spoiler-policy", choices=("none", "partial_split", "full_spoiler"), default="partial_split")
    p_in.add_argument("--work-title", default="Untitled Work")
    p_in.add_argument("--copyright-holder", default="Original Rights Holder")
    p_in.add_argument("--director", default="")
    p_in.add_argument("--year", type=int, default=0)
    p_in.add_argument("--ott-link", action="append", default=[])
    p_in.add_argument("--takedown-contact", default="contact@example.com")

    p_cs = sub.add_parser("catalog-scenes", help="Extract scene contact sheets and build scene-catalog-v1.json")
    p_cs.add_argument("--project", type=Path, required=True)
    p_cs.add_argument("--cols", type=int, default=4)
    p_cs.add_argument("--rows", type=int, default=4)
    p_cs.add_argument("--reset", action="store_true")

    p_ps = sub.add_parser("plan-story", help="Generate Korean movie review script scaffold for an archetype")
    p_ps.add_argument("--project", type=Path, required=True)
    p_ps.add_argument("--archetype", choices=tuple(STORY_ARCHETYPES), default="kr_story_walkthrough")
    p_ps.add_argument("--thesis", default="")
    p_ps.add_argument("--work-title", default=None)
    p_ps.add_argument("--transcript-md", type=Path, default=None)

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

    pr = sub.add_parser("phrase-render", help="G Movie style phrase-synced render with built-in RFU gate")
    pr.add_argument("--beats", required=True)
    args = ap.parse_args(argv)
    if "phrase-render" in (sys.argv[1:2] or [""]):
        import review_phrase_cut
        review_phrase_cut.main(Path(args.beats).resolve())
        return 0
    try:
        if args.cmd == "intake":
            res = intake(
                args.project, args.source, stills=args.still, rights_status=args.rights_status,
                license_evidence=args.license_evidence, submode=args.submode, archetype=args.archetype, media_kind=args.media_kind,
                spoiler_policy=args.spoiler_policy, work_title=args.work_title, copyright_holder=args.copyright_holder,
                director_or_studio=args.director, year=args.year, ott_links=args.ott_link, takedown_contact=args.takedown_contact,
            )
            print(json.dumps({"ok": True, "sources": len(res["sources"]), "stills": len(res["stills"]), "submode": res["submode"], "archetype": res.get("archetype")}, ensure_ascii=False))
            return 0
        if args.cmd == "catalog-scenes":
            res = catalog_scenes(args.project, cols=args.cols, rows=args.rows, reset=args.reset)
            print(json.dumps({"ok": True, **res}, ensure_ascii=False))
            return 0
        if args.cmd == "plan-story":
            res = plan_story(
                args.project, archetype=args.archetype, thesis=args.thesis,
                work_title=args.work_title, transcript_md=args.transcript_md,
            )
            print(json.dumps({"ok": True, "archetype": res["archetype"], "segments": len(res["segments"]), "candidate_quotes": len(res["candidate_quotes"])}, ensure_ascii=False))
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
