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
