#!/usr/bin/env python3
"""판독 결과(jobs/results) → aggregate 입력 manifest.

P-12: 영상의 AI/사람 구분과 장르 적합은 **META 줄(시트 판독)** 로만 정한다.
 - origin=unsure 이거나 fit=no 인 영상은 제외하고 사유를 `excluded`에 남긴다.
 - fit=partial 은 포함하되 `partial`로 표시한다(민감도 분석용).
 - 사전 분류(제목·채널)와 META가 다르면 `reclassified`에 기록한다.
usage: build_manifest.py --jobs DIR --prior prior.json --out manifest.json
 prior.json: {"vid": {"genre":"horror","group":"ai","stratum":"ai_top"}}  (사전 분류, 참고용)
"""
from __future__ import annotations
import argparse, json, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ann_schema import SchemaError, parse_result  # noqa: E402


def build(jobs: list[dict], prior: dict) -> dict:
    by_vid = defaultdict(list)
    for j in jobs:
        by_vid[j["vid"]].append(j)
    videos, excluded, reclass = [], [], []
    for vid, js in sorted(by_vid.items()):
        js.sort(key=lambda j: j["w"])
        first = Path(js[0]["result"])
        if not first.exists():
            excluded.append({"vid": vid, "reason": "첫 시트 결과 없음"}); continue
        try:
            meta, _ = parse_result(first.read_text(encoding="utf-8"), js[0]["n_shots"], need_meta=True)
        except SchemaError as e:
            excluded.append({"vid": vid, "reason": f"META 오류: {e}"}); continue
        files = [j["result"] for j in js if Path(j["result"]).exists()]
        if len(files) < len(js):
            excluded.append({"vid": vid, "reason": f"시트 결과 {len(files)}/{len(js)}만 존재"}); continue
        if meta["origin"] == "unsure":
            excluded.append({"vid": vid, "reason": "origin=unsure"}); continue
        if meta["fit"] == "no":
            excluded.append({"vid": vid, "reason": f"장르 부적합: {meta['note']}"}); continue
        pr = prior.get(vid, {})
        genre = pr.get("genre") or js[0].get("genre")
        if pr.get("group") and pr["group"] != meta["origin"]:
            reclass.append({"vid": vid, "prior": pr["group"], "sheet": meta["origin"], "note": meta["note"]})
        videos.append({"vid": vid, "genre": genre, "group": meta["origin"], "files": files,
                       "partial": meta["fit"] == "partial", "stratum": pr.get("stratum")})
    return {"videos": videos, "excluded": excluded, "reclassified": reclass}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("--jobs", required=True); ap.add_argument("--prior"); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    jobs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(a.jobs).glob("*.json"))]
    prior = json.loads(Path(a.prior).read_text(encoding="utf-8")) if a.prior else {}
    m = build(jobs, prior)
    Path(a.out).write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"videos": len(m["videos"]), "excluded": len(m["excluded"]), "reclassified": len(m["reclassified"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
