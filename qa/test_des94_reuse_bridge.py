"""DES-94 W21 / AT11: reuse approval bridge for existing previs_v2v clips.

Verifies that:
- `ready` / `pending` / `missing` cuts are surfaced cleanly with `auto_approve=False`;
- `ready` is NEVER auto-approved (explicit user quote + verified evidence required);
- the generated `Take` + `Authority` bundle passes `production.quality.accept_supplied`;
- tampered bytes, missing evidence, or non-ready cuts fail closed;
- `project_pre_to_pro` surfaces reuse candidates read-only without creating grants.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]


def _make_video(path: Path, *, duration_s: float = 1.0, color: str = "blue", width: int = 160, height: int = 90) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c={color}:s={width}x{height}:r=24:d={duration_s}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(path),
        ],
        check=True,
    )
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_previs_cut(
    project: Path,
    cut: str,
    *,
    camera: str = "PASS",
    visual: str | None = "PASS",
    tamper: bool = False,
    with_manifest: bool = True,
) -> tuple[Path, str]:
    cd = project / "04_board" / "previs" / cut
    cd.mkdir(parents=True, exist_ok=True)
    clip = cd / f"v2v_{cut}.final.mp4"
    sha = _make_video(clip, duration_s=1.0, color="navy")
    if tamper:
        _make_video(clip, duration_s=1.0, color="red")
    if with_manifest:
        (cd / "previs-v2v-manifest.json").write_text(
            json.dumps({
                "v2v": {"output": {"path": clip.name, "sha256": sha}},
                "camera_qa": {"verdict": camera},
            }),
            encoding="utf-8",
        )
    if visual is not None:
        (cd / "visual-qa.json").write_text(json.dumps({"verdict": visual}), encoding="utf-8")
    return clip, sha


def _make_prod_state(project: Path, cut: str = "C1"):
    from production.contracts import fingerprint
    from production.models import (
        Batch,
        Clip,
        Pin,
        Requirement,
        State,
    )

    req = Requirement(id="R1", shot="S01-C01", panels=("P1",), modality="video", locator="STB@v1#S01-C01")
    cov_doc = project / "coverage.json"
    cov_doc.write_text(
        json.dumps({"format": "production-coverage/1", "requirements": [req.model_dump()]}),
        encoding="utf-8",
    )
    cov_pin = Pin(
        id="coverage.json",
        version="1",
        sha256=hashlib.sha256(cov_doc.read_bytes()).hexdigest(),
        path="coverage.json",
    )
    prompt_doc = project / "prompt.txt"
    prompt_doc.write_text("camera move completes", encoding="utf-8")
    prompt_pin = Pin(
        id="prompt.txt",
        version="1",
        sha256=hashlib.sha256(prompt_doc.read_bytes()).hexdigest(),
        path="prompt.txt",
    )
    clip = Clip(
        id=cut,
        shots=("S01-C01",),
        requirements=("R1",),
        duration_s=1.0,
        prompt=prompt_pin,
        audio_path="separate",
        audio_required=False,
        provider_params={"previs_usage": "guided"},
    )
    batch = Batch(
        id="B1",
        revision=1,
        scope_revision="scope-1",
        coverage=(req,),
        clips=(clip,),
        edit_order=(cut,),
        joins=(),
    )
    state = State(
        batch=batch,
        coverage_source=cov_pin,
        approved_coverage=(req,),
    )
    return state, clip, fingerprint(state, cut)


def test_scan_classifies_ready_pending_missing_without_auto_approve(tmp_path):
    import previs_reuse_bridge as bridge

    _make_previs_cut(tmp_path, "C1", camera="PASS", visual="PASS")
    _make_previs_cut(tmp_path, "C2", camera="FAIL", visual="PASS")
    _make_previs_cut(tmp_path, "C3", camera="PASS", visual="PASS", tamper=True)
    _make_previs_cut(tmp_path, "C4", camera="PASS", visual=None)
    _make_previs_cut(tmp_path, "C5", with_manifest=False)

    candidates = bridge.scan_previs_reuse_candidates(tmp_path)
    by_cut = {c["cut"]: c for c in candidates}

    assert set(by_cut) == {"C1", "C2", "C3", "C4", "C5"}
    assert by_cut["C1"]["status"] == "ready"
    assert by_cut["C1"]["action"] == "ask_user_reuse_or_regenerate"
    assert by_cut["C2"]["status"] == "pending"
    assert by_cut["C2"]["action"] == "blocked_report_reasons"
    assert by_cut["C3"]["status"] == "pending"
    assert by_cut["C4"]["status"] == "pending"
    assert by_cut["C5"]["status"] == "missing"
    assert by_cut["C5"]["action"] == "generate_new"
    assert all(c["auto_approve"] is False for c in candidates)

    table = bridge.format_reuse_table(candidates)
    assert "| C1 | ready | ask_user_reuse_or_regenerate |" in table
    assert "| C5 | missing | generate_new |" in table


def test_build_bundle_refuses_non_ready_and_missing_approval(tmp_path):
    import previs_reuse_bridge as bridge
    from production.models import ContractError

    _make_previs_cut(tmp_path, "C1", camera="PASS", visual="PASS")
    _make_previs_cut(tmp_path, "C2", camera="FAIL", visual="PASS")
    _make_previs_cut(tmp_path, "C3", with_manifest=False)
    ev = tmp_path / "approval.txt"
    ev.write_text("user approved reuse of C1", encoding="utf-8")
    state, clip, _ = _make_prod_state(tmp_path, "C1")

    # Non-ready cuts fail closed
    with pytest.raises(ContractError, match="previs_reuse"):
        bridge.build_reuse_approval_bundle(
            tmp_path, "C2", state=state, clip=clip.model_copy(update={"id": "C2"}),
            authority_id="AP-REUSE-C2", evidence_path=ev, quote="재사용 승인",
        )
    with pytest.raises(ContractError, match="previs_reuse"):
        bridge.build_reuse_approval_bundle(
            tmp_path, "C3", state=state, clip=clip.model_copy(update={"id": "C3"}),
            authority_id="AP-REUSE-C3", evidence_path=ev, quote="재사용 승인",
        )

    # Empty or whitespace quote fails closed (no auto-approval)
    with pytest.raises(ContractError, match="quote"):
        bridge.build_reuse_approval_bundle(
            tmp_path, "C1", state=state, clip=clip,
            authority_id="AP-REUSE-C1", evidence_path=ev, quote="   ",
        )

    # Missing evidence fails closed
    with pytest.raises(ContractError, match="evidence"):
        bridge.build_reuse_approval_bundle(
            tmp_path, "C1", state=state, clip=clip,
            authority_id="AP-REUSE-C1", evidence_path=tmp_path / "missing.txt", quote="재사용 승인",
        )


def test_build_bundle_passes_accept_supplied_and_rejects_tamper(tmp_path):
    import previs_reuse_bridge as bridge
    from production.models import ContractError, Playback, Review, Verdict
    from production.quality import accept_supplied

    clip_path, clip_sha = _make_previs_cut(tmp_path, "C1", camera="PASS", visual="PASS")
    ev = tmp_path / "approvals" / "c1-reuse.txt"
    ev.parent.mkdir(parents=True)
    ev.write_text("사용자 원문: C1 기존 클립 재사용 승인", encoding="utf-8")
    state, clip, _ = _make_prod_state(tmp_path, "C1")

    bundle = bridge.build_reuse_approval_bundle(
        tmp_path,
        "C1",
        state=state,
        clip=clip,
        authority_id="AP-REUSE-C1",
        evidence_path=ev,
        quote="C1 기존 클립 재사용 승인",
    )
    take = bundle["take"]
    authority = bundle["authority"]
    assert take.origin == "approved_reuse"
    assert take.attempt_id is None
    assert take.asset.sha256 == clip_sha
    assert authority.reuse is True and authority.generation is False
    assert authority.allowed_hashes == (clip_sha,)
    assert bundle["auto_approved"] is False
    assert bundle["quote"] == "C1 기존 클립 재사용 승인"

    review = Review(
        verdict=Verdict.ACCEPTED,
        fulfilled=("R1",),
        playback=Playback(
            asset_hash=take.asset.sha256,
            source_range=take.source_range,
            reviewer="human-qa",
            evidence="watched full reused clip",
            video_watched=True,
            audio_listened=False,
        ),
        defects=(),
    )
    updated = accept_supplied(state, take, review, authority, tmp_path)
    assert not updated.attempts
    assert updated.selections[0].take.origin == "approved_reuse"
    assert updated.selections[0].take.attempt_id is None

    # Swapping bytes after approval bundle creation must fail accept_supplied
    _make_video(clip_path, duration_s=1.0, color="green")
    with pytest.raises(ContractError):
        accept_supplied(state, take, review, authority, tmp_path)


def test_cli_write_refuses_overwrite_of_input_artifacts(tmp_path):
    import previs_reuse_bridge as bridge
    from production.models import ContractError

    clip_path, _ = _make_previs_cut(tmp_path, "C1", camera="PASS", visual="PASS")
    ev = tmp_path / "approval.txt"
    ev.write_text("C1 승인", encoding="utf-8")
    state, clip, _ = _make_prod_state(tmp_path, "C1")

    with pytest.raises(ContractError, match="overwrite"):
        bridge.write_reuse_bundle(
            tmp_path,
            "C1",
            state=state,
            clip=clip,
            authority_id="AP-REUSE-C1",
            evidence_path=ev,
            quote="C1 승인",
            out_dir=clip_path.parent,
            take_name="previs-v2v-manifest.json",
        )


def test_scan_is_read_only_and_cli_json_works(tmp_path):
    _make_previs_cut(tmp_path, "C1", camera="PASS", visual="PASS")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "previs_reuse_bridge.py"), "scan", "--project", str(tmp_path), "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    assert payload["candidates"][0]["cut"] == "C1"
    assert payload["candidates"][0]["status"] == "ready"
    assert payload["candidates"][0]["auto_approve"] is False
    assert "table" in payload


def test_project_pre_to_pro_surfaces_previs_reuse_candidates_read_only(tmp_path, monkeypatch):
    import sys as _sys
    _sys.path.insert(0, str(ROOT / "qa"))
    from test_project_pre_to_pro import _setup_project
    from project_pre_to_pro import project_pre_to_pro

    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    _setup_project(tmp_path)
    _make_previs_cut(tmp_path, "S01-C01", camera="PASS", visual="PASS")
    _make_previs_cut(tmp_path, "S01-C02", with_manifest=False)

    rc, res = project_pre_to_pro(tmp_path, stage="qa4", force=True)
    assert rc == 0 and res["ok"] is True
    source_map = json.loads(Path(res["source_map"]).read_text(encoding="utf-8"))
    cands = {c["cut"]: c for c in source_map["previs_reuse_candidates"]}
    assert cands["S01-C01"]["status"] == "ready"
    assert cands["S01-C01"]["action"] == "ask_user_reuse_or_regenerate"
    assert cands["S01-C01"]["auto_approve"] is False
    assert cands["S01-C02"]["status"] == "missing"
    assert cands["S01-C02"]["auto_approve"] is False
    # Never auto-creates approvals or production state
    assert not (tmp_path / "reuse-authority.json").exists()
    assert not (tmp_path / "reuse-take.json").exists()
