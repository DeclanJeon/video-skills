#!/usr/bin/env python3
"""Content-adaptive Motion Graphics & Infographic combination engine driven by motion-infographic-taxonomy.csv."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_TAXONOMY_CSV = Path(__file__).resolve().parents[2] / "references" / "motion-infographic-taxonomy.csv"

# Content genre profiles: preferred energy, stamp baseline, and category weights
GENRE_PROFILES: dict[str, dict[str, Any]] = {
    "investigative_docu": {
        "base_energy": "medium",
        "stamp_baseline": True,
        "category_bonus": {
            "editorial_archival": 1.6,
            "narrative_reference": 1.5,
            "temporal_process": 1.4,
            "spatial_network": 1.3,
            "kinetic_impact": 1.1,
            "mask_reveal": 1.1,
        },
        "preferred_transitions": ["MG-30", "MG-28", "MG-32", "MG-29"],
    },
    "ai_tech_explainer": {
        "base_energy": "high",
        "stamp_baseline": True,
        "category_bonus": {
            "quantitative_chart": 1.7,
            "comparative_matrix": 1.5,
            "ui_simulation": 1.5,
            "kinetic_impact": 1.4,
            "mask_reveal": 1.3,
            "temporal_process": 1.2,
        },
        "preferred_transitions": ["MG-28", "MG-29", "MG-31", "MG-30"],
    },
    "cultural_essay": {
        "base_energy": "low",
        "stamp_baseline": False,
        "category_bonus": {
            "editorial_archival": 1.8,
            "camera_parallax": 1.7,
            "narrative_reference": 1.6,
            "comparative_matrix": 1.0,
        },
        "preferred_transitions": ["MG-36", "MG-32", "MG-25"],
    },
    "finance_biz": {
        "base_energy": "medium",
        "stamp_baseline": True,
        "category_bonus": {
            "quantitative_chart": 1.9,
            "comparative_matrix": 1.6,
            "kinetic_impact": 1.3,
            "temporal_process": 1.3,
        },
        "preferred_transitions": ["MG-28", "MG-29", "MG-31"],
    },
    "science_history": {
        "base_energy": "medium",
        "stamp_baseline": True,
        "category_bonus": {
            "temporal_process": 1.7,
            "spatial_network": 1.6,
            "narrative_reference": 1.6,
            "editorial_archival": 1.5,
            "camera_parallax": 1.3,
        },
        "preferred_transitions": ["MG-29", "MG-36", "MG-32", "MG-28"],
    },
    "shorts_viral": {
        "base_energy": "high",
        "stamp_baseline": True,
        "category_bonus": {
            "kinetic_impact": 2.0,
            "comparative_matrix": 1.5,
            "mask_reveal": 1.5,
            "quantitative_chart": 1.4,
        },
        "preferred_transitions": ["MG-28", "MG-29", "MG-30"],
    },
    "news_explainer": {
        "base_energy": "high",
        "stamp_baseline": True,
        "category_bonus": {
            "editorial_archival": 1.6,
            "quantitative_chart": 1.6,
            "narrative_reference": 1.5,
            "mask_reveal": 1.4,
        },
        "preferred_transitions": ["MG-29", "MG-28", "MG-30"],
    },
}

STAMP_ELIGIBLE_INTENTS = {"hook", "warning", "reveal", "document_proof", "number_stat"}


@dataclass(frozen=True)
class TechniqueEntry:
    id: str
    domain: str
    category: str
    name_en: str
    name_ko: str
    narrative_intents: tuple[str, ...]
    energy_level: str
    best_genres: tuple[str, ...]
    sfx_technique: str
    recommended_dur_s: str
    default_pairing_ids: tuple[str, ...]
    implementation_status: str
    callable_ref: str
    notes_ko: str


def _split_semi(val: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in (val or "").split(";") if x.strip())


def load_taxonomy(csv_path: str | Path = DEFAULT_TAXONOMY_CSV) -> list[TechniqueEntry]:
    """Load the unified motion graphics & infographic CSV catalog."""
    p = Path(csv_path)
    entries: list[TechniqueEntry] = []
    with p.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            entries.append(
                TechniqueEntry(
                    id=row["id"].strip(),
                    domain=row["domain"].strip(),
                    category=row["category"].strip(),
                    name_en=row["name_en"].strip(),
                    name_ko=row["name_ko"].strip(),
                    narrative_intents=_split_semi(row["narrative_intents"]),
                    energy_level=row["energy_level"].strip(),
                    best_genres=_split_semi(row["best_genres"]),
                    sfx_technique=row["sfx_technique"].strip(),
                    recommended_dur_s=row["recommended_dur_s"].strip(),
                    default_pairing_ids=_split_semi(row["default_pairing_ids"]),
                    implementation_status=row["implementation_status"].strip(),
                    callable_ref=row["callable_ref"].strip(),
                    notes_ko=row["notes_ko"].strip(),
                )
            )
    if not entries:
        raise ValueError(f"Empty taxonomy CSV: {p}")
    return entries


def _target_energy(beat_type: str, genre_base: str, fmt: str) -> str:
    if fmt == "shorts" and beat_type != "breath":
        return "high"
    if beat_type == "hit":
        return "high"
    if beat_type == "breath":
        return "low"
    if beat_type == "proof":
        return "low" if genre_base == "low" else "medium"
    return genre_base


def _score_candidate(
    item: TechniqueEntry,
    *,
    intent: str,
    genre: str,
    target_energy: str,
    profile: dict[str, Any],
    last_id: str | None,
    recent_ids: list[str],
    recent_cats: list[str],
    paired_with_id: str | None = None,
) -> float:
    score = 0.0
    if intent in item.narrative_intents:
        score += 4.5
    if genre in item.best_genres:
        score += 3.0
    if item.energy_level == target_energy:
        score += 2.0
    elif (item.energy_level == "medium" and target_energy in ("high", "low")) or (target_energy == "medium"):
        score += 0.8

    score += float((profile.get("category_bonus") or {}).get(item.category, 0.0))

    if paired_with_id and paired_with_id in item.default_pairing_ids:
        score += 2.2

    # Hard anti-monotony penalties: avoid back-to-back repeats & recent overuse
    if last_id and item.id == last_id:
        score -= 12.0
    recent_hits = sum(1 for r in recent_ids[-4:] if r == item.id)
    score -= recent_hits * 3.5
    if len(recent_cats) >= 2 and recent_cats[-1] == item.category and recent_cats[-2] == item.category:
        score -= 2.5

    if item.implementation_status == "implemented_motion_kit":
        score += 0.4
    return score


def select_techniques_for_beats(
    beats: list[dict[str, Any]],
    *,
    genre: str = "investigative_docu",
    fmt: str = "longform",
    implemented_only: bool = False,
    csv_path: str | Path = DEFAULT_TAXONOMY_CSV,
) -> dict[str, Any]:
    """Select an optimal, non-repetitive (Infographic + Motion + Transition + SFX) plan for every beat."""
    taxonomy = load_taxonomy(csv_path)
    by_id = {e.id: e for e in taxonomy}
    profile = GENRE_PROFILES.get(genre, GENRE_PROFILES["investigative_docu"])
    base_energy = str(profile["base_energy"])

    pool = taxonomy
    if implemented_only:
        pool = [e for e in taxonomy if e.implementation_status == "implemented_motion_kit"]

    ig_pool = [e for e in pool if e.domain == "infographic"]
    mg_pool = [e for e in pool if e.domain == "motion_graphics" and e.category != "transition"]
    tr_pool = [e for e in pool if e.domain == "motion_graphics" and e.category == "transition"]

    if not ig_pool or not mg_pool:
        raise ValueError("Insufficient infographic or motion_graphics entries in taxonomy pool")

    recent_ig: list[str] = []
    recent_ig_cats: list[str] = []
    recent_mg: list[str] = []
    recent_mg_cats: list[str] = []
    recent_tr: list[str] = []

    planned: list[dict[str, Any]] = []
    for idx, b in enumerate(beats):
        bid = str(b.get("id", f"B{idx+1:02d}"))
        intent = str(b.get("intent", "document_proof")).strip()
        btype = str(b.get("beat_type", "proof")).strip()
        t_energy = _target_energy(btype, base_energy, fmt)

        # 1. Pick Primary Infographic / Composition
        ig_best = max(
            ig_pool,
            key=lambda it: (
                _score_candidate(
                    it,
                    intent=intent,
                    genre=genre,
                    target_energy=t_energy,
                    profile=profile,
                    last_id=recent_ig[-1] if recent_ig else None,
                    recent_ids=recent_ig,
                    recent_cats=recent_ig_cats,
                ),
                it.id,
            ),
        )

        # 2. Pick Paired Motion Graphics Technique
        mg_best = max(
            mg_pool,
            key=lambda it: (
                _score_candidate(
                    it,
                    intent=intent,
                    genre=genre,
                    target_energy=t_energy,
                    profile=profile,
                    last_id=recent_mg[-1] if recent_mg else None,
                    recent_ids=recent_mg,
                    recent_cats=recent_mg_cats,
                    paired_with_id=ig_best.id,
                )
                + (1.8 if it.id in ig_best.default_pairing_ids else 0.0),
                it.id,
            ),
        )

        # 3. Pick Cut Transition (for high/hit/reveal/breath or act shifts)
        tr_best: TechniqueEntry | None = None
        if tr_pool and (btype in ("hit", "breath") or intent in ("hook", "reveal", "warning", "closing") or fmt == "shorts"):
            pref_tr = set(profile.get("preferred_transitions") or [])
            tr_best = max(
                tr_pool,
                key=lambda it: (
                    _score_candidate(
                        it,
                        intent=intent,
                        genre=genre,
                        target_energy=t_energy,
                        profile=profile,
                        last_id=recent_tr[-1] if recent_tr else None,
                        recent_ids=recent_tr,
                        recent_cats=[],
                    )
                    + (1.5 if it.id in pref_tr else 0.0),
                    it.id,
                ),
            )

        # 4. Default Stamp Slam baseline check
        attach_stamp = bool(
            profile.get("stamp_baseline", False)
            and btype != "breath"
            and (intent in STAMP_ELIGIBLE_INTENTS or btype == "hit")
            and mg_best.id != "MG-01"
            and "MG-01" in by_id
        )

        recent_ig.append(ig_best.id)
        recent_ig_cats.append(ig_best.category)
        recent_mg.append(mg_best.id)
        recent_mg_cats.append(mg_best.category)
        if tr_best:
            recent_tr.append(tr_best.id)

        planned.append({
            "beat_id": bid,
            "intent": intent,
            "beat_type": btype,
            "infographic": {
                "id": ig_best.id,
                "name_ko": ig_best.name_ko,
                "category": ig_best.category,
                "callable_ref": ig_best.callable_ref,
                "status": ig_best.implementation_status,
            },
            "motion": {
                "id": mg_best.id,
                "name_ko": mg_best.name_ko,
                "category": mg_best.category,
                "callable_ref": mg_best.callable_ref,
                "status": mg_best.implementation_status,
            },
            "default_stamp": attach_stamp,
            "transition": {
                "id": tr_best.id,
                "name_ko": tr_best.name_ko,
                "callable_ref": tr_best.callable_ref,
            } if tr_best else None,
            "sfx_technique": mg_best.sfx_technique if btype != "breath" else "micro_silence",
        })

    # Compute diversity & streak metrics
    def _max_streak(seq: list[str]) -> int:
        best = cur = 0
        prev = None
        for x in seq:
            cur = cur + 1 if x == prev else 1
            prev = x
            best = max(best, cur)
        return best

    return {
        "genre": genre,
        "format": fmt,
        "implemented_only": implemented_only,
        "beat_count": len(planned),
        "metrics": {
            "unique_infographics": len(set(recent_ig)),
            "unique_motions": len(set(recent_mg)),
            "max_consecutive_ig": _max_streak(recent_ig),
            "max_consecutive_mg": _max_streak(recent_mg),
            "stamp_enabled_beats": sum(1 for p in planned if p["default_stamp"] or p["motion"]["id"] == "MG-01"),
        },
        "plan": planned,
    }


def recommend_genre_blueprint(
    genre: str = "investigative_docu",
    *,
    fmt: str = "longform",
    csv_path: str | Path = DEFAULT_TAXONOMY_CSV,
) -> dict[str, Any]:
    """Return top recommended motion & infographic techniques for a given content genre."""
    taxonomy = load_taxonomy(csv_path)
    profile = GENRE_PROFILES.get(genre, GENRE_PROFILES["investigative_docu"])
    ranked_ig = sorted(
        [e for e in taxonomy if e.domain == "infographic"],
        key=lambda e: ((3.0 if genre in e.best_genres else 0.0) + float((profile.get("category_bonus") or {}).get(e.category, 0.0)), e.id),
        reverse=True,
    )
    ranked_mg = sorted(
        [e for e in taxonomy if e.domain == "motion_graphics"],
        key=lambda e: ((3.0 if genre in e.best_genres else 0.0) + float((profile.get("category_bonus") or {}).get(e.category, 0.0)), e.id),
        reverse=True,
    )
    return {
        "genre": genre,
        "format": fmt,
        "stamp_baseline": bool(profile.get("stamp_baseline")),
        "top_infographics": [{"id": e.id, "name_ko": e.name_ko, "category": e.category, "status": e.implementation_status} for e in ranked_ig[:8]],
        "top_motions": [{"id": e.id, "name_ko": e.name_ko, "category": e.category, "status": e.implementation_status} for e in ranked_mg[:10]],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Select content-adaptive motion graphics & infographic combinations")
    ap.add_argument("--genre", default="investigative_docu", choices=sorted(GENRE_PROFILES.keys()))
    ap.add_argument("--format", default="longform", choices=("longform", "shorts"))
    ap.add_argument("--beats-json", default=None, help="JSON list of {id, intent, beat_type} beats")
    ap.add_argument("--implemented-only", action="store_true")
    args = ap.parse_args(argv)

    if args.beats_json:
        beats = json.loads(Path(args.beats_json).read_text(encoding="utf-8"))
        out = select_techniques_for_beats(beats, genre=args.genre, fmt=args.format, implemented_only=args.implemented_only)
    else:
        out = recommend_genre_blueprint(args.genre, fmt=args.format)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
