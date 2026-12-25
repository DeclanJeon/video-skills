"""DES-60 P3: the previs core runs through a host adapter contract; gflow is just the first implementation."""
import hashlib
import json
import re
from pathlib import Path

import pytest

from previs_v2v import bundle as bundle_mod, hosts, pipeline
from previs_v2v.hosts.fake import FakeAdapter
from previs_v2v.motion_transfer import HostCapabilities, MotionTransferRequest, UnsupportedHost, call_digest, scrub
from test_previs_v2v_pipeline import CUT, Fake, project  # noqa: F401

PKG = Path(pipeline.__file__).resolve().parent


def _req(**kw):
    base = dict(mode="video_edit", prompt="keep the camera", duration_s=5.0, aspect="16:9",
                motion_source=Path("plate.mp4"), reference_images=(Path("a.png"),))
    return MotionTransferRequest(**{**base, **kw})


@pytest.fixture(params=["gflow", "fake"])
def adapter(request):
    return hosts.get_adapter(request.param)


def test_every_adapter_reports_capabilities(adapter):
    caps = adapter.capabilities()
    assert isinstance(caps, HostCapabilities) and caps.host == adapter.host
    assert "video_edit" in caps.modes and caps.max_reference_images >= 1 and caps.aspects


def test_every_adapter_rejects_too_many_refs_and_unsupported_aspect(adapter):
    caps = adapter.capabilities()
    too_many = _req(reference_images=tuple(Path(f"r{i}.png") for i in range(caps.max_reference_images + 1)))
    assert adapter.validate(too_many) and adapter.validate(_req(aspect="2.39:1")) and adapter.validate(_req()) == []


def test_prepared_call_is_a_checkable_envelope_and_tampering_changes_the_digest(adapter):
    call = adapter.prepare(_req(), model="m", max_credits=100, out_file=Path("o.mp4"))
    env = call.envelope()
    assert env["format"] == "sequence-generation-call/1" and env["submitted"] is False
    assert env["call_sha256"] == call_digest(env["tool"], env["arguments"])
    tampered = {**env["arguments"], "prompt": "something else"}
    assert call_digest(env["tool"], tampered) != env["call_sha256"]


def test_scrub_redacts_secret_keys_nested_in_tuples():
    cleaned = scrub({"cmd": ({"token": "LEAKED", "safe": "ok"},), "items": [{"authorization": "LEAKED"}]})
    encoded = json.dumps(cleaned)
    assert "LEAKED" not in encoded and encoded.count("[redacted]") == 2
    assert cleaned["cmd"][0]["safe"] == "ok"


def test_unregistered_host_is_unsupported_not_silently_defaulted():
    with pytest.raises(UnsupportedHost, match="mystery"):
        hosts.get_adapter("mystery")


def test_project_endpoint_overrides_adapter_defaults(tmp_path):
    (tmp_path / "model-facts" / "hosts").mkdir(parents=True)
    (tmp_path / "model-facts" / "hosts" / "gflow.json").write_text(json.dumps({"max_reference_images": 3}))
    caps = hosts.get_adapter("gflow").capabilities(tmp_path)
    assert caps.max_reference_images == 3 and caps.source == "project_endpoint"
    assert hosts.get_adapter("gflow").capabilities().source == "adapter_defaults"


def _prepared(project, adapter, **kw):
    f = Fake()
    pipeline.run_cut(project, CUT, stage="plate", runners=pipeline.Runners(run=f.run), now=lambda: 1000.0,
                     sleeper=lambda s: None, legacy_no_refs=True, adapter=adapter)
    return pipeline.run_cut(project, CUT, stage="v2v", runners=pipeline.Runners(run=f.run), now=lambda: 1000.0,
                            sleeper=lambda s: None, legacy_no_refs=True, adapter=adapter, **kw), f


def test_v2v_runs_end_to_end_through_a_non_gflow_adapter(project):
    fake_host = FakeAdapter()
    result, runner = _prepared(project, fake_host)
    assert result["status"] == "ok" and len(fake_host.submitted) == 1
    assert not any(c[0] == "gflow" for c in runner.calls)               # nothing in the core spoke gflow
    rec = json.loads((project / "04_board/previs" / CUT / f"v2v_result.json").read_text())
    assert rec["host"] == "fake" and rec["model"] == "fake-model" and rec["call_sha256"] == fake_host.submitted[0].envelope()["call_sha256"]
    assert "gflow_version" not in rec["host_record"]


@pytest.mark.parametrize("outcome,status,blocked", [("waf", "BLOCKED", "cooldown"), ("consent", "BLOCKED", "user_action"),
                                                    ("download", "BLOCKED", "recover_download"), ("fail", "FAIL", None)])
def test_adapter_outcomes_map_to_pipeline_status(project, outcome, status, blocked):
    result, _ = _prepared(project, FakeAdapter((outcome,)))
    assert (result["status"], result["blocked"]) == (status, blocked)


def test_missing_model_is_a_clear_failure_not_a_silent_fallback(project):
    result, _ = _prepared(project, FakeAdapter(no_model=True))
    assert result["status"] == "FAIL" and "model resolution failed" in result["message"]


def test_credit_gate_blocks_before_any_adapter_call(project, monkeypatch):
    from cp2 import credit_gate
    monkeypatch.setattr(credit_gate, "gate_enabled", lambda: True)
    monkeypatch.setattr(credit_gate, "check", lambda p: {"ok": False, "reason": "no AP-VID approval"})
    host = FakeAdapter()
    result, _ = _prepared(project, host)
    assert (result["status"], result["blocked"]) == ("BLOCKED", "credit_approval") and host.submitted == []


def test_unsupported_host_name_fails_the_cut_cleanly(project):
    result = pipeline.run_cut(project, CUT, stage="plate", runners=pipeline.Runners(run=Fake().run), host="mystery")
    assert result["status"] == "FAIL" and "mystery" in result["message"]


def test_bundle_slot_cap_comes_from_the_host(project, monkeypatch):
    seen = {}
    monkeypatch.setattr(bundle_mod, "build_bundle", lambda *a, **kw: seen.update(kw) or {"findings": [{"code": "X", "message": "stop"}]})
    pipeline.run_cut(project, CUT, stage="bundle", runners=pipeline.Runners(run=Fake().run), adapter=FakeAdapter(max_refs=2))
    assert seen["slot_cap"] == 2 and seen["slot_cap_source"] == "fake:adapter_defaults"


def test_preflight_lists_the_selected_host_only():
    items = {i["item"] for i in pipeline.preflight(which=lambda n: "x", find_spec=lambda n: True, plateforge=True,
                                                  threejs={"node": True, "deps": True, "chrome": True}, host="fake")}
    assert "fake-host" in items and "gflow" not in items


def test_golden_gflow_commands_are_byte_identical():
    from previs_v2v.hosts import gflow
    edit = gflow.build_edit_command(Path("plate.mp4"), "p", model="omni-1.2-flash", aspect="16:9", out_file=Path("o.mp4"),
                                    max_credits=100, refs=[Path("a.png"), Path("b.png")])
    assert edit == ["gflow", "video", "edit", "plate.mp4", "p", "--model", "omni-1.2-flash", "--resolution", "720p", "--aspect",
                    "16:9", "--out-file", "o.mp4", "--json", "--max-credits", "100", "--ref", "a.png", "--ref", "b.png"]
    i2v = gflow.build_i2v_command(Path("f.png"), "p", model="m", aspect="9:16", out_file=Path("o.mp4"), max_credits=None, duration_s=6)
    assert i2v == ["gflow", "video", "i2v", "--initial-frame", "f.png", "p", "--model", "m", "--resolution", "720p", "--aspect",
                   "9:16", "--out-file", "o.mp4", "--json", "--duration", "6", "--no-max-credits"]
    via_adapter = hosts.get_adapter("gflow").prepare(_req(motion_source=Path("plate.mp4"), reference_images=(Path("a.png"), Path("b.png"))),
                                                     model="omni-1.2-flash", max_credits=100, out_file=Path("o.mp4"))
    assert list(via_adapter.command) == gflow.build_edit_command(Path("plate.mp4"), "keep the camera", model="omni-1.2-flash",
                                                                 aspect="16:9", out_file=Path("o.mp4"), max_credits=100,
                                                                 refs=[Path("a.png"), Path("b.png")])


def test_only_the_host_package_mentions_gflow():
    offenders = [p.name for p in PKG.glob("*.py") if re.search(r"gflow", p.read_text(encoding="utf-8"), re.I)]
    assert offenders == [], f"host-specific code leaked into the neutral core: {offenders}"
