"""모델 사실 레지스트리 읽기와 제출 차단 판정 (RR-6)."""
import json, datetime, pathlib
REQUIRED = ('max_duration_s', 'aspects')
def load(path): return json.loads(pathlib.Path(path).read_text())
def effective_status(fact, ttl_days, today=None):
    today = today or datetime.date.today()
    source = fact.get('source')
    if fact.get('status') != 'verified' or not isinstance(source, str) or not source.strip():
        return 'unverified'
    try:
        age = (today - datetime.date.fromisoformat(fact.get('verified_at'))).days
    except (TypeError, ValueError):
        return 'unverified'
    if age < 0:
        return 'unverified'
    return 'expired' if age > ttl_days else 'verified'
def submission_gate(registry, accepted_risk=None, today=None):
    """-> (allowed, reasons). max_duration_s·aspects 가 verified 가 아니면 차단, accepted_risk 가 있으면 허용(사유 기록)."""
    ttl = registry.get('ttl_days', 30); reasons = []
    for k in REQUIRED:
        st = effective_status(registry.get('facts', {}).get(k, {}), ttl, today)
        if st != 'verified': reasons.append(f'{k}: {st}')
    if not reasons: return True, []
    if accepted_risk: return True, [f'accepted_risk="{accepted_risk}"'] + reasons
    return False, reasons
def _verified_bool(facts, key, ttl, today):
    fact = facts.get(key, {})
    if not isinstance(fact, dict):
        return False, 'unverified'
    st = effective_status(fact, ttl, today)
    return st == 'verified' and fact.get('value') is True, st


def _language_supported(facts, dialogue_language, ttl, today):
    if dialogue_language is None:
        return True, 'verified'
    fact = facts.get('dialogue_languages', {})
    if not isinstance(fact, dict):
        return False, 'unverified'
    st = effective_status(fact, ttl, today)
    val = fact.get('value')
    if st != 'verified':
        return False, st
    if not isinstance(val, list) or dialogue_language not in val:
        return False, 'unsupported'
    return True, 'verified'


def _voice_ref_supported(facts, ttl, today):
    for key in ('voice_reference', 'speech_video_reference'):
        fact = facts.get(key, {})
        if not isinstance(fact, dict):
            continue
        if effective_status(fact, ttl, today) == 'verified':
            val = fact.get('value')
            if isinstance(val, dict) and val.get('supported') is True:
                return True
    return False


def initial_audio_path(registry, today=None, *, dialogue_language=None, require_voice_ref=False, pilot_passed=None):
    """Determine initial audio_path ('native' | 'hybrid' | 'separate') while preserving today as 2nd positional arg."""
    facts = registry.get('facts', {})
    ttl = registry.get('ttl_days', 30)
    na_ok, _ = _verified_bool(facts, 'native_audio', ttl, today)
    ns_ok, _ = _verified_bool(facts, 'native_sfx', ttl, today)
    dl_ok, _ = _language_supported(facts, dialogue_language, ttl, today)

    if pilot_passed == 'partial':
        return 'hybrid'
    if pilot_passed is False:
        return 'hybrid' if ns_ok else 'separate'
    if not na_ok or not dl_ok:
        return 'hybrid' if ns_ok else 'separate'
    if require_voice_ref and not _voice_ref_supported(facts, ttl, today):
        # Stage 1 provisional native (requires post-AP-VID pilot unless already passed/failed).
        return 'native'
    return 'native'


def audio_gate(registry, audio_path, dialogue_language=None, today=None, *, require_voice_ref=False, pilot_passed=None):
    """-> (allowed, reasons). Validate audio_path against verified model_facts and pilot/voice-ref status."""
    if audio_path not in ('native', 'hybrid', 'separate'):
        return False, [f'audio_path: invalid ({audio_path})']
    if audio_path == 'separate':
        return True, []

    facts = registry.get('facts', {})
    ttl = registry.get('ttl_days', 30)
    na_ok, na_st = _verified_bool(facts, 'native_audio', ttl, today)
    ns_ok, ns_st = _verified_bool(facts, 'native_sfx', ttl, today)
    dl_ok, dl_st = _language_supported(facts, dialogue_language, ttl, today)
    reasons = []

    if audio_path == 'native':
        if not na_ok:
            reasons.append(f'native_audio: {na_st}')
        if not dl_ok:
            reasons.append(f'dialogue_languages: {dl_st}')
        if pilot_passed is False:
            reasons.append('pilot_result: failed')
        if reasons:
            return False, reasons
        if require_voice_ref and not _voice_ref_supported(facts, ttl, today) and pilot_passed is not True:
            return True, ['pilot_required']
        return True, []

    # audio_path == 'hybrid'
    if pilot_passed is False and not ns_ok:
        return False, ['pilot_result: failed']
    if not (ns_ok or (na_ok and dl_ok)):
        if not na_ok:
            reasons.append(f'native_audio: {na_st}')
        if not ns_ok:
            reasons.append(f'native_sfx: {ns_st}')
        if not dl_ok:
            reasons.append(f'dialogue_languages: {dl_st}')
        return False, reasons
    return True, []


# --- enhancement W2 additions (duration quanta / pricing / check reporting) ---

TEMPLATE: dict = {
    "model": "<id>", "endpoint": "<optional>",
    "facts": {
        "max_duration_s": {"value": None, "status": "unverified"},
        "aspects": {"value": [], "status": "unverified"},
        "native_audio": {"value": "UNVERIFIED", "status": "unverified"},
        "native_sfx": {"value": False, "status": "unverified"},
        "dialogue_languages": {"value": [], "status": "unverified"},
        "voice_reference": {"value": {"supported": False, "custom_audio_clone": False, "formats": [],
                                      "max_per_request": 0, "min_s": None, "max_s": None}, "status": "unverified"},
        "speech_video_reference": {"value": {"supported": False, "formats": [], "max_per_request": 0,
                                             "min_s": None, "max_s": None}, "status": "unverified"},
        "max_dialogue_s": {"value": None, "status": "unverified"},
        "reference_images_max": {"value": None, "status": "unverified"},
        "mode_reference_caps": {"value": None, "status": "unverified"},
        "prompt_chars_max": {"value": None, "status": "unverified"},
        "prompt_tokens_max": {"value": None, "status": "unverified"},
        "external_face_ref_allowed": {"value": None, "status": "unverified"},
        "combat_weapon_policy": {"value": None, "status": "unverified"},
        "duration_quanta": {"value": None, "status": "unverified"},
        "draft_mode": {"value": None, "status": "unverified"},
        "resolutions": {"value": [], "status": "unverified"},
        "pricing": {"value": None, "status": "unverified"},
        # Round 15 rights facts: verified like any other fact (source+date+ttl).
        "output_commercial_use": {"value": None, "status": "unverified"},
        "attribution_required": {"value": None, "status": "unverified"},
        "ai_disclosure_required": {"value": None, "status": "unverified"},
        # Round 18 cold-start fallback for time estimation (seconds per cut,
        # queue included). Low confidence by construction; history replaces it.
        "typical_generation_s": {"value": None, "status": "unverified"},
    },
    "ttl_days": 30,
}


def field_statuses(registry, today=None):
    return {name: effective_status(field, registry.get('ttl_days', 30), today=today) if isinstance(field, dict) else 'unverified'
            for name, field in (registry.get('facts') or {}).items()}


def check_file(path, today=None):
    """Structured report: per-field effective status and whether submission-blocking facts are verified."""
    registry = load(path)
    statuses = field_statuses(registry, today=today)
    blocking = [k for k in ('max_duration_s', 'aspects') if statuses.get(k) != 'verified']
    expired = sorted(k for k, v in statuses.items() if v == 'expired')
    return {
        "ok": not blocking,
        "model": registry.get("model"),
        "statuses": statuses,
        "expired": expired,
        "blocking_unverified": blocking,
        "rights": rights_facts(registry, today=today),
        "note": "max_duration_s and aspects must be verified before QA4 PASS (schema rule); expired facts count as unverified",
    }


def quanta_violations(registry, durations, today=None):
    """Durations that verified `duration_quanta` cannot express. Empty when facts unverified."""
    fact = (registry.get('facts') or {}).get('duration_quanta') or {}
    if effective_status(fact, registry.get('ttl_days', 30), today=today) != 'verified' or not isinstance(fact.get('value'), dict):
        return []
    quanta = fact['value']
    allowed = quanta.get('allowed')
    unit = quanta.get('unit_s')
    problems = []
    for duration in durations:
        if isinstance(allowed, list) and allowed:
            ok = any(abs(duration - float(a)) < 0.05 for a in allowed)
        elif isinstance(unit, (int, float)) and unit > 0:
            ok = abs((duration / unit) - round(duration / unit)) < 0.02 and duration >= unit
        else:
            continue
        if not ok:
            problems.append({"duration_s": duration, "quanta": quanta,
                             "message": f"{duration}s is not expressible in this model's duration quanta"})
    return problems


def estimate_credits(registry, *, duration_s, resolution=None, today=None):
    """Best-effort per-clip price from verified pricing facts; None when unknown (never invented)."""
    fact = (registry.get('facts') or {}).get('pricing') or {}
    if effective_status(fact, registry.get('ttl_days', 30), today=today) != 'verified' or not isinstance(fact.get('value'), dict):
        return None
    price = fact['value']
    base = price.get('credits_per_clip')
    if not isinstance(base, (int, float)):
        return None
    total = float(base)
    per_second = price.get('per_second')
    if isinstance(per_second, (int, float)):
        total += float(per_second) * duration_s
    multipliers = price.get('resolution_multiplier')
    if resolution and isinstance(multipliers, dict) and isinstance(multipliers.get(resolution), (int, float)):
        total *= float(multipliers[resolution])
    return round(total, 4)


RIGHTS_FACTS = ("output_commercial_use", "attribution_required", "ai_disclosure_required")


def rights_facts(registry, today=None):
    """Round 15: output-rights facts with effective status, for the credit
    notice and delivery gate. Unverified stays unverified (never invented):
    monetizing output whose commercial use is unverified is a warning."""
    ttl = registry.get("ttl_days", 30)
    facts = registry.get("facts") or {}
    out = {}
    for key in RIGHTS_FACTS:
        fact = facts.get(key) if isinstance(facts.get(key), dict) else {}
        out[key] = {"value": fact.get("value"),
                    "status": effective_status(fact, ttl, today=today)}
    warnings = []
    if out["output_commercial_use"]["status"] != "verified":
        warnings.append("output_commercial_use unverified: do not claim monetization rights for this model's output")
    elif out["output_commercial_use"]["value"] is False:
        warnings.append("output_commercial_use=false (verified): output must not be monetized/ad/client-delivered")
    if out["attribution_required"]["value"] is True and out["attribution_required"]["status"] == "verified":
        warnings.append("attribution_required: credit the provider/model as its terms state")
    if out["ai_disclosure_required"]["value"] is True and out["ai_disclosure_required"]["status"] == "verified":
        warnings.append("ai_disclosure_required: mark the output as AI-generated where published")
    out["warnings"] = warnings
    return out


def typical_generation(registry, today=None):
    """Round 18: typical_generation_s fallback fact, or None when unrecorded.

    Carries source + verified date so the estimate can label itself
    confidence=low. An expired/unverified fact is still returned with its
    status (warning mode) rather than silently treated as verified.
    """
    fact = (registry.get("facts") or {}).get("typical_generation_s")
    if not isinstance(fact, dict) or not isinstance(fact.get("value"), (int, float)) or fact["value"] <= 0:
        return None
    return {"typical_generation_s": float(fact["value"]),
            "source": fact.get("source"), "verified_at": fact.get("verified_at"),
            "status": effective_status(fact, registry.get("ttl_days", 30), today=today),
            "confidence": "low"}
