"""DES-102: Unified model-fit specification resolver.

Merges model constraints deterministically across:
  1. `references/model-cards/hosts.yaml` (host-specific overrides, e.g. Newtake 30s Seedance / 45s HappyWan)
  2. Verified `model_facts` JSON (when provided)
  3. `references/model-cards/cards/<id>.json`
  4. `references/prompt-profiles/*.yaml` (`advisory_max_duration_s_by_model`, `advisory_max_duration_s`, `max_prompt_chars`)
  5. `references/model-cards/families.yaml` (syntax, language rules, long-take risks, max_chars)

Guarantees a single truth for `max_duration_s`, `max_prompt_chars`, `prompt_language_policy`,
`negative_prompt_mode`, `dialogue_syntax`, `sfx_syntax`, and `tag_syntax`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
MODEL_CARDS_DIR = REPO_ROOT / "references" / "model-cards"
PROMPT_PROFILES_DIR = REPO_ROOT / "references" / "prompt-profiles"

EN_REQUIRED_DIALECTS = frozenset({"flow_r2v", "veo", "omni", "runway", "luma"})
EN_REQUIRED_FAMILIES = frozenset({"veo", "omni"})

_CACHE: dict[str, Any] = {}


def _norm_id(value: str | None) -> str:
    return re.sub(r"[-.\s/]+", "_", str(value or "").strip().lower()).strip("_")


def _load_yaml_cached(path: Path) -> dict[str, Any]:
    key = str(path)
    if key not in _CACHE:
        if path.is_file():
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            _CACHE[key] = data if isinstance(data, dict) else {}
        else:
            _CACHE[key] = {}
    return _CACHE[key]


def _load_families() -> dict[str, Any]:
    return _load_yaml_cached(MODEL_CARDS_DIR / "families.yaml")


def _load_hosts() -> dict[str, Any]:
    return _load_yaml_cached(MODEL_CARDS_DIR / "hosts.yaml")


def _load_model_card(model_id: str) -> dict[str, Any]:
    norm = _norm_id(model_id)
    hosts = _load_hosts()
    aliases = hosts.get("aliases") if isinstance(hosts.get("aliases"), dict) else {}
    norm = _norm_id(aliases.get(norm, norm))
    card_path = MODEL_CARDS_DIR / "cards" / f"{norm}.json"
    key = f"card:{card_path}"
    if key not in _CACHE:
        if card_path.is_file():
            try:
                _CACHE[key] = json.loads(card_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                _CACHE[key] = {}
        else:
            _CACHE[key] = {}
    return _CACHE[key]


def _match_family(model_id: str) -> tuple[str, dict[str, Any]]:
    norm = _norm_id(model_id)
    hosts = _load_hosts()
    aliases = hosts.get("aliases") if isinstance(hosts.get("aliases"), dict) else {}
    norm = _norm_id(aliases.get(norm, norm))
    fams = (_load_families().get("families") or {})
    for fam_name, fam_cfg in fams.items():
        if not isinstance(fam_cfg, dict):
            continue
        for pat in fam_cfg.get("match") or []:
            if re.search(str(pat), norm):
                return str(fam_name), fam_cfg
    return "generic", dict(fams.get("generic") or {})


def _load_prompt_profile_for_model(model_id: str) -> dict[str, Any]:
    norm = _norm_id(model_id)
    if not PROMPT_PROFILES_DIR.is_dir():
        return {}
    for ypath in sorted(PROMPT_PROFILES_DIR.glob("*.yaml")):
        if ypath.name.startswith("_"):
            continue
        data = _load_yaml_cached(ypath)
        models = data.get("models") or []
        if any(_norm_id(m) == norm for m in models):
            return data
    return {}


def _lookup_by_model_map(mapping: Any, model_id: str) -> Any:
    if not isinstance(mapping, dict) or not model_id:
        return None
    if model_id in mapping:
        return mapping[model_id]
    norm = _norm_id(model_id)
    for k, v in mapping.items():
        if _norm_id(k) == norm:
            return v
    return None


def _host_override(host: str | None, model_id: str) -> dict[str, Any]:
    if not host:
        return {}
    hosts_data = _load_hosts().get("hosts") or {}
    hnorm = _norm_id(host)
    if hnorm.endswith("_canvas"):
        hnorm = hnorm[: -len("_canvas")]
    h_entry = None
    for hk, hv in hosts_data.items():
        if _norm_id(hk) == hnorm:
            h_entry = hv
            break
    if not isinstance(h_entry, dict):
        return {}
    aliases = _load_hosts().get("aliases") or {}
    mnorm = _norm_id(aliases.get(_norm_id(model_id), model_id))
    for mk, mv in h_entry.items():
        if _norm_id(mk) == mnorm and isinstance(mv, dict):
            return mv
    return {}


def _extract_rule(rules: list[dict[str, Any]], check_name: str) -> Any:
    for r in rules:
        if isinstance(r, dict) and r.get("check") == check_name:
            return r.get("value")
    return None


def resolve_fit(
    target_model: str | None,
    *,
    model_profile: dict[str, Any] | None = None,
    model_facts: dict[str, Any] | None = None,
    host: str | None = None,
) -> dict[str, Any]:
    """Return unified model-fit specification for prompt planning, compilation, and QA."""
    mid = str(target_model or (model_profile or {}).get("id") or "generic").strip()
    profile = dict(model_profile) if isinstance(model_profile, dict) else _load_prompt_profile_for_model(mid)
    card = _load_model_card(mid)
    fam_name, fam_cfg = _match_family(mid)
    h_ov = _host_override(host, mid)
    fam_rules = list(fam_cfg.get("rules") or [])
    writer = fam_cfg.get("writer") if isinstance(fam_cfg.get("writer"), dict) else {}

    dialect = str(profile.get("dialect") or "").strip().lower()
    if not dialect:
        if fam_name.startswith("seedance"):
            dialect = "seedance"
        elif fam_name.startswith("kling"):
            dialect = "kling"
        elif fam_name in ("veo", "omni"):
            dialect = "flow_r2v"
        elif fam_name in ("wan3", "wan_legacy", "happy_wan", "happy_horse"):
            dialect = "wan"
        elif fam_name == "grok":
            dialect = "grok"
        elif fam_name in ("hailuo", "h3"):
            dialect = "hailuo"
        else:
            dialect = "generic"

    # 1. max_duration_s priority: host override > explicit profile max_duration_s > model_facts >
    #    card.spec.duration.max > profile.advisory_max_duration_s_by_model > profile.advisory_max_duration_s
    max_duration_s: float | None = None
    h_dur = (h_ov.get("duration") or {}).get("max") if isinstance(h_ov.get("duration"), dict) else None
    if isinstance(h_dur, (int, float)) and h_dur > 0:
        max_duration_s = float(h_dur)
    elif isinstance(profile.get("max_duration_s"), (int, float)) and profile["max_duration_s"] > 0:
        max_duration_s = float(profile["max_duration_s"])
    elif isinstance(model_facts, dict):
        f_dur = (model_facts.get("facts") or {}).get("max_duration_s")
        if isinstance(f_dur, dict) and isinstance(f_dur.get("value"), (int, float)) and f_dur["value"] > 0:
            max_duration_s = float(f_dur["value"])
    if max_duration_s is None:
        by_model = _lookup_by_model_map(profile.get("advisory_max_duration_s_by_model"), mid)
        if isinstance(by_model, (int, float)) and by_model > 0:
            max_duration_s = float(by_model)
    if max_duration_s is None:
        c_dur = ((card.get("spec") or {}).get("duration") or {}).get("max")
        if isinstance(c_dur, (int, float)) and c_dur > 0:
            max_duration_s = float(c_dur)
    if max_duration_s is None and isinstance(profile.get("advisory_max_duration_s"), (int, float)):
        max_duration_s = float(profile["advisory_max_duration_s"])

    # 2. max_prompt_chars / budget
    max_prompt_chars: int | None = None
    by_chars = _lookup_by_model_map(profile.get("max_prompt_chars_by_model"), mid)
    if isinstance(by_chars, int) and by_chars > 0:
        max_prompt_chars = by_chars
    elif isinstance(profile.get("max_prompt_chars"), int) and profile["max_prompt_chars"] > 0:
        max_prompt_chars = profile["max_prompt_chars"]
    else:
        rule_chars = _extract_rule(fam_rules, "max_chars")
        if isinstance(rule_chars, int) and rule_chars > 0:
            max_prompt_chars = rule_chars
    prompt_budget_chars = (
        int(profile["prompt_budget_chars"])
        if isinstance(profile.get("prompt_budget_chars"), int) and profile["prompt_budget_chars"] > 0
        else max_prompt_chars
    )

    # 3. prompt_language_policy
    explicit_lang_policy = str(profile.get("prompt_language_policy") or "").strip().lower()
    fam_langs = _extract_rule(fam_rules, "languages")
    if explicit_lang_policy:
        prompt_language_policy = explicit_lang_policy
    elif dialect in EN_REQUIRED_DIALECTS or fam_name in EN_REQUIRED_FAMILIES:
        prompt_language_policy = "en_required"
    elif isinstance(fam_langs, list):
        lset = {str(x).lower() for x in fam_langs}
        if lset <= {"en"}:
            prompt_language_policy = "en_required"
        elif "ko" not in lset and {"zh", "en"} <= lset:
            prompt_language_policy = "zh_en"
        elif "ko" not in lset and {"ja", "en"} <= lset:
            prompt_language_policy = "ja_en"
        else:
            prompt_language_policy = "multilingual_ko_en_zh"
    else:
        prompt_language_policy = "multilingual_ko_en_zh"

    long_take_risk_s = _extract_rule(fam_rules, "long_multishot")
    max_shots = _extract_rule(fam_rules, "max_shots")
    action_weakness = any(isinstance(r, dict) and r.get("check") == "action_heavy" for r in fam_rules)

    return {
        "target_model": mid,
        "host": host or "",
        "dialect": dialect,
        "family": fam_name,
        "max_duration_s": max_duration_s,
        "max_prompt_chars": max_prompt_chars,
        "prompt_budget_chars": prompt_budget_chars,
        "max_prompt_tokens": profile.get("max_prompt_tokens"),
        "cjk_chars_per_token": float(profile.get("cjk_chars_per_token") or 1.6),
        "prompt_language_policy": prompt_language_policy,
        "negative_prompt_mode": str(profile.get("negative_prompt_mode") or "inline_block"),
        "dialogue_syntax": str(profile.get("dialogue_syntax") or "inline_quoted"),
        "sfx_syntax": str(profile.get("sfx_syntax") or "plain"),
        "supports_multishot_timeline": profile.get("supports_multishot_timeline", True),
        "tag_syntax": writer.get("tag"),
        "tag_base": int(writer.get("tag_base", 1)),
        "max_shots": int(max_shots) if isinstance(max_shots, int) else None,
        "long_take_risk_s": float(long_take_risk_s) if isinstance(long_take_risk_s, (int, float)) else None,
        "action_weakness": action_weakness,
        "native_audio": fam_cfg.get("audio", True) is not False and profile.get("dialogue_syntax") != "separate_only",
    }
