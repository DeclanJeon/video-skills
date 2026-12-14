#!/usr/bin/env python3
"""Threshold calibration from labelled outcomes (DES-61 D6-0, D6-3). Without enough labels nothing is calibrated and the metric stays `uncalibrated`.

Power first: `min_n_per_group` is derived from the pre-registered effect size, alpha and power (references/calibration-plan.yaml), not from a round number.
A stratum is (metric, model, genre). Positives are `rejected` takes, negatives are `accepted` ones (`conditional` takes are left out of the fit).
A threshold is only offered when both groups reach `min_n`, the AUC is at least `min_auc`, and a seeded permutation test beats chance at alpha.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import yaml

PLAN = Path(__file__).resolve().parents[1] / "references" / "calibration-plan.yaml"


def load_plan(path: Path = PLAN) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def min_n_per_group(d: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Two-sample comparison, standardised effect d, two-sided alpha (normal approximation): n per group = 2 ((z_a + z_b) / d)^2, rounded up."""
    if d <= 0 or not 0 < alpha < 1 or not 0 < power < 1:
        raise ValueError("need d > 0, 0 < alpha < 1, 0 < power < 1")
    nd = NormalDist()
    return math.ceil(2 * ((nd.inv_cdf(1 - alpha / 2) + nd.inv_cdf(power)) / d) ** 2)


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    """P(pos > neg) with ties counted half (Mann-Whitney)."""
    gt = (pos[:, None] > neg[None, :]).mean()
    eq = (pos[:, None] == neg[None, :]).mean()
    return float(gt + 0.5 * eq)


def best_threshold(pos: np.ndarray, neg: np.ndarray) -> dict:
    """The cut that maximises Youden's J, with the direction (`>=` when rejected takes score higher)."""
    higher = auc(pos, neg) >= 0.5
    vals = np.unique(np.concatenate([pos, neg]))
    best = None
    for t in vals:
        tpr = (pos >= t).mean() if higher else (pos <= t).mean()
        fpr = (neg >= t).mean() if higher else (neg <= t).mean()
        j = tpr - fpr
        if best is None or j > best[0]:
            best = (j, float(t), float(tpr), float(fpr))
    return {"threshold": best[1], "direction": ">=" if higher else "<=", "youden_j": round(best[0], 3), "tpr": round(best[2], 3), "fpr": round(best[3], 3)}


def perm_p(pos: np.ndarray, neg: np.ndarray, n_perm: int, seed: int) -> float:
    rng = np.random.default_rng(seed)
    obs = abs(auc(pos, neg) - 0.5)
    allv = np.concatenate([pos, neg])
    np_ = len(pos)
    hits = 0
    for _ in range(n_perm):
        p = rng.permutation(allv)
        hits += abs(auc(p[:np_], p[np_:]) - 0.5) >= obs
    return (hits + 1) / (n_perm + 1)


def calibrate(records: list[dict], metric: str, plan: dict | None = None, run_id: str = "run") -> list[dict]:
    plan = plan or load_plan()
    c = plan["calibration"]
    need = min_n_per_group(c["min_detectable_effect_d"], c["alpha"], c["power"])
    strata: dict[tuple, dict[str, list[float]]] = {}
    for r in records:
        v = (r.get("observed") or {}).get(metric)
        if v is None or isinstance(v, bool) or r.get("reviewer_verdict") == "conditional" or not isinstance(v, (int, float)):
            continue
        g = strata.setdefault((r["model"], r["genre"]), {"rejected": [], "accepted": []})
        g[r["reviewer_verdict"]].append(float(v))
    out = []
    for (model, genre), g in sorted(strata.items()):
        pos, neg = np.array(g["rejected"]), np.array(g["accepted"])
        res = {"metric": metric, "model": model, "genre": genre, "n_rejected": len(pos), "n_accepted": len(neg), "min_n": need, "tolerance_basis": "uncalibrated"}
        if min(len(pos), len(neg)) < need:
            res |= {"calibration": "deferred", "reason": f"needs {need} labelled takes in each group (rejected {len(pos)}, accepted {len(neg)})"}
        else:
            a = auc(pos, neg)
            strength = max(a, 1 - a)
            p = perm_p(pos, neg, c["n_perm"], c["seed"])
            if strength < c["min_auc"] or p >= c["alpha"]:
                res |= {"calibration": "deferred", "reason": f"no usable separation (AUC {strength:.2f}, permutation p {p:.3f})", "auc": round(strength, 3), "perm_p": round(p, 4)}
            else:
                res |= {"calibration": "calibrated", "auc": round(strength, 3), "perm_p": round(p, 4), **best_threshold(pos, neg), "tolerance_basis": f"calibrated:{run_id}"}
        out.append(res)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("min-n"); p.add_argument("--d", type=float); p.add_argument("--alpha", type=float, default=0.05); p.add_argument("--power", type=float, default=0.8)
    p = sub.add_parser("run"); p.add_argument("--project", type=Path, required=True); p.add_argument("--metric", required=True); p.add_argument("--run-id", default="run")
    a = ap.parse_args(argv)
    if a.cmd == "min-n":
        plan = load_plan()["calibration"]
        print(min_n_per_group(a.d or plan["min_detectable_effect_d"], a.alpha, a.power))
        return 0
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import outcome_ledger  # noqa: PLC0415
    print(json.dumps(calibrate(outcome_ledger.read(a.project), a.metric, run_id=a.run_id), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
