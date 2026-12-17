#!/usr/bin/env python3
"""카드의 예시 문장이 실제 라우터(genre_profile.py)를 기대대로 통과하는지 검사한다.

cards/**/*.md 안의 `<!-- verify: {...} -->` 블록(파일당 여러 개 가능, JSON)을 읽는다. 키:
  phrases(list) route(str) route_any(list, 최대 2 + route_any_reason 필수)
  forbidden_routes(list) route_bucket(exact_route|question_expected|non_route_modifier)
  overlays_include(list) vertical_mode(str) axes_include({축:[값]}, 'direction.sound' 지원) id(str)
route/route_any/route_bucket 중 하나는 반드시 있어야 한다(경로 미검증 카드 금지, 8회차).
아키타입 카드(cards/*.md)는 최소 섹션(복붙 문장/반드시 들어가야 하는 말/선택 문구)을 강제한다.
README 카탈로그 수치와 실제 카드 수를 대조한다(인덱스 파일 대신 단일 assertion, 8회차 P2).
`--variants`는 natural-variants.json 골든 셋을 검사한다(dev 실패=실패, holdout 실패=경고 리포트).
종료 코드 0=전부 일치, 1=불일치. `-q`는 실패만 출력.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "video-preproduction-skills" / "scripts"))
import genre_profile as gp  # noqa: E402

PAT = re.compile(r"<!--\s*verify:\s*(\{.*?\})\s*-->", re.S)
REGISTRY = HERE.parent / "references" / "route-registry.json"
ROUTES = set(json.loads(REGISTRY.read_text(encoding="utf-8"))["routes"]) if REGISTRY.exists() else set()
BUCKETS = {"exact_route", "question_expected", "non_route_modifier"}
ARCHETYPE_SECTIONS = ("복붙 문장", "반드시 들어가야 하는 말", "선택 문구")


def axis_values(r: dict, axis: str) -> list:
    if axis == "direction.sound":
        return [r["axes"].get("direction", {}).get("sound")]
    return r["axes"].get(axis, {}).get("values", [])


def spec_errors(spec: dict, r: dict) -> list:
    errs = []
    bucket = spec.get("route_bucket")
    if bucket and bucket not in BUCKETS:
        errs.append(f"route_bucket 값 오류 {bucket}")
    if not spec.get("route") and not spec.get("route_any") and not bucket:
        errs.append("route/route_any/route_bucket 없음 (경로 미검증)")
    if bucket == "exact_route" and not spec.get("route"):
        errs.append("exact_route인데 route 없음")
    if bucket == "question_expected" and not r.get("question"):
        errs.append("question_expected인데 question 없음")
    if bucket == "non_route_modifier" and not spec.get("route_bucket_reason"):
        errs.append("non_route_modifier인데 route_bucket_reason 없음")
    if "route" in spec:
        if ROUTES and spec["route"] not in ROUTES:
            errs.append(f"route {spec['route']}가 route-registry에 없음")
        if r["route"] != spec["route"]:
            errs.append(f"route {r['route']} != {spec['route']}")
    any_routes = spec.get("route_any") or []
    if any_routes:
        if len(any_routes) > 2:
            errs.append("route_any는 최대 2개 (3개 이상이면 question_expected 검토)")
        if not spec.get("route_any_reason"):
            errs.append("route_any_reason 없음")
        if r["route"] not in any_routes:
            errs.append(f"route {r['route']} not in route_any {any_routes}")
    if r["route"] in (spec.get("forbidden_routes") or []):
        errs.append(f"route {r['route']}가 forbidden_routes에 있음")
    for o in spec.get("overlays_include", []):
        if o not in r["overlays"]:
            errs.append(f"overlay 누락 {o}")
    vm = spec.get("vertical_mode")
    if vm and r["delivery"].get("vertical_mode") != vm:
        errs.append(f"vertical_mode {r['delivery'].get('vertical_mode')} != {vm}")
    for axis, vals in spec.get("axes_include", {}).items():
        got = axis_values(r, axis)
        errs += [f"{axis}={v} 누락(실제 {got})" for v in vals if v not in got]
    return errs


def readme_count_errors() -> list:
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    errs = []
    for fam, label in (("drama", "드라마"), ("ad", "광고"), ("mv", "뮤직비디오"), ("doc", "다큐"), ("long", "롱폼")):
        actual = len(list((HERE / "cards" / "catalog" / fam).glob("*.md")))
        m = re.search(rf"\|\s*{label}[^|]*\|\s*(\d+)\s*\|", readme)
        if not m:
            errs.append(f"README에 {label} 카드 수 행 없음")
        elif int(m.group(1)) != actual:
            errs.append(f"README {label} {m.group(1)} != 실제 {actual}")
    total = sum(len(list((HERE / "cards" / "catalog" / f).glob("*.md"))) for f in ("drama", "ad", "mv", "doc", "long"))
    m = re.search(r"카탈로그 \((\d+)장", readme)
    if m and int(m.group(1)) != total:
        errs.append(f"README 카탈로그 총수 {m.group(1)} != 실제 {total}")
    return errs


def variant_errors() -> tuple[list, list]:
    path = HERE / "natural-variants.json"
    if not path.exists():
        return ["natural-variants.json 없음"], []
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    fails, warns = [], []
    for c in cases:
        r = gp.build(c["phrase"])
        errs = []
        if c.get("expect_route") and r["route"] != c["expect_route"]:
            errs.append(f"route {r['route']} != {c['expect_route']}")
        if c.get("expect_question") and not r.get("question"):
            errs.append("question 기대했으나 없음")
        if errs:
            (warns if c.get("split") == "holdout" else fails).append(f"{c['phrase']!r}: {'; '.join(errs)}")
    return fails, warns


def main() -> int:
    quiet = "-q" in sys.argv
    fails = checked = 0
    seen_ids = {}
    for card in sorted((HERE / "cards").rglob("*.md")):
        text = card.read_text(encoding="utf-8")
        if card.parent == HERE / "cards":
            for sec in ARCHETYPE_SECTIONS:
                if sec not in text:
                    print(f"FAIL {card.name}: 아키타입 섹션 누락 '{sec}'"); fails += 1
        blocks = PAT.findall(text)
        if not blocks and card.name != "INDEX.md":
            print(f"FAIL {card.name}: verify 블록 없음"); fails += 1; continue
        for raw in blocks:
            try:
                spec = json.loads(raw)
            except ValueError as e:
                print(f"FAIL {card.name}: verify JSON 파싱 실패 {e}"); fails += 1; continue
            cid = spec.get("id")
            if cid:
                if cid in seen_ids:
                    print(f"FAIL {cid}: 카드 id 중복 ({seen_ids[cid]}, {card.name})"); fails += 1
                seen_ids[cid] = card.name
            for phrase in spec["phrases"]:
                checked += 1
                errs = spec_errors(spec, gp.build(phrase))
                tag = cid or card.name
                if errs:
                    fails += 1; print(f"FAIL {tag}: {phrase!r}\n     " + "; ".join(errs))
                elif not quiet:
                    print(f"ok   {tag}: {phrase[:50]}…")
    for e in readme_count_errors():
        print(f"FAIL README 수치: {e}"); fails += 1
    if "--variants" in sys.argv:
        vf, vw = variant_errors()
        for e in vw:
            print(f"WARN holdout 변형 (라우터 사전 보강 후보): {e}")
        for e in vf:
            print(f"FAIL dev 변형: {e}"); fails += 1
        print(f"자연어 변형: dev 실패 {len(vf)}, holdout 경고 {len(vw)}")
    print(f"\n{checked}문장 검사, 실패 {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
