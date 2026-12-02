#!/usr/bin/env python3
"""장르 연출 카드 사람 검수: export(검수표) → 사람이 결정 기록 → apply(반영).

이 도구는 승인을 만들어 내지 않는다. 결정 파일은 사람이 쓴다.
 decisions.yaml:  reviewer: 이름
                  decisions: {<지시 id>: {decision: approve|revise|reject, note: 선택}}
 approve → reviewed_by/reviewed_at 기록(카드의 모든 지시가 승인되면 카드 status=reviewed)
 revise  → review_note 기록(내용은 사람이 카드 YAML에서 고친다)
 reject  → 지시 삭제
검증기는 reviewed_by가 있는 지시에 한해 confidence=I 의 must/never 를 허용한다(gdk_build.py).
usage: gdk_review.py export [--out review.md] [--only-hard] | apply decisions.yaml [--cards DIR] [--date YYYY-MM-DD]
"""
from __future__ import annotations
import argparse, datetime, sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import gdk_build as gb  # noqa: E402

DECISIONS = {"approve", "revise", "reject"}


def export_md(cards: list[dict], only_hard: bool = False) -> str:
    out = ["# 장르 연출 카드 검수표", "", "각 지시를 읽고 `decisions.yaml`에 approve / revise / reject를 적는다. 근거 수준: `I`=관행, `O`=출처 있는 관측.", ""]
    for c in cards:
        ds = [d for d in c["directives"] if not only_hard or d["strength"] in ("must", "never")]
        if not ds:
            continue
        f = c["facet"]
        out += [f"## {c['card_id']}  ({f['axis']}={f['value']}, status={c.get('status')})", "", c.get("summary", ""), "",
                "| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |", "|---|---|---|---|---|---|---|---|"]
        for d in ds:
            rule = d["rule"].replace("|", "\\|")
            out.append(f"| `{d['id']}` | {d['dept']} | {d['key']} | {d['strength']} | {d['confidence']}{'/'+d['basis'] if d.get('basis') else ''} | {d.get('cliche_risk', '')} | {rule} | {'✔ '+d['reviewed_by'] if d.get('reviewed_by') else ''} |")
        out.append("")
    return "\n".join(out)


def apply(decisions: dict, cards_dir: Path, date: str | None = None) -> dict:
    reviewer = (decisions.get("reviewer") or "").strip()
    if not reviewer:
        raise ValueError("reviewer(사람 이름)가 필요하다")
    dec = decisions.get("decisions") or {}
    bad = [k for k, v in dec.items() if not isinstance(v, dict) or v.get("decision") not in DECISIONS]
    if bad:
        raise ValueError(f"decision은 {sorted(DECISIONS)} 중 하나여야 한다: {bad}")
    date = date or datetime.date.today().isoformat()
    paths = {p: yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(cards_dir.glob("*.yaml")) if p.name != "keys.yaml"}
    ids = {d["id"] for c in paths.values() for d in c["directives"]}
    unknown = sorted(set(dec) - ids)
    if unknown:
        raise ValueError(f"카드에 없는 지시 id: {unknown}")
    tally = {"approve": 0, "revise": 0, "reject": 0}
    for p, c in paths.items():
        keep, touched = [], False
        for d in c["directives"]:
            r = dec.get(d["id"])
            if r is None:
                keep.append(d); continue
            touched = True; tally[r["decision"]] += 1
            if r["decision"] == "reject":
                continue
            if r["decision"] == "approve":
                d["reviewed_by"] = reviewer; d["reviewed_at"] = date; d.pop("review_note", None)
            else:
                d["review_note"] = r.get("note") or "수정 필요"
                d.pop("reviewed_by", None); d.pop("reviewed_at", None)
            keep.append(d)
        if touched:
            c["directives"] = keep
            c["status"] = "reviewed" if keep and all(x.get("reviewed_by") for x in keep) else c.get("status", "seed")
            p.write_text(yaml.safe_dump(c, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    errs = gb.validate(gb.load_cards(cards_dir), yaml.safe_load((cards_dir / "keys.yaml").read_text(encoding="utf-8")))
    return {"applied": tally, "validation_errors": errs}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export"); e.add_argument("--out"); e.add_argument("--only-hard", action="store_true"); e.add_argument("--cards", default=str(gb.CARDS))
    a_ = sub.add_parser("apply"); a_.add_argument("decisions"); a_.add_argument("--cards", default=str(gb.CARDS)); a_.add_argument("--date")
    a = ap.parse_args(argv)
    if a.cmd == "export":
        md = export_md(gb.load_cards(Path(a.cards)), a.only_hard)
        if a.out: Path(a.out).write_text(md, encoding="utf-8"); print(f"검수표 저장: {a.out}")
        else: print(md)
        return 0
    try:
        res = apply(yaml.safe_load(Path(a.decisions).read_text(encoding="utf-8")), Path(a.cards), a.date)
    except ValueError as e_:
        print(f"거부: {e_}", file=sys.stderr); return 2
    import json; print(json.dumps(res, ensure_ascii=False)); return 1 if res["validation_errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
