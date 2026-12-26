"""Tests for DES-100 r3: frame_driven production Step-1 Start/End frame lock & QA hard gate."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from production.bindings import prepare_request
from production.frame_lock import FRAME_QA_LOCK_FILE, enforce_frame_lock, record_frame_qa
from production.models import Binding, ContractError, Pin
from tests.conftest import configurations


def _write_png(path: Path, size: tuple[int, int] = (512, 288), color: tuple[int, int, int] = (20, 60, 100)) -> tuple[Path, str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return path, sha


def _make_asset_pin(asset_id: str, rel: str, sha: str) -> Pin:
    return Pin(id=asset_id, version="v1", path=rel, sha256=sha)


def test_standard_mode_not_blocked_by_frame_lock(tmp_path: Path, seed, capability) -> None:
    clip = seed.batch.clips[0]
    res = enforce_frame_lock(clip, capability, (), tmp_path)
    assert res == {"enforced": False, "reason": "not_frame_driven"}


def test_fd01_fd02_fd03_fd04_frame_lock_enforcement(tmp_path: Path, seed, capability) -> None:
    start_rel = "05_frames/S01-C01-start.png"
    end_rel = "05_frames/S01-C01-end.png"
    end_bad_rel = "05_frames/S01-C01-end-bad.png"
    tiny_rel = "05_frames/S01-C01-tiny.png"

    _, start_sha = _write_png(tmp_path / start_rel, (512, 288))
    _, end_sha = _write_png(tmp_path / end_rel, (512, 288), (80, 40, 20))
    _, end_bad_sha = _write_png(tmp_path / end_bad_rel, (288, 512))  # 9:16 mismatch vs 16:9
    _, tiny_sha = _write_png(tmp_path / tiny_rel, (128, 128))

    clip = seed.batch.clips[0].model_copy(
        update={
            "provider_params": {
                "preprod_mode": "frame_driven",
                "start_source": "flf2v",
            }
        }
    )
    cap_flf = capability.model_copy(
        update={"mode": "flf2v", "observed_mode": "flf2v", "roles": ("asset", "first_frame", "last_frame")}
    )

    b_start = Binding(
        pin=_make_asset_pin("FRM-S", start_rel, start_sha),
        role="first_frame",
        modality="image",
        imports=("identity",),
        native_asset_id="na-s",
        native_reference_id="nr-s",
        ready=True,
    )
    b_end = Binding(
        pin=_make_asset_pin("FRM-E", end_rel, end_sha),
        role="last_frame",
        modality="image",
        imports=("identity",),
        native_asset_id="na-e",
        native_reference_id="nr-e",
        ready=True,
    )
    b_end_bad = b_end.model_copy(update={"pin": _make_asset_pin("FRM-EB", end_bad_rel, end_bad_sha)})
    b_tiny = b_start.model_copy(update={"pin": _make_asset_pin("FRM-T", tiny_rel, tiny_sha)})

    # FD01: missing start frame
    with pytest.raises(ContractError, match="FD01"):
        enforce_frame_lock(clip, cap_flf, (), tmp_path)

    # FD02: flf2v missing end frame
    with pytest.raises(ContractError, match="FD02"):
        enforce_frame_lock(clip, cap_flf, (b_start,), tmp_path)

    # FD03: undersized frame
    with pytest.raises(ContractError, match="FD03"):
        enforce_frame_lock(clip, cap_flf, (b_tiny, b_end), tmp_path)

    # FD04: missing QA lock
    with pytest.raises(ContractError, match="FD04"):
        enforce_frame_lock(clip, cap_flf, (b_start, b_end), tmp_path)

    # Record passing SHA-locked QA for both frames -> PASSES!
    record_frame_qa(tmp_path, clip.id, [start_rel, end_rel], status="pass", reviewer="qa-agent")
    ok = enforce_frame_lock(clip, cap_flf, (b_start, b_end), tmp_path)
    assert ok["enforced"] is True
    assert ok["checked_frames"] == 2
    assert ok["start_size"] == [512, 288]

    # FD03: aspect ratio mismatch even when QA passes
    record_frame_qa(tmp_path, clip.id, [start_rel, end_bad_rel], status="pass", reviewer="qa-agent")
    with pytest.raises(ContractError, match="FD03.*aspect mismatch"):
        enforce_frame_lock(clip, cap_flf, (b_start, b_end_bad), tmp_path)

    # FD04 stale-lock invalidation: regenerate start frame -> SHA changes -> old lock automatically fails!
    record_frame_qa(tmp_path, clip.id, [start_rel, end_rel], status="pass", reviewer="qa-agent")
    _, new_start_sha = _write_png(tmp_path / start_rel, (512, 288), (200, 10, 10))
    b_start_new = b_start.model_copy(update={"pin": _make_asset_pin("FRM-S", start_rel, new_start_sha)})
    with pytest.raises(ContractError, match="FD04"):
        enforce_frame_lock(clip, cap_flf, (b_start_new, b_end), tmp_path)


def test_prepare_request_reads_frame_driven_from_source_map(tmp_path: Path, seed, capability, authority) -> None:
    (tmp_path / "production-source-map-v1.json").write_text(
        json.dumps({"preprod_mode": "frame_driven"}), encoding="utf-8"
    )
    clip0 = seed.batch.clips[0]
    cap_i2v = capability.model_copy(update={"mode": "i2v", "observed_mode": "i2v"})
    auth = authority.model_copy(update={"mode": "i2v", "configurations": configurations(seed, cap_i2v)})
    asset_binding = Binding(
        pin=clip0.assets[0],
        role="asset",
        modality="image",
        imports=("identity",),
        native_asset_id="na-1",
        native_reference_id="nr-1",
        ready=True,
    )
    with pytest.raises(ContractError, match="FD01"):
        prepare_request(seed, clip0.id, cap_i2v, auth, (asset_binding,), tmp_path)
    assert not (tmp_path / FRAME_QA_LOCK_FILE).exists()


def test_standard_mode_selective_frame_lock_enforces_fd01_fd04(tmp_path: Path, seed, capability) -> None:
    # Standard mode clip with selective_frame_lock=True enforces FD01-FD04 just like frame_driven
    clip_std_sel = seed.batch.clips[0].model_copy(
        update={"provider_params": {"preprod_mode": "standard", "selective_frame_lock": True}}
    )
    cap_flf = capability.model_copy(update={"mode": "flf2v", "observed_mode": "flf2v"})
    with pytest.raises(ContractError, match="FD01"):
        enforce_frame_lock(clip_std_sel, cap_flf, (), tmp_path)

    start_rel = "05_sheet/frames/S01-C01-start.png"
    end_rel = "05_sheet/frames/S01-C01-end.png"
    _, s_sha = _write_png(tmp_path / start_rel, (512, 288), (20, 40, 80))
    _, e_sha = _write_png(tmp_path / end_rel, (512, 288), (30, 50, 90))
    b_start = Binding(pin=_make_asset_pin("FRM-S", start_rel, s_sha), role="first_frame", modality="image", imports=("composition",), native_asset_id="a1", native_reference_id="r1", ready=True)
    b_end = Binding(pin=_make_asset_pin("FRM-E", end_rel, e_sha), role="last_frame", modality="image", imports=("composition",), native_asset_id="a2", native_reference_id="r2", ready=True)
    record_frame_qa(tmp_path, clip_std_sel.id, [start_rel, end_rel], status="pass", reviewer="qa-agent")
    res = enforce_frame_lock(clip_std_sel, cap_flf, (b_start, b_end), tmp_path)
    assert res["enforced"] is True
    assert res["checked_frames"] == 2
