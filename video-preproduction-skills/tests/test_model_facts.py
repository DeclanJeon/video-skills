import pathlib, sys, datetime, json
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / 'scripts'))
from cp2.model_facts import submission_gate, initial_audio_path, effective_status
from cp2 import model_facts
D = datetime.date(2026, 11, 25)
def reg(dur='verified', asp='verified', when='2026-11-20', audio=None):
    f = {'max_duration_s': {'value': 10, 'status': dur, 'verified_at': when, 'source': 'doc:fixture'}, 'aspects': {'value': ['9:16'], 'status': asp, 'verified_at': when, 'source': 'doc:fixture'}}
    if audio: f['native_audio'] = audio
    return {'facts': f, 'ttl_days': 30}
def test_verified_passes(): assert submission_gate(reg(), today=D) == (True, [])
def test_unverified_blocks():
    ok, why = submission_gate(reg(dur='unverified'), today=D); assert not ok and 'max_duration_s: unverified' in why
def test_expired_blocks():
    ok, why = submission_gate(reg(when='2026-09-01'), today=D); assert not ok and any('expired' in w for w in why)
def test_accepted_risk_allows_but_records():
    ok, why = submission_gate(reg(asp='unverified'), accepted_risk='사용자: 근사 비율 감수', today=D); assert ok and why[0].startswith('accepted_risk')
def test_missing_fact_is_unverified(): assert effective_status({}, 30, D) == 'unverified'
def test_audio_defaults_to_separate_when_unverified():
    assert initial_audio_path(reg(), D) == 'separate'
    assert initial_audio_path(reg(audio={'value': True, 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'}), D) == 'native'


def test_source_required_and_future_date_rejected():
    assert effective_status({'status': 'verified', 'verified_at': '2026-11-20'}, 30, D) == 'unverified'
    assert effective_status({'status': 'verified', 'verified_at': '2026-11-26', 'source': 'doc:fixture'}, 30, D) == 'unverified'


def test_unsupported_native_audio_not_inferred_from_string():
    audio = {'value': 'unsupported', 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'}
    assert initial_audio_path(reg(audio=audio), D) == 'separate'


def test_initial_audio_path_preserves_positional_today_arg():
    audio = {'value': True, 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'}
    assert initial_audio_path(reg(audio=audio), D) == 'native'
    assert initial_audio_path(reg(audio=audio), datetime.date(2027, 1, 1)) == 'separate'


def test_initial_audio_path_returns_hybrid_when_sfx_only_or_pilot_partial():
    r_sfx = reg(audio={'value': False, 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'})
    r_sfx['facts']['native_sfx'] = {'value': True, 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'}
    assert initial_audio_path(r_sfx, D) == 'hybrid'

    r_nat = reg(audio={'value': True, 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'})
    r_nat['facts']['dialogue_languages'] = {'value': ['ko'], 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'}
    assert initial_audio_path(r_nat, D, dialogue_language='ko', pilot_passed='partial') == 'hybrid'


def test_initial_audio_path_falls_back_to_separate_when_language_unsupported():
    r = reg(audio={'value': True, 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'})
    r['facts']['dialogue_languages'] = {'value': ['en'], 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'}
    assert initial_audio_path(r, D, dialogue_language='ko') == 'separate'


def test_audio_gate_checks_native_and_provisional_pilot():
    from cp2.model_facts import audio_gate
    r = reg(audio={'value': True, 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'})
    r['facts']['dialogue_languages'] = {'value': ['ko'], 'status': 'verified', 'verified_at': '2026-11-20', 'source': 'doc:fixture'}
    ok, reasons = audio_gate(r, 'native', dialogue_language='ko', today=D, require_voice_ref=True)
    assert ok and 'pilot_required' in reasons
    ok_fail, fail_reasons = audio_gate(r, 'native', dialogue_language='ko', today=D, pilot_passed=False)
    assert not ok_fail and any('pilot' in x for x in fail_reasons)
    ok_sep, sep_reasons = audio_gate(r, 'separate', dialogue_language='ko', today=D)
    assert ok_sep and sep_reasons == []


# --- enhancement W2 additions ---
def _w2_registry(quanta=None, pricing=None, verified_at="2026-11-20"):
    facts = {
        "max_duration_s": {"value": 10, "status": "verified", "source": "doc:fixture", "verified_at": verified_at},
        "aspects": {"value": ["16:9"], "status": "verified", "source": "doc:fixture", "verified_at": verified_at},
    }
    if quanta is not None:
        facts["duration_quanta"] = {"value": quanta, "status": "verified", "source": "doc:fixture", "verified_at": verified_at}
    if pricing is not None:
        facts["pricing"] = {"value": pricing, "status": "verified", "source": "doc:fixture", "verified_at": verified_at}
    return {"model": "test-model", "facts": facts, "ttl_days": 30}

def test_original_submission_gate_still_works():
    registry = _w2_registry()
    allowed, reasons = model_facts.submission_gate(registry, today=D)
    assert allowed and not reasons
    registry["facts"]["aspects"]["status"] = "unverified"
    allowed, reasons = model_facts.submission_gate(registry, today=D)
    assert not allowed and reasons


def test_check_file_reports_blocking_and_expiry(tmp_path):
    registry = _w2_registry(verified_at="2020-01-01")
    path = tmp_path / "mf.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    out = model_facts.check_file(path)
    assert out["ok"] is False
    assert "max_duration_s" in out["expired"]
    assert "max_duration_s" in out["blocking_unverified"]


def test_quanta_violations_with_allowed_list():
    registry = _w2_registry(quanta={"allowed": [5, 10], "rounding": "ceil"})
    assert model_facts.quanta_violations(registry, [5.0, 10.0], today=D) == []
    problems = model_facts.quanta_violations(registry, [6.2], today=D)
    assert len(problems) == 1 and problems[0]["duration_s"] == 6.2


def test_quanta_violations_with_unit_multiple():
    registry = _w2_registry(quanta={"unit_s": 4, "rounding": "ceil"})
    assert model_facts.quanta_violations(registry, [8.0], today=D) == []
    assert len(model_facts.quanta_violations(registry, [6.0], today=D)) == 1


def test_quanta_unverified_is_not_enforced():
    registry = _w2_registry()
    assert model_facts.quanta_violations(registry, [6.2], today=D) == []


def test_estimate_credits_combines_base_per_second_and_resolution():
    pricing = {"credits_per_clip": 10, "per_second": 0.5,
               "resolution_multiplier": {"480p": 0.5, "1080p": 1.5}}
    registry = _w2_registry(pricing=pricing)
    assert model_facts.estimate_credits(registry, duration_s=10.0, today=D) == 15.0          # 10 + 0.5*10
    assert model_facts.estimate_credits(registry, duration_s=10.0, resolution="1080p", today=D) == 22.5
    assert model_facts.estimate_credits(registry, duration_s=10.0, resolution="480p", today=D) == 7.5


def test_estimate_credits_none_when_unverified():
    assert model_facts.estimate_credits(_w2_registry(), duration_s=10.0, today=D) is None
