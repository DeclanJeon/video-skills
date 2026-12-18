#!/usr/bin/env python3
"""Second-level structure checks for short-form boards (DES-62 §4.2). All findings are warnings; nothing is blocked.

  ST01  a beat that declares a window (hook/setup/escalate/turn/ending) sits outside it
  ST02  the hook beat ends later than the hook's absolute limit
  ST03  the first cut lasts longer than the profile guard
  ST04  the first cut has no sound source at all (no dialogue, ambience, sfx or music)
  ST05  the hook looks like it starts with explanation (suspect only: needs a human check)
  ST06  loop_plan is `visual` but the first and last frames differ (SSIM below the profile minimum)
  ST07  loop_plan is `line` or `audio`: a human-check item (no automatic verdict)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import story_doc  # noqa: E402
REPO = Path(__file__).resolve().parents[2]
PROFILES = REPO / "references" / "short-structure-profiles.yaml"
LEXICON = REPO / "references" / "action-verb-lexicon.yaml"
WINDOW_ORDER = ("hook", "setup", "escalate", "turn", "ending")


def load_profiles(path: Path = PROFILES) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


MIN_N_FOR_P = 30        # E2-4: a profile calibrated from fewer than this many measured videos may not claim `P` (a floor, not a power calculation)


def validate_profiles(cfg: dict) -> list[str]:
    """Provenance rules for the structure profiles: confidence I/P/V, n a non-negative integer, `n < 30` can never be `P` or `V`, and `V` needs a source other than a checklist."""
    errs: list[str] = []
    for name, prof in cfg.get("profiles", {}).items():
        pv = prof.get("provenance")
        if not isinstance(pv, dict):
            errs.append(f"{name}: provenance is required")
            continue
        n, conf = pv.get("n"), pv.get("confidence")
        if conf not in ("I", "P", "V"):
            errs.append(f"{name}: confidence must be I, P or V")
        if not isinstance(n, int) or isinstance(n, bool) or n < 0:
            errs.append(f"{name}: n must be a non-negative integer")
        elif conf in ("P", "V") and n < MIN_N_FOR_P:
            errs.append(f"{name}: n={n} is below {MIN_N_FOR_P}, so confidence {conf} is not allowed (keep I)")
        if conf in ("P", "V") and pv.get("source") in (None, "checklist"):
            errs.append(f"{name}: confidence {conf} needs a measured source, not the checklist")
        ob = prof.get("observed")
        if ob is not None:
            on, oc = ob.get("n"), ob.get("confidence")
            if not str(ob.get("source") or "").strip():
                errs.append(f"{name}: observed needs a source")
            if not isinstance(on, int) or isinstance(on, bool) or on < 0:
                errs.append(f"{name}: observed.n must be a non-negative integer")
            elif oc in ("P", "V") and on < MIN_N_FOR_P:
                errs.append(f"{name}: observed.n={on} is below {MIN_N_FOR_P}, so confidence {oc} is not allowed (keep I)")
            if ob.get("scope") != "descriptive":
                errs.append(f"{name}: observed must be scope: descriptive (a corpus distribution is not a quality criterion)")
    return errs


def select_profile(runtime_s: float, cfg: dict | None = None) -> str | None:
    cfg = cfg or load_profiles()
    for name, (lo, hi) in cfg["selection"].items():
        if lo <= runtime_s < hi or (name == "long_45_60" and runtime_s == hi):
            return name
    return None


def window_bounds(profile: dict, runtime_s: float) -> dict[str, tuple[float, float]]:
    out, start = {}, 0.0
    for name in WINDOW_ORDER:
        w = profile["windows"][name]
        end = runtime_s * w["end_pct"] / 100.0
        if "max_end_s" in w:
            end = min(end, w["max_end_s"])
        out[name] = (start, end)
        start = end
    return out


def parse_plt(text: str) -> dict[str, dict]:
    """`## Bnn` sections; an optional line `window: <name>` declares the beat's window."""
    beats: dict[str, dict] = {}
    registry = None
    for m in re.finditer(r"^##\s+(B\d+)\b(.*?)(?=^##\s|\Z)", text or "", re.M | re.S):
        w = re.search(r"^\s*window\s*:\s*(\w+)", m.group(2), re.M)
        if w:
            beats[m.group(1)] = {"window": w.group(1)}
            continue
        fn = re.search(r"^\s*function\s*[:：]\s*(\w+)", m.group(2), re.M)
        if fn:  # DES-70 §3.4: no explicit window -> take the window of the beat function
            registry = registry if registry is not None else story_doc.load_beat_registry()
            if fn.group(1) in registry:
                beats[m.group(1)] = {"window": registry[fn.group(1)]["window"], "window_source": "function"}
                continue
        beats[m.group(1)] = {"window": None}
    return beats


def beat_spans(rows: list[dict]) -> dict[str, tuple[float, float]]:
    spans: dict[str, tuple[float, float]] = {}
    for r in rows:
        try:
            t0, t1 = float(r["t_start"]), float(r["t_end"])
        except (KeyError, ValueError):
            continue
        for b in re.findall(r"B\d+", r.get("beats", "") or ""):
            a = spans.get(b, (t0, t1))
            spans[b] = (min(a[0], t0), max(a[1], t1))
    return spans


def _is_suspect_opening(text: str, lex: dict) -> bool:
    has_action = any(s in text for s in lex["stems_ko"]) or any(re.search(rf"\b{s}", text, re.I) for s in lex["stems_en"])
    explanatory = any(re.search(p, text.strip()) for p in lex["explanatory_patterns_ko"])
    return explanatory and not has_action


def check_board(rows: list[dict], header: dict, plt_text: str | None = None, cfg: dict | None = None, lexicon: dict | None = None) -> list[dict]:
    cfg = cfg or load_profiles()
    lex = lexicon or yaml.safe_load(LEXICON.read_text(encoding="utf-8"))
    out: list[dict] = []
    try:
        runtime = float(header.get("runtime_s"))
    except (TypeError, ValueError):
        return out
    name = select_profile(runtime, cfg)
    if name is None or not rows:
        return out
    prof = cfg["profiles"][name]
    bounds = window_bounds(prof, runtime)
    tol = float(cfg.get("tolerance_s", 1.0))

    def add(code, msg):
        out.append({"code": code, "severity": "warning", "profile": name, "confidence": prof["provenance"]["confidence"], "message": msg})

    spans = beat_spans(rows)
    declared = parse_plt(plt_text) if plt_text else {}
    for b, info in declared.items():
        w = info["window"]
        if w is None or b not in spans:
            continue
        if w not in bounds:
            add("ST01", f"{b} declares unknown window {w!r}; expected one of {WINDOW_ORDER}")
            continue
        (t0, t1), (w0, w1) = spans[b], bounds[w]
        if t0 < w0 - tol or t1 > w1 + tol:
            add("ST01", f"{b} spans {t0:g}-{t1:g}s but its window '{w}' is {w0:g}-{w1:g}s (tolerance {tol:g}s, profile {name})")
    hook_limit = prof["windows"]["hook"].get("max_end_s")
    for b, info in declared.items():
        if info["window"] == "hook" and b in spans and hook_limit is not None and spans[b][1] > hook_limit:
            add("ST02", f"hook beat {b} ends at {spans[b][1]:g}s, later than the hook limit {hook_limit:g}s")
    first = rows[0]
    try:
        dur = float(first["t_end"]) - float(first["t_start"])
        if dur > prof["guards"]["first_cut_max_s"]:
            add("ST03", f"first cut {first['cut']} lasts {dur:g}s (> {prof['guards']['first_cut_max_s']:g}s)")
    except (KeyError, ValueError):
        pass
    has_dialogue = bool(re.search(r"\bD\d{3}\b", first.get("dialogue") or ""))
    has_sound = any((first.get(c) or "").strip() for c in ("ambience", "sfx", "music"))
    if not has_dialogue and not has_sound:
        add("ST04", f"first cut {first['cut']} has no sound source (no dialogue, ambience, sfx or music); the first sound should start within {prof['guards']['first_sound_max_s']:g}s")
    hook_end = bounds["hook"][1]
    texts = []
    for r in rows:
        try:
            if float(r["t_start"]) < hook_end and r.get("dialogue_text"):
                texts += list(json.loads(r["dialogue_text"]).values())
        except (ValueError, KeyError, TypeError):
            continue
    opening = " ".join(texts).strip()
    if opening and _is_suspect_opening(opening, lex):
        add("ST05", "the hook may start with explanation (no action word, explanatory ending) — suspect only, a person must confirm")
    return out


def loop_findings(header: dict, video: Path | None = None, cfg: dict | None = None) -> list[dict]:
    cfg = cfg or load_profiles()
    plan = (header.get("loop_plan") or "none").strip()
    out: list[dict] = []
    if plan == "visual":
        if video is None:
            return [{"code": "ST06", "severity": "info", "message": "loop_plan visual but no video supplied: loop similarity unmeasured"}]
        sys.path.insert(0, str(REPO / "scripts" / "corpus"))
        import shorts_structure_measure as m  # noqa: PLC0415
        probe = m.probe(video)
        fr = m.frames(video, probe["duration"])
        res = m.loop_similarity_v2(fr)
        if res is None:
            return [{"code": "ST06", "severity": "info", "message": "too few frames to measure the loop"}]
        need = cfg["loop"]["visual_ssim_min"]
        if res["ssim"] < need:
            out.append({"code": "ST06", "severity": "warning", "message": f"first/last frame SSIM {res['ssim']} < {need} for a visual loop", "measure": res})
    elif plan in ("line", "audio"):
        out.append({"code": "ST07", "severity": "info", "message": f"loop_plan {plan}: confirm by hearing/reading that the ending connects to the opening (no automatic verdict)"})
    return out


def reference_vs_plan(measure: dict, rows: list[dict], header: dict, cfg: dict | None = None) -> dict:
    """E4-4: the measured structure of a reference video next to our plan, for the BMK observation."""
    cfg = cfg or load_profiles()
    runtime = float(header.get("runtime_s") or 0)
    name = select_profile(runtime, cfg)
    plan_first = float(rows[0]["t_end"]) - float(rows[0]["t_start"]) if rows else None
    return {"profile": name, "reference": {"duration_s": measure.get("duration"), "first_cut_s": measure.get("first_cut_s"),
                                          "cuts_by_window": measure.get("cuts_by_window"), "asl_s": measure.get("asl_s"),
                                          "first_sound_s": (measure.get("audio") or {}).get("first_sound_s")},
            "plan": {"runtime_s": runtime or None, "first_cut_s": plan_first, "n_cuts": len(rows)}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--video", type=Path, help="rendered cut to measure a visual loop")
    ap.add_argument("--reference", type=Path, help="measure JSON of a reference video (scripts/corpus/shorts_structure_measure.py): print it next to the plan")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    board = a.project / "04_board"
    with (board / "index.csv").open(newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]
    header = json.loads((board / "index-header.json").read_text(encoding="utf-8"))
    plt = None
    try:
        from cp2.ledger import Ledger  # noqa: PLC0415
        vs = [v for v in (Ledger.load(a.project).artifacts.get("PLT") or []) if v.get("status") == "current"]
        plt = (a.project / vs[-1]["path"]).read_text(encoding="utf-8") if vs else None
    except Exception:  # noqa: BLE001
        plt = None
    if a.reference:
        ref = json.loads(a.reference.read_text(encoding="utf-8"))
        ref = ref[0] if isinstance(ref, list) else ref
        print(json.dumps(reference_vs_plan(ref, rows, header), ensure_ascii=False, indent=1))
        return 0
    found = check_board(rows, header, plt) + loop_findings(header, a.video)
    print(json.dumps(found, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
