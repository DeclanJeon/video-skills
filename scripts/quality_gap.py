#!/usr/bin/env python3
"""Directing quality-gap diagnostics and regression gate (DES-67).

Compares measured directing metrics from reverse-analysis-v1 / animatic-analysis-v1
JSON files against a Genre Directing Profile (GDP) band and emits quality-gap-v1
with DQP-01..DQP-09 findings. Offline and deterministic; no external calls.

Assessments are reference distances to an awarded corpus band, never proof of
success or a pass certificate. Unmeasured non-optional metrics are not counted
as passing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

try:  # PyYAML is available in the repo toolchain; keep a fallback for safety.
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None  # type: ignore

SCHEMA_OUT = "quality-gap-v1"
PROFILE_SCHEMA = "genre-directing-profile-v1"
REVERSE_SCHEMA = "reverse-analysis-v1"
ANIMATIC_SCHEMA = "animatic-analysis-v1"
DQP_BEGIN = "<!-- DES-67:DQP:BEGIN -->"
DQP_END = "<!-- DES-67:DQP:END -->"

# Fixed 15 metrics (in canonical order). cu_only_share is tracked separately as
# an always-reference-only derived metric.
METRIC_SPECS: list[tuple[str, str, str]] = [
    ("asl_s", "rhythm", "rhythm.asl_s"),
    ("frac_lt_2_5s", "rhythm", "rhythm.frac_lt_2_5s"),
    ("cuts_per_min", "rhythm", "rhythm.cuts_per_min"),
    ("hook_first_15s_shots", "rhythm", "rhythm.hook_first_15s_shots"),
    ("hook_first_15s_asl", "rhythm", "rhythm.hook_first_15s_asl"),
    ("cu_share", "scale", "size_mix[ECU/CU,MCU]/rhythm.shot_count"),
    ("mean_luma", "color", "color.mean_luma"),
    ("mean_sat", "color", "color.mean_sat"),
    ("mean_warmth", "color", "color.mean_warmth"),
    ("mean_motion_diff", "motion", "motion.mean_diff"),
    ("static_ratio", "motion", "motion.static_ratio"),
    ("silence_ratio", "audio", "audio.silence_ratio"),
    ("dynamic_range_db", "audio", "audio.dynamic_range_db"),
    ("onset_rate_per_min", "audio", "audio.onset_rate_per_min"),
    ("wpm_over_video", "speech", "asr.wpm_over_video"),
]
METRIC_META = {name: (family, source) for name, family, source in METRIC_SPECS}
FIXED_METRICS = [name for name, _, _ in METRIC_SPECS]
OPTIONAL_METRICS = {"wpm_over_video"}
NON_OPTIONAL_METRICS = [m for m in FIXED_METRICS if m not in OPTIONAL_METRICS]
NOT_APPLICABLE_ANIMATIC = [
    "cu_share",
    "mean_luma",
    "mean_sat",
    "mean_warmth",
    "mean_motion_diff",
    "static_ratio",
    "silence_ratio",
    "dynamic_range_db",
    "onset_rate_per_min",
]
ANIMATIC_RHYTHM_METRICS = [
    "asl_s",
    "frac_lt_2_5s",
    "cuts_per_min",
    "hook_first_15s_shots",
    "hook_first_15s_asl",
]
RHYTHM_FIELDS = [
    "asl_s",
    "frac_lt_2_5s",
    "cuts_per_min",
    "hook_first_15s_shots",
    "hook_first_15s_asl",
]
AUDIO_METRICS = ["silence_ratio", "dynamic_range_db", "onset_rate_per_min"]
COLOR_MOTION_METRICS = [
    "mean_luma",
    "mean_sat",
    "mean_warmth",
    "mean_motion_diff",
    "static_ratio",
]
HOOK_METRICS = ["hook_first_15s_shots", "hook_first_15s_asl"]
WAIVER_FIELDS = ["id", "metric", "reason", "approved_by", "expires_at"]
KNOWN_METRICS = set(FIXED_METRICS) | {"cu_only_share"}


class MarkerError(ValueError):
    pass


# ------------------------------------------------------------------ helpers
def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    f = float(value)
    if not math.isfinite(f):
        return None
    return f


def _get(obj: Any, *keys: str) -> Any:
    cur = obj
    for key in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def _round(value: float | None, digits: int = 6) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def _shot_count(d: dict[str, Any]) -> float:
    sc = _num(_get(d, "rhythm", "shot_count"))
    if sc is None or sc <= 0:
        return 0.0
    return sc


def _scale_share(d: dict[str, Any], *classes: str) -> float | None:
    sc = _shot_count(d)
    if sc <= 0:
        return None
    sm = d.get("size_mix")
    if not isinstance(sm, dict):
        sm = {}
    total = 0.0
    for cls in classes:
        val = _num(sm.get(cls, 0))
        if val is not None:
            total += val
    return total / sc


def extract_metric(d: dict[str, Any], metric: str) -> float | None:
    """Extract one fixed metric value from a reverse/animatic analysis dict."""
    schema = d.get("schema")
    if metric == "cu_only_share":
        if schema != REVERSE_SCHEMA:
            return None
        return _scale_share(d, "ECU/CU")
    if schema == ANIMATIC_SCHEMA:
        if metric in ANIMATIC_RHYTHM_METRICS:
            return _num(_get(d, "rhythm", metric))
        return None
    if schema != REVERSE_SCHEMA:
        return None
    if metric in RHYTHM_FIELDS:
        return _num(_get(d, "rhythm", metric))
    if metric == "cu_share":
        return _scale_share(d, "ECU/CU", "MCU")
    if metric == "mean_luma":
        return _num(_get(d, "color", "mean_luma"))
    if metric == "mean_sat":
        return _num(_get(d, "color", "mean_sat"))
    if metric == "mean_warmth":
        return _num(_get(d, "color", "mean_warmth"))
    if metric == "mean_motion_diff":
        return _num(_get(d, "motion", "mean_diff"))
    if metric == "static_ratio":
        return _num(_get(d, "motion", "static_ratio"))
    if metric in AUDIO_METRICS:
        audio = d.get("audio")
        if not isinstance(audio, dict) or audio.get("measured") is False:
            return None
        return _num(audio.get(metric))
    if metric == "wpm_over_video":
        asr = d.get("asr")
        if not isinstance(asr, dict):
            return None
        if "segments" not in asr or asr.get("segments") is None:
            return None
        return _num(asr.get("wpm_over_video"))
    return None


def _as_of(value: Any, default: date) -> date:
    if value is None:
        return default
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError(f"--as-of must be YYYY-MM-DD: {value!r}")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(f"--as-of must be YYYY-MM-DD: {value!r}")
    return parsed


# ------------------------------------------------------------------ profile
GDP_TOP_LEVEL_REQUIRED = (
    "schema", "profile_id", "title", "status", "match", "emphasis", "cards",
    "caveat", "evidence_refs", "bands", "color_light_notes", "camera_vocab",
    "sound_cues", "subtitle_notes", "structure", "beats", "devices",
    "directives_extra", "optional_metrics", "do_not", "qa_questions",
)
GDP_STATUSES = ("seed", "evidence_backed", "reviewed", "deprecated")


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_gdp_schema(data: dict[str, Any]) -> tuple[str | None, dict[str, tuple[float, float]]]:
    for key in GDP_TOP_LEVEL_REQUIRED:
        if key not in data:
            return f"profile schema violation: missing required key {key!r}", {}
    if data.get("schema") != PROFILE_SCHEMA:
        return f"profile schema violation: schema must be {PROFILE_SCHEMA}", {}
    if not _is_nonempty_str(data.get("profile_id")):
        return "profile schema violation: profile_id must be a non-empty string", {}
    if not _is_nonempty_str(data.get("title")):
        return "profile schema violation: title must be a non-empty string", {}
    if data.get("status") not in GDP_STATUSES:
        return f"profile schema violation: status must be one of {', '.join(GDP_STATUSES)}", {}
    if not _is_nonempty_str(data.get("caveat")):
        return "profile schema violation: caveat must be a non-empty string", {}
    match = data.get("match")
    if not isinstance(match, dict) or not match:
        return "profile schema violation: match must be a non-empty mapping", {}
    for axis, values in match.items():
        if not isinstance(values, list) or not values or not all(_is_nonempty_str(v) for v in values):
            return f"profile schema violation: match.{axis} must be a non-empty list of strings", {}
    if not isinstance(data.get("cards"), list) or not all(_is_nonempty_str(c) for c in data.get("cards", [])):
        return "profile schema violation: cards must be a list of strings", {}
    if not isinstance(data.get("emphasis"), list) or not all(_is_nonempty_str(v) for v in data.get("emphasis", [])):
        return "profile schema violation: emphasis must be a list of strings", {}
    if not isinstance(data.get("evidence_refs"), list) or not all(_is_nonempty_str(v) for v in data.get("evidence_refs", [])):
        return "profile schema violation: evidence_refs must be a list of strings", {}
    beats = data.get("beats")
    if not isinstance(beats, list) or not beats or not all(isinstance(b, dict) and _is_nonempty_str(b.get("function")) for b in beats):
        return "profile schema violation: beats must be a non-empty list of objects with function", {}
    do_not = data.get("do_not")
    if not isinstance(do_not, list) or not all(isinstance(r, dict) for r in do_not):
        return "profile schema violation: do_not must be a list of objects", {}
    if not isinstance(data.get("optional_metrics"), list):
        return "profile schema violation: optional_metrics must be a list", {}
    bands = data.get("bands")
    if not isinstance(bands, dict) or not bands:
        return "profile schema violation: bands must be a non-empty mapping", {}
    parsed: dict[str, tuple[float, float]] = {}
    for name, entry in bands.items():
        if name not in FIXED_METRICS:
            return f"profile schema violation: bands.{name} is outside the fixed 15-metric list", {}
        if not isinstance(entry, dict):
            return f"profile schema violation: bands.{name} must be a mapping", {}
        for key in ("target", "band", "n", "source", "cohort"):
            if key not in entry:
                return f"profile schema violation: bands.{name} missing required key {key!r}", {}
        target = _num(entry.get("target"))
        if target is None:
            return f"profile schema violation: bands.{name}.target must be a finite number", {}
        band = entry.get("band")
        if not (
            isinstance(band, list)
            and len(band) == 2
            and _num(band[0]) is not None
            and _num(band[1]) is not None
        ):
            return f"profile schema violation: bands.{name}.band must be [lo, hi]", {}
        lo, hi = float(band[0]), float(band[1])
        if lo > hi:
            return f"profile schema violation: bands.{name}.band lo > hi", {}
        if not (lo <= target <= hi):
            return f"profile schema violation: bands.{name}.target outside band", {}
        n = entry.get("n")
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            return f"profile schema violation: bands.{name}.n must be an integer >= 1", {}
        if not _is_nonempty_str(entry.get("source")):
            return f"profile schema violation: bands.{name}.source must be a non-empty string", {}
        if not _is_nonempty_str(entry.get("cohort")):
            return f"profile schema violation: bands.{name}.cohort must be a non-empty string", {}
        parsed[name] = (lo, hi)
    return None, parsed


def load_profile(path: Path) -> tuple[dict[str, Any] | None, str | None, str | None]:
    """Return (data, sha256_hex, error_message)."""
    if not path.is_file():
        return None, None, f"profile not found: {path}"
    try:
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8")
    except OSError as exc:
        return None, None, f"profile read error: {exc}"
    except UnicodeDecodeError as exc:
        return None, None, f"profile decode error: {exc}"
    try:
        if yaml is not None:
            data = yaml.safe_load(text)
        else:  # pragma: no cover - simple JSON fallback
            data = json.loads(text)
    except Exception as exc:
        return None, None, f"profile parse error: {exc}"
    if not isinstance(data, dict):
        return None, sha, "profile schema violation: root must be a mapping"
    err, parsed = _validate_gdp_schema(data)
    if err:
        return None, sha, err
    out = dict(data)
    out["_bands_parsed"] = parsed
    return out, sha, None


# ------------------------------------------------------------------ waivers
def validate_waivers(
    raw: Any,
    *,
    as_of: date,
) -> tuple[set[str], list[dict[str, Any]]]:
    """Return (active waived metric set, DQP-06 findings)."""
    active: set[str] = set()
    findings: list[dict[str, Any]] = []

    def bad(metric: Any, detail: str) -> None:
        findings.append(
            {
                "code": "DQP-06",
                "metric": metric if isinstance(metric, str) and metric else "<waiver>",
                "severity": "error",
                "message": f"invalid waiver: {detail}",
            }
        )

    if raw is None:
        return active, findings
    if not isinstance(raw, list):
        bad("<waiver>", "waivers JSON must be an array")
        return active, findings
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            bad("<waiver>", f"waiver[{idx}] must be an object")
            continue
        metric = item.get("metric")
        label = metric if isinstance(metric, str) and metric else f"<waiver[{idx}]>"
        issues: list[str] = []
        for field in WAIVER_FIELDS:
            val = item.get(field)
            if not isinstance(val, str) or not val.strip():
                issues.append(f"missing/empty {field}")
        if isinstance(metric, str) and metric.strip() and metric not in KNOWN_METRICS:
            issues.append(f"unknown metric {metric!r}")
        expires_raw = item.get("expires_at")
        if isinstance(expires_raw, str) and expires_raw.strip():
            try:
                if len(expires_raw) != 10:
                    raise ValueError
                exp = date.fromisoformat(expires_raw)
                if exp.isoformat() != expires_raw:
                    raise ValueError
            except ValueError:
                issues.append(f"invalid expires_at {expires_raw!r} (need YYYY-MM-DD)")
            else:
                if exp < as_of:
                    issues.append(f"expired at {expires_raw} (as-of {as_of.isoformat()})")
        if issues:
            bad(label, "; ".join(issues))
            continue
        active.add(metric)
    return active, findings


# ------------------------------------------------------------------ loading
def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _analysis_id(path: Path, data: dict[str, Any]) -> str:
    ident = data.get("id") or data.get("analysis_id")
    if isinstance(ident, str) and ident.strip():
        return ident.strip()
    source_build = data.get("source_build")
    if isinstance(source_build, str) and source_build.strip():
        rel = source_build.strip().replace("\\", "/")
        if rel.endswith(".json"):
            rel = rel[:-5]
        if rel:
            return rel
    return path.stem


def load_analysis_dir(
    folder: Path,
    *,
    label: str | None = None,
) -> tuple[list[dict[str, Any]], list[str], Path]:
    """Recursively load analysis files, deduping by resolved path.

    Returns (rows, paths_list, folder) where rows carry internals prefixed
    with '_file' / '_resolved'. Raises FileNotFoundError / PermissionError.
    """
    folder = Path(folder)
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"directory not found or not a directory: {folder}")
    if not os.access(folder, os.R_OK | os.X_OK):
        raise PermissionError(f"directory is not readable: {folder}")
    try:
        candidates = sorted(folder.rglob("*.json"))
    except OSError as exc:
        raise PermissionError(f"cannot walk directory {folder}: {exc}") from exc
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for f in candidates:
        try:
            resolved = str(f.resolve())
        except OSError:
            continue
        if resolved in seen:
            continue
        data = _read_json(f)
        if not isinstance(data, dict):
            continue
        if data.get("schema") not in (REVERSE_SCHEMA, ANIMATIC_SCHEMA):
            continue
        if label is not None and data.get("label") != label:
            continue
        seen.add(resolved)
        row = dict(data)
        row["_file"] = str(f)
        row["_resolved"] = resolved
        rows.append(row)
    return rows, [r["_resolved"] for r in rows], folder


def load_analysis_files(paths: list[Path], *, label: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for p in paths:
        path = Path(p)
        if not path.is_file():
            raise FileNotFoundError(f"analysis file not found: {path}")
        resolved = str(path.resolve())
        if resolved in seen:
            continue
        data = _read_json(path)
        if not isinstance(data, dict):
            raise ValueError(f"analysis file is not valid JSON object: {path}")
        if data.get("schema") not in (REVERSE_SCHEMA, ANIMATIC_SCHEMA):
            raise ValueError(f"unsupported analysis schema in {path}: {data.get('schema')!r}")
        if label is not None and data.get("label") != label:
            continue
        seen.add(resolved)
        row = dict(data)
        row["_file"] = str(path)
        row["_resolved"] = resolved
        rows.append(row)
    return rows


# ------------------------------------------------------------------ evaluation
def _metric_entry(
    name: str,
    family: str,
    source: str,
    *,
    status: str,
    own_value: float | None = None,
    band: tuple[float, float] | None = None,
    distance: float | None = None,
    optional: bool = False,
    reference_only: bool = False,
    reason: str | None = None,
) -> dict[str, Any]:
    return {
        "family": family,
        "own_value": _round(own_value),
        "band": [float(band[0]), float(band[1])] if band is not None else None,
        "status": status,
        "distance": _round(distance),
        "metric_source": source,
        "optional": optional,
        "reference_only": reference_only,
        "reason": reason,
    }


def _judge(status_value: float | None, band: tuple[float, float] | None) -> tuple[str, float | None]:
    if status_value is None or band is None:
        return "unmeasured", None
    lo, hi = band
    width = hi - lo
    if width <= 0:
        return "unmeasured", None
    if status_value < lo:
        return "below_band", (lo - status_value) / width
    if status_value > hi:
        return "above_band", (status_value - hi) / width
    return "within_band", 0.0


def _severity(code: str, gate_strict: bool) -> str:
    if code in ("DQP-05", "DQP-06"):
        return "error"
    if code == "DQP-09":
        return "warning"
    return "error" if gate_strict else "warning"


def evaluate(
    rows: list[dict[str, Any]],
    profile: dict[str, Any] | None,
    *,
    profile_id: str,
    profile_sha256: str | None,
    profile_error: str | None,
    mode: str = "auto",
    active_waivers: set[str] | None = None,
    waiver_findings: list[dict[str, Any]] | None = None,
    gate_strict: bool = False,
    generated_at: str | None = None,
) -> dict[str, Any]:
    active_waivers = active_waivers or set()
    generated_at = generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    schemas = [r.get("schema") for r in rows]
    warnings: list[str] = []
    if mode == "auto":
        if rows and all(s == ANIMATIC_SCHEMA for s in schemas):
            effective_mode = "animatic"
        else:
            effective_mode = "final"
            if rows and any(s == ANIMATIC_SCHEMA for s in schemas) and any(
                s == REVERSE_SCHEMA for s in schemas
            ):
                warnings.append("mixed input schemas (animatic-analysis-v1 + reverse-analysis-v1): analysis_mode=final")
    else:
        effective_mode = mode
        if any(s == ANIMATIC_SCHEMA for s in schemas) and any(s == REVERSE_SCHEMA for s in schemas):
            warnings.append("mixed input schemas (animatic-analysis-v1 + reverse-analysis-v1)")

    empty = len(rows) == 0
    assessment = "unmeasured" if empty else "measured"
    bands: dict[str, tuple[float, float]] = (
        profile.get("_bands_parsed", {}) if isinstance(profile, dict) else {}
    )

    # per-metric valid values across analyses (unmeasured excluded from median)
    raw_values: dict[str, list[float]] = {m: [] for m in FIXED_METRICS}
    for row in rows:
        for m in FIXED_METRICS:
            val = extract_metric(row, m)
            if val is not None:
                raw_values[m].append(val)

    metrics: dict[str, dict[str, Any]] = {}
    for name in FIXED_METRICS:
        family, source = METRIC_META[name]
        optional = name in OPTIONAL_METRICS
        band = bands.get(name)
        vals = raw_values[name]
        own_value = statistics.median(vals) if vals else None

        if optional:
            if band is None or own_value is None:
                reason = "no_band" if band is None else "unmeasured"
                metrics[name] = _metric_entry(
                    name, family, source,
                    status="optional_unmeasured",
                    own_value=own_value, band=band, distance=None,
                    optional=True, reference_only=False, reason=reason,
                )
            else:
                st, dist = _judge(own_value, band)
                if st == "unmeasured":
                    metrics[name] = _metric_entry(
                        name, family, source, status="optional_unmeasured",
                        own_value=own_value, band=band, optional=True,
                        reason="zero_width_band",
                    )
                else:
                    metrics[name] = _metric_entry(
                        name, family, source, status=st, own_value=own_value,
                        band=band, distance=dist, optional=True,
                    )
            continue

        if band is None:
            metrics[name] = _metric_entry(
                name, family, source, status="reference_only",
                own_value=own_value, band=None, optional=False, reference_only=True,
            )
            continue

        if own_value is None:
            reason = None
            if effective_mode == "animatic" and name in NOT_APPLICABLE_ANIMATIC:
                reason = "not_applicable_animatic"
            metrics[name] = _metric_entry(
                name, family, source, status="unmeasured", own_value=None,
                band=band, distance=None, optional=False, reference_only=False,
                reason=reason,
            )
            continue

        st, dist = _judge(own_value, band)
        if st == "unmeasured":  # zero-width band
            metrics[name] = _metric_entry(
                name, family, source, status="unmeasured", own_value=own_value,
                band=band, distance=None, reason="zero_width_band",
            )
        else:
            metrics[name] = _metric_entry(
                name, family, source, status=st, own_value=own_value,
                band=band, distance=dist,
            )

    # cu_only_share is always reference_only and excluded from summary/findings.
    cu_only_vals = [
        v for v in (extract_metric(r, "cu_only_share") for r in rows) if v is not None
    ]
    cu_only = statistics.median(cu_only_vals) if cu_only_vals else None
    metrics["cu_only_share"] = _metric_entry(
        "cu_only_share", "scale", "size_mix[ECU/CU]/rhythm.shot_count",
        status="reference_only", own_value=cu_only, band=None,
        distance=None, optional=False, reference_only=True,
    )

    summary = {"below": 0, "above": 0, "within": 0, "unmeasured": 0, "optional_unmeasured": 0}
    for name in FIXED_METRICS:
        entry = metrics[name]
        if entry["reference_only"]:
            continue
        mapping = {
            "below_band": "below",
            "above_band": "above",
            "within_band": "within",
            "unmeasured": "unmeasured",
            "optional_unmeasured": "optional_unmeasured",
        }
        key = mapping.get(entry["status"])
        if key:
            summary[key] += 1

    findings: list[dict[str, Any]] = []
    if profile_error:
        findings.append(
            {
                "code": "DQP-05",
                "metric": "<profile>",
                "severity": "error",
                "message": profile_error,
            }
        )
    if waiver_findings:
        findings.extend(waiver_findings)

    def out_metrics(metric_names: list[str], *, min_count: int) -> list[str]:
        missed = [
            m
            for m in metric_names
            if m not in active_waivers
            and metrics[m]["status"] in ("below_band", "above_band")
        ]
        return missed if len(missed) >= min_count else []

    # DQP-01: rhythm trio, 2+ outside after waivers (hook excluded).
    missed = out_metrics(["asl_s", "frac_lt_2_5s", "cuts_per_min"], min_count=2)
    if missed:
        findings.append(
            {
                "code": "DQP-01",
                "metric": ",".join(missed),
                "severity": _severity("DQP-01", gate_strict),
                "message": "rhythm band deviation (2+ of asl_s/frac_lt_2_5s/cuts_per_min): "
                + ", ".join(f"{m}={metrics[m]['status']}" for m in missed),
            }
        )

    # DQP-02: cu_share outside.
    missed = out_metrics(["cu_share"], min_count=1)
    if missed:
        findings.append(
            {
                "code": "DQP-02",
                "metric": "cu_share",
                "severity": _severity("DQP-02", gate_strict),
                "message": f"cu_share band deviation: {metrics['cu_share']['status']}",
            }
        )

    # DQP-03: audio dynamics/density, 1+ outside after waivers.
    missed = out_metrics(AUDIO_METRICS, min_count=1)
    if missed:
        findings.append(
            {
                "code": "DQP-03",
                "metric": ",".join(missed),
                "severity": _severity("DQP-03", gate_strict),
                "message": "audio band deviation: "
                + ", ".join(f"{m}={metrics[m]['status']}" for m in missed),
            }
        )

    # DQP-04: color/motion group, 2+ outside after waivers.
    missed = out_metrics(COLOR_MOTION_METRICS, min_count=2)
    if missed:
        findings.append(
            {
                "code": "DQP-04",
                "metric": ",".join(missed),
                "severity": _severity("DQP-04", gate_strict),
                "message": "color/motion band deviation (2+ metrics): "
                + ", ".join(f"{m}={metrics[m]['status']}" for m in missed),
            }
        )

    # DQP-07: hook metrics (dedicated code; never part of DQP-01).
    missed = out_metrics(HOOK_METRICS, min_count=1)
    if missed:
        findings.append(
            {
                "code": "DQP-07",
                "metric": ",".join(missed),
                "severity": _severity("DQP-07", gate_strict),
                "message": "hook band deviation: "
                + ", ".join(f"{m}={metrics[m]['status']}" for m in missed),
            }
        )

    # DQP-08: wpm_over_video only when profile provides a band.
    if (
        "wpm_over_video" in bands
        and "wpm_over_video" not in active_waivers
        and metrics["wpm_over_video"]["status"] in ("below_band", "above_band")
    ):
        findings.append(
            {
                "code": "DQP-08",
                "metric": "wpm_over_video",
                "severity": _severity("DQP-08", gate_strict),
                "message": f"wpm_over_video band deviation: {metrics['wpm_over_video']['status']}",
            }
        )

    # DQP-09: banded non-optional metric unmeasured (not animatic-not-applicable).
    for name in NON_OPTIONAL_METRICS:
        entry = metrics[name]
        if entry["reference_only"] or entry["status"] != "unmeasured":
            continue
        if effective_mode == "animatic" and entry.get("reason") == "not_applicable_animatic":
            continue
        if name not in bands:
            continue
        if empty:
            msg = f"{name}: 0 analysis — unmeasured, NOT pass"
        else:
            msg = f"{name}: unmeasured — not pass (unmeasured is not counted as pass)"
        findings.append(
            {"code": "DQP-09", "metric": name, "severity": "warning", "message": msg}
        )

    analysis_ids = sorted({_analysis_id(Path(r.get("_file", "")), r) for r in rows})
    payload: dict[str, Any] = {
        "schema": SCHEMA_OUT,
        "profile_id": profile_id,
        "profile_sha256": profile_sha256,
        "analysis_ids": analysis_ids,
        "analysis_mode": effective_mode,
        "assessment": assessment,
        "generated_at": generated_at,
        "metrics": metrics,
        "summary": summary,
        "findings": findings,
    }
    if empty:
        payload["note"] = "0 analysis — unmeasured, NOT pass"
    if warnings:
        payload["warnings"] = warnings
    return payload


# ------------------------------------------------------------------ markdown
def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:g}"
    if isinstance(value, list):
        return "[" + ", ".join(_fmt(v) for v in value) + "]"
    return str(value)


def render_dqp_block(payload: dict[str, Any]) -> str:
    empty = payload.get("assessment") == "unmeasured" and not payload.get("analysis_ids")
    lines = [
        DQP_BEGIN,
        "## DES-67 DQP — 연출 품질 격차 게이트",
        "",
    ]
    if empty:
        lines.append("**0 analysis — unmeasured, NOT pass**")
        lines.append("")
    lines.append(
        "- 정직 규칙: 수상작 코퍼스에는 비수상 대조군이 없다 → 아래 판정은 참고 대역과의 거리이며 "
        "성공 예측·합격 증명이 아니다. `unmeasured`는 통과로 계산하지 않는다."
    )
    lines.append(f"- profile: {payload.get('profile_id')} (sha256 {payload.get('profile_sha256')})")
    lines.append(f"- analysis_mode: {payload.get('analysis_mode')} · assessment: {payload.get('assessment')}")
    ids = payload.get("analysis_ids") or []
    lines.append(f"- analysis_ids ({len(ids)}): {', '.join(ids) if ids else '—'}")
    lines.append(f"- generated_at: {payload.get('generated_at')}")
    summary = payload.get("summary") or {}
    lines.append(
        "- summary: "
        + ", ".join(f"{k}={summary.get(k, 0)}" for k in ("below", "above", "within", "unmeasured", "optional_unmeasured"))
    )
    lines += [
        "",
        "### 지표 판정",
        "",
        "| metric | family | own_value | band | status | distance | optional | reference_only | reason |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    metrics = payload.get("metrics") or {}
    for name in FIXED_METRICS + ["cu_only_share"]:
        entry = metrics.get(name)
        if not entry:
            continue
        lines.append(
            "| "
            + " | ".join(
                [
                    name,
                    str(entry.get("family") or "—"),
                    _fmt(entry.get("own_value")),
                    _fmt(entry.get("band")),
                    str(entry.get("status") or "—"),
                    _fmt(entry.get("distance")),
                    str(bool(entry.get("optional"))).lower(),
                    str(bool(entry.get("reference_only"))).lower(),
                    str(entry.get("reason") or "—"),
                ]
            )
            + " |"
        )
    lines += ["", "### Findings", ""]
    findings = payload.get("findings") or []
    if findings:
        lines += ["| code | metric | severity | message |", "|---|---|---|---|"]
        for f in findings:
            msg = str(f.get("message") or "").replace("|", "/").replace("\n", " ")
            lines.append(
                f"| {f.get('code')} | {f.get('metric')} | {f.get('severity')} | {msg} |"
            )
    else:
        lines.append("findings: none")
    lines.append("")
    lines.append(DQP_END)
    return "\n".join(lines)


def merge_dqp_block(existing: str | None, block: str) -> str:
    if existing is None:
        return block + "\n"
    bcount = existing.count(DQP_BEGIN)
    ecount = existing.count(DQP_END)
    if bcount == 0 and ecount == 0:
        sep = "" if existing.endswith("\n") else "\n"
        return existing + sep + block + "\n"
    if bcount != 1 or ecount != 1:
        raise MarkerError("DES-67 DQP marker block must appear exactly once (BEGIN/END)")
    b = existing.index(DQP_BEGIN)
    e = existing.index(DQP_END)
    if e < b:
        raise MarkerError("DES-67 DQP END marker appears before BEGIN marker")
    return existing[:b] + block + existing[e + len(DQP_END):]


# ------------------------------------------------------------------ CLI
def _emit_check(
    payload: dict[str, Any],
    *,
    out_path: Path | None,
    as_json: bool,
    exit_code: int,
) -> int:
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text + "\n", encoding="utf-8")
    if as_json:
        print(text)
    elif out_path is None:
        print(text)
    else:
        summary = payload.get("summary") or {}
        print(
            f"{payload.get('schema')} assessment={payload.get('assessment')} "
            f"analysis={len(payload.get('analysis_ids') or [])} "
            f"findings={len(payload.get('findings') or [])} summary={summary}"
        )
    return exit_code


def _exit_code(payload: dict[str, Any], fail_on: str) -> int:
    findings = payload.get("findings") or []
    errors = [f for f in findings if f.get("severity") == "error"]
    warnings = [f for f in findings if f.get("severity") == "warning"]
    if errors:
        return 2
    if fail_on == "warning" and warnings:
        return 2
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    if not args.analysis and not args.analysis_dir:
        print("ERROR: --analysis or --analysis-dir is required", file=sys.stderr)
        return 2
    generated_dt = datetime.now(timezone.utc)
    generated_at = generated_dt.isoformat(timespec="seconds")
    try:
        as_of = _as_of(args.as_of, generated_dt.date())
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    rows: list[dict[str, Any]] = []
    try:
        if args.analysis_dir:
            # explicit --label filter applies to directory loading
            rows_dir, _, _ = load_analysis_dir(Path(args.analysis_dir), label=args.label)
            rows.extend(rows_dir)
        if args.analysis:
            extra = load_analysis_files([Path(p) for p in args.analysis], label=args.label)
            seen = {r["_resolved"] for r in rows}
            for r in extra:
                if r["_resolved"] not in seen:
                    seen.add(r["_resolved"])
                    rows.append(r)
    except (FileNotFoundError, PermissionError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    profile_path = Path(args.profile)
    profile, profile_sha, profile_err = load_profile(profile_path)
    profile_id = (
        profile.get("profile_id")
        if isinstance(profile, dict) and profile.get("profile_id")
        else profile_path.stem
    )

    raw_waivers: Any = None
    if args.waivers:
        wp = Path(args.waivers)
        if not wp.is_file():
            raw_waivers = "MISSING"  # triggers DQP-06 below
        else:
            try:
                raw_waivers = json.loads(wp.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw_waivers = "INVALID"
    if raw_waivers == "MISSING":
        active: set[str] = set()
        wfindings = [
            {
                "code": "DQP-06",
                "metric": "<waiver>",
                "severity": "error",
                "message": f"invalid waiver: waivers file not found: {args.waivers}",
            }
        ]
    elif raw_waivers == "INVALID":
        active = set()
        wfindings = [
            {
                "code": "DQP-06",
                "metric": "<waiver>",
                "severity": "error",
                "message": f"invalid waiver: waivers file is not valid JSON: {args.waivers}",
            }
        ]
    else:
        active, wfindings = validate_waivers(raw_waivers, as_of=as_of)

    gate_strict = False
    if args.project:
        ledger = _read_json(Path(args.project) / "ledger.json")
        if isinstance(ledger, dict) and ledger.get("gate_strict") is True:
            gate_strict = True

    payload = evaluate(
        rows,
        profile,
        profile_id=profile_id,
        profile_sha256=profile_sha,
        profile_error=profile_err,
        mode=args.mode,
        active_waivers=active,
        waiver_findings=wfindings,
        gate_strict=gate_strict,
        generated_at=generated_at,
    )
    code = _exit_code(payload, args.fail_on)
    return _emit_check(
        payload,
        out_path=Path(args.out) if args.out else None,
        as_json=args.json,
        exit_code=code,
    )


def cmd_report(args: argparse.Namespace) -> int:
    out_md = Path(args.out_md)
    # Validate existing marker before doing anything destructive.
    existing_text: str | None = None
    if out_md.exists():
        try:
            existing_text = out_md.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"ERROR: cannot read {out_md}: {exc}", file=sys.stderr)
            return 2
        bcount = existing_text.count(DQP_BEGIN)
        ecount = existing_text.count(DQP_END)
        if not (bcount == 0 and ecount == 0):
            if bcount != 1 or ecount != 1:
                print(
                    f"ERROR: invalid DES-67 DQP marker block in {out_md}: BEGIN/END must appear exactly once",
                    file=sys.stderr,
                )
                return 2
            if existing_text.index(DQP_END) < existing_text.index(DQP_BEGIN):
                print(
                    f"ERROR: invalid DES-67 DQP marker block in {out_md}: END appears before BEGIN",
                    file=sys.stderr,
                )
                return 2

    if not args.analysis_dir and not args.own_dir:
        print("ERROR: --analysis-dir or --own-dir is required", file=sys.stderr)
        return 2

    generated_dt = datetime.now(timezone.utc)
    generated_at = generated_dt.isoformat(timespec="seconds")
    try:
        as_of = _as_of(args.as_of, generated_dt.date())
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    rows: list[dict[str, Any]] = []
    try:
        if args.analysis_dir:
            label = args.label if args.label is not None else "own"
            rows, _, _ = load_analysis_dir(Path(args.analysis_dir), label=label)
        if args.own_dir:
            label = args.label  # explicit label only; directory itself denotes own
            rows_own, _, _ = load_analysis_dir(Path(args.own_dir), label=label)
            seen = {r["_resolved"] for r in rows}
            for r in rows_own:
                if r["_resolved"] not in seen:
                    seen.add(r["_resolved"])
                    rows.append(r)
        if args.corpus_dir:
            cdir = Path(args.corpus_dir)
            if not cdir.exists() or not cdir.is_dir():
                raise FileNotFoundError(f"directory not found or not a directory: {cdir}")
    except (FileNotFoundError, PermissionError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    profile_path = Path(args.profile)
    profile, profile_sha, profile_err = load_profile(profile_path)
    profile_id = (
        profile.get("profile_id")
        if isinstance(profile, dict) and profile.get("profile_id")
        else profile_path.stem
    )

    active: set[str] = set()
    wfindings: list[dict[str, Any]] = []
    if args.waivers:
        wp = Path(args.waivers)
        try:
            raw_w = json.loads(wp.read_text(encoding="utf-8")) if wp.is_file() else None
        except (OSError, ValueError):
            raw_w = None
        if raw_w is None:
            wfindings = [
                {
                    "code": "DQP-06",
                    "metric": "<waiver>",
                    "severity": "error",
                    "message": f"invalid waiver: waivers file missing or invalid JSON: {wp}",
                }
            ]
        else:
            active, wfindings = validate_waivers(raw_w, as_of=as_of)

    payload = evaluate(
        rows,
        profile,
        profile_id=profile_id,
        profile_sha256=profile_sha,
        profile_error=profile_err,
        mode=args.mode,
        active_waivers=active,
        waiver_findings=wfindings,
        gate_strict=False,
        generated_at=generated_at,
    )
    block = render_dqp_block(payload)
    try:
        merged = merge_dqp_block(existing_text, block)
    except MarkerError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(merged, encoding="utf-8")
    if args.out_json:
        oj = Path(args.out_json)
        oj.parent.mkdir(parents=True, exist_ok=True)
        oj.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(
            json.dumps(
                {
                    "schema": SCHEMA_OUT,
                    "analysis_ids": payload["analysis_ids"],
                    "assessment": payload["assessment"],
                    "findings": len(payload["findings"]),
                    "summary": payload["summary"],
                },
                ensure_ascii=False,
            )
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="DES-67 directing quality-gap diagnostics / gate")
    sub = ap.add_subparsers(dest="command", required=True)

    pc = sub.add_parser("check", help="compare analysis JSON against a profile band")
    pc.add_argument("--analysis", action="append", default=[], help="reverse/animatic analysis JSON (repeatable)")
    pc.add_argument("--analysis-dir", default=None, help="directory of analysis JSON files (recursive)")
    pc.add_argument("--label", default=None, help="filter analysis-dir rows by label (e.g. own/corpus)")
    pc.add_argument("--profile", required=True, help="genre-kb/profiles/<id>.yaml")
    pc.add_argument("--mode", choices=["auto", "final", "animatic"], default="auto")
    pc.add_argument("--waivers", default=None, help="waivers.json")
    pc.add_argument("--as-of", default=None, help="waiver as-of date YYYY-MM-DD")
    pc.add_argument("--project", default=None, help="project root for ledger.json gate_strict")
    pc.add_argument("--fail-on", choices=["warning", "error"], default="error")
    pc.add_argument("--out", default=None, help="write quality-gap-v1 JSON")
    pc.add_argument("--json", action="store_true")
    pc.set_defaults(func=cmd_check)

    pr = sub.add_parser("report", help="write GAP-REPORT DQP marker block (+ optional JSON)")
    pr.add_argument("--analysis-dir", default=None)
    pr.add_argument("--label", default=None, help="label filter for analysis-dir (default: own)")
    pr.add_argument("--corpus-dir", default=None)
    pr.add_argument("--own-dir", default=None)
    pr.add_argument("--profile", required=True)
    pr.add_argument("--mode", choices=["auto", "final", "animatic"], default="auto")
    pr.add_argument("--waivers", default=None)
    pr.add_argument("--as-of", default=None)
    pr.add_argument("--out-md", required=True)
    pr.add_argument("--out-json", default=None)
    pr.add_argument("--json", action="store_true")
    pr.set_defaults(func=cmd_report)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
