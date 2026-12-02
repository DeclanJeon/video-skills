#!/usr/bin/env python3
"""기존 연출 규칙 팩(concept-rules.yaml direction_rules) → seed 카드. 문장은 그대로 옮기고 부서·key만 배정한다.

팩 키 → (dept, phase, key): concept_check.V2_CONSUMER_MAP 의 소비처를 따른다.
forbidden_props 는 never(basis=inherited_pack), 나머지는 should. confidence=I, 근거는 '기존 규칙 팩 <id> 승계'.
usage: gdk_import_packs.py [--out genre-cards]   (멱등: seedpack.* 파일만 덮어쓴다)
"""
from __future__ import annotations
import argparse, sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import concept_check as cc  # noqa: E402

MAP = {"props_wardrobe": ("costume-designer", "P2", "design.wardrobe"),
       "forbidden_props": ("production-designer", "P2", "design.forbidden"),
       "acting_dialogue": ("performance-director", "P3", "performance.register"),
       "color_texture": ("lighting-director", "P3", "color.palette"),
       "music_sfx": ("sound-designer", "P3", "sound.music_role"),
       "camera_edit": ("cinematographer", "P3", "camera.movement"),
       "conflict_pattern": ("story-writer", "P1", "story.trope_beat"),
       "emotion_intensity": ("performance-director", "P3", "performance.intensity")}


def convert(pack: dict) -> dict | None:
    when = {k: v for k, v in pack["when"].items() if not k.startswith("direction.")}
    if len(when) != 1:
        return None
    axis, value = next(iter(when.items()))
    value = value[0] if isinstance(value, list) else value
    cid = f"GDC-seedpack.{pack['id']}"
    ds, n = [], 0
    for rk, texts in pack["rules"].items():
        if rk not in MAP:
            continue
        dept, phase, key = MAP[rk]
        for t in (texts if isinstance(texts, list) else [texts]):
            n += 1
            d = {"id": f"{cid}.D{n:02d}", "dept": dept, "phase": phase, "key": key,
                 "strength": "never" if rk == "forbidden_props" else "should", "rule": t if rk != "forbidden_props" else f"{t}을(를) 화면·소품·대사에 넣지 않는다.",
                 "confidence": "I", "evidence": [f"기존 규칙 팩 {pack['id']} 승계(concept-rules.yaml)"], "cliche_risk": "medium"}
            if rk == "forbidden_props":
                d["basis"] = "inherited_pack"
                d["terms"] = [t]                       # 산출물 텍스트 스캔용 금지어(genre_dir.py lint)
            ds.append(d)
    return {"card_id": cid, "facet": {"axis": axis, "value": value}, "version": 1, "status": "seed",
            "summary": f"기존 규칙 팩 {pack['id']} 이관", "emphasis": sorted({d["dept"] for d in ds}), "directives": ds}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "genre-cards"))
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    made = skipped = 0
    for pack in cc.DEFAULT_RULES["direction_rules"]:
        c = convert(pack)
        if c is None:
            skipped += 1; continue
        (out / f"seedpack.{pack['id']}.yaml").write_text(yaml.safe_dump(c, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
        made += 1
    print(f"seed 카드 {made}장 생성, 건너뜀 {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
