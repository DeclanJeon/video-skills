#!/usr/bin/env python3
"""DES-98 runtime helper CLI for Newtake mediakit control specs.

Subcommands:
  emotion-coord      Look up 5x5 (distance x arousal) emotion cue & micro-acting
  palette            Inspect 3-part color palette cards (swatches, black_floor, wardrobe_shift)
  lighting-spec      Inspect prop-state coupling, gobo patterns, specialty setups, twilight curve
  build-9grid-prompt Generate deterministic 3-block 3x3 multicam storyboard prompt scaffold
  check-era-lock     Check period costume preset vs modern/conflicting set architecture (MKQ-02)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

PRE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PRE_ROOT.parent

EMOTION_MATRIX_PATH = PRE_ROOT / "performance-director" / "references" / "emotion-distance-matrix.yaml"
LIGHTING_SPEC_PATH = PRE_ROOT / "lighting-director" / "references" / "lighting-prop-and-gobo-rules.yaml"
PALETTE_CARDS_PATH = REPO_ROOT / "references" / "color-palette-cards.yaml"
LOCK_LOCALIZE_PATH = PRE_ROOT / "concept-benchmark" / "references" / "lock-vs-localize-schema.yaml"

_PERIOD_ERA_CONFLICTS: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
    (
        "1930s_hollywood",
        re.compile(r"1930년대\s*할리우드|1930s\s*hollywood|classic\s*hollywood\s*1930", re.I),
        re.compile(r"현대\s*(?:유리\s*)?펜트하우스|고층\s*(?:유리\s*)?아파트|미니멀\s*펜트하우스|glass\s*penthouse|modern\s*high[- ]?rise|smartphone|led\s*panel", re.I),
    ),
    (
        "joseon_palace",
        re.compile(r"한국\s*전통\s*궁중|조선\s*궁궐|당의\s*한복|joseon\s*palace", re.I),
        re.compile(r"형광등|콘크리트\s*오피스|유리\s*커튼월|스마트폰|modern\s*office|fluorescent\s*ceiling|glass\s*curtain\s*wall", re.I),
    ),
    (
        "hongkong_vintage",
        re.compile(r"홍콩\s*빈티지|hong\s*kong\s*vintage|1990s\s*hong\s*kong", re.I),
        re.compile(r"사이버펑크\s*우주선|퓨처리스틱\s*화이트\s*복도|sci[- ]?fi\s*white\s*corridor|spaceship\s*bridge", re.I),
    ),
)


def _load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def lookup_emotion_coord(distance: int | None = None, arousal: int | None = None, cue: str | None = None) -> dict[str, Any]:
    data = _load_yaml(EMOTION_MATRIX_PATH)
    anchors = data.get("anchors") or []
    if cue:
        q = cue.strip().lower()
        for a in anchors:
            if q in str(a.get("cue_ko", "")).lower() or q in str(a.get("use_for", "")).lower():
                return {"match": "cue", "anchor": a, "rules": data.get("rules", {})}
    if distance is not None and arousal is not None:
        if not (1 <= distance <= 5 and 1 <= arousal <= 5):
            raise ValueError("distance and arousal must be in 1..5")
        best = min(
            anchors,
            key=lambda a: abs(a["coord"]["distance"] - distance) + abs(a["coord"]["arousal"] - arousal),
        )
        dist = abs(best["coord"]["distance"] - distance) + abs(best["coord"]["arousal"] - arousal)
        return {
            "match": "exact" if dist == 0 else "nearest",
            "query": {"distance": distance, "arousal": arousal},
            "manhattan_delta": dist,
            "anchor": best,
            "rules": data.get("rules", {}),
        }
    return {"schema": data.get("schema"), "axes": data.get("axes"), "anchors": anchors, "rules": data.get("rules", {})}


def lookup_palette(palette_id: str | None = None) -> dict[str, Any]:
    data = _load_yaml(PALETTE_CARDS_PATH)
    palettes = data.get("palettes") or {}
    if palette_id:
        if palette_id not in palettes:
            raise KeyError(f"unknown palette_id: {palette_id!r} (available: {sorted(palettes)})")
        return {"id": palette_id, **palettes[palette_id]}
    return {"schema": data.get("schema"), "count": len(palettes), "palettes": palettes}


def lookup_lighting_spec(kind: str = "all") -> dict[str, Any]:
    data = _load_yaml(LIGHTING_SPEC_PATH)
    if kind == "all":
        return data
    if kind not in data:
        raise KeyError(f"unknown lighting spec section: {kind!r}")
    return {kind: data[kind]}


def build_9grid_prompt(
    refs: list[dict[str, str]],
    *,
    aspect: str = "16:9",
    stage_desc: str,
    sun_vector: str,
    locks: list[str] | None = None,
    panel_notes: list[str] | None = None,
) -> dict[str, Any]:
    """Assemble a DES-98 3-block 3x3 multicam storyboard prompt scaffold."""
    if not refs:
        raise ValueError("at least one reference mapping is required")
    b1_lines = []
    for idx, ref in enumerate(refs, start=1):
        name = ref.get("name", f"캐릭터{idx}")
        face_src = ref.get("face_cut", "우하단 얼굴 클로즈업 컷")
        body_src = ref.get("body_cut", "정면 전신 컷")
        wardrobe = ref.get("wardrobe", "지정 의상")
        b1_lines.append(
            f"이미지{idx}: {name} 캐릭터 시트. {face_src}으로 얼굴을, {body_src}으로 체형과 {wardrobe}을 정의한다. "
            "레이아웃과 흰 배경, 시트 테두리는 참고하지 않는다."
        )
    b2 = (
        f"【출력 형식】 단일 3×3 그리드 이미지, 얇은 흰색 여백(gutter), 각 셀은 완성된 {aspect} 영화 프레임, "
        "좌→우·상→하 순서. 텍스트·숫자·알파벳·패널 번호·자막·말풍선은 일절 넣지 않는다."
    )
    lock_lines = list(locks or [])
    if not any("발바닥" in x or "매몰" in x or "절단" in x for x in lock_lines):
        lock_lines.append("전신 컷에서는 두 발바닥까지 지면 위에 온전히 드러나게 유지하며 하반신 매몰·절단을 금지한다.")
    b3_lines = [
        "【공통 설정·전 패널 엄수】",
        f"- 무대 공간: {stage_desc}",
        f"- 전역 광원: {sun_vector} (전 9개 패널 동일 방향 상속)",
    ] + [f"- 물리 잠금: {lk}" for lk in lock_lines]
    if panel_notes:
        b3_lines.append("【패널 1–9 카메라 커버리지】")
        for i, note in enumerate(panel_notes[:9], start=1):
            b3_lines.append(f"- 패널 {i}: {note}")
    prompt = "\n".join(b1_lines + ["", b2, ""] + b3_lines)
    return {
        "schema": "multicam-9grid-prompt-v1",
        "aspect": aspect,
        "ref_count": len(refs),
        "panel_count": min(len(panel_notes or []), 9),
        "prompt": prompt,
    }


def check_era_lock(text: str, set_architecture_lock: bool = True) -> dict[str, Any]:
    """MKQ-02 checker: detect period costume presets paired with conflicting modern/era architecture."""
    findings: list[dict[str, str]] = []
    if set_architecture_lock:
        for era_id, era_pat, conflict_pat in _PERIOD_ERA_CONFLICTS:
            m_era = era_pat.search(text or "")
            m_conf = conflict_pat.search(text or "")
            if m_era and m_conf:
                findings.append({
                    "code": "MKQ-02",
                    "severity": "warning",
                    "era": era_id,
                    "costume_match": m_era.group(0),
                    "conflict_match": m_conf.group(0),
                    "message": f"시대 의상({m_era.group(0)})과 충돌하는 배경 건축({m_conf.group(0)})이 함께 지정됨",
                    "fix_hint": "set_architecture_lock 규칙에 따라 배경 건축·창호·광원을 의상 시대에 맞춘다",
                })
    return {
        "schema": "mkq02-era-lock-v1",
        "set_architecture_lock": set_architecture_lock,
        "ok": len(findings) == 0,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="DES-98 Newtake mediakit control specs CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_emo = sub.add_parser("emotion-coord")
    p_emo.add_argument("--distance", type=int)
    p_emo.add_argument("--arousal", type=int)
    p_emo.add_argument("--cue")

    p_pal = sub.add_parser("palette")
    p_pal.add_argument("--id", dest="palette_id")

    p_lgt = sub.add_parser("lighting-spec")
    p_lgt.add_argument("--section", default="all")

    p_grid = sub.add_parser("build-9grid-prompt")
    p_grid.add_argument("--stage", required=True)
    p_grid.add_argument("--sun", required=True)
    p_grid.add_argument("--aspect", default="16:9")
    p_grid.add_argument("--ref-name", action="append", default=[])
    p_grid.add_argument("--lock", action="append", default=[])

    p_era = sub.add_parser("check-era-lock")
    p_era.add_argument("--text", required=True)

    args = ap.parse_args(argv)
    try:
        if args.cmd == "emotion-coord":
            out = lookup_emotion_coord(args.distance, args.arousal, args.cue)
        elif args.cmd == "palette":
            out = lookup_palette(args.palette_id)
        elif args.cmd == "lighting-spec":
            out = lookup_lighting_spec(args.section)
        elif args.cmd == "build-9grid-prompt":
            refs = [{"name": n} for n in (args.ref_name or ["주인공"])]
            out = build_9grid_prompt(refs, aspect=args.aspect, stage_desc=args.stage, sun_vector=args.sun, locks=args.lock)
        elif args.cmd == "check-era-lock":
            out = check_era_lock(args.text)
        else:
            return 2
    except (KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
