#!/usr/bin/env python3
"""영상 단위 특징 → 장르 비교 → 순열 기준선 + 가족오류(FWER) 보정 판정.

게시 규칙(P-13): 보정 p < 0.05 인 특징만 후보. 없으면 "후보 없음"을 그대로 출력한다.
신뢰도 게이트(P-14): reliability.json 에서 κ<0.70 이거나 미측정인 필드를 쓰는 특징은 거부한다.
입력 manifest: {"videos":[{"vid","genre","group":"ai|human","files":["*.txt(v3)"]}]}
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from ann_schema import parse_text  # noqa: E402

RELIABILITY = Path(__file__).resolve().parent.parent / "reliability.json"
KAPPA_MIN = 0.70

# 특징: (사용 필드, 샷 → bool)
FEATURES = {
    "저조도": ({"light"}, lambda s: s.light == "L"),
    "하이키": ({"light"}, lambda s: s.light == "H"),
    "차가운 톤": ({"temp"}, lambda s: s.temp == "c"),
    "따뜻한 톤": ({"temp"}, lambda s: s.temp == "w"),
    "와이드": ({"size"}, lambda s: s.size in "WX"),
    "클로즈업(E/C)": ({"size"}, lambda s: s.size in "EC"),
    "인서트": ({"size"}, lambda s: s.size == "I"),
    "어깨너머": ({"size"}, lambda s: s.size == "O"),
    "인물 없음": ({"faces"}, lambda s: s.faces == 0),
    "다인 프레임": ({"faces"}, lambda s: s.faces >= 2),
    "고강도 표정": ({"expr"}, lambda s: s.expr in "akfc"),
    "미소": ({"expr"}, lambda s: s.expr == "s"),
    "무표정": ({"expr"}, lambda s: s.expr == "n"),
    "화면 대사 자막": ({"text"}, lambda s: s.text == "c"),
    "타이틀/UI": ({"text"}, lambda s: s.text in "tu"),
}


def usable_features(reliability: dict | None = None) -> tuple[dict, dict]:
    rel = (reliability or json.loads(RELIABILITY.read_text(encoding="utf-8")))["fields"]
    ok, rejected = {}, {}
    for name, (fields, fn) in FEATURES.items():
        bad = [f for f in fields if (rel.get(f, {}).get("kappa") or 0) < KAPPA_MIN]
        if bad:
            rejected[name] = bad
        else:
            ok[name] = fn
    return ok, rejected


def video_matrix(manifest: dict, feats: dict, base: Path | None = None) -> tuple[list[dict], np.ndarray]:
    vids, rows = [], []
    for v in manifest["videos"]:
        shots = []
        for f in v["files"]:
            p = Path(f)
            p = p if p.is_absolute() or base is None else base / p   # 상대 경로는 매니페스트 위치 기준
            shots += parse_text(p.read_text(encoding="utf-8"))
        shots = [s for s in shots if "F" not in s.flags and "O" not in s.flags]
        if not shots:
            continue
        vids.append({k: v[k] for k in ("vid", "genre", "group")} | {"n_shots": len(shots)})
        rows.append([np.mean([fn(s) for s in shots]) for fn in feats.values()])
    return vids, np.array(rows, float)


def cliff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """열마다 Cliff's delta. a:(na,k) b:(nb,k)"""
    gt = (a[:, None, :] > b[None, :, :]).mean((0, 1))
    lt = (a[:, None, :] < b[None, :, :]).mean((0, 1))
    return gt - lt


def compare(manifest: dict, genre_a: str, genre_b: str, min_videos: int = 6, n_perm: int = 2000,
            n_boot: int = 1000, seed: int = 7, reliability: dict | None = None, base: Path | None = None) -> dict:
    feats, rejected = usable_features(reliability)
    vids, X = video_matrix(manifest, feats, base)
    ia = np.array([v["genre"] == genre_a for v in vids])
    # genre_b == "*" : 나머지 모든 장르(one-vs-rest)
    ib = np.array([v["genre"] != genre_a for v in vids]) if genre_b == "*" else np.array([v["genre"] == genre_b for v in vids])
    if ia.sum() < min_videos or ib.sum() < min_videos:
        raise ValueError(f"영상 수 부족: {genre_a}={int(ia.sum())}, {genre_b}={int(ib.sum())} (최소 {min_videos})")
    rng = np.random.default_rng(seed)
    obs = cliff(X[ia], X[ib])
    # 부트스트랩 CI(영상 단위)
    boots = np.array([cliff(X[ia][rng.integers(0, ia.sum(), ia.sum())], X[ib][rng.integers(0, ib.sum(), ib.sum())])
                      for _ in range(n_boot)])
    lo, hi = np.percentile(boots, [2.5, 97.5], axis=0)
    # AI/사람 부분집합 방향 일치
    grp = np.array([v["group"] for v in vids])
    sub = {}
    for g in ("ai", "human"):
        ma, mb = ia & (grp == g), ib & (grp == g)
        sub[g] = cliff(X[ma], X[mb]) if ma.sum() and mb.sum() else np.full(X.shape[1], np.nan)
    # 순열: 장르 라벨 섞기(그룹 크기 유지) → 최대 |δ|
    idx = np.where(ia | ib)[0]; na = int(ia.sum()); maxd = np.empty(n_perm)
    for i in range(n_perm):
        perm = rng.permutation(idx)
        maxd[i] = np.abs(cliff(X[perm[:na]], X[perm[na:]])).max()
    p_fwer = np.array([(maxd >= abs(d)).mean() for d in obs])
    names = list(feats)
    table = [{"feature": names[k], "mean_a": float(X[ia][:, k].mean()), "mean_b": float(X[ib][:, k].mean()),
              "delta": float(obs[k]), "ci": [float(lo[k]), float(hi[k])],
              "delta_ai": None if np.isnan(sub["ai"][k]) else float(sub["ai"][k]),
              "delta_human": None if np.isnan(sub["human"][k]) else float(sub["human"][k]),
              "p_fwer": float(p_fwer[k])} for k in range(len(names))]
    cands = [t["feature"] for t in table if t["p_fwer"] < 0.05]
    return {"genre_a": genre_a, "genre_b": genre_b, "n_videos": {genre_a: int(ia.sum()), genre_b: int(ib.sum())},
            "rejected_fields": rejected, "perm_max_abs_delta_95": float(np.percentile(maxd, 95)),
            "table": sorted(table, key=lambda t: t["p_fwer"]), "candidates": cands,
            "verdict": f"후보 {len(cands)}개: {cands}" if cands else "후보 없음(보정 p<0.05 통과 특징 없음)"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("manifest"); ap.add_argument("genre_a"); ap.add_argument("genre_b")
    ap.add_argument("--min-videos", type=int, default=6); ap.add_argument("--perm", type=int, default=2000)
    a = ap.parse_args(argv)
    try:
        mp = Path(a.manifest)
        rep = compare(json.loads(mp.read_text(encoding="utf-8")), a.genre_a, a.genre_b, a.min_videos, a.perm, base=mp.resolve().parent)
    except ValueError as e:
        print(f"거부: {e}", file=sys.stderr); return 2
    print(json.dumps(rep, ensure_ascii=False, indent=1)); return 0


if __name__ == "__main__":
    sys.exit(main())
