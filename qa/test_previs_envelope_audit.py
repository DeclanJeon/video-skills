"""DES-60 P3: a host adapter's prepared call is auditable by production's `audit_native` (no submit, digest-bound)."""
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "video-preproduction-skills" / "scripts"), str(_ROOT / "video-production-skills"),
                str(_ROOT / "video-production-skills" / "tests")]

from previs_v2v import hosts  # noqa: E402
from previs_v2v.motion_transfer import MotionTransferRequest  # noqa: E402
from production.adapters import NativeCall, audit_native  # noqa: E402
from production.models import ContractError  # noqa: E402
from production.files import packet_hash  # noqa: E402


@pytest.fixture(params=["gflow", "fake"])
def adapter(request):
    return hosts.get_adapter(request.param)


def _env(adapter):
    req = MotionTransferRequest(mode="video_edit", prompt="keep the camera", duration_s=2.0, aspect="16:9",
                                motion_source=Path("plate.mp4"), reference_images=(Path("a.png"),))
    return adapter.prepare(req, model="m", max_credits=100, out_file=Path("o.mp4")).envelope()


def test_envelope_is_a_valid_native_call(adapter):
    env = _env(adapter)
    assert NativeCall.model_validate(env).call_sha256 == env["call_sha256"]


def _pin(root, name, text):
    import hashlib
    from production.models import Pin
    (root / name).write_text(text)
    return Pin(id=name, version="1", sha256=hashlib.sha256((root / name).read_bytes()).hexdigest(), path=name)


def _packet(tmp_path, prompt_text):
    from production.models import Authority, Binding, Capability, ModeReferenceCap, ModeReferenceCaps, Prepared
    ev = _pin(tmp_path, "cap.txt", "fixture")
    cap = Capability(account="a", model="m", transport="offline", mode="video_edit", observed_mode="video_edit",
                     roles=("camera_motion", "asset"), modalities=("video", "image"), max_references=2, max_active=1,
                     durations=(2,), width=1280, height=720, audio=False, evidence=ev,
                     mode_reference_caps=ModeReferenceCaps(video_edit=ModeReferenceCap(images=1, videos=1)))
    binds = (Binding(pin=_pin(tmp_path, "plate.mp4", "p"), role="camera_motion", modality="video", imports=("camera",),
                     native_asset_id="x", native_reference_id="plate.mp4", ready=True),
             Binding(pin=_pin(tmp_path, "a.png", "i"), role="asset", modality="image", imports=("identity",),
                     native_asset_id="y", native_reference_id="a.png", ready=True))
    auth = Authority(id="AP", clips=("C1",), allowed_hashes=(), configurations=(), account="a", model="m", transport="offline",
                     mode="video_edit", evidence=ev)
    packet = Prepared(clip_id="C1", fingerprint="0" * 64, capability=cap, authority=auth, bindings=binds,
                      prompt=_pin(tmp_path, "p.txt", prompt_text), prompt_text=prompt_text, audio_requested=False,
                      duration_s=2.0, request_hash="0" * 64)
    return packet.model_copy(update={"request_hash": packet_hash(packet)})


def test_audit_native_binds_prompt_model_duration_and_refs(adapter, tmp_path):
    env = _env(adapter)
    audit = audit_native(_packet(tmp_path, "keep the camera"), env, env["tool"], "/model", "/prompt", "/references", "/duration_s")
    assert audit.submitted is False and audit.reference_ids == ("plate.mp4", "a.png")


def test_audit_native_refuses_a_call_whose_prompt_differs_from_the_prepared_packet(adapter, tmp_path):
    env = _env(adapter)
    with pytest.raises(ContractError, match="prompt"):
        audit_native(_packet(tmp_path, "a different approved prompt"), env, env["tool"], "/model", "/prompt", "/references", "/duration_s")
