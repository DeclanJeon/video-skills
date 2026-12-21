#!/usr/bin/env python3
"""Camera Shot Grammar Matrix: validate, export CSV, query advice, and lint boards.

Matches narrative/emotional beats to shot size, camera angle, lens, DoF, motion,
physical expression cues, blocking/eyeline, environment/background role, and 9:16 rules.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

SCRIPT_DIR = Path(__file__).resolve().parent
PRE_ROOT = SCRIPT_DIR.parent
DEFAULT_MATRIX = PRE_ROOT / "cinematographer" / "references" / "shot-grammar-matrix.yaml"
DEFAULT_CSV = PRE_ROOT / "cinematographer" / "references" / "shot-grammar-matrix.csv"

VALID_SHOT_SIZES = {"ELS", "EWS", "LS", "WS", "FS", "MFS", "MS", "MCU", "CU", "ECU", "OTS", "INSERT"}
REQUIRED_FIELDS = (
    "rule_id",
    "category",
    "slug",
    "beat_name_ko",
    "beat_name_en",
    "keywords",
    "primary_shot_size",
    "allowed_shot_sizes",
    "forbidden_shot_sizes",
    "body_crop",
    "camera_angle",
    "lens_focal_mm",
    "depth_of_field",
    "camera_motion",
    "ai_prompt_prefix",
    "subject_expression_cues",
    "blocking_and_eyeline",
    "environment_background_role",
    "lighting_contrast_cue",
    "vertical_916_rule",
    "cut_transition_next",
    "anti_patterns",
    "sources",
)
CSV_COLUMNS = [
    "rule_id",
    "category",
    "slug",
    "beat_name_ko",
    "beat_name_en",
    "primary_shot_size",
    "allowed_shot_sizes",
    "forbidden_shot_sizes",
    "body_crop",
    "camera_angle",
    "lens_focal_mm",
    "depth_of_field",
    "camera_motion",
    "ai_prompt_prefix",
    "subject_expression_cues",
    "blocking_and_eyeline",
    "environment_background_role",
    "lighting_contrast_cue",
    "vertical_916_rule",
    "cut_transition_next",
    "anti_patterns",
    "keywords",
    "sources",
]
LIST_FIELDS = {
    "keywords",
    "allowed_shot_sizes",
    "forbidden_shot_sizes",
    "subject_expression_cues",
    "anti_patterns",
    "sources",
}


def load_matrix(path: Path = DEFAULT_MATRIX) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise ValueError(f"Invalid matrix YAML: {path}")
    return data


def _serialize_csv_row(rule: dict[str, Any]) -> dict[str, str]:
    row: dict[str, str] = {}
    for col in CSV_COLUMNS:
        val = rule.get(col, "")
        if isinstance(val, list):
            row[col] = " | ".join(str(x) for x in val)
        else:
            row[col] = str(val or "")
    return row


def validate_matrix(
    matrix_path: Path = DEFAULT_MATRIX,
    check_csv_path: Path | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    data = load_matrix(matrix_path)
    rules = data.get("rules") or []
    if not rules:
        return {"ok": False, "rule_count": 0, "errors": ["rules must be non-empty"]}

    shot_types = data.get("shot_types") or []
    if len(shot_types) != 9:
        errors.append(f"shot_types must have 9 entries, got {len(shot_types)}")
    camera_angles = data.get("camera_angles") or {}
    if not isinstance(camera_angles, dict) or len(camera_angles) < 7:
        errors.append(f"camera_angles must have >= 7 entries, got {len(camera_angles)}")

    seen_ids: set[str] = set()
    seen_slugs: set[str] = set()
    for idx, rule in enumerate(rules):
        rid = str(rule.get("rule_id") or f"#{idx}")
        slug = str(rule.get("slug") or "")
        if rid in seen_ids:
            errors.append(f"{rid}: duplicate rule_id")
        seen_ids.add(rid)
        if slug in seen_slugs:
            errors.append(f"{rid}: duplicate slug {slug}")
        seen_slugs.add(slug)

        for field in REQUIRED_FIELDS:
            val = rule.get(field)
            if field in ("forbidden_shot_sizes",):
                if not isinstance(val, list):
                    errors.append(f"{rid}: {field} must be a list")
                continue
            if not val:
                errors.append(f"{rid}: missing or empty required field '{field}'")

        primary = str(rule.get("primary_shot_size") or "")
        if primary not in VALID_SHOT_SIZES:
            errors.append(f"{rid}: invalid primary_shot_size '{primary}'")

        allowed = set(rule.get("allowed_shot_sizes") or [])
        forbidden = set(rule.get("forbidden_shot_sizes") or [])
        bad_allowed = allowed - VALID_SHOT_SIZES
        bad_forbidden = forbidden - VALID_SHOT_SIZES
        if bad_allowed:
            errors.append(f"{rid}: invalid allowed_shot_sizes {sorted(bad_allowed)}")
        if bad_forbidden:
            errors.append(f"{rid}: invalid forbidden_shot_sizes {sorted(bad_forbidden)}")
        if primary and allowed and primary not in allowed:
            errors.append(f"{rid}: primary_shot_size '{primary}' must be in allowed_shot_sizes")
        overlap = allowed & forbidden
        if overlap:
            errors.append(f"{rid}: shot sizes in both allowed and forbidden: {sorted(overlap)}")

    if check_csv_path is not None:
        if not check_csv_path.is_file():
            errors.append(f"CSV file missing: {check_csv_path}")
        else:
            with check_csv_path.open(newline="", encoding="utf-8") as f:
                csv_rows = list(csv.DictReader(f))
            expected_rows = [_serialize_csv_row(r) for r in rules]
            if csv_rows != expected_rows:
                errors.append(
                    f"CSV out of sync with YAML ({len(csv_rows)} vs {len(expected_rows)} rows); run export-csv"
                )

    return {"ok": not errors, "rule_count": len(rules), "errors": errors}


def export_csv(matrix_path: Path = DEFAULT_MATRIX, out_path: Path = DEFAULT_CSV) -> Path:
    data = load_matrix(matrix_path)
    rules = data["rules"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for rule in rules:
            writer.writerow(_serialize_csv_row(rule))
    return out_path


def _common_prefix_len(a: str, b: str) -> int:
    n = 0
    for ca, cb in zip(a, b):
        if ca != cb:
            break
        n += 1
    return n


def _stem_hit(kw_l: str, query_tokens: set[str]) -> bool:
    """한국어 어미 변형 매칭: 키워드와 쿼리 토큰이 공유 접두 2자 이상.

    "떨림"↔"떨며"(공유 "떨"), "들어오"↔"들어오며" 같은 활용형을 잡는다.
    정확 부분문자열 히트보다 낮은 점수로 랭킹만 보조한다.
    """
    if len(kw_l) < 2:
        return False
    for tok in query_tokens:
        if len(tok) >= 2 and _common_prefix_len(kw_l, tok) >= 2:
            return True
    return False


def _score_rule(rule: dict[str, Any], query_lower: str, query_tokens: set[str]) -> tuple[int, list[str]]:
    hits: list[str] = []
    score = 0
    for kw in rule.get("keywords") or []:
        kw_l = str(kw).lower()
        if kw_l and kw_l in query_lower:
            score += 3 if len(kw_l) >= 2 else 1
            hits.append(str(kw))
        elif len(kw_l) >= 2 and _stem_hit(kw_l, query_tokens):
            score += 2
            stem_label = f"{kw}~"
            if stem_label not in hits:
                hits.append(stem_label)
    meta_text = " ".join(
        [
            str(rule.get("beat_name_ko") or ""),
            str(rule.get("beat_name_en") or ""),
            str(rule.get("slug") or "").replace("_", " "),
        ]
    ).lower()
    for tok in query_tokens:
        if len(tok) >= 2 and tok in meta_text:
            score += 1
            if tok not in hits:
                hits.append(tok)
    return score, hits


def match_query(
    query: str,
    aspect: str = "9:16",
    top: int = 3,
    matrix_path: Path = DEFAULT_MATRIX,
) -> dict[str, Any]:
    data = load_matrix(matrix_path)
    q_lower = query.lower()
    q_tokens = set(re.findall(r"[가-힣a-z0-9]+", q_lower))
    scored: list[tuple[int, list[str], dict[str, Any]]] = []
    for rule in data["rules"]:
        sc, hits = _score_rule(rule, q_lower, q_tokens)
        if sc > 0:
            scored.append((sc, hits, rule))
    scored.sort(key=lambda item: (-item[0], item[2]["rule_id"]))
    results = []
    for sc, hits, rule in scored[:top]:
        exact_hit = any(not h.endswith("~") for h in hits)
        entry = {
            "rule_id": rule["rule_id"],
            "beat_name_ko": rule["beat_name_ko"],
            "beat_name_en": rule["beat_name_en"],
            "score": sc,
            "confidence": "high" if exact_hit and sc >= 3 else "low",
            "matched_keywords": hits,
            "primary_shot_size": rule["primary_shot_size"],
            "allowed_shot_sizes": rule["allowed_shot_sizes"],
            "forbidden_shot_sizes": rule["forbidden_shot_sizes"],
            "body_crop": rule["body_crop"],
            "camera_angle": rule["camera_angle"],
            "lens_focal_mm": rule["lens_focal_mm"],
            "depth_of_field": rule["depth_of_field"],
            "camera_motion": rule["camera_motion"],
            "ai_prompt_prefix": rule["ai_prompt_prefix"],
            "subject_expression_cues": rule["subject_expression_cues"],
            "blocking_and_eyeline": rule["blocking_and_eyeline"],
            "environment_background_role": rule["environment_background_role"],
            "lighting_contrast_cue": rule["lighting_contrast_cue"],
            "cut_transition_next": rule["cut_transition_next"],
            "anti_patterns": rule["anti_patterns"],
        }
        if aspect == "9:16":
            entry["vertical_916_rule"] = rule["vertical_916_rule"]
        results.append(entry)
    return {"query": query, "aspect": aspect, "matches": results}


def _parse_conti_perf(conti_path: Path | None) -> dict[str, str]:
    if not conti_path or not conti_path.is_file():
        return {}
    perf: dict[str, str] = {}
    for line in conti_path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.split("|")[1:-1]]
        if len(cols) >= 7:
            cid = cols[0].strip("` ")
            if re.match(r"^S\d+-C\d+", cid):
                perf[cid] = " ".join(cols[2:])
    return perf


_SHOT_ALIASES = {
    "EXTREME LONG SHOT": "ELS",
    "EXTREME WIDE SHOT": "EWS",
    "EXTREME CLOSE-UP": "ECU",
    "EXTREME CLOSE UP": "ECU",
    "MEDIUM FULL SHOT": "MFS",
    "MEDIUM CLOSE-UP": "MCU",
    "MEDIUM CLOSE": "MCU",
    "MED_CLOSE": "MCU",
    "OVER-THE-SHOULDER": "OTS",
    "OVER_SHOULDER": "OTS",
    "LONG SHOT": "LS",
    "WIDE SHOT": "WS",
    "FULL SHOT": "FS",
    "MEDIUM SHOT": "MS",
    "CLOSE-UP": "CU",
    "CLOSE UP": "CU",
    "COWBOY": "MFS",
}
_SHOT_EQUIV = {
    "ELS": {"ELS", "EWS"},
    "EWS": {"ELS", "EWS"},
    "LS": {"LS", "WS"},
    "WS": {"LS", "WS"},
}


def _normalize_shot(raw: str) -> str:
    s = (raw or "").strip().upper()
    if s in VALID_SHOT_SIZES:
        return s
    if s in _SHOT_ALIASES:
        return _SHOT_ALIASES[s]
    for alias, canon in _SHOT_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", s):
            return canon
    for tok in ("ECU", "MCU", "ELS", "EWS", "OTS", "MFS", "LS", "WS", "FS", "MS", "CU"):
        if re.search(rf"\b{tok}\b", s):
            return tok
    return s


def _has_onscreen_speaker(row: dict[str, str]) -> bool:
    spk = (row.get("speakers_onscreen") or "").strip()
    if not spk or spk.lower().startswith("none") or spk.upper() == "NAR":
        return False
    return bool(re.search(r"CHR-\d+|^[A-Z]", spk))


def check_board(
    board_path: Path,
    conti_path: Path | None = None,
    matrix_path: Path = DEFAULT_MATRIX,
) -> dict[str, Any]:
    data = load_matrix(matrix_path)
    rules = data["rules"]
    perf_map = _parse_conti_perf(conti_path)
    with board_path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    advice: list[dict[str, Any]] = []
    matched_cuts = 0

    static_streak = 0
    prev_shot = None
    prev_scene = None

    for row in rows:
        cut = (row.get("cut") or "").strip()
        shot = _normalize_shot(row.get("shot_size") or "")
        motion = (row.get("camera_motion") or "").strip().lower()
        scene = (row.get("scene") or "").strip()
        if scene == prev_scene and "static" in motion:
            static_streak += 1
            if static_streak >= 3:
                warnings.append(
                    {
                        "code": "SG03",
                        "cut": cut,
                        "message": f"{cut}: 3+ consecutive static camera cuts in scene '{scene}' (shot_size '{shot}')",
                    }
                )
        else:
            static_streak = 1 if "static" in motion else 0
        prev_shot, prev_scene = shot, scene

        text = " ".join(
            [
                row.get("action") or "",
                row.get("dialogue_text") or "",
                row.get("scene_note") or "",
                row.get("emotion_tag") or "",
                perf_map.get(cut, ""),
            ]
        )
        q_lower = text.lower()
        q_tokens = set(re.findall(r"[가-힣a-z0-9]+", q_lower))

        pinned_id = (row.get("sg_rule") or "").strip().upper()
        pinned = False
        if pinned_id:
            rule_by_id = {r["rule_id"]: r for r in rules}
            if pinned_id not in rule_by_id:
                errors.append(
                    {
                        "code": "SG04",
                        "cut": cut,
                        "rule_id": pinned_id,
                        "message": f"{cut}: sg_rule pin '{pinned_id}' does not exist in the matrix",
                    }
                )
                continue
            best = (0, [], rule_by_id[pinned_id])
            pinned = True
        else:
            best: tuple[int, list[str], dict[str, Any]] | None = None
            for rule in rules:
                sc, hits = _score_rule(rule, q_lower, q_tokens)
                if sc >= 3 and (best is None or sc > best[0]):
                    best = (sc, hits, rule)
            if not best:
                continue

        matched_cuts += 1
        sc, hits, rule = best
        forbidden = set(rule["forbidden_shot_sizes"])
        allowed = set(rule["allowed_shot_sizes"])
        onscreen_spk = _has_onscreen_speaker(row)
        is_ots = "ots" in (row.get("camera_motion") or "").lower() or "ots" in perf_map.get(cut, "").lower()
        effective_sizes = _SHOT_EQUIV.get(shot, {shot}) | ({"OTS"} if is_ots else set())

        if (effective_sizes & forbidden) and not (effective_sizes & allowed):
            issue = {
                "code": "SG01",
                "cut": cut,
                "rule_id": rule["rule_id"],
                "beat": rule["beat_name_ko"],
                "actual_shot_size": shot,
                "forbidden_shot_sizes": rule["forbidden_shot_sizes"],
                "recommended_primary": rule["primary_shot_size"],
                "message": (
                    f"{cut} ({rule['rule_id']} {rule['beat_name_ko']}): shot_size '{shot}' is forbidden "
                    f"(use {rule['allowed_shot_sizes']}; env: {rule['environment_background_role']})"
                ),
            }
            if pinned:
                issue["pinned"] = True
            if pinned or (onscreen_spk and rule["category"] == "dialogue_conflict"):
                errors.append(issue)
            else:
                warnings.append(issue)
        elif allowed and not (effective_sizes & allowed):
            warnings.append(
                {
                    "code": "SG02",
                    "cut": cut,
                    "rule_id": rule["rule_id"],
                    "beat": rule["beat_name_ko"],
                    "actual_shot_size": shot,
                    "allowed_shot_sizes": rule["allowed_shot_sizes"],
                    "recommended_primary": rule["primary_shot_size"],
                    "message": (
                        f"{cut} ({rule['rule_id']} {rule['beat_name_ko']}): '{shot}' outside recommended "
                        f"{rule['allowed_shot_sizes']} (primary: {rule['primary_shot_size']})"
                    ),
                }
            )

        advice.append(
            {
                "cut": cut,
                "actual_shot_size": shot,
                "matched_rule": rule["rule_id"],
                "beat_name_ko": rule["beat_name_ko"],
                "score": sc,
                "recommended_primary": rule["primary_shot_size"],
                "camera_angle": rule["camera_angle"],
                "environment_background_role": rule["environment_background_role"],
            }
        )

    return {
        "verdict": "PASS" if not errors else "FAIL",
        "cut_count": len(rows),
        "matched_cuts": matched_cuts,
        "errors": errors,
        "warnings": warnings,
        "cut_advice": advice,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Camera Shot Grammar Matrix CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate")
    p_val.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    p_val.add_argument("--check-csv", type=Path, default=None)
    p_val.add_argument("--json", action="store_true")

    p_exp = sub.add_parser("export-csv")
    p_exp.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    p_exp.add_argument("--out", type=Path, default=DEFAULT_CSV)

    p_mat = sub.add_parser("match")
    p_mat.add_argument("--query", required=True)
    p_mat.add_argument("--aspect", default="9:16", choices=["9:16", "16:9"])
    p_mat.add_argument("--top", type=int, default=3)
    p_mat.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    p_mat.add_argument("--json", action="store_true")

    p_chk = sub.add_parser("check-board")
    p_chk.add_argument("--board", type=Path, required=True)
    p_chk.add_argument("--conti", type=Path, default=None)
    p_chk.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    p_chk.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "validate":
        res = validate_matrix(args.matrix, args.check_csv)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1
    if args.cmd == "export-csv":
        out = export_csv(args.matrix, args.out)
        print(json.dumps({"ok": True, "csv": str(out)}, ensure_ascii=False))
        return 0
    if args.cmd == "match":
        res = match_query(args.query, aspect=args.aspect, top=args.top, matrix_path=args.matrix)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "check-board":
        res = check_board(args.board, conti_path=args.conti, matrix_path=args.matrix)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["verdict"] == "PASS" else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
