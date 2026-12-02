#!/usr/bin/env python3
"""장르 연출 카드 검증·버전. 카드 = genre-cards/*.yaml (DES-20).

검사: 필수 필드, dept·phase·strength 어휘, key 등록 여부, id 유일, facet이 분류에 존재, must/never 근거 규칙, 근거 표기.
must/never 규칙: confidence=O(관측·문서화)이거나 basis ∈ {platform_fact, production_necessity, inherited_pack}.
kb_version = 카드 내용 해시 앞 7자리(같은 입력이면 같은 DIR을 보장하는 핀).
usage: gdk_build.py [--check]
"""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import concept_check as cc  # noqa: E402
import taxonomy_v2 as tv  # noqa: E402

CARDS = Path(__file__).resolve().parent.parent / "genre-cards"
MANIFEST = Path(__file__).resolve().parent.parent / "manifest.json"
EXTRA_DEPTS = {"caption-direction"}                              # 포스트 부서
PHASES = {"P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "any"}
STRENGTH = {"never": 0, "must": 1, "avoid": 2, "should": 3, "may": 4}
CONF = {"O": 0, "I": 1}
BASIS = {"platform_fact", "production_necessity", "inherited_pack"}
REQUIRED = ("id", "dept", "phase", "key", "strength", "rule", "confidence", "evidence")


def load_cards(root: Path = CARDS) -> list[dict]:
    return [cc.load_yaml(p) for p in sorted(root.glob("*.yaml")) if p.name != "keys.yaml"]


def depts() -> set[str]:
    return set(json.loads(MANIFEST.read_text(encoding="utf-8"))["skills"]) | EXTRA_DEPTS


def kb_version(cards: list[dict]) -> str:
    blob = json.dumps(sorted(cards, key=lambda c: c["card_id"]), ensure_ascii=False, sort_keys=True)
    return "gdk-" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:7]


def validate(cards: list[dict], keys: dict | None = None) -> list[str]:
    errs: list[str] = []
    keys = keys or cc.load_yaml(CARDS / "keys.yaml")
    keyset = set(keys["keys"]); dset = depts()
    tax, _ = tv.load(); axes = cc.index(tax)
    seen_cards: set[str] = set(); seen_dirs: set[str] = set()
    for c in cards:
        cid = c.get("card_id", "?")
        if cid in seen_cards:
            errs.append(f"{cid}: card_id 중복")
        seen_cards.add(cid)
        f = c.get("facet") or {}
        if f.get("axis") not in axes or f.get("value") not in axes.get(f.get("axis"), {"all": set()})["all"]:
            errs.append(f"{cid}: facet {f} 이(가) 분류에 없음")
        if not c.get("directives"):
            errs.append(f"{cid}: directives 없음")
        for d in c.get("directives", []):
            did = d.get("id", "?")
            miss = [k for k in REQUIRED if k not in d]
            if miss:
                errs.append(f"{did}: 필드 누락 {miss}"); continue
            if did in seen_dirs:
                errs.append(f"{did}: id 중복")
            seen_dirs.add(did)
            if d["dept"] not in dset: errs.append(f"{did}: 알 수 없는 dept {d['dept']!r}")
            if d["phase"] not in PHASES: errs.append(f"{did}: phase {d['phase']!r}")
            if d["strength"] not in STRENGTH: errs.append(f"{did}: strength {d['strength']!r}")
            if d["confidence"] not in CONF: errs.append(f"{did}: confidence {d['confidence']!r}")
            if d["key"] not in keyset: errs.append(f"{did}: key {d['key']!r} 미등록(keys.yaml)")
            if not isinstance(d["evidence"], list) or not d["evidence"]: errs.append(f"{did}: evidence 비어 있음")
            if d["strength"] in ("must", "never") and d["confidence"] != "O" and d.get("basis") not in BASIS and not d.get("reviewed_by"):
                errs.append(f"{did}: {d['strength']}는 confidence=O, basis∈{sorted(BASIS)}, 또는 reviewed_by(사람 검수) 필요")
            if "terms" in d and (d["strength"] != "never" or not d["terms"] or not all(isinstance(t, str) and t.strip() for t in d["terms"])):
                errs.append(f"{did}: terms는 never 지시에만, 비어 있지 않은 문자열 목록이어야 한다")
            if d["strength"] == "never" and d.get("basis") == "inherited_pack" and "terms" not in d:
                errs.append(f"{did}: 이관된 never 지시는 terms(금지어)가 필요하다")
            if len(d["rule"]) > 400: errs.append(f"{did}: rule이 너무 길다(>400자)")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0]); ap.add_argument("--check", action="store_true")
    ap.parse_args(argv)
    cards = load_cards(); errs = validate(cards)
    n = sum(len(c["directives"]) for c in cards)
    print(json.dumps({"cards": len(cards), "directives": n, "kb_version": kb_version(cards), "errors": errs}, ensure_ascii=False, indent=1))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
