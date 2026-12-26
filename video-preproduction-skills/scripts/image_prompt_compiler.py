#!/usr/bin/env python3
"""English-Only Image Prompt Compiler & Linter (`IP01`-`IP05`) for Reference Sheets and Start/End Keyframes.

Compiles deterministic, pure-English image generation prompts from `02_bible/*.md`
(`CHR`/`LOC`/`PRP`/`WRD`/`LOOK`) and `04_board/index.csv` (Start/End keyframes),
preferring `## anchor_en` / `## prompt_en` and English parenthetical display names
(`# CHR-01 — 서연 (Seoyeon)` -> `Seoyeon`), and enforces `IP01`-`IP05` quality gates.

Lint codes:
  IP01  error    non-English CJK text detected in image generation prompt
  IP02  error    internal artifact/cut/emotion ID leaked into image prompt
  IP03  warning  missing clean-frame / no-text / no-grid negative guard
  IP04  warning  missing framing, lighting, or aspect specification
  IP05  warning  multi-shot video timeline or dialogue syntax inside a static image prompt

Usage:
  python3 video-preproduction-skills/scripts/image_prompt_compiler.py build --project <ROOT> [--write] [--json]
  python3 video-preproduction-skills/scripts/image_prompt_compiler.py lint --prompt-file <FILE> [--kind keyframe|reference] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from cp2.prompt_parse import INTERNAL_ID  # noqa: E402

_CJK_RE = re.compile(r"[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]")
_CLEAN_FRAME_RE = re.compile(
    r"\b(?:no\s+(?:text|captions?|subtitles?|watermarks?|logos?|grid|split[-\s]?screen)|clean\s+unlabeled\s+frame)\b",
    re.I,
)
_FRAMING_LIGHT_RE = re.compile(
    r"\b(?:16:9|9:16|20:9|4:5|1:1|2\.39:1|close-?up|medium\s+shot|wide\s+shot|portrait|establishing|over-the-shoulder|"
    r"\d{2,3}mm|lighting|light|daylight|backlit|rim\s+light|studio\s+light|natural\s+light)\b",
    re.I,
)
_VIDEO_TIMELINE_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*[-–]\s*\d+(?:\.\d+)?s\s*:|\bhard[-\s]?cut\b|\bthen\s+cuts?\s+to\b|\bspeaks?\s+in\s+[A-Za-z]+\s*:)",
    re.I,
)

_SHOT_SIZE_EN = {
    "ECU": "extreme close-up",
    "CU": "close-up",
    "MCU": "medium close-up",
    "MS": "medium shot",
    "MLS": "medium long shot",
    "WS": "wide shot",
    "EWS": "extreme wide establishing shot",
    "OTS": "over-the-shoulder medium close-up",
    "POV": "first-person POV shot",
    "TWO": "two-shot medium framing",
}


def _extract_section(text: str, heading: str) -> str:
    m = re.search(rf"^##[ \t]+{re.escape(heading)}[ \t]*\r?\n(.*?)(?=^#{{1,2}}[ \t]|\Z)", text, re.M | re.S | re.I)
    if not m:
        return ""
    cleaned = re.sub(r"\b(?:LOCKED|FREE)\s*:\s*", "", m.group(1), flags=re.I)
    return " ".join(cleaned.split()).strip()


def _en_display_name(text: str, fallback: str) -> str:
    first = (text.splitlines() or [""])[0].lstrip("# ").strip()
    m_en = re.search(r"\(([A-Za-z][A-Za-z0-9 _\-']{1,40})\)", first)
    if m_en:
        return m_en.group(1).strip()
    parts = re.split(r"\s*[—–]\s*|\s+-\s+", first, maxsplit=1)
    cand = parts[-1].split("(")[0].strip() if len(parts) > 1 else fallback
    return cand if (cand and not _CJK_RE.search(cand)) else fallback


def _en_anchor(text: str, fallback: str = "") -> str:
    for sec in ("anchor_en", "prompt_en", "anchor", "prompt", "description"):
        val = _extract_section(text, sec)
        if val and not _CJK_RE.search(val):
            return INTERNAL_ID.sub("the subject", val).strip()
    return fallback


def _find_bible_file(project: Path, entity_id: str) -> Path | None:
    base = entity_id.split("@", 1)[0].strip()
    for d in (project / "02_bible", project.parent / "00_season_bible", project / "00_season_bible"):
        p = d / f"{base}.md"
        if p.is_file():
            return p
    return None


def _load_look_en(project: Path) -> str:
    for d in (project / "02_bible", project.parent / "00_season_bible"):
        p = d / "LOOK.md"
        if p.is_file():
            txt = p.read_text(encoding="utf-8", errors="ignore")
            val = _en_anchor(txt)
            if val:
                return val
    return "cinematic live-action film photography, natural skin texture, coherent color palette, subtle 35mm film grain"


_SHAPE_EN = {
    "circle": "soft rounded contours and approachable curved silhouette",
    "square": "broad sturdy rectangular shoulders and grounded boxy stance",
    "triangle": "sharp angular jawline, diagonal collar lines, and kinetic triangular silhouette",
}


def _extract_shape_language_en(raw_md: str) -> str:
    """Extract DES-105 shape_language from CHR ## persona-architecture (JSON/YAML) into pure English."""
    m = re.search(r"##[ \t]+persona-architecture.*?\n```(json|yaml|yml)\s*\n(.*?)```", raw_md, re.S | re.I)
    if not m:
        return ""
    fmt, body = m.group(1).lower(), m.group(2)
    try:
        if fmt == "json":
            doc = json.loads(body)
        else:
            import yaml  # noqa: PLC0415

            doc = yaml.safe_load(body)
    except Exception:
        return ""
    if not isinstance(doc, dict):
        return ""
    sl = doc.get("shape_language")
    if not isinstance(sl, dict):
        return ""
    bits: list[str] = []
    prim = str(sl.get("primary_shape") or "").strip().lower()
    if prim in _SHAPE_EN:
        bits.append(f"primary shape language ({prim}): {_SHAPE_EN[prim]}")
    hid = str(sl.get("hidden_accent_shape") or "").strip().lower()
    if hid in _SHAPE_EN and hid != prim:
        bits.append(f"subtle hidden {hid} accent in eye corners or collar geometry")
    hook = str(sl.get("silhouette_hook") or "").strip()
    if hook and not _CJK_RE.search(hook):
        bits.append(f"clear readable silhouette: {INTERNAL_ID.sub('subject', hook)}")
    return "; ".join(bits)


def compile_reference_prompt(
    project: Path,
    entity_id: str,
    *,
    asset_kind: str = "auto",
    style_lock: str = "",
    aspect: str = "16:9",
) -> dict[str, Any]:
    """Compile a pure-English reference sheet image prompt for CHR/LOC/PRP/WRD."""
    root = project.resolve()
    base_id = entity_id.split("@", 1)[0].strip()
    kind = asset_kind.upper() if asset_kind != "auto" else base_id.split("-", 1)[0].upper()
    path = _find_bible_file(root, base_id)
    raw = path.read_text(encoding="utf-8", errors="ignore") if path else ""
    look = style_lock.strip() or _load_look_en(root)
    name = _en_display_name(raw, "subject" if kind == "CHR" else "asset")
    desc = _en_anchor(raw)

    if kind == "CHR":
        subj = desc or f"{name}, grounded cinematic character design with realistic facial structure and consistent proportions"
        shape_en = _extract_shape_language_en(raw)
        shape_clause = f" Shape design: {shape_en}." if shape_en else ""
        prompt = (
            f"Character identity reference portrait ({aspect}), {look}. "
            f"Subject: {subj}.{shape_clause} "
            "Even soft studio key lighting showing clear face, hair, age, and upper-body silhouette against a plain neutral grey backdrop. "
            "Single subject only, natural neutral expression, no text labels, no captions, no watermarks, no logos, no extra characters."
        )
    elif kind == "LOC":
        subj = desc or f"{name}, grounded film location with coherent architectural geometry and practical lighting"
        prompt = (
            f"Location establishing reference plate ({aspect}), {look}. "
            f"Environment: {subj}. "
            "Wide architectural framing establishing spatial layout, light direction, color temperature, and surface materials. "
            "Empty set with no people, no text, no captions, no watermarks, no logos, no split-screen grid."
        )
    elif kind == "PRP":
        subj = desc or f"{name}, hero physical prop with authentic surface wear and material texture"
        prompt = (
            f"Isolated hero prop reference study ({aspect}), {look}. "
            f"Object: {subj}. "
            "Clean three-quarter product framing under soft directional light revealing silhouette, scale cues, and material finish. "
            "No hands, no people, no readable text, no watermarks, no logos, no split-screen grid."
        )
    else:
        subj = desc or f"{name}, detailed film wardrobe garment with authentic fabric texture and drape"
        prompt = (
            f"Wardrobe reference plate ({aspect}), {look}. "
            f"Garment: {subj}. "
            "Full-length neutral studio framing highlighting silhouette, seams, color, and fabric weave. "
            "No text labels, no watermarks, no logos, no split-screen grid."
        )

    prompt = re.sub(r"\s+", " ", prompt).strip()
    findings = lint_image_prompt(prompt, kind="reference", expected_aspect=aspect)
    return {
        "entity_id": base_id,
        "kind": kind,
        "display_name": name,
        "aspect": aspect,
        "prompt_language": "en",
        "prompt": prompt,
        "lint_ok": not any(f["severity"] == "error" for f in findings),
        "findings": findings,
    }


def compile_keyframe_prompt(
    project: Path,
    cut_id: str,
    *,
    role: str = "start_frame",
    aspect: str = "16:9",
    shot_size: str = "MS",
    composition: str = "",
    lighting: str = "",
    pose_or_state: str = "",
    cast_ids: list[str] | tuple[str, ...] = (),
    loc_id: str = "",
    prop_ids: list[str] | tuple[str, ...] = (),
    style_lock: str = "",
) -> dict[str, Any]:
    """Compile a pure-English static Start/End keyframe image prompt grounded in bible anchors."""
    root = project.resolve()
    look = style_lock.strip() or _load_look_en(root)
    framing = _SHOT_SIZE_EN.get(shot_size.strip().upper(), shot_size.strip() or "medium shot")
    role_lbl = "Start keyframe" if role == "start_frame" else ("End keyframe" if role == "end_frame" else "Hero keyframe")

    cast_bits: list[str] = []
    for cid in cast_ids:
        p = _find_bible_file(root, cid)
        if p:
            raw = p.read_text(encoding="utf-8", errors="ignore")
            nm = _en_display_name(raw, "character")
            anc = _en_anchor(raw)
            cast_bits.append(f"{nm} ({anc})" if anc else nm)

    loc_bit = ""
    if loc_id:
        lp = _find_bible_file(root, loc_id)
        if lp:
            loc_bit = _en_anchor(lp.read_text(encoding="utf-8", errors="ignore"))

    prop_bits: list[str] = []
    for pid in prop_ids:
        pp = _find_bible_file(root, pid)
        if pp:
            p_anc = _en_anchor(pp.read_text(encoding="utf-8", errors="ignore"))
            if p_anc:
                prop_bits.append(p_anc)

    parts = [f"{role_lbl} cinematic still ({aspect}), {framing}, {look}."]
    if cast_bits:
        parts.append("Subjects: " + "; ".join(cast_bits) + ".")
    if loc_bit:
        parts.append(f"Setting: {loc_bit}.")
    if prop_bits:
        parts.append("Props: " + "; ".join(prop_bits) + ".")
    if composition and not _CJK_RE.search(composition):
        parts.append(f"Composition: {INTERNAL_ID.sub('subject', composition).strip().rstrip('.')}.")
    if pose_or_state and not _CJK_RE.search(pose_or_state):
        parts.append(f"Frozen visual state: {INTERNAL_ID.sub('subject', pose_or_state).strip().rstrip('.')}.")
    light_txt = lighting.strip() if (lighting and not _CJK_RE.search(lighting)) else "consistent motivated directional lighting and color temperature"
    parts.append(f"Lighting: {light_txt.rstrip('.')}.")
    parts.append(
        "Single unbroken photographic still frame, exact facial and wardrobe consistency, no face drift, "
        "no duplicate characters, no split-screen, no storyboard grid, no text, no captions, no watermarks, no logos."
    )
    prompt = re.sub(r"\s+", " ", " ".join(parts)).strip()
    findings = lint_image_prompt(prompt, kind="keyframe", expected_aspect=aspect)
    return {
        "cut_id": cut_id,
        "role": role,
        "aspect": aspect,
        "prompt_language": "en",
        "prompt": prompt,
        "lint_ok": not any(f["severity"] == "error" for f in findings),
        "findings": findings,
    }


def lint_image_prompt(
    prompt: str,
    *,
    kind: str = "keyframe",
    expected_aspect: str | None = None,
) -> list[dict[str, str]]:
    """Run IP01-IP05 checks on a single image generation prompt."""
    findings: list[dict[str, str]] = []
    text = (prompt or "").strip()

    def add(code: str, severity: str, message: str) -> None:
        findings.append({"code": code, "severity": severity, "target": kind, "message": message})

    cjk_hits = _CJK_RE.findall(text)
    if cjk_hits:
        add("IP01", "error", f"image prompt contains {len(cjk_hits)} non-English CJK character(s); all image prompts must be English")

    id_hit = INTERNAL_ID.search(text)
    if id_hit:
        add("IP02", "error", f"internal ID '{id_hit.group(0)}' leaked into image prompt")

    if not _CLEAN_FRAME_RE.search(text):
        add("IP03", "warning", "image prompt missing clean-frame negative guard (no text / no watermark / no split-screen grid)")

    if not _FRAMING_LIGHT_RE.search(text) or (expected_aspect and expected_aspect not in text):
        add("IP04", "warning", f"image prompt missing framing, lighting, or aspect ({expected_aspect or 'ratio'}) specification")

    if _VIDEO_TIMELINE_RE.search(text):
        add("IP05", "warning", "static image prompt contains multi-shot video timeline or spoken dialogue syntax")

    return findings


def _split_ids(raw: str | None) -> list[str]:
    return [x.split("@", 1)[0].strip() for x in (raw or "").split(";") if x.strip()]


def build_project_image_prompts(project: Path, *, write: bool = False) -> dict[str, Any]:
    """Compile all bible reference prompts and board Start/End keyframe prompts for a project."""
    root = project.resolve()
    header_path = root / "04_board" / "index-header.json"
    header = json.loads(header_path.read_text(encoding="utf-8")) if header_path.is_file() else {}
    aspect = str(header.get("aspect") or "16:9")

    ref_prompts: list[dict[str, Any]] = []
    bible_dir = root / "02_bible"
    if bible_dir.is_dir():
        for prefix in ("CHR", "LOC", "PRP", "WRD"):
            for md in sorted(bible_dir.glob(f"{prefix}-*.md")):
                ref_prompts.append(compile_reference_prompt(root, md.stem, asset_kind=prefix, aspect=aspect))

    keyframe_prompts: list[dict[str, Any]] = []
    board_csv = root / "04_board" / "index.csv"
    if board_csv.is_file():
        with board_csv.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                cid = (row.get("cut") or "").strip()
                if not cid:
                    continue
                cast = [x for x in _split_ids(row.get("characters_visible")) if x.startswith("CHR-")]
                locs = [x for x in _split_ids(row.get("location")) if x.startswith("LOC-")]
                props = [x for x in _split_ids(row.get("props")) if x.startswith("PRP-")]
                sz = (row.get("shot_size") or "MS").strip()
                start_src = (row.get("start_source") or "keyframe").strip()
                if start_src != "prev_tail":
                    keyframe_prompts.append(
                        compile_keyframe_prompt(
                            root,
                            cid,
                            role="start_frame",
                            aspect=aspect,
                            shot_size=sz,
                            cast_ids=cast,
                            loc_id=locs[0] if locs else "",
                            prop_ids=props,
                            pose_or_state=(row.get("action") or ""),
                        )
                    )
                end_state = (row.get("end_state") or "").strip()
                if end_state and end_state.upper() != "TBD":
                    keyframe_prompts.append(
                        compile_keyframe_prompt(
                            root,
                            cid,
                            role="end_frame",
                            aspect=aspect,
                            shot_size=sz,
                            cast_ids=cast,
                            loc_id=locs[0] if locs else "",
                            prop_ids=props,
                            pose_or_state=end_state,
                        )
                    )

    all_findings = [
        {**f, "item": item.get("entity_id") or f"{item.get('cut_id')}:{item.get('role')}"}
        for item in (*ref_prompts, *keyframe_prompts)
        for f in item.get("findings") or []
    ]
    out: dict[str, Any] = {
        "format": "image-prompts/1",
        "prompt_language": "en",
        "aspect": aspect,
        "reference_count": len(ref_prompts),
        "keyframe_count": len(keyframe_prompts),
        "references": ref_prompts,
        "keyframes": keyframe_prompts,
        "ok": not any(f["severity"] == "error" for f in all_findings),
        "finding_count": len(all_findings),
        "findings": all_findings,
    }
    if write:
        dest = root / "05_sheet" / "image-prompts-v1.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out["written_path"] = str(dest)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_b = sub.add_parser("build", help="Compile English reference & keyframe image prompts for a project")
    p_b.add_argument("--project", type=Path, required=True)
    p_b.add_argument("--write", action="store_true")
    p_b.add_argument("--json", action="store_true", dest="as_json")

    p_l = sub.add_parser("lint", help="Lint an image prompt file (IP01-IP05)")
    p_l.add_argument("--prompt-file", type=Path, required=True)
    p_l.add_argument("--kind", choices=("keyframe", "reference"), default="keyframe")
    p_l.add_argument("--aspect", default=None)
    p_l.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.cmd == "build":
        res = build_project_image_prompts(args.project, write=args.write)
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"image-prompts: refs={res['reference_count']} keyframes={res['keyframe_count']} findings={res['finding_count']} ok={res['ok']}")
        return 0 if res["ok"] else 1

    text = args.prompt_file.read_text(encoding="utf-8")
    findings = lint_image_prompt(text, kind=args.kind, expected_aspect=args.aspect)
    ok = not any(f["severity"] == "error" for f in findings)
    if args.as_json:
        print(json.dumps({"ok": ok, "findings": findings}, ensure_ascii=False, indent=2))
    else:
        print(f"image-prompt-lint: findings={len(findings)} ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
