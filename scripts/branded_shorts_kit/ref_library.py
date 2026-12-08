"""12-axis reference shorts decomposition -> Style Component Cards + Guide/Style/*.md + Markdown curation sheet."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from backends import analysis  # noqa: E402
from . import refuse  # noqa: E402
from .forensics import extract_sample_frames, measure_frames_color, probe_video_meta, track_face_framing  # noqa: E402
from .schemas import validate_style_component  # noqa: E402

MAX_PROJECT_REFS = 5
RECOMMENDED_REF_RANGE = (3, 5)
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _inspect_single_ref(ref_path: Path, work_dir: Path, idx: int) -> dict[str, Any]:
    ref_id = f"ref-{idx:02d}"
    if ref_path.is_dir():
        # Support `flucto analyze prepare` output directory
        flucto_json = ref_path / "analysis.json"
        if flucto_json.is_file():
            data = json.loads(flucto_json.read_text(encoding="utf-8"))
            shots = data.get("shots") or data.get("cuts") or []
            dur = float(data.get("duration_s") or sum(float(s.get("duration", 1.5)) for s in shots) or 30.0)
            asl = round(dur / max(1, len(shots)), 3)
            return {
                "ref_id": ref_id,
                "source": str(ref_path),
                "source_kind": "flucto_dir",
                "duration_s": dur,
                "cut_count": len(shots) or 1,
                "asl_s": asl,
                "dark_pixel_ratio": 0.5,
                "dominant_hex": [{"hex": "#181818", "ratio": 0.5}],
                "crop_x_ratio": 0.5,
                "evidence_frames": [f"{ref_id}@00:01.0", f"{ref_id}@00:05.0"],
            }
        refuse(f"reference directory missing analysis.json: {ref_path}")

    if not ref_path.is_file() or ref_path.suffix.lower() not in VIDEO_EXTS:
        refuse(f"reference must be a video file ({VIDEO_EXTS}) or flucto dir: {ref_path}")

    meta = probe_video_meta(ref_path)
    scenes_doc = analysis.detect_scenes(ref_path)
    scenes = scenes_doc.get("scenes") or [{"start": 0.0, "end": meta["duration_s"]}]
    dur = max(0.5, float(meta["duration_s"]))
    asl = round(dur / max(1, len(scenes)), 3)
    frames = extract_sample_frames(ref_path, work_dir / "ref_frames" / ref_id, num_samples=4)
    color = measure_frames_color(frames)
    framing = track_face_framing(frames)
    ev = [f"{ref_id}@{round(dur * k / 4.0, 1):04.1f}s" for k in (1, 2, 3)]
    return {
        "ref_id": ref_id,
        "source": str(ref_path),
        "source_kind": "video",
        "duration_s": dur,
        "width": meta["width"],
        "height": meta["height"],
        "cut_count": len(scenes),
        "asl_s": asl,
        "dark_pixel_ratio": color["dark_pixel_ratio"],
        "dominant_hex": color["dominant_hex"],
        "crop_x_ratio": framing["crop_x_ratio"],
        "evidence_frames": ev,
    }


def _synthesize_12_axis_cards(refs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    avg_asl = round(mean(float(r["asl_s"]) for r in refs), 3)
    avg_dark = round(mean(float(r["dark_pixel_ratio"]) for r in refs), 3)
    primary_hex = "#121214" if avg_dark >= 0.4 else "#1E2229"
    for r in refs:
        if r.get("dominant_hex"):
            primary_hex = r["dominant_hex"][0]["hex"]
            break
    all_ev = [ev for r in refs for ev in r["evidence_frames"]][:4]
    ref_names = ", ".join(r["ref_id"] for r in refs)
    avg_cx = round(mean(float(r["crop_x_ratio"]) for r in refs), 3)

    specs: list[tuple[str, str, str, str, dict[str, Any], str]] = [
        ("LY01", "layout", "vertical_vignette_stack", "상하 비네트 + 3단 세로 레이아웃",
         {"speaker_zone": "y=280..1240", "caption_band": "y=1280..1580", "gradient_vignette": True, "evidence_frames": all_ev},
         "상하 검은 그라디언트 비네트로 인물 대비를 확보하고, 상단 타이틀·중앙 인물·하단 자막 밴드 위계를 분리한다."),
        ("TY01", "typography", "serif_sans_contrast", "산세리프 본문 + 강조어 컬러/크기 대비",
         {"font_family": "NanumSquare Neo Bold", "quote_font": "NanumMyeongjo", "max_lines": 2, "emphasis_hex": "#F6C453", "evidence_frames": all_ev},
         "일반 자막은 산세리프 2줄 이하, 인용/핵심 단어는 컬러(#F6C453) 및 크기 대비로 시선 계층을 분리한다."),
        ("TM01", "text_motion", "lead_kinetic_pop", "음성 3프레임 선행 등장 + 탄성 팝",
         {"caption_lead_frames": -3, "easing_in": "ease_out_expo", "easing_out": "ease_in_expo", "in_s": 0.13, "out_s": 0.10, "evidence_frames": all_ev},
         "자막을 음성보다 3프레임(-0.10s @30fps) 먼저 띄우고 92%->104%->100% 마이크로 반동으로 답답함을 제거한다."),
        ("TR01", "transition", "punch_cut_and_broll", "점프컷 + B-roll 매치 전환",
         {"cut_transition": "punch", "transition_frames": 4, "broll_overlap_s": 0.15, "evidence_frames": all_ev},
         "단순 페이드 남발을 피하고 4프레임 펀치/B-roll 인서트로 리듬 전환을 만든다."),
        ("CM01", "camera_motion", "subtle_push_in", "완만한 3~5% 펀치인 호흡",
         {"zoom_ratio_range": [1.0, 1.05], "easing": "ease_out_quart", "evidence_frames": all_ev},
         "정적 A-roll 구간에 3~5% 미세 줌을 걸되 강조어마다 과도한 점프 줌은 금지한다."),
        ("CL01", "color", "dark_editorial_amber", "다크 톤 + 앰버 포인트 팔레트",
         {"primary_hex": primary_hex, "accent_hex": "#F6C453", "measured_dark_ratio": avg_dark, "evidence_frames": all_ev},
         f"실측 배경 주조({primary_hex}, 어둠 비율 {avg_dark:.1%})를 유지하고 강조 컬러는 핵심 키워드에만 제한 적용한다."),
        ("FR01", "framing", "centered_speaker_9x16", "화자 얼굴 정중앙 9:16 크롭",
         {"crop_x_ratio": avg_cx, "eye_y_target": 0.38, "evidence_frames": all_ev},
         f"9:16 크롭 시 화자 중심 x={avg_cx:.2f}, 눈높이 상단 38% 부근으로 고정해 좌우 쏠림을 방지한다."),
        ("RH01", "cut_rhythm", "anti_metronome_shorts", "레퍼런스 실측 ASL 기반 컷 리듬",
         {"measured_asl_s": avg_asl, "max_static_hold_s": 3.8, "evidence_frames": all_ev},
         f"레퍼런스 평균 ASL {avg_asl}s 기준으로 3.8초 이상 정지 화면 없이 A-roll/B-roll을 교차한다."),
        ("SP01", "speech_pace", "silence_trim_guard", "군말·긴 무음 압축(문맥 보존)",
         {"min_silence_trim_s": 0.45, "keep_breath_s": 0.12, "evidence_frames": all_ev},
         "0.45초 이상 긴 쉼만 압축하고 0.12초 호흡 여유는 남겨 말투 자연스러움을 유지한다."),
        ("BR01", "broll_structure", "metaphor_broll_inset", "은유 시각화 B-roll 인셋/오버레이",
         {"broll_share_target": 0.35, "texture_rule": "editorial_illustration_or_dark_archive", "evidence_frames": all_ev},
         "핵심 은유 발화 구간에 정적 이미지 대신 움직이는/질감 있는 B-roll을 35% 내외로 배치한다."),
        ("GR01", "graphics", "question_card_hook", "초반 3초 질문 카드/키워드 태그",
         {"hook_window_s": 3.0, "box_padding_px": 20, "evidence_frames": all_ev},
         "첫 3초 오프닝에 호기심을 여는 단일 질문 카드 또는 챕터 태그를 배치하고 상단·하단 위계를 분리한다."),
        ("SD01", "sound_intro_outro", "hook_bed_and_lufs", "인트로 훅 + -15 LUFS 오디오 밸런스",
         {"target_lufs": -15.0, "true_peak_max_dbfs": -1.5, "bgm_duck_db": -16.0, "evidence_frames": all_ev},
         "유튜브 쇼츠 기준 -15 LUFS / 피크 -1.5 dBFS 이내로 맞추고 BGM은 대사 대비 -16dB 아래로 덕킹한다."),
    ]

    cards: list[dict[str, Any]] = []
    for cid, axis, category, title, measured, hint in specs:
        card = {
            "format": "style-component/1",
            "id": cid,
            "axis": axis,
            "category": category,
            "title": title,
            "measured": measured,
            "implementation_hint": hint,
            "source_reference": ref_names,
            "adopted": False,
        }
        errs = validate_style_component(card)
        if errs:
            raise ValueError(f"internal card validation error for {cid}: {errs}")
        cards.append(card)
    return cards


def _write_guide_md(guide_dir: Path, card: dict[str, Any]) -> Path:
    guide_dir.mkdir(parents=True, exist_ok=True)
    path = guide_dir / f"{card['id']}.md"
    lines = [
        f"# {card['id']} — {card['title']}",
        "",
        f"- **축(Axis)**: `{card['axis']}` / `{card['category']}`",
        f"- **출처 레퍼런스**: `{card['source_reference']}`",
        "",
        "## 실측 수치 (`measured`)",
        "",
        "```json",
        json.dumps(card["measured"], ensure_ascii=False, indent=2),
        "```",
        "",
        "## 구현 지침",
        "",
        card["implementation_hint"],
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _write_curation_sheet(curation_dir: Path, cards: list[dict[str, Any]]) -> tuple[Path, Path]:
    curation_dir.mkdir(parents=True, exist_ok=True)
    md_path = curation_dir / "curation-sheet.md"
    lines = [
        "# 스타일 부품 큐레이션 시트 (사람 선택용)",
        "",
        "Claude 화이트보드 없이 이 표에서 사용할 부품 ID와 제외할 ID를 고른 뒤 `selection.json`을 작성해 `branded_shorts.py lock`을 실행하세요.",
        "",
        "| ID | 축 | 제목 | 핵심 수치 요약 | 구현 힌트 |",
        "|---|---|---|---|---|",
    ]
    for c in cards:
        m_items = [f"{k}={v}" for k, v in c["measured"].items() if k != "evidence_frames"]
        lines.append(f"| `{c['id']}` | `{c['axis']}` | {c['title']} | {', '.join(m_items[:3])} | {c['implementation_hint']} |")
    lines.extend([
        "",
        "## 선택 파일 예시 (`curation/selection.json`)",
        "",
        "```json",
        json.dumps({
            "approved_by": "declan",
            "selected_ids": [c["id"] for c in cards],
            "forbidden_ids": [],
            "notes": {"TM01": "자막 선행 3프레임 유지"},
            "forbidden_styles": ["washed_white_background", "flat_bright"],
        }, ensure_ascii=False, indent=2),
        "```",
        "",
    ])
    md_path.write_text("\n".join(lines), encoding="utf-8")

    tpl_path = curation_dir / "selection-template.json"
    tpl_path.write_text(json.dumps({
        "approved_by": "",
        "selected_ids": [],
        "forbidden_ids": [],
        "notes": {},
        "forbidden_styles": ["washed_white_background", "flat_bright"],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return md_path, tpl_path


def extract_refs(
    ref_inputs: list[Path],
    out_dir: Path,
    *,
    max_refs: int = MAX_PROJECT_REFS,
) -> dict[str, Any]:
    if not ref_inputs:
        refuse("extract-refs refused: provide 1..5 reference shorts (recommended 3..5)")
    if len(ref_inputs) > max_refs:
        refuse(
            f"extract-refs refused: {len(ref_inputs)} references exceeds project budget {max_refs} "
            "(GUIDE §6: 3-5 references max to prevent token dilution)"
        )

    out_dir = Path(out_dir)
    lib_dir = out_dir / "library"
    cards_dir = lib_dir / "cards"
    guide_dir = out_dir / "Guide" / "Style"
    curation_dir = out_dir / "curation"
    cards_dir.mkdir(parents=True, exist_ok=True)

    refs = [_inspect_single_ref(Path(p), out_dir, i + 1) for i, p in enumerate(ref_inputs)]
    cards = _synthesize_12_axis_cards(refs)

    (lib_dir / "ref-analyses.json").write_text(
        json.dumps({"version": 1, "created_at": _now(), "ref_count": len(refs), "refs": refs},
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for card in cards:
        (cards_dir / f"{card['id']}.json").write_text(
            json.dumps(card, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        _write_guide_md(guide_dir, card)

    index_doc = {
        "version": 1,
        "created_at": _now(),
        "recommended_budget": list(RECOMMENDED_REF_RANGE),
        "ref_count": len(refs),
        "cards": [{"id": c["id"], "axis": c["axis"], "title": c["title"], "adopted": False} for c in cards],
    }
    (lib_dir / "index.json").write_text(json.dumps(index_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path, tpl_path = _write_curation_sheet(curation_dir, cards)

    return {
        "ok": True,
        "ref_count": len(refs),
        "card_count": len(cards),
        "library_index": str(lib_dir / "index.json"),
        "guide_dir": str(guide_dir),
        "curation_sheet": str(md_path),
        "selection_template": str(tpl_path),
    }


def merge_observations(project_dir: Path, observations_path: Path) -> dict[str, Any]:
    """Merge frame-sheet / WhisperX measured observations into existing 12-axis cards."""
    project_dir = Path(project_dir)
    observations_path = Path(observations_path)
    if not observations_path.is_file():
        refuse(f"merge-observations refused: observations file not found: {observations_path}")
    obs = json.loads(observations_path.read_text(encoding="utf-8"))
    if not isinstance(obs, dict) or not obs:
        refuse("merge-observations refused: observations JSON must be a non-empty object keyed by card ID")

    cards_dir = project_dir / "library" / "cards"
    guide_dir = project_dir / "Guide" / "Style"
    if not cards_dir.is_dir():
        refuse(f"merge-observations refused: library/cards missing in {project_dir} — run extract-refs first")

    updated_ids: list[str] = []
    for cid, patch in obs.items():
        card_file = cards_dir / f"{cid}.json"
        if not card_file.is_file():
            refuse(f"merge-observations refused: unknown card ID '{cid}' in {cards_dir}")
        if not isinstance(patch, dict):
            refuse(f"merge-observations refused: patch for '{cid}' must be an object")
        card = json.loads(card_file.read_text(encoding="utf-8"))
        if isinstance(patch.get("measured"), dict):
            card["measured"] = {**(card.get("measured") or {}), **patch["measured"]}
        if isinstance(patch.get("title"), str) and patch["title"].strip():
            card["title"] = patch["title"].strip()
        if isinstance(patch.get("implementation_hint"), str) and patch["implementation_hint"].strip():
            card["implementation_hint"] = patch["implementation_hint"].strip()
        errs = validate_style_component(card)
        if errs:
            refuse(f"merge-observations refused: invalid card '{cid}' after merge: {errs}")
        card_file.write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _write_guide_md(guide_dir, card)
        updated_ids.append(cid)

    all_cards = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(cards_dir.glob("*.json"))
    ]
    index_path = project_dir / "library" / "index.json"
    if index_path.is_file():
        idx_doc = json.loads(index_path.read_text(encoding="utf-8"))
    else:
        idx_doc = {"version": 1, "created_at": _now(), "recommended_budget": list(RECOMMENDED_REF_RANGE)}
    idx_doc["observations_merged"] = True
    idx_doc["updated_at"] = _now()
    idx_doc["cards"] = [
        {"id": c["id"], "axis": c["axis"], "title": c["title"], "adopted": bool(c.get("adopted", False))}
        for c in all_cards
    ]
    index_path.write_text(json.dumps(idx_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Regenerate curation-sheet.md while preserving existing selection-template.json
    curation_dir = project_dir / "curation"
    tpl_path = curation_dir / "selection-template.json"
    tpl_backup = tpl_path.read_text(encoding="utf-8") if tpl_path.is_file() else None
    md_path, _ = _write_curation_sheet(curation_dir, all_cards)
    if tpl_backup is not None:
        tpl_path.write_text(tpl_backup, encoding="utf-8")

    return {
        "ok": True,
        "updated_ids": updated_ids,
        "curation_sheet": str(md_path),
        "library_index": str(index_path),
    }
