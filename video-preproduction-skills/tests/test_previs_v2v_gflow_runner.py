"""DES-35 §5 PV3 / §7: gflow V2V submission policy (no real gflow calls)."""
import json
from pathlib import Path

import pytest

from previs_v2v.gflow_runner import (NoModelError, build_edit_command, classify, resolve_model,
                                     spacing_wait, submit)

MODELS = {"video": {"models": [
    {"name": "omni_flash", "aliases": ["omni-flash"], "ref_cap": 7, "max_duration": 10, "retires_on": "2026-12-05"},
    {"name": "omni_1_2_flash", "aliases": ["omni-1.2-flash", "omni-1.2"], "ref_cap": 7, "max_duration": 15, "retires_on": None},
    {"name": "veo_3_1_lite", "aliases": ["veo-lite"], "ref_cap": 3, "max_duration": 8, "retires_on": None},
]}}

OK = {"status": "ok", "succeeded": True}
DRIFT = {"status": "fail", "error": {"title": "Flow UI selector drift", "detail": "a video edit control did not respond"}}
WAF = {"status": "fail", "error": {"type": "https://gflow-cli.dev/errors/waf-rejection",
                                    "detail": "PUBLIC_ERROR_UNUSUAL_ACTIVITY"}}
CONSENT = {"status": "fail", "error": {"type": "https://gflow-cli.dev/errors/media-upload-rejected",
                                        "detail": "flow-upload-consent-dialog opened"}}
LOCKED = {"status": "fail", "error": {"type": "https://gflow-cli.dev/errors/profile-locked"}}
CAP = {"status": "fail", "error": {"type": "https://gflow-cli.dev/errors/credit-cap-exceeded",
                                    "title": "Credit cap exceeded", "detail": "Flow's credit quote was unavailable; the maximum is 100."}}


def test_resolve_model_skips_retiring_and_picks_omni_1_2_flash():
    assert resolve_model(MODELS, clip_s=5) == "omni-1.2-flash"


def test_resolve_model_rejects_when_clip_too_long_or_refs_too_many():
    with pytest.raises(NoModelError):
        resolve_model(MODELS, clip_s=16)
    with pytest.raises(NoModelError):
        resolve_model(MODELS, clip_s=5, ref_count=8)


def test_build_edit_command_includes_max_credits_and_never_no_max():
    cmd = build_edit_command(Path("p.mp4"), "prompt", model="omni-1.2-flash", aspect="16:9",
                             out_file=Path("o.mp4"), max_credits=100)
    assert cmd[:4] == ["gflow", "video", "edit", "p.mp4"] and cmd[4] == "prompt"
    assert cmd[cmd.index("--max-credits") + 1] == "100"
    assert "--no-max-credits" not in cmd and "--json" in cmd
    assert cmd[cmd.index("--resolution") + 1] == "720p"


def test_refs_over_five_raises():
    with pytest.raises(ValueError):
        build_edit_command(Path("p.mp4"), "x", model="m", aspect="16:9", out_file=Path("o.mp4"),
                           refs=[Path(f"r{i}.png") for i in range(6)], max_credits=1)


@pytest.mark.parametrize("payload,expected", [(OK, "ok"), (DRIFT, "selector_drift"), (WAF, "waf"),
                                              (CONSENT, "consent"), (LOCKED, "profile_locked"), (CAP, "credit_cap"),
                                              ({"status": "fail", "error": {"title": "x"}}, "other")])
def test_classify(payload, expected):
    assert classify(payload) == expected


class Fake:
    def __init__(self, *payloads):
        self.payloads, self.calls, self.sleeps = list(payloads), 0, []

    def run(self, cmd):
        self.calls += 1
        p = self.payloads.pop(0)
        return (0 if p.get("status") == "ok" else 1), json.dumps(p), ""

    def sleep(self, s):
        self.sleeps.append(s)


def test_submit_retries_selector_drift_once_then_ok():
    f = Fake(DRIFT, OK)
    r = submit(["gflow"], runner=f.run, sleeper=f.sleep)
    assert (r.status, r.attempts, f.calls, f.sleeps) == ("ok", 2, 2, [120])


def test_submit_second_drift_is_not_retried_a_third_time():
    f = Fake(DRIFT, DRIFT, OK)
    r = submit(["gflow"], runner=f.run, sleeper=f.sleep)
    assert (r.status, r.attempts, f.calls) == ("FAIL", 2, 2)


def test_waf_blocks_immediately_without_retry():
    f = Fake(WAF, OK)
    r = submit(["gflow"], runner=f.run, sleeper=f.sleep)
    assert (r.status, r.blocked, f.calls, f.sleeps) == ("BLOCKED", "cooldown", 1, [])


def test_consent_and_lock_are_blocked_without_retry():
    for payload, why in ((CONSENT, "user_action"), (LOCKED, "lock")):
        f = Fake(payload, OK)
        r = submit(["gflow"], runner=f.run, sleeper=f.sleep)
        assert (r.status, r.blocked, f.calls) == ("BLOCKED", why, 1)


def test_spacing_wait():
    assert spacing_wait(None, 1000.0) == 0
    assert spacing_wait(1000.0, 1100.0, gap_s=600) == 500
    assert spacing_wait(1000.0, 2000.0, gap_s=600) == 0


def test_no_credit_cap_is_explicit_opt_in():
    cmd = build_edit_command(Path("p.mp4"), "x", model="m", aspect="16:9", out_file=Path("o.mp4"), max_credits=None)
    assert "--no-max-credits" in cmd and "--max-credits" not in cmd


def test_credit_cap_error_is_blocked_user_action_without_retry():
    f = Fake(CAP, OK)
    r = submit(["gflow"], runner=f.run, sleeper=f.sleep)
    assert (r.status, r.blocked, f.calls) == ("BLOCKED", "credit_cap", 1)


def test_resolve_model_rejects_clip_shorter_than_min_duration():
    models = {"video": {"models": [{"name": "omni_1_2_flash", "aliases": ["omni-1.2-flash"], "ref_cap": 7,
                                    "max_duration": 15, "durations": list(range(3, 16)), "retires_on": None}]}}
    assert resolve_model(models, clip_s=5) == "omni-1.2-flash"
    with pytest.raises(NoModelError):
        resolve_model(models, clip_s=2)  # observed: a 2 s plate never passed Flow's submit step
