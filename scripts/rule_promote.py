#!/usr/bin/env python3
"""Rule promotion proposals (DES-61 D6-4): a rule's confidence moves I -> P -> V only when the outcome ledger shows it, never on belief.

For each model x genre stratum (comparisons never cross strata: model and genre confound everything) the reject rate of takes that used a rule is compared with
takes that did not. The statistic is the difference in reject rate (Cliff's delta on a binary outcome, the same statistic DES-21 genre-kb uses). Significance is
a single-step max-T permutation over all rules of the stratum (Westfall-Young): the family-wise error is controlled, not the per-rule one.

Output is a proposal. Nothing edits a matrix: a person applies a promotion, and a rule that cannot be shown stays where it is.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import yaml

PLAN = Path(__file__).resolve().parents[1] / "references" / "calibration-plan.yaml"


def load_plan(path: Path = PLAN) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["promotion"]


def reduction(u: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Per rule: reject rate WITHOUT the rule minus reject rate WITH it (positive = the rule goes with fewer rejects). u: (n, k) 0/1, y: (n,) 0/1."""
    with_n, without_n = u.sum(axis=0), (1 - u).sum(axis=0)
    with_rate = (u * y[:, None]).sum(axis=0) / np.maximum(with_n, 1)
    without_rate = ((1 - u) * y[:, None]).sum(axis=0) / np.maximum(without_n, 1)
    return without_rate - with_rate


def maxt_pvalues(u: np.ndarray, y: np.ndarray, n_perm: int, seed: int) -> np.ndarray:
    """Westfall-Young single-step adjusted p-values for the one-sided 'rule reduces rejects' statistic."""
    rng = np.random.default_rng(seed)
    obs = reduction(u, y)
    maxima = np.empty(n_perm)
    for i in range(n_perm):
        maxima[i] = reduction(u, rng.permutation(y)).max()
    return np.array([(1 + (maxima >= o).sum()) / (n_perm + 1) for o in obs])


def propose(records: list[dict], plan: dict | None = None, current: dict[str, str] | None = None) -> list[dict]:
    plan = plan or load_plan()
    current = current or {}
    labelled = [r for r in records if r.get("reviewer_verdict") in ("accepted", "rejected")]
    strata: dict[tuple, list[dict]] = {}
    for r in labelled:
        strata.setdefault((r["model"], r["genre"]), []).append(r)
    out = []
    for (model, genre), recs in sorted(strata.items()):
        rules = sorted({rid for r in recs for rid in r["rule_ids"]})
        if not rules:
            continue
        u = np.array([[1.0 if rid in r["rule_ids"] else 0.0 for rid in rules] for r in recs])
        y = np.array([1.0 if r["reviewer_verdict"] == "rejected" else 0.0 for r in recs])
        p_adj = maxt_pvalues(u, y, plan["n_perm"], plan["seed"])
        red = reduction(u, y)
        for k, rid in enumerate(rules):
            n_with, n_without = int(u[:, k].sum()), int((1 - u[:, k]).sum())
            projects = {r["project_id"] for r, row in zip(recs, u) if row[k] == 1}
            level = current.get(rid, "I")
            res = {"rule": rid, "model": model, "genre": genre, "n_with": n_with, "n_without": n_without, "projects": len(projects), "reject_rate_reduction": round(float(red[k]), 3),
                   "p_adj": round(float(p_adj[k]), 4), "from": level, "to": level, "decision": "hold"}
            step, key = ("I", "I_to_P") if level == "I" else ("P", "P_to_V") if level == "P" else (None, None)
            if step is None:
                res["reason"] = f"already {level}"
            else:
                req = plan[key]
                why = []
                if min(n_with, n_without) < req["min_n_each"]:
                    why.append(f"needs {req['min_n_each']} takes with and without the rule (has {n_with}/{n_without})")
                if len(projects) < req["min_projects"]:
                    why.append(f"seen in {len(projects)} project(s), needs {req['min_projects']}")
                if red[k] <= 0 or p_adj[k] >= plan["alpha"]:
                    why.append(f"no family-wise significant reduction (reduction {red[k]:+.2f}, adjusted p {p_adj[k]:.3f})")
                if key == "P_to_V" and red[k] < req["min_reject_rate_reduction"]:
                    why.append(f"reduction {red[k]:.2f} is below the pre-registered {req['min_reject_rate_reduction']}")
                if why:
                    res["reason"] = "; ".join(why)
                else:
                    res |= {"decision": "promote", "to": "P" if key == "I_to_P" else "V", "reason": "meets the pre-registered n, project replication and family-wise significance"}
            out.append(res)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=Path, required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import outcome_ledger  # noqa: PLC0415
    print(json.dumps(propose(outcome_ledger.read(a.project)), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
