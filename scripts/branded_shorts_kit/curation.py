"""Human curation gate -> freeze style_lock.json, compile requirements.md & edit-spec.json."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import refuse
from .schemas import CARD_ID_RE, compute_canonical_sha256, validate_style_lock


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def lock_style(
    project_dir: Path,
    selection_path: Path,
    *,
    approved_by: str | None = None,
) -> dict[str, Any]:
    project_dir = Path(project_dir)
    selection_path = Path(selection_path)
    if not selection_path.is_file():
        refuse(f"lock refused: selection file not found: {selection_path}")

    sel_doc = _load_json(selection_path)
    approver = (approved_by or sel_doc.get("approved_by") or "").strip()
    if not approver:
        refuse("lock refused: approved_by is required (human curation gate)")

    selected_ids = [str(x).strip() for x in (sel_doc.get("selected_ids") or []) if str(x).strip()]
    forbidden_ids = [str(x).strip() for x in (sel_doc.get("forbidden_ids") or []) if str(x).strip()]
    if not selected_ids:
        refuse("lock refused: selected_ids must be non-empty")

    overlap = set(selected_ids) & set(forbidden_ids)
    if overlap:
        refuse(f"lock refused: selected_ids and forbidden_ids overlap: {sorted(overlap)}")

    cards_dir = project_dir / "library" / "cards"
    loaded_cards: dict[str, dict[str, Any]] = {}
    for cid in selected_ids:
        if not CARD_ID_RE.fullmatch(cid):
            refuse(f"lock refused: invalid component id '{cid}'")
        card_file = cards_dir / f"{cid}.json"
        if cards_dir.is_dir():
            if not card_file.is_file():
                refuse(f"lock refused: selected card '{cid}' not found in {cards_dir}")
            loaded_cards[cid] = _load_json(card_file)

    clip_path = project_dir / "analysis" / "clip-analysis.json"
    clip = _load_json(clip_path) if clip_path.is_file() else {}
    cl_card = loaded_cards.get("CL01", {}).get("measured", {})
    ty_card = loaded_cards.get("TY01", {}).get("measured", {})
    tm_card = loaded_cards.get("TM01", {}).get("measured", {})
    ly_card = loaded_cards.get("LY01", {}).get("measured", {})
    br_card = loaded_cards.get("BR01", {}).get("measured", {})
    fr_card = loaded_cards.get("FR01", {}).get("measured", {})

    primary_hex = str(sel_doc.get("primary_hex") or cl_card.get("primary_hex") or "#141619")
    accent_hex = str(sel_doc.get("accent_hex") or cl_card.get("accent_hex") or ty_card.get("emphasis_hex") or "#F6C453")
    gradient_vignette = bool(sel_doc["gradient_vignette"]) if "gradient_vignette" in sel_doc else bool(ly_card.get("gradient_vignette", True))
    font_family = str(sel_doc.get("font_family") or ty_card.get("font_family") or "NanumSquare Neo Bold")
    emphasis_treatment = str(sel_doc.get("emphasis_treatment") or f"accent_color:{accent_hex}_bold_pop")
    caption_hierarchy = str(sel_doc.get("caption_hierarchy") or "top_question_card_vs_bottom_2line_caption")
    broll_texture_rule = str(sel_doc.get("broll_texture_rule") or br_card.get("texture_rule") or "editorial_illustration_or_dark_archive")
    forbidden_styles = list(sel_doc.get("forbidden_styles") or ["washed_white_background", "flat_bright"])
    tone_frame_ref = str(sel_doc.get("tone_frame_ref") or (clip.get("sample_frames") or ["analysis/frames/frame_01.jpg"])[0])
    lead_frames = int(sel_doc.get("caption_lead_frames", tm_card.get("caption_lead_frames", -3)))
    easing_in = str(sel_doc.get("easing_in") or tm_card.get("easing_in") or "ease_out_expo")
    easing_out = str(sel_doc.get("easing_out") or tm_card.get("easing_out") or "ease_in_expo")
    notes = dict(sel_doc.get("notes") or {})

    lock_path = project_dir / "style_lock.json"
    prev_rev = 0
    if lock_path.is_file():
        try:
            prev_rev = int(_load_json(lock_path).get("revision") or 0)
        except (ValueError, OSError, json.JSONDecodeError):
            prev_rev = 0

    lock_doc: dict[str, Any] = {
        "format": "style-lock/1",
        "revision": prev_rev + 1,
        "approved_by": approver,
        "approved_at": _now(),
        "selected_ids": selected_ids,
        "forbidden_ids": forbidden_ids,
        "primary_hex": primary_hex,
        "accent_hex": accent_hex,
        "gradient_vignette": gradient_vignette,
        "font_family": font_family,
        "emphasis_treatment": emphasis_treatment,
        "caption_hierarchy": caption_hierarchy,
        "broll_texture_rule": broll_texture_rule,
        "forbidden_styles": forbidden_styles,
        "tone_frame_ref": tone_frame_ref,
        "caption_lead_frames": lead_frames,
        "easing_in": easing_in,
        "easing_out": easing_out,
        "notes": notes,
    }
    lock_doc["sha256"] = compute_canonical_sha256(lock_doc)
    errs = validate_style_lock(lock_doc)
    if errs:
        refuse(f"lock refused: invalid style_lock: {errs}")

    lock_path.write_text(json.dumps(lock_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Mark adopted cards in library
    index_path = project_dir / "library" / "index.json"
    if index_path.is_file():
        idx_doc = _load_json(index_path)
        sel_set = set(selected_ids)
        for item in idx_doc.get("cards") or []:
            item["adopted"] = item.get("id") in sel_set
        index_path.write_text(json.dumps(idx_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for cid, card in loaded_cards.items():
        card["adopted"] = True
        (cards_dir / f"{cid}.json").write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Compile requirements.md
    req_lines = [
        f"# 브랜디드 쇼츠 편집 요구사항 명세 (Revision {lock_doc['revision']})",
        "",
        f"- **승인자**: `{approver}` (`{lock_doc['approved_at']}`)",
        f"- **style_lock SHA-256**: `{lock_doc['sha256']}`",
        f"- **주조 / 강조 HEX**: `{primary_hex}` / `{accent_hex}`",
        f"- **상하 비네트 그라디언트**: `{gradient_vignette}`",
        f"- **폰트 / 강조 규칙**: `{font_family}` / `{emphasis_treatment}`",
        f"- **자막 선행 프레임**: `{lead_frames}f` (`{easing_in}` -> `{easing_out}`)",
        f"- **금지 스타일**: `{', '.join(forbidden_styles)}`",
        "",
        "## 채택된 스타일 부품",
        "",
    ]
    for cid in selected_ids:
        note = notes.get(cid, "")
        title = loaded_cards.get(cid, {}).get("title", cid)
        req_lines.append(f"- **`{cid}`** ({title})" + (f" — 메모: {note}" if note else ""))
        guide_file = project_dir / "Guide" / "Style" / f"{cid}.md"
        if guide_file.is_file():
            req_lines.append(f"  - 구현 가이드: `Guide/Style/{cid}.md`")
    (project_dir / "requirements.md").write_text("\n".join(req_lines) + "\n", encoding="utf-8")

    # Build/update edit-spec.json
    source_video = str(sel_doc.get("source_video") or clip.get("source_video") or "")
    crop_x = float((clip.get("framing") or {}).get("crop_x_ratio") or fr_card.get("crop_x_ratio") or 0.5)
    duration_s = float((clip.get("meta") or {}).get("duration_s") or 30.0)
    edit_spec = {
        "version": 1,
        "revision": lock_doc["revision"],
        "style_lock_sha256": lock_doc["sha256"],
        "source_video": source_video,
        "crop_x_ratio": crop_x,
        "target_duration_s": min(60.0, duration_s),
        "segments": [],
        "active_parts": selected_ids,
        "broll_overlays": [],
        "captions": [],
        "accent_words": [],
        "bgm": None,
        "part_overrides": {},
    }
    (project_dir / "edit-spec.json").write_text(json.dumps(edit_spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "revision": lock_doc["revision"],
        "style_lock": str(lock_path),
        "style_lock_sha256": lock_doc["sha256"],
        "requirements_md": str(project_dir / "requirements.md"),
        "edit_spec": str(project_dir / "edit-spec.json"),
        "selected_ids": selected_ids,
    }
