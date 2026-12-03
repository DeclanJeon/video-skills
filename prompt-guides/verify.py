#!/usr/bin/env python3
"""카드의 예시 문장이 실제 라우터(genre_profile.py)를 기대대로 통과하는지 검사한다.

cards/**/*.md 안의 `<!-- verify: {...} -->` 블록(파일당 여러 개 가능, JSON)을 읽는다. 키:
  phrases(list) route(str, 선택) overlays_include(list, 선택) vertical_mode(str, 선택)
  axes_include({축: [값,...]}, 선택; 'direction.sound' 지원)  id(str, 선택)
종료 코드 0=전부 일치, 1=불일치. `-q` 는 실패만 출력.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "video-preproduction-skills" / "scripts"))
import genre_profile as gp  # noqa: E402

PAT = re.compile(r"<!--\s*verify:\s*(\{.*?\})\s*-->", re.S)


def route(phrase: str) -> dict:
    return gp.build(phrase)


def axis_values(r: dict, axis: str) -> list:
    if axis == "direction.sound":
        return [r["axes"].get("direction", {}).get("sound")]
    return r["axes"].get(axis, {}).get("values", [])


def main() -> int:
    quiet = "-q" in sys.argv
    fails = checked = 0
    for card in sorted((HERE / "cards").rglob("*.md")):
        text = card.read_text(encoding="utf-8")
        blocks = PAT.findall(text)
        if not blocks and card.name != "INDEX.md":
            print(f"FAIL {card.name}: verify 블록 없음"); fails += 1; continue
        for raw in blocks:
            spec = json.loads(raw)
            for phrase in spec["phrases"]:
                checked += 1
                r = route(phrase)
                errs = []
                if "route" in spec and r["route"] != spec["route"]:
                    errs.append(f"route {r['route']} != {spec['route']}")
                for o in spec.get("overlays_include", []):
                    if o not in r["overlays"]:
                        errs.append(f"overlay 누락 {o}")
                vm = spec.get("vertical_mode")
                if vm and r["delivery"].get("vertical_mode") != vm:
                    errs.append(f"vertical_mode {r['delivery'].get('vertical_mode')} != {vm}")
                for axis, vals in spec.get("axes_include", {}).items():
                    got = axis_values(r, axis)
                    errs += [f"{axis}={v} 누락(실제 {got})" for v in vals if v not in got]
                tag = spec.get("id") or card.name
                if errs:
                    fails += 1; print(f"FAIL {tag}: {phrase!r}\n     " + "; ".join(errs))
                elif not quiet:
                    print(f"ok   {tag}: {phrase[:50]}…")
    print(f"\n{checked}문장 검사, 실패 {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
