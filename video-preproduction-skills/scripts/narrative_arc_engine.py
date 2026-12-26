#!/usr/bin/env python3
"""DES-104 W4: Universal Serial Narrative Arc, Multi-Horizon Foreshadowing & Domino-Hook Engine (`NA01`-`NA10`).

Genre-agnostic deterministic architecture & scoring engine for any multi-episode series
(mystery, historical palace drama, fantasy, thriller, romance, sci-fi, web drama).

Core universal algorithms encoded over `series-narrative-graph.json`:
  1. Multi-horizon foreshadowing (`short` 1-2ep / `mid` 3-5ep / `long` 6-12ep) + gradual `clue_beats` cadence
  2. Case-to-Conspiracy DAG (individual episode `micro_case` feeds `macro_arcs`)
  3. Domino Hook causal chain (`case_resolution -> unintended_fallout -> next_ep.inciting_trigger`)
  4. Curiosity Pressure Band (`2 <= active_open_questions <= 4` per episode)
  5. 4-Actor Information Asymmetry (`audience`/`protagonist`/`partner`/`antagonist`) + Chemistry Temperature evolution
  6. Deterministic `binge_score` (0-100) highlighting weak episodes

Lint codes:
  NA01  error    invalid schema, missing episodes, or non-monotonic/duplicate episode order
  NA02  warning  mid/long foreshadow neglected >=2 consecutive episodes without clue_beats
  NA03  warning  unpaid foreshadow by final episode or payoff without plant / out of order
  NA04  warning  >=2 consecutive episodes disconnected from every macro_arc (filler stall)
  NA05  warning  broken domino hook (ep[N] lacks unintended_fallout -> ep[N+1] inciting_trigger link)
  NA06  warning  curiosity starvation (<2 active open questions at episode end, except final ep)
  NA07  warning  mystery overload (>4 active open questions at episode end)
  NA08  warning  >=2 consecutive episodes with 0 four-actor knowledge_shifts
  NA09  warning  >=3 consecutive episodes with 0 lead chemistry_delta temperature shift
  NA10  info     binge_score (0-100) summary and weakest-episode diagnostic

Usage:
  python3 video-preproduction-skills/scripts/narrative_arc_engine.py scaffold --project <ROOT> --episodes 6 --title "..." [--write]
  python3 video-preproduction-skills/scripts/narrative_arc_engine.py check --project <ROOT> [--json]
  python3 video-preproduction-skills/scripts/narrative_arc_engine.py score --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

GRAPH_FILE = "series-narrative-graph.json"
VALID_HORIZONS = frozenset({"short", "mid", "long"})
VALID_ACTORS = frozenset({"audience", "protagonist", "partner", "antagonist"})
VALID_KNOWLEDGE_STATES = frozenset({"unknown", "suspected", "partial", "known"})


def _ep_num(code: Any) -> int | None:
    if isinstance(code, int):
        return code
    m = re.search(r"(\d+)", str(code or ""))
    return int(m.group(1)) if m else None


def find_graph_path(project: Path) -> Path | None:
    root = project.resolve()
    for cand in (
        root / GRAPH_FILE,
        root / "00_season_bible" / GRAPH_FILE,
        root.parent / "00_season_bible" / GRAPH_FILE,
    ):
        if cand.is_file():
            return cand
    return None


def scaffold_graph(title: str, episodes: int = 6) -> dict[str, Any]:
    """Generate a genre-agnostic multi-horizon serial narrative graph skeleton."""
    n = max(2, int(episodes))
    mid_payoff = f"EP{max(3, min(n - 1, n // 2 + 1)):02d}"
    long_payoff = f"EP{max(2, n - 1):02d}"
    final_ep = f"EP{n:02d}"

    clues_long = [
        {"ep": f"EP{k:02d}", "clue": f"장기 비밀 단서 {idx + 1} (예: 습관·물증·제3자의 반응)"}
        for idx, k in enumerate(range(2, max(3, n - 1), 2))
    ]
    ep_rows: list[dict[str, Any]] = []
    for k in range(1, n + 1):
        ep_id = f"EP{k:02d}"
        is_last = k == n
        ep_rows.append({
            "ep": ep_id,
            "inciting_trigger_id": f"TRIG-{ep_id}" if k > 1 else "TRIG-INIT",
            "micro_case": f"{ep_id} 개별 사건 (주인공의 내부 모순·집착이 사건을 점화)",
            "case_resolution": f"{ep_id} 핵심 단서 규명 및 1차 해소(카타르시스)",
            "unintended_fallout": "" if is_last else f"{ep_id} 해결 과정의 발각/대가/새 지위 변화가 다음 화 사건을 촉발",
            "next_ep_trigger_id": "" if is_last else f"TRIG-EP{k + 1:02d}",
            "feeds_macro_arc": "ARC-01" if k % 2 == 1 else "ARC-02",
            "opened_questions": [] if is_last else ([f"Q-L01", f"Q-M01", f"Q-S{k:02d}"] if k == 1 else [f"Q-S{k:02d}"]),
            "answered_questions": (["Q-L01", "Q-M01", f"Q-S{k - 1:02d}"] if is_last else ([f"Q-S{k - 1:02d}"] if k > 1 else [])),
            "knowledge_shifts": [
                {
                    "secret_id": "SEC-MAIN",
                    "actor": "audience" if k % 2 == 1 else "partner",
                    "from": "unknown" if k <= 2 else "suspected",
                    "to": "suspected" if k <= 2 else "partial",
                }
            ],
            "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": min(10, 1 + k)},
        })

    return {
        "format": "series-narrative-graph/1",
        "doc": "DES-104",
        "series_title": title,
        "planned_episodes": n,
        "macro_arcs": [
            {"id": "ARC-01", "title": "외부 거대 음모 / 세계 위기 아크", "climax_ep": final_ep},
            {"id": "ARC-02", "title": "주인공·파트너의 정체·혈통 비밀 아크", "climax_ep": long_payoff},
        ],
        "foreshadows": [
            {
                "id": "FS-S01",
                "horizon": "short",
                "summary": "1화 단기 복선 (즉각 능력 입증 및 보상)",
                "planted_ep": "EP01",
                "clue_beats": [],
                "payoff_ep": "EP02",
                "feeds_macro_arc": "ARC-01",
            },
            {
                "id": "FS-M01",
                "horizon": "mid",
                "summary": "중기 반전 복선 (개별 사건들의 배후 연결)",
                "planted_ep": "EP01",
                "clue_beats": [{"ep": "EP02", "clue": "중간 배후 흔적 노출"}],
                "payoff_ep": mid_payoff,
                "feeds_macro_arc": "ARC-01",
            },
            {
                "id": "FS-L01",
                "horizon": "long",
                "summary": "장기 시즌 비밀 (혈통·위장 신분·거대 내전)",
                "planted_ep": "EP01",
                "clue_beats": clues_long,
                "payoff_ep": long_payoff,
                "feeds_macro_arc": "ARC-02",
            },
        ],
        "episodes": ep_rows,
    }


def evaluate_graph(graph: Any) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []

    def add(code: str, target: str, message: str, severity: str = "warning") -> None:
        findings.append({"code": code, "severity": severity, "target": target, "message": message})

    if not isinstance(graph, dict) or graph.get("format") != "series-narrative-graph/1":
        add("NA01", "graph", "missing or invalid format (expected 'series-narrative-graph/1')", severity="error")
        return {"ok": False, "doc": "DES-104", "binge_score": 0, "findings": findings, "episode_metrics": []}

    episodes = graph.get("episodes")
    if not isinstance(episodes, list) or len(episodes) < 2:
        add("NA01", "episodes", "series-narrative-graph requires >=2 episodes", severity="error")
        return {"ok": False, "doc": "DES-104", "binge_score": 0, "findings": findings, "episode_metrics": []}

    ep_nums: list[int] = []
    ep_by_num: dict[int, dict[str, Any]] = {}
    for idx, ep in enumerate(episodes):
        if not isinstance(ep, dict):
            add("NA01", f"episodes[{idx}]", "episode entry must be an object", severity="error")
            continue
        num = _ep_num(ep.get("ep"))
        if num is None or num in ep_by_num:
            add("NA01", f"episodes[{idx}]", f"missing or duplicate episode id: {ep.get('ep')!r}", severity="error")
            continue
        if ep_nums and num <= ep_nums[-1]:
            add("NA01", str(ep.get("ep")), "episodes must be strictly ordered by ascending episode number", severity="error")
        ep_nums.append(num)
        ep_by_num[num] = ep

    if any(f["severity"] == "error" for f in findings):
        return {"ok": False, "doc": "DES-104", "binge_score": 0, "findings": findings, "episode_metrics": []}

    final_num = ep_nums[-1]
    macro_ids = {str(a.get("id")).strip() for a in (graph.get("macro_arcs") or []) if isinstance(a, dict) and a.get("id")}

    # 1. Foreshadow checks: NA02 (neglected mid/long clue_beats) & NA03 (unpaid/inverted plant->payoff)
    foreshadows = [f for f in (graph.get("foreshadows") or []) if isinstance(f, dict)]
    for fs in foreshadows:
        fid = str(fs.get("id") or "FS-?")
        horizon = str(fs.get("horizon") or "mid").strip().lower()
        p_num = _ep_num(fs.get("planted_ep"))
        pay_num = _ep_num(fs.get("payoff_ep"))
        carryover = bool(fs.get("season_carryover"))
        if p_num is None:
            add("NA03", fid, f"{fid} has no planted_ep")
            continue
        if pay_num is None:
            if not carryover:
                add("NA03", fid, f"{fid} planted in EP{p_num:02d} has no payoff_ep (and no season_carryover=true)")
        elif pay_num <= p_num:
            add("NA03", fid, f"{fid} payoff_ep (EP{pay_num:02d}) must be strictly after planted_ep (EP{p_num:02d})")

        # NA02: mid/long foreshadow must drop a clue_beat at least every 2 episodes between plant and payoff
        end_bound = pay_num if (pay_num is not None and pay_num > p_num) else final_num
        if horizon in ("mid", "long") and (end_bound - p_num) >= 3:
            clue_eps = sorted({
                n for cb in (fs.get("clue_beats") or [])
                if isinstance(cb, dict) and (n := _ep_num(cb.get("ep"))) is not None and p_num < n < end_bound
            })
            checkpoints = [p_num, *clue_eps, end_bound]
            max_gap = max(b - a - 1 for a, b in zip(checkpoints, checkpoints[1:]))
            if max_gap >= 2:
                add(
                    "NA02",
                    fid,
                    f"{horizon} foreshadow {fid} goes {max_gap} consecutive episodes without a clue_beat between EP{p_num:02d} and EP{end_bound:02d}",
                )

    # 2. Per-episode walk: NA04 (macro arc DAG), NA05 (domino hook), NA06/NA07 (curiosity band 2..4),
    # NA08 (knowledge shifts), NA09 (chemistry evolution)
    active_questions: list[str] = []
    disconnected_streak = 0
    zero_knowledge_streak = 0
    stagnant_chem_streak = 0
    prev_temp_by_pair: dict[str, float] = {}
    ep_metrics: list[dict[str, Any]] = []

    for idx, num in enumerate(ep_nums):
        ep = ep_by_num[num]
        ep_id = str(ep.get("ep") or f"EP{num:02d}")
        is_last = idx == len(ep_nums) - 1
        ep_penalties = 0

        # NA04: Case-to-Conspiracy DAG
        fed_arc = str(ep.get("feeds_macro_arc") or "").strip()
        if fed_arc and (not macro_ids or fed_arc in macro_ids):
            disconnected_streak = 0
        else:
            disconnected_streak += 1
            if disconnected_streak >= 2:
                add("NA04", ep_id, f"{ep_id} is the {disconnected_streak}nd consecutive episode disconnected from macro_arcs (filler risk)")
                ep_penalties += 12

        # NA05: Domino Hook causal link ep[N].unintended_fallout -> ep[N+1].inciting_trigger_id
        if not is_last:
            nxt = ep_by_num[ep_nums[idx + 1]]
            nxt_id = str(nxt.get("ep") or f"EP{ep_nums[idx + 1]:02d}")
            fallout = str(ep.get("unintended_fallout") or "").strip()
            out_trig = str(ep.get("next_ep_trigger_id") or "").strip()
            in_trig = str(nxt.get("inciting_trigger_id") or "").strip()
            if not fallout:
                add("NA05", ep_id, f"{ep_id} missing unintended_fallout (resolution does not causally trigger {nxt_id})")
                ep_penalties += 15
            elif out_trig and in_trig and out_trig != in_trig:
                add("NA05", f"{ep_id}->{nxt_id}", f"domino hook mismatch: {ep_id}.next_ep_trigger_id={out_trig!r} != {nxt_id}.inciting_trigger_id={in_trig!r}")
                ep_penalties += 15
            elif not out_trig or not in_trig:
                add("NA05", f"{ep_id}->{nxt_id}", f"missing causal trigger ID linking {ep_id} fallout to {nxt_id} inciting beat")
                ep_penalties += 10

        # NA06 / NA07: Curiosity Pressure Band (2..4 active open questions)
        for q in ep.get("answered_questions") or []:
            qs = str(q).strip()
            if qs in active_questions:
                active_questions.remove(qs)
        for q in ep.get("opened_questions") or []:
            qs = str(q).strip()
            if qs and qs not in active_questions:
                active_questions.append(qs)
        q_count = len(active_questions)
        if not is_last:
            if q_count < 2:
                add("NA06", ep_id, f"{ep_id} ends with only {q_count} active open question(s) (target band: 2-4)")
                ep_penalties += 12
            elif q_count > 4:
                add("NA07", ep_id, f"{ep_id} ends with {q_count} active open questions (>4 overload risk)")
                ep_penalties += 8

        # NA08: 4-actor knowledge asymmetry shifts
        valid_shifts = [
            ks for ks in (ep.get("knowledge_shifts") or [])
            if isinstance(ks, dict)
            and str(ks.get("actor") or "").lower() in VALID_ACTORS
            and str(ks.get("from") or "").lower() != str(ks.get("to") or "").lower()
        ]
        if valid_shifts:
            zero_knowledge_streak = 0
        else:
            zero_knowledge_streak += 1
            if zero_knowledge_streak >= 2:
                add("NA08", ep_id, f"{zero_knowledge_streak} consecutive episodes with 0 four-actor knowledge_shifts")
                ep_penalties += 10

        # NA09: Lead chemistry temperature evolution
        chem = ep.get("chemistry_delta")
        chem_moved = False
        if isinstance(chem, dict) and chem.get("pair") and isinstance(chem.get("temperature"), (int, float)):
            pair = str(chem["pair"])
            temp = float(chem["temperature"])
            if pair not in prev_temp_by_pair or abs(temp - prev_temp_by_pair[pair]) > 0.01:
                chem_moved = True
            prev_temp_by_pair[pair] = temp
        if chem_moved:
            stagnant_chem_streak = 0
        else:
            stagnant_chem_streak += 1
            if stagnant_chem_streak >= 3:
                add("NA09", ep_id, f"{stagnant_chem_streak} consecutive episodes with 0 lead chemistry temperature shift")
                ep_penalties += 8

        ep_metrics.append({
            "ep": ep_id,
            "active_open_questions": q_count,
            "knowledge_shifts": len(valid_shifts),
            "feeds_macro_arc": fed_arc or None,
            "episode_score": max(0, 100 - ep_penalties),
        })

    # Compute overall binge_score (0-100)
    warn_penalty = sum(
        6 if f["code"] in ("NA02", "NA03", "NA04", "NA05") else 4
        for f in findings
        if f["severity"] == "warning"
    )
    avg_ep = sum(m["episode_score"] for m in ep_metrics) / max(1, len(ep_metrics))
    binge_score = max(0, min(100, round(avg_ep - warn_penalty * 0.5)))
    weakest = min(ep_metrics, key=lambda m: m["episode_score"])
    add(
        "NA10",
        "series",
        f"binge_score={binge_score}/100 across {len(ep_metrics)} episodes (weakest: {weakest['ep']}={weakest['episode_score']}/100)",
        severity="info",
    )

    return {
        "ok": not any(f["severity"] == "error" for f in findings),
        "doc": "DES-104",
        "series_title": graph.get("series_title"),
        "episode_count": len(ep_metrics),
        "foreshadow_count": len(foreshadows),
        "binge_score": binge_score,
        "weakest_episode": weakest["ep"],
        "warning_count": sum(1 for f in findings if f["severity"] == "warning"),
        "findings": findings,
        "episode_metrics": ep_metrics,
    }


def check_project(project: Path) -> dict[str, Any]:
    path = find_graph_path(project)
    if path is None:
        return {
            "ok": True,
            "present": False,
            "doc": "DES-104",
            "binge_score": None,
            "findings": [],
            "episode_metrics": [],
        }
    try:
        graph = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "present": True,
            "doc": "DES-104",
            "binge_score": 0,
            "findings": [{"code": "NA01", "severity": "error", "target": path.name, "message": str(exc)}],
            "episode_metrics": [],
        }
    res = evaluate_graph(graph)
    res["present"] = True
    res["graph_path"] = str(path)
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("scaffold", help="Generate a universal serial narrative graph skeleton")
    ps.add_argument("--project", type=Path, required=True)
    ps.add_argument("--title", default="Untitled Series")
    ps.add_argument("--episodes", type=int, default=6)
    ps.add_argument("--write", action="store_true")

    for name in ("check", "score"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, required=True)
        p.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.cmd == "scaffold":
        graph = scaffold_graph(args.title, episodes=args.episodes)
        if args.write:
            out = args.project.resolve() / GRAPH_FILE
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(graph, ensure_ascii=False, indent=2))
        return 0

    res = check_project(args.project)
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"narrative-arc-engine: present={res['present']} binge_score={res.get('binge_score')} "
            f"warnings={res.get('warning_count', 0)} ok={res['ok']}"
        )
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
