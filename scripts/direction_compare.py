#!/usr/bin/env python3
"""Expected vs observed per cut (DES-61 D5). The output is a checklist for the take-reviewer, never a verdict.

  expect   write take-expectations-v1.json: what a cut's direction fields imply, from structured fields only
  compare  expectations x take-observations-v1 -> mismatch codes `dir_*`
  seam     adjacent cuts of one scene: key side flips (`dir_light_flip`) and temperature jumps (`dir_temp_jump`) as continuity-review suspects

Hard rules, each pinned by a test:
  - every code is `warning` or `info`; nothing here can return `reject`, with or without calibration (a reject candidate needs a separate approval);
  - a metric that was not measured is `dir_unmeasured` (info, a person checks): a cut is never reported as passing because nothing could be measured;
  - `dir_*` codes are never written into `reported_defects`. `promote_to_rlm` turns one into an existing RLM code only with a reviewer's recorded viewing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts"))

EXPECT_SCHEMA = "take-expectations-v1"
COMPARE_SCHEMA = "take-compare-v1"
SEVERITY = {"dir_expression_polarity": "warning", "dir_expression_frozen": "warning", "dir_light_side": "warning", "dir_temp_band": "warning",
            "dir_sound_arousal": "warning", "dir_contrast_band": "info", "dir_light_flip": "warning", "dir_temp_jump": "warning", "dir_roomtone_jump": "warning", "dir_env_state": "info", "dir_unmeasured": "info"}
RLM_MAP = {"dir_expression_polarity": "rlm_expression_mismatch", "dir_expression_frozen": "rlm_expression_frozen",
           "dir_light_side": "rlm_light_flip", "dir_light_flip": "rlm_light_flip"}
POLARITY_MARGIN = 0.1            # starting values (hypotheses), all advisory until D6 calibrates them
TEMP_MARGIN_K = 300.0
TEMP_JUMP_RB = 25.0
CONTRAST_TOL = 1.5               # starting value (hypothesis): multiplicative slack around the expected ratio band
ROOMTONE_JUMP_DB = 6.0           # starting value (hypothesis): room-tone envelope distance across a cut above which a continuity reviewer should listen
AROUSAL_BANDS = {"low": [0.0, 0.45], "medium": [0.25, 0.75], "high": [0.5, 1.0], "very_high": [0.65, 1.0]}
FROZEN_MIN_INTENSITY = 3         # a micro-expression (intensity 1-2) is allowed to be still
KELVIN = re.compile(r"(\d{4})\s*K?\s*-\s*(\d{4})\s*K")
RATIO = re.compile(r"(\d+(?:\.\d+)?):1\s*-\s*(\d+(?:\.\d+)?):1")


def severity(code: str, tolerance_basis: str = "uncalibrated") -> str:
    """The grade of a code. `tolerance_basis` is accepted so callers pass it, but no basis can raise a grade: there is no reject here."""
    return SEVERITY[code]


def build_expectation(row: dict, indexes: dict, env_state: dict | None = None) -> dict:
    eid = (row.get("emotion_id") or "").strip()
    emo = indexes["emotion"].get(eid)
    expect: dict = {}
    if emo:
        pol = {"negative": "negative", "positive": "positive"}.get(emo["valence"])
        intensity = int(emo["intensity"]) if str(emo.get("intensity", "")).isdigit() else None
        expect["expression"] = {"polarity": pol, "frozen": False if (intensity or 0) >= FROZEN_MIN_INTENSITY else None}
        if emo.get("arousal") in AROUSAL_BANDS:
            expect["sound"] = {"arousal_proxy": AROUSAL_BANDS[emo["arousal"]]}
    light_id = (row.get("light_color_rule") or "").strip() or (emo or {}).get("light_color_rule", "")
    light = indexes["light_color"].get(light_id)
    lx: dict = {}
    if light:
        k = KELVIN.search(light.get("color_temp", ""))
        if k:
            lx["temp_K"] = [float(k.group(1)), float(k.group(2))]
        r = RATIO.search(light.get("contrast_ratio", ""))
        if r:
            lx["contrast_ratio"] = [float(r.group(1)), float(r.group(2))]
    ks = (row.get("key_side") or "").strip()
    if ks in ("left", "right", "side", "front"):
        lx["key_side"] = ks
    if lx:
        expect["light"] = lx
    if env_state:
        expect["env"] = {"weather": env_state["weather"]["state"], "wetness": env_state["wetness"]["surface"]}
    return {"cut": row["cut"], "emotion_id": eid or None, "expect": expect, "tolerance_basis": "uncalibrated"}


def _val(flat: dict, metric: str):
    o = flat.get(metric)
    return None if not o or o.get("status") == "unmeasured" else o.get("value")


def compare(expectation: dict, flat: dict) -> dict:
    """expectation: one build_expectation() dict; flat: direction_observe.flatten(...)."""
    ex = expectation["expect"]
    basis = expectation.get("tolerance_basis", "uncalibrated")
    out = {"cut": expectation["cut"], "tolerance_basis": basis, "mismatches": [], "checked": [], "unmeasured": [], "reject": False, "verdict_authority": "reviewer"}

    def mismatch(code, expected, observed, msg):
        out["mismatches"].append({"code": code, "severity": severity(code, basis), "expected": expected, "observed": observed, "message": f"{expectation['cut']}: {msg}"})

    def need(metric: str, label: str):
        v = _val(flat, metric)
        if v is None:
            out["unmeasured"].append(metric)
            out["mismatches"].append({"code": "dir_unmeasured", "severity": severity("dir_unmeasured"), "metric": metric, "message": f"{expectation['cut']}: {label} not measured ({(flat.get(metric) or {}).get('reason', 'no observation')}): a person must check"})
        else:
            out["checked"].append(metric)
        return v

    e = ex.get("expression") or {}
    if e.get("polarity"):
        v = need("expression_polarity", "expression polarity")
        if v is not None and ((e["polarity"] == "negative" and v > POLARITY_MARGIN) or (e["polarity"] == "positive" and v < -POLARITY_MARGIN)):
            mismatch("dir_expression_polarity", e["polarity"], v, f"expected a {e['polarity']} expression, measured polarity {v:+.2f}")
    if e.get("frozen") is False:
        v = need("expression_frozen", "expression freeze")
        if v is True:
            mismatch("dir_expression_frozen", False, True, "the expression barely changes over the take (advisory threshold)")
    lx = ex.get("light") or {}
    if lx.get("key_side"):
        v = need("key_side", "key side")
        want = lx["key_side"]
        if v is not None and not (v in ("left", "right") if want == "side" else v == want):
            mismatch("dir_light_side", want, v, f"expected key side {want}, scene gradient says {v}")
    if lx.get("temp_K"):
        v = need("temp_K_est", "colour temperature")
        lo, hi = lx["temp_K"]
        if v is not None and not lo - TEMP_MARGIN_K <= v <= hi + TEMP_MARGIN_K:
            mismatch("dir_temp_band", [lo, hi], v, f"gray-world estimate {v:.0f} K is outside {lo:.0f}-{hi:.0f} K (an estimate, compare relatively)")
    if lx.get("contrast_ratio"):
        v = need("contrast_ratio_est", "contrast ratio")
        lo, hi = lx["contrast_ratio"]
        if v is not None and not lo / CONTRAST_TOL <= v <= hi * CONTRAST_TOL:
            mismatch("dir_contrast_band", [lo, hi], v, f"estimated scene contrast {v:.1f}:1 is outside {lo:g}:1-{hi:g}:1: INFO only, the estimate is a whole-frame luminance spread, not the face key:fill ratio the matrix describes (0 of 21 popular comedy videos fall in a 1.5-2.5:1 band)")
    s = ex.get("sound") or {}
    if s.get("arousal_proxy"):
        v = need("arousal_proxy", "sound activity")
        lo, hi = s["arousal_proxy"]
        if v is not None and not lo <= v <= hi:
            mismatch("dir_sound_arousal", [lo, hi], v, f"sound activity {v:.2f} is outside the expected band {lo}-{hi}")
    if ex.get("env"):
        out["mismatches"].append({"code": "dir_env_state", "severity": severity("dir_env_state"), "expected": ex["env"], "message": f"{expectation['cut']}: weather/wetness {ex['env']['weather']}/{ex['env']['wetness']} can only be confirmed by viewing"})
    out["status"] = "no_machine_check" if not out["checked"] else "checked"
    return out


def seam(cut_a: str, flat_a: dict, cut_b: str, flat_b: dict, same_scene: bool) -> list[dict]:
    """Continuity-review suspects between two adjacent cuts. Empty across a scene change. Advisory: the reviewer decides."""
    if not same_scene:
        return []
    out = []
    ka, kb = _val(flat_a, "key_side"), _val(flat_b, "key_side")
    if ka in ("left", "right") and kb in ("left", "right") and ka != kb:
        out.append({"code": "dir_light_flip", "severity": severity("dir_light_flip"), "cuts": [cut_a, cut_b], "suspect": RLM_MAP["dir_light_flip"], "needs_review": True,
                    "message": f"key side flips {ka} -> {kb} between {cut_a} and {cut_b} (scene gradient proxy)"})
    ta, tb = _val(flat_a, "temp_rb"), _val(flat_b, "temp_rb")
    if ta is not None and tb is not None and abs(tb - ta) > TEMP_JUMP_RB:
        out.append({"code": "dir_temp_jump", "severity": severity("dir_temp_jump"), "cuts": [cut_a, cut_b], "suspect": None, "needs_review": True,
                    "message": f"temperature steps {tb - ta:+.0f} (R-B) between {cut_a} and {cut_b} with no time cut declared"})
    return out


def roomtone(cut_a: str, cut_b: str, observation: dict | None, same_scene: bool) -> list[dict]:
    """Room-tone continuity across one boundary of an assembled cut (`roomtone_distance` from the room-tone observer). Advisory; silent when unmeasured or across a scene change."""
    if not same_scene or not observation or observation.get("status") == "unmeasured" or observation.get("value") is None:
        return []
    if observation["value"] > ROOMTONE_JUMP_DB:
        return [{"code": "dir_roomtone_jump", "severity": severity("dir_roomtone_jump"), "cuts": [cut_a, cut_b], "suspect": None, "needs_review": True,
                 "message": f"room tone changes by {observation['value']:.1f} dB (envelope distance) between {cut_a} and {cut_b}: listen for a seam"}]
    return []


def promote_to_rlm(mismatch: dict, review: dict | None) -> str:
    """The existing RLM code a reviewer may record for this mismatch. Refuses without a recorded viewing: machine output alone never becomes a defect."""
    if not review or review.get("viewed") is not True or review.get("confirmed") is not True or not str(review.get("reviewer") or "").strip():
        raise PermissionError("a dir_* mismatch becomes an RLM defect only after a reviewer viewed the take and confirmed it (viewed, confirmed, reviewer)")
    code = RLM_MAP.get(mismatch["code"])
    if code is None:
        raise ValueError(f"{mismatch['code']} has no RLM mapping")
    return code


def summary(compare_file: Path) -> dict | None:
    """For stage_bridge: counts only (advisory). None when no comparison exists."""
    if not compare_file.is_file():
        return None
    data = json.loads(compare_file.read_text(encoding="utf-8"))
    cuts = data.get("cuts", [])
    return {"cuts": len(cuts), "mismatches": sum(1 for c in cuts for m in c["mismatches"] if m["severity"] == "warning"),
            "unmeasured": sum(1 for c in cuts if c["status"] == "no_machine_check"), "advisory": True}


def expect_project(project: Path) -> dict:
    """Expectations for every board cut: ENV state from the cut's ENV documents when they carry a valid `## state` block."""
    import bible_blocks  # noqa: PLC0415
    import direction_compile as dc  # noqa: PLC0415
    import direction_matrix as dm  # noqa: PLC0415
    import envstate  # noqa: PLC0415
    indexes = dm.load_direction_indexes()
    cache: dict = {}
    cuts = []
    for row in dc._board(project):
        state = None
        for eid in dc._ids(row.get("location", ""), "ENV"):
            txt = cache.setdefault(eid, dc._doc_text(project, eid))
            data = bible_blocks.extract(txt, "state") if txt else None
            if data and not envstate.validate(data):
                state = data
                break
        cuts.append(build_expectation(row, indexes, state))
    return {"schema": EXPECT_SCHEMA, "cuts": cuts}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("expect"); p.add_argument("--project", type=Path, required=True)
    p = sub.add_parser("compare"); p.add_argument("--expectations", type=Path, required=True); p.add_argument("--observations", type=Path, required=True, help="take-observations-v1.json for ONE cut's take")
    p.add_argument("--cut", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "expect":
        out = a.project / "04_board" / "direction" / "take-expectations-v1.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(expect_project(a.project), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(out)
        return 0
    import direction_observe as do  # noqa: PLC0415
    exps = json.loads(a.expectations.read_text(encoding="utf-8"))["cuts"]
    exp = next((e for e in exps if e["cut"] == a.cut), None)
    if exp is None:
        ap.error(f"no expectation for {a.cut}")
    print(json.dumps(compare(exp, do.flatten(json.loads(a.observations.read_text(encoding="utf-8")))), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
