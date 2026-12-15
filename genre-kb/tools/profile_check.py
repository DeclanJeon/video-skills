#!/usr/bin/env python3
"""Validate Genre Directing Profile (GDP) YAML files (DES-66 §2.1).

Usage:
  python3 genre-kb/tools/profile_check.py --all [--json]
  python3 genre-kb/tools/profile_check.py --profile PATH [--json]
      [--corpus-profile PATH] [--evidence-dir DIR] [--reviews-dir DIR]
      [--cards-dir DIR] [--profiles-dir DIR]

Exit codes: 0 = valid, 2 = validation/input error (no network access).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from pathlib import Path

import yaml

SCHEMA_ID = "genre-directing-profile-v1"
STATUSES = ("seed", "evidence_backed", "reviewed", "deprecated")
CONFIDENCES = {"O", "P", "I"}
OPTIONAL_METRICS_FIXED = {"wpm_over_video"}
FIXED_METRICS = (
    "asl_s",
    "frac_lt_2_5s",
    "cuts_per_min",
    "hook_first_15s_shots",
    "hook_first_15s_asl",
    "cu_share",
    "mean_luma",
    "mean_sat",
    "mean_warmth",
    "mean_motion_diff",
    "static_ratio",
    "silence_ratio",
    "dynamic_range_db",
    "onset_rate_per_min",
    "wpm_over_video",
)
DEFAULT_FAMILY = {
    "asl_s": "rhythm",
    "frac_lt_2_5s": "rhythm",
    "cuts_per_min": "rhythm",
    "hook_first_15s_shots": "rhythm",
    "hook_first_15s_asl": "rhythm",
    "cu_share": "scale",
    "mean_luma": "color",
    "mean_sat": "color",
    "mean_warmth": "color",
    "mean_motion_diff": "motion",
    "static_ratio": "motion",
    "silence_ratio": "audio",
    "dynamic_range_db": "audio",
    "onset_rate_per_min": "audio",
    "wpm_over_video": "speech",
}
TOP_LEVEL_REQUIRED = (
    "schema",
    "profile_id",
    "title",
    "status",
    "match",
    "emphasis",
    "cards",
    "caveat",
    "evidence_refs",
    "bands",
    "color_light_notes",
    "camera_vocab",
    "sound_cues",
    "subtitle_notes",
    "structure",
    "beats",
    "devices",
    "directives_extra",
    "optional_metrics",
    "do_not",
    "qa_questions",
)
EVIDENCE_DIR_REL = Path("docs/research/evidence/2026-12-16-awarded-corpus")
WAVE1_NAME = "2026-12-01-genre-corpus-wave1.md"
PILOT2_NAME = "2026-12-01-genre-corpus-pilot2-rofan-vs-office.md"


def _is_num(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_nonempty_str(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _load_taxonomy_match_values(root: Path) -> dict[str, set[str]]:
    """Load allowed match axis values from taxonomy_v2 (merged taxonomy)."""
    scripts = root / "video-preproduction-skills" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        import taxonomy_v2 as tv  # noqa: PLC0415

        tax, _ = tv.load()
    except Exception:
        # Offline fallback: parse the base + ext taxonomy directly.
        ref = root / "video-preproduction-skills" / "concept-benchmark" / "references"
        tax = yaml.safe_load((ref / "concept-taxonomy.yaml").read_text(encoding="utf-8"))
        ext = yaml.safe_load((ref / "concept-taxonomy.ext.yaml").read_text(encoding="utf-8"))
        axes = {a["id"]: a for a in tax["axes"]}
        for add in ext.get("add_items", []):
            axis = axes[add["axis"]]
            groups = {g["id"]: g for g in axis["groups"]}
            grp = groups.get(add["group"])
            if grp is None:
                grp = {"id": add["group"], "items": []}
                axis["groups"].append(grp)
            grp["items"].extend(add["items"])
        for na in ext.get("new_axes", []):
            tax["axes"].append(na)
    allowed: dict[str, set[str]] = {}
    for axis in tax.get("axes", []):
        vals: set[str] = set()
        for grp in axis.get("groups", []):
            for item in grp.get("items", []):
                if isinstance(item, dict) and "id" in item:
                    vals.add(str(item["id"]))
        allowed[str(axis["id"])] = vals
    return allowed


def _safe_get(data, *keys):
    cur = data
    for key in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def _film_metric(film: dict, metric: str):
    if metric == "cu_share":
        shot_count = _safe_get(film, "rhythm", "shot_count")
        if not _is_num(shot_count) or shot_count <= 0:
            return None
        size_mix = film.get("size_mix")
        if not isinstance(size_mix, dict):
            size_mix = {}
        total = 0.0
        for cls in ("ECU/CU", "MCU"):
            val = size_mix.get(cls, 0)
            if _is_num(val):
                total += float(val)
        return total / float(shot_count)
    mapping = {
        "asl_s": ("rhythm", "asl_s"),
        "frac_lt_2_5s": ("rhythm", "frac_lt_2_5s"),
        "cuts_per_min": ("rhythm", "cuts_per_min"),
        "hook_first_15s_shots": ("rhythm", "hook_first_15s_shots"),
        "hook_first_15s_asl": ("rhythm", "hook_first_15s_asl"),
        "mean_luma": ("color", "mean_luma"),
        "mean_sat": ("color", "mean_sat"),
        "mean_warmth": ("color", "mean_warmth"),
        "mean_motion_diff": ("motion", "mean_diff"),
        "static_ratio": ("motion", "static_ratio"),
        "silence_ratio": ("audio", "silence_ratio"),
        "dynamic_range_db": ("audio", "dynamic_range_db"),
        "onset_rate_per_min": ("audio", "onset_rate_per_min"),
        "wpm_over_video": ("wpm_over_video",),
    }
    path = mapping.get(metric)
    if not path:
        return None
    value = _safe_get(film, *path)
    if metric == "wpm_over_video" and value is None:
        value = _safe_get(film, "asr", "wpm_over_video")
    return value if _is_num(value) else None


def _quantile_stats(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "median": None, "p25": None, "p75": None}
    ordered = sorted(values)

    def q(p: float) -> float:
        if len(ordered) == 1:
            return ordered[0]
        k = (len(ordered) - 1) * p
        lo = int(k)
        hi = min(lo + 1, len(ordered) - 1)
        return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)

    return {
        "n": len(ordered),
        "median": round(statistics.median(ordered), 4),
        "p25": round(q(0.25), 4),
        "p75": round(q(0.75), 4),
    }


def _derive_stats_from_films(films: list) -> dict:
    stats: dict[str, dict] = {}
    for metric in FIXED_METRICS:
        values = []
        for film in films:
            if not isinstance(film, dict):
                continue
            val = _film_metric(film, metric)
            if val is not None:
                values.append(float(val))
        entry = _quantile_stats(values)
        entry["family"] = DEFAULT_FAMILY[metric]
        stats[metric] = entry
    return stats


class ProfileValidator:
    def __init__(
        self,
        root: Path,
        corpus_profile: Path | None = None,
        evidence_dir: Path | None = None,
        reviews_dir: Path | None = None,
        cards_dir: Path | None = None,
    ):
        self.root = root
        self.custom_evidence = evidence_dir is not None
        self.evidence_dir = evidence_dir or (root / EVIDENCE_DIR_REL)
        self.reviews_dir = reviews_dir
        self.cards_dir = cards_dir or (root / "video-preproduction-skills" / "genre-cards")
        # --corpus-profile is the dedicated override for the corpus profile; --evidence-dir only
        # scopes GAP/PILOT2/wave1/reviews-summary evidence files (DES-66 evidence table).
        self.corpus_profile_path = corpus_profile or (root / EVIDENCE_DIR_REL / "corpus-profile.json")
        self.allowed_match = _load_taxonomy_match_values(root)
        self.errors: list[dict] = []
        self._corpus_loaded = False
        self._corpus_data = None
        self._corpus_error_added = False
        self._card_cache: dict[Path, dict] = {}
        self._card_index: dict[str, Path] | None = None

    # ── error recording ────────────────────────────────────────────────
    def add(self, file, code: str, message: str) -> None:
        self.errors.append({"file": str(file), "code": code, "message": message})

    # ── corpus profile loading/stats ───────────────────────────────────
    def _ensure_corpus(self):
        if self._corpus_loaded:
            return self._corpus_data
        self._corpus_loaded = True
        path = self.corpus_profile_path
        if not path.is_file():
            self._corpus_data = None
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            self._corpus_data = None
            return None
        self._corpus_data = data if isinstance(data, dict) else None
        return self._corpus_data

    def _corpus_stats(self) -> dict:
        data = self._ensure_corpus()
        if not data:
            return {}
        stats: dict[str, dict] = {}
        metrics = data.get("metrics")
        if isinstance(metrics, dict):
            for name, entry in metrics.items():
                if not isinstance(entry, dict):
                    continue
                p25, p75 = entry.get("p25"), entry.get("p75")
                if _is_num(p25) and _is_num(p75):
                    stats[str(name)] = {
                        "family": entry.get("family") or DEFAULT_FAMILY.get(str(name)),
                        "n": entry.get("n"),
                        "median": entry.get("median"),
                        "p25": p25,
                        "p75": p75,
                    }
        films = data.get("films")
        if isinstance(films, list):
            derived = _derive_stats_from_films(films)
            for name, entry in derived.items():
                if name not in stats or not _is_num(stats[name].get("p25")) or not _is_num(stats[name].get("p75")):
                    stats[name] = entry
        for name, entry in stats.items():
            if not entry.get("family"):
                entry["family"] = DEFAULT_FAMILY.get(name)
        return stats

    # ── card lookup ────────────────────────────────────────────────────
    def _load_card_file(self, path: Path):
        if path in self._card_cache:
            return self._card_cache[path]
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception:
            data = None
        self._card_cache[path] = data if isinstance(data, dict) else {}
        return self._card_cache[path]

    def _find_card(self, card_id: str) -> Path | None:
        stem = card_id[4:] if card_id.startswith("GDC-") else card_id
        for ext in (".yaml", ".yml"):
            path = self.cards_dir / f"{stem}{ext}"
            if path.is_file():
                return path
        if self._card_index is None:
            self._card_index = {}
            if self.cards_dir.is_dir():
                for path in sorted(list(self.cards_dir.glob("*.yaml")) + list(self.cards_dir.glob("*.yml"))):
                    data = self._load_card_file(path)
                    cid = data.get("card_id")
                    if isinstance(cid, str):
                        self._card_index[cid] = path
        return self._card_index.get(card_id)

    def _resolve_gdc(self, token: str):
        m = re.match(r"^(GDC-.+?)(?:\.(D\d+))?$", token)
        if not m:
            return False, "EVIDENCE_UNRESOLVED", "invalid GDC id"
        base, directive_suffix = m.group(1), m.group(2)
        path = self._find_card(base)
        if path is None:
            return False, "CARD_UNRESOLVED", f"card not found in {self.cards_dir}"
        if directive_suffix:
            data = self._load_card_file(path)
            directives = data.get("directives")
            ids = set()
            if isinstance(directives, list):
                for item in directives:
                    if isinstance(item, dict) and isinstance(item.get("id"), str):
                        ids.add(item["id"])
            if token not in ids:
                return False, "CARD_DIRECTIVE_UNRESOLVED", f"directive {directive_suffix} not in {base}"
        return True, "", ""

    # ── evidence resolution ────────────────────────────────────────────
    def _evidence_scoped_file(self, filename: str) -> Path | None:
        candidates = []
        if self.custom_evidence:
            candidates += [
                self.evidence_dir / filename,
                self.evidence_dir / "docs" / "research" / filename,
            ]
        else:
            candidates += [
                self.root / "docs" / "research" / filename,
                self.evidence_dir / filename,
            ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        return None

    def _resolve_token(self, token, confidence=None, context="evidence_ref"):
        if not _is_nonempty_str(token):
            return False, "EVIDENCE_INVALID", "evidence id must be a non-empty string"
        token = token.strip()

        if token.startswith("seed:"):
            slug = token[len("seed:"):]
            if not slug.strip():
                return False, "SEED_INVALID", "empty seed slug"
            if context != "rule":
                return False, "SEED_CONTEXT", "seed: evidence is only allowed on rule items"
            if confidence not in ("I", "P"):
                return False, "SEED_CONFIDENCE", "seed: evidence requires confidence I or P"
            return True, "", ""

        if token == "CR-AWARDED-2026" or token.startswith("CR-AWARDED-2026:"):
            data = self._ensure_corpus()
            if data is None:
                if not self._corpus_error_added:
                    self._corpus_error_added = True
                    self.add(self.corpus_profile_path, "CORPUS_PROFILE_MISSING", "corpus-profile.json missing or unreadable")
                return False, "CR_UNRESOLVED", "corpus-profile.json missing or unreadable"
            if ":" in token:
                suffix = token.split(":", 1)[1].strip()
                if not suffix:
                    return False, "CR_METRIC_UNRESOLVED", "empty metric suffix"
                stats = self._corpus_stats()
                metric_names = set(stats)
                families = {entry.get("family") for entry in stats.values() if entry.get("family")}
                if suffix not in metric_names and suffix not in families:
                    return False, "CR_METRIC_UNRESOLVED", f"unknown metric/family {suffix!r}"
            return True, "", ""

        if token == "GAP-REPORT.md#gaps":
            if (self.evidence_dir / "GAP-REPORT.md").is_file() or (self.evidence_dir / "gap-report-v1.json").is_file():
                return True, "", ""
            return False, "GAP_REPORT_UNRESOLVED", f"missing GAP-REPORT.md/gap-report-v1.json in {self.evidence_dir}"

        if token == "PILOT2-ROFAN-VS-OFFICE":
            if self._evidence_scoped_file(PILOT2_NAME) is not None:
                return True, "", ""
            return False, "PILOT2_UNRESOLVED", f"missing {PILOT2_NAME}"

        m = re.match(r"^REF-CORPUS-ROFAN-(\d{2})(?:\.\.(\d{2}))?$", token)
        if m:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else start
            if not (1 <= start <= 11 and 1 <= end <= 11 and start <= end):
                return False, "REF_CORPUS_RANGE", "REF-CORPUS-ROFAN only allows 01..11"
            if self._evidence_scoped_file(WAVE1_NAME) is None:
                return False, "REF_CORPUS_UNRESOLVED", f"missing {WAVE1_NAME}"
            return True, "", ""

        m = re.match(r"^DES-(\d+)(?::(.*))?$", token)
        if m:
            if m.group(2) is not None and not m.group(2).strip():
                return False, "DES_SECTION_EMPTY", "empty DES section suffix"
            num = f"{int(m.group(1)):02d}"
            design = self.root / "video-preproduction-skills" / "docs" / "design"
            if list(design.glob(f"{num}-*.md")):
                return True, "", ""
            return False, "DES_UNRESOLVED", f"missing design doc {num}-*.md"

        m = re.match(r"^reviews/(.+)\.md$", token)
        if m:
            rid = m.group(1)
            if not rid or "/" in rid or "\\" in rid or rid in (".", ".."):
                return False, "REVIEWS_INVALID", "invalid review id"
            if self.reviews_dir is not None:
                if (self.reviews_dir / f"{rid}.md").is_file():
                    return True, "", ""
                return False, "REVIEW_UNRESOLVED", f"review {rid}.md not found in {self.reviews_dir}"
            for summary_name in ("reviews-summary.md", "REVIEWS_SUMMARY.md"):
                summary = self.evidence_dir / summary_name
                if summary.is_file():
                    try:
                        text = summary.read_text(encoding="utf-8")
                    except Exception:
                        text = ""
                    if rid in text:
                        return True, "", ""
            return False, "REVIEW_UNRESOLVED", f"review {rid}.md neither in --reviews-dir nor reviews-summary.md"

        if token.startswith("GDC-"):
            return self._resolve_gdc(token)

        return False, "EVIDENCE_UNRESOLVED", "unknown evidence pattern"

    def check_evidence(self, file, token, confidence=None, context="evidence_ref", where=""):
        ok, code, msg = self._resolve_token(token, confidence=confidence, context=context)
        if not ok:
            prefix = f"{where}: " if where else ""
            self.add(file, code, f"{prefix}{token!r} — {msg}")
        return ok

    @staticmethod
    def _is_observation_token(token: str) -> bool:
        token = token.strip()
        return (
            token.startswith("CR-AWARDED-2026")
            or token.startswith("reviews/")
            or token == "GAP-REPORT.md#gaps"
        )

    # ── rule item validation ───────────────────────────────────────────
    def _validate_rule_item(self, file, section: str, item, index: int, label_key: str | None = "text"):
        where = f"{section}[{index}]"
        if not isinstance(item, dict):
            self.add(file, "RULE_TYPE", f"{where}: must be an object")
            return
        if label_key is not None:
            if not _is_nonempty_str(item.get(label_key)):
                self.add(file, "RULE_LABEL", f"{where}: missing/non-empty string {label_key!r}")
        confidence = item.get("confidence")
        if confidence not in CONFIDENCES:
            self.add(file, "CONFIDENCE_INVALID", f"{where}: confidence must be O/P/I")
        evidence = item.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            self.add(file, "EVIDENCE_EMPTY", f"{where}: evidence must be a non-empty list")
            evidence = []
        tokens = []
        for token in evidence:
            tokens.append(token)
            self.check_evidence(file, token, confidence=confidence, context="rule", where=where)
        if confidence == "O":
            if not any(isinstance(t, str) and self._is_observation_token(t) for t in tokens):
                self.add(
                    file,
                    "CONFIDENCE_O_UNSUPPORTED",
                    f"{where}: confidence O requires at least one observation/measurement evidence token",
                )
        for optional in ("origin", "delegated_to"):
            if optional in item and not _is_nonempty_str(item.get(optional)):
                self.add(file, "RULE_FIELD_TYPE", f"{where}: {optional} must be a non-empty string")

    def _validate_rule_list(self, file, section: str, data, label_key: str = "text", require_nonempty: bool = True):
        items = data.get(section)
        if not isinstance(items, list):
            self.add(file, "SECTION_TYPE", f"{section}: must be a list")
            return
        if require_nonempty and not items:
            self.add(file, "SECTION_EMPTY", f"{section}: must not be empty")
            return
        for idx, item in enumerate(items):
            self._validate_rule_item(file, section, item, idx, label_key=label_key)

    # ── bands validation ───────────────────────────────────────────────
    def _validate_bands(self, file, data, optional_metrics: set[str], status: str):
        bands = data.get("bands")
        if not isinstance(bands, dict):
            self.add(file, "BANDS_TYPE", "bands: must be a mapping")
            return
        if not bands:
            self.add(file, "BANDS_EMPTY", "bands: must not be empty")
            return
        corpus_stats = None
        for metric, entry in bands.items():
            mkey = str(metric)
            if mkey not in FIXED_METRICS:
                self.add(file, "BAND_UNKNOWN_METRIC", f"bands.{mkey}: metric is outside the fixed 15-metric list")
            if mkey in optional_metrics or mkey in OPTIONAL_METRICS_FIXED:
                self.add(file, "BAND_OPTIONAL_METRIC", f"bands.{mkey}: metric is optional_metric and must not be in bands")
            if not isinstance(entry, dict):
                self.add(file, "BAND_TYPE", f"bands.{mkey}: must be an object")
                continue
            for key in ("target", "band", "n", "source", "cohort"):
                if key not in entry:
                    self.add(file, "BAND_REQUIRED_KEY", f"bands.{mkey}: missing required key {key!r}")
            target = entry.get("target")
            band = entry.get("band")
            if target is not None and not _is_num(target):
                self.add(file, "BAND_TYPE", f"bands.{mkey}.target: must be a finite number")
            if not isinstance(band, list) or len(band) != 2 or not all(_is_num(v) for v in band):
                self.add(file, "BAND_TYPE", f"bands.{mkey}.band: must be [lo, hi] finite numbers")
                band = None
            else:
                lo, hi = float(band[0]), float(band[1])
                if lo > hi:
                    self.add(file, "BAND_ORDER", f"bands.{mkey}: band[0] must be <= band[1]")
                if _is_num(target):
                    t = float(target)
                    if not (lo <= t <= hi):
                        self.add(file, "BAND_TARGET_OUTSIDE", f"bands.{mkey}: target {target} not within band {band}")
            n = entry.get("n")
            if "n" in entry:
                if not isinstance(n, int) or isinstance(n, bool) or n < 1:
                    self.add(file, "BAND_N_INVALID", f"bands.{mkey}.n: must be an integer >= 1")
            for key in ("source", "cohort"):
                if key in entry and not _is_nonempty_str(entry.get(key)):
                    self.add(file, "BAND_FIELD_EMPTY", f"bands.{mkey}.{key}: must be a non-empty string")
            if "constraint" in entry and not _is_nonempty_str(entry.get("constraint")):
                self.add(file, "BAND_CONSTRAINT_EMPTY", f"bands.{mkey}.constraint: must be a non-empty string")
            if "definition" in entry and not _is_nonempty_str(entry.get("definition")):
                self.add(file, "BAND_DEFINITION_EMPTY", f"bands.{mkey}.definition: must be a non-empty string")

            if status == "evidence_backed":
                if isinstance(n, int) and not isinstance(n, bool) and n < 6:
                    self.add(file, "EVIDENCE_BACKED_N", f"bands.{mkey}: status evidence_backed requires n >= 6")
                source = entry.get("source")
                if _is_nonempty_str(source):
                    ok, code, msg = self._resolve_token(source, confidence=None, context="source")
                    if not ok:
                        self.add(file, "EVIDENCE_BACKED_SOURCE", f"bands.{mkey}.source {source!r} — {msg}")

            # Non-constrained bands must match corpus profile p25/p75 exactly (no rounding).
            has_constraint = "constraint" in entry and _is_nonempty_str(entry.get("constraint"))
            if not has_constraint and band is not None and mkey in FIXED_METRICS:
                if corpus_stats is None:
                    corpus_stats = self._corpus_stats()
                stat = corpus_stats.get(mkey)
                if not stat or not _is_num(stat.get("p25")) or not _is_num(stat.get("p75")):
                    self.add(file, "BAND_CORPUS_MISSING", f"bands.{mkey}: metric not found in corpus-profile.json")
                else:
                    lo, hi = float(band[0]), float(band[1])
                    exp_lo, exp_hi = float(stat["p25"]), float(stat["p75"])
                    if lo != exp_lo or hi != exp_hi:
                        self.add(
                            file,
                            "BAND_CORPUS_MISMATCH",
                            f"bands.{mkey}: band {band} != corpus-profile p25/p75 [{stat['p25']}, {stat['p75']}]",
                        )

    # ── profile validation ─────────────────────────────────────────────
    def validate_profile(self, path: Path) -> str | None:
        if not path.is_file():
            self.add(path, "PROFILE_MISSING", "profile file not found")
            return None
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:
            self.add(path, "YAML_INVALID", f"cannot parse YAML: {exc}")
            return None
        if not isinstance(data, dict):
            self.add(path, "PROFILE_TYPE", "profile must be a YAML mapping")
            return None

        for key in TOP_LEVEL_REQUIRED:
            if key not in data:
                self.add(path, "REQUIRED_KEY", f"missing required key {key!r}")

        if data.get("schema") != SCHEMA_ID:
            self.add(path, "SCHEMA_ID", f"schema must be {SCHEMA_ID!r}")
        profile_id = data.get("profile_id")
        if not _is_nonempty_str(profile_id):
            self.add(path, "PROFILE_ID", "profile_id must be a non-empty string")
            profile_id = None
        if not _is_nonempty_str(data.get("title")):
            self.add(path, "TITLE", "title must be a non-empty string")
        status = data.get("status")
        if status not in STATUSES:
            self.add(path, "STATUS_INVALID", f"status must be one of {', '.join(STATUSES)}")
        if not _is_nonempty_str(data.get("caveat")):
            self.add(path, "CAVEAT", "caveat must be a non-empty string")

        emphasis = data.get("emphasis")
        if not isinstance(emphasis, list) or not all(_is_nonempty_str(v) for v in emphasis):
            self.add(path, "EMPHASIS_TYPE", "emphasis must be a list of non-empty strings")

        # match contract
        match = data.get("match")
        if not isinstance(match, dict) or not match:
            self.add(path, "MATCH_TYPE", "match must be a non-empty mapping")
        else:
            for axis, values in match.items():
                if axis not in self.allowed_match:
                    self.add(path, "MATCH_AXIS_INVALID", f"match.{axis}: axis is not in GPR/taxonomy")
                    continue
                if not isinstance(values, list) or not values or not all(_is_nonempty_str(v) for v in values):
                    self.add(path, "MATCH_VALUES_TYPE", f"match.{axis}: must be a non-empty list of strings")
                    continue
                if len(values) != len(set(values)):
                    self.add(path, "MATCH_VALUES_DUPLICATE", f"match.{axis}: duplicate values")
                allowed_values = self.allowed_match[axis]
                for value in values:
                    if value not in allowed_values:
                        self.add(path, "MATCH_VALUE_INVALID", f"match.{axis}: unknown taxonomy value {value!r}")

        # cards
        cards = data.get("cards")
        if not isinstance(cards, list) or not cards:
            self.add(path, "CARDS_EMPTY", "cards must be a non-empty list")
        else:
            seen_cards = set()
            for card in cards:
                if not _is_nonempty_str(card):
                    self.add(path, "CARD_INVALID", "cards entries must be non-empty strings")
                    continue
                if card in seen_cards:
                    self.add(path, "CARD_DUPLICATE", f"cards: duplicate card id {card!r}")
                seen_cards.add(card)
                self.check_evidence(path, card, confidence=None, context="card", where="cards")

        # evidence_refs
        evidence_refs = data.get("evidence_refs")
        if not isinstance(evidence_refs, list) or not evidence_refs:
            self.add(path, "EVIDENCE_REFS_EMPTY", "evidence_refs must be a non-empty list")
        else:
            seen_refs = set()
            for token in evidence_refs:
                if not _is_nonempty_str(token):
                    self.add(path, "EVIDENCE_REFS_INVALID", "evidence_refs entries must be non-empty strings")
                    continue
                if token in seen_refs:
                    self.add(path, "EVIDENCE_REFS_DUPLICATE", f"evidence_refs: duplicate id {token!r}")
                seen_refs.add(token)
                self.check_evidence(path, token, confidence=None, context="evidence_ref", where="evidence_refs")

        # optional_metrics
        optional = data.get("optional_metrics")
        optional_set: set[str] = set()
        if not isinstance(optional, list) or not all(_is_nonempty_str(v) for v in optional):
            self.add(path, "OPTIONAL_METRICS_TYPE", "optional_metrics must be a list of strings")
        else:
            if len(optional) != len(set(optional)):
                self.add(path, "OPTIONAL_METRICS_DUPLICATE", "optional_metrics contains duplicates")
            for metric in optional:
                optional_set.add(metric)
                if metric not in FIXED_METRICS or metric not in OPTIONAL_METRICS_FIXED:
                    self.add(path, "OPTIONAL_METRIC_INVALID", f"optional_metrics: only fixed optional metrics are allowed, got {metric!r}")
            if set(optional) != OPTIONAL_METRICS_FIXED:
                self.add(path, "OPTIONAL_METRICS_MISMATCH", f"optional_metrics must be exactly {sorted(OPTIONAL_METRICS_FIXED)}")

        # bands
        self._validate_bands(path, data, optional_set, status if isinstance(status, str) else "")

        # rule sections
        self._validate_rule_list(path, "color_light_notes", data, "text")
        self._validate_rule_list(path, "camera_vocab", data, "name")
        self._validate_rule_list(path, "sound_cues", data, "text")
        self._validate_rule_list(path, "subtitle_notes", data, "text")
        self._validate_rule_list(path, "qa_questions", data, "text")

        structure = data.get("structure")
        if not isinstance(structure, dict):
            self.add(path, "STRUCTURE_TYPE", "structure must be a mapping")
        else:
            for key in ("hook", "escalation", "turn", "button"):
                if key not in structure:
                    self.add(path, "STRUCTURE_KEY", f"structure: missing required key {key!r}")
                else:
                    self._validate_rule_item(path, f"structure.{key}", structure[key], 0, label_key="text")

        beats = data.get("beats")
        if not isinstance(beats, list) or not beats:
            self.add(path, "BEATS_EMPTY", "beats must be a non-empty list")
        else:
            seen_functions = set()
            for idx, beat in enumerate(beats):
                if not isinstance(beat, dict):
                    self.add(path, "BEAT_TYPE", f"beats[{idx}]: must be an object")
                    continue
                function = beat.get("function")
                if not _is_nonempty_str(function):
                    self.add(path, "BEAT_FUNCTION", f"beats[{idx}]: function must be a non-empty string")
                elif function in seen_functions:
                    self.add(path, "BEAT_DUPLICATE", f"beats[{idx}]: duplicate function {function!r}")
                else:
                    seen_functions.add(function)
                self._validate_rule_item(path, "beats", beat, idx, label_key=None)
                for field in (
                    "shot_size",
                    "camera",
                    "light",
                    "sound",
                    "performance",
                    "transition",
                    "prompt_hint",
                ):
                    if field in beat and not _is_nonempty_str(beat.get(field)):
                        self.add(path, "BEAT_FIELD_TYPE", f"beats[{idx}].{field}: must be a non-empty string")
                if "duration_s" in beat and not _is_num(beat.get("duration_s")):
                    self.add(path, "BEAT_FIELD_TYPE", f"beats[{idx}].duration_s: must be a finite number")
                if "seed" in beat and not isinstance(beat.get("seed"), bool):
                    self.add(path, "BEAT_FIELD_TYPE", f"beats[{idx}].seed: must be boolean")

        do_not = data.get("do_not")
        if not isinstance(do_not, list) or not do_not:
            self.add(path, "DO_NOT_EMPTY", "do_not must be a non-empty list")
        else:
            for idx, item in enumerate(do_not):
                self._validate_rule_item(path, "do_not", item, idx, label_key="text")
                if isinstance(item, dict) and item.get("strength") != "never":
                    self.add(path, "DO_NOT_STRENGTH", f"do_not[{idx}]: strength must be 'never'")

        devices = data.get("devices")
        if not isinstance(devices, list):
            self.add(path, "DEVICES_TYPE", "devices must be a list")
        else:
            seen_devices = set()
            for dev in devices:
                if not _is_nonempty_str(dev):
                    self.add(path, "DEVICE_INVALID", "devices entries must be non-empty strings")
                    continue
                if dev in seen_devices:
                    self.add(path, "DEVICE_DUPLICATE", f"devices: duplicate card id {dev!r}")
                seen_devices.add(dev)
                self.check_evidence(path, dev, confidence=None, context="device", where="devices")

        if not isinstance(data.get("directives_extra"), list):
            self.add(path, "DIRECTIVES_EXTRA_TYPE", "directives_extra must be a list")

        return profile_id


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Validate genre directing profile (GDP) YAML files.")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="validate all genre-kb/profiles/*.yaml")
    group.add_argument("--profile", help="validate one profile YAML path")
    ap.add_argument("--profiles-dir", help="override directory scanned by --all")
    ap.add_argument("--corpus-profile", help="override corpus-profile.json path")
    ap.add_argument("--evidence-dir", help="override evidence directory (CR/GAP/PILOT2/wave1/reviews-summary)")
    ap.add_argument("--reviews-dir", help="override reviews directory for reviews/<id>.md")
    ap.add_argument("--cards-dir", help="override genre-cards directory")
    ap.add_argument("--json", action="store_true", help="print machine-readable JSON result")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(__file__).resolve().parents[2]

    def _path(value):
        return Path(value).expanduser() if value else None

    validator = ProfileValidator(
        root=root,
        corpus_profile=_path(args.corpus_profile),
        evidence_dir=_path(args.evidence_dir),
        reviews_dir=_path(args.reviews_dir),
        cards_dir=_path(args.cards_dir),
    )
    checked: list[str] = []
    profile_ids: list[str] = []

    if args.all:
        pdir = _path(args.profiles_dir) or (root / "genre-kb" / "profiles")
        files = []
        if pdir.is_dir():
            files = sorted(
                p for p in list(pdir.glob("*.yaml")) + list(pdir.glob("*.yml")) if not p.name.startswith("_")
            )
        if not files:
            validator.add(pdir, "NO_PROFILES", f"no profile YAML files found in {pdir}")
        seen_ids: dict[str, Path] = {}
        for path in files:
            checked.append(str(path))
            pid = validator.validate_profile(path)
            if pid:
                if pid in seen_ids:
                    validator.add(path, "PROFILE_ID_DUPLICATE", f"duplicate profile_id {pid!r} (also in {seen_ids[pid]})")
                else:
                    seen_ids[pid] = path
                profile_ids.append(pid)
    else:
        path = _path(args.profile)
        checked.append(str(path))
        pid = validator.validate_profile(path)
        if pid:
            profile_ids.append(pid)

    ok = not validator.errors
    payload = {
        "ok": ok,
        "checked": checked,
        "profiles": profile_ids,
        "errors": validator.errors,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if ok:
            print(f"OK: {len(checked)} profile(s) validated")
        else:
            print(f"FAILED: {len(validator.errors)} error(s)", file=sys.stderr)
            for err in validator.errors:
                print(f"- [{err['code']}] {err['file']}: {err['message']}", file=sys.stderr)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
