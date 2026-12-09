"""Regression tests for W17 DES-48 scene/cut/take continuity & jump-cut mitigation."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
PROD_ROOT = ROOT / "video-production-skills"
POST_ROOT = ROOT / "video-postproduction-skills"

for p in (PRE_SCRIPTS, PROD_ROOT, POST_ROOT):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)
if str(PROD_ROOT / "scripts") not in sys.path:
    sys.path.append(str(PROD_ROOT / "scripts"))


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_clip(path: Path, color: str, freq: int, dur_s: float = 1.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"color=c={color}:s=160x120:r=24:d={dur_s}",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={dur_s}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
        ],
        check=True,
    )


def test_w17_01_state_lint_cut_col_wardrobe_position_and_jcut(tmp_path: Path):
    from cp2 import state_lint
    import timeline_check

    (tmp_path / "04_board").mkdir()
    (tmp_path / "04_board" / "index.csv").write_text(
        "cut,t_start,t_end\nS01-C10,0,3\nS01-C02,3,6\n",
        encoding="utf-8",
    )
    (tmp_path / "04_board" / "cut-state.json").write_text(
        json.dumps({
            "S01-C10": {"scene": "S01", "wardrobe": "blue_coat", "position": "left_window", "actions": []},
            "S01-C02": {"scene": "S01", "wardrobe": "red_dress", "position": "right_door", "actions": []},
        }),
        encoding="utf-8",
    )
    assert state_lint.cut_order(tmp_path) == ["S01-C10", "S01-C02"]
    codes = {f["code"] for f in state_lint.lint(tmp_path)}
    assert "rlm_wardrobe_drift" in codes
    assert "rlm_position_jump" in codes

    rows = [
        {"cut": "S01-C01", "t_start": "0", "t_end": "3", "dialogue": "", "segments": ""},
        {"cut": "S01-C02", "t_start": "3", "t_end": "6", "dialogue": "D001", "segments": "jcut:D001<S01-C01"},
    ]
    findings = timeline_check.check_timeline(rows, "6")
    assert not [f for f in findings if f["code"] == "TL03"]


def test_w17_02_tail_extract_and_handoff_handles(tmp_path: Path, monkeypatch):
    from production.models import (
        ApprovedConfig, AudioPath, Authority, Batch, Clip, DerivedAssetLineage, FlowReview, Pin, Playback,
        Requirement, Review, ReviewRender, Selection, SourceRange, State, Take, Verdict,
    )
    from production.approval import clip_configuration_hash
    from production.tail_extract import extract_clean_tail_frame, recommend_join_mode
    from production.handoff import build_handoff, selection_hash
    from production.quality import NON_CONDITIONAL_DEFECTS

    assert {"rlm_light_flip", "rlm_form_break", "rlm_expression_mismatch"} <= NON_CONDITIONAL_DEFECTS
    assert recommend_join_mode("continuous_action", has_tail_frame=True) == "prev_tail_flf2v"

    clip_path = tmp_path / "07_takes" / "c1.mp4"
    _make_clip(clip_path, "blue", 440, dur_s=1.0)
    ev_path = tmp_path / "ev.txt"
    ev_path.write_text("ok", encoding="utf-8")
    pr_path = tmp_path / "p1.txt"
    pr_path.write_text("prompt", encoding="utf-8")

    pin_clip = Pin(id="c1-vid", version="1", path="07_takes/c1.mp4", sha256=_sha256_file(clip_path))
    pin_ev = Pin(id="ev", version="1", path="ev.txt", sha256=_sha256_file(ev_path))
    pin_pr = Pin(id="pr", version="1", path="p1.txt", sha256=_sha256_file(pr_path))

    # Trimmed interior take (frames 2..20 out of 24 total -> handles=(2, 4))
    take = Take(
        id="t1", clip_id="GEN-01", attempt_id="att1", origin="generated",
        asset=pin_clip, frame_count=24, total_frames=24, fps=24.0, width=160, height=120,
        has_audio=True, decode_evidence="ok", source_range=SourceRange(start=2, end=20),
        fingerprint="a" * 64,
    )
    clip = Clip(id="GEN-01", shots=("S01-C01",), requirements=("REQ-1",), duration_s=1.0, prompt=pin_pr)
    batch = Batch(
        id="b1",
        scope_revision="1",
        coverage=(Requirement(id="REQ-1", shot="S01-C01", panels=("p1",), locator="04_board/index.csv#S01-C01"),),
        clips=(clip,),
        edit_order=("GEN-01",),
        joins=(),
    )
    cfg = ApprovedConfig(
        clip_id="GEN-01", scope_revision="1", coverage_hash="0" * 64,
        clip_hash=clip_configuration_hash(clip), duration_s=1.0, width=160, height=120, audio_requested=True,
    )
    auth = Authority(
        id="auth1", account="acc", model="kling", transport="api", mode="i2v",
        clips=("GEN-01",), allowed_hashes=(pin_clip.sha256, pin_pr.sha256),
        configurations=(cfg,), evidence=pin_ev,
    )
    sel = Selection(
        take=take,
        review=Review(
            verdict=Verdict.ACCEPTED, fulfilled=("REQ-1",),
            playback=Playback(asset_hash=pin_clip.sha256, source_range=take.source_range,
                              reviewer="qa", evidence="ok", video_watched=True, audio_listened=True),
        ),
        approval=auth,
        acceptance_revision=1, reviewed_fingerprint="b" * 64,
    )
    state = State(batch=batch, approved_coverage=batch.coverage, coverage_source=pin_ev, selections=(sel,))
    # Fix reviewed_fingerprint to match real fingerprint
    from production.contracts import fingerprint as calc_fp
    fp = calc_fp(state, "GEN-01")
    sel = sel.model_copy(update={"reviewed_fingerprint": fp})
    state = state.model_copy(update={"selections": (sel,)})

    tail_png = tmp_path / "07_takes" / "c1_tail.png"
    tail_pin, lineage = extract_clean_tail_frame(state, "GEN-01", tmp_path, tail_png)
    assert tail_png.is_file()
    assert isinstance(lineage, DerivedAssetLineage)
    assert tail_pin.sha256 == lineage.output_sha256

    shash = selection_hash(state)
    flow = FlowReview(
        passed=True, continuous_playback=True, audio_listened=True, evidence="flow-ok",
        selection_hash=shash, clip_order=("GEN-01",),
        review_render=ReviewRender(artifact=pin_clip, manifest=pin_ev, selection_hash=shash),
    )
    monkeypatch.setattr("production.upstream.verify_scope", lambda *a, **kw: None)
    ho = build_handoff(state, flow, "post-team", "rights-ok", tmp_path)
    assert ho.handles == (("GEN-01", 2, 4),)


def test_w17_03_04_05_jcut_assemble_deflicker_and_seam_checks(tmp_path: Path):
    from postproduction import finish_ops
    from postproduction.finish_evidence import _op_verdict
    from postproduction.quality_models import QualityVerdict
    import visual_seam_check
    import audio_seam_check

    a = tmp_path / "a.mp4"
    b = tmp_path / "b.mp4"
    _make_clip(a, "red", 300, dur_s=2.0)
    _make_clip(b, "blue", 700, dur_s=2.0)

    jcut_out = tmp_path / "jcut_synced.mp4"
    res = finish_ops.crossfade_join(
        a, b, jcut_out, overlap_frames=0, fps=24, audio_lead_frames=12, b_handle_in_frames=12
    )
    assert res.measurements["jcut_sync_mode"] == 1.0
    assert res.measurements["frames"] == 48 + (48 - 12)

    seq_out = tmp_path / "seq.mp4"
    seq_res = finish_ops.assemble_sequence((a, b), seq_out, transitions=("dip_black",), overlap_frames=6, fps=24)
    assert seq_out.is_file() and seq_res.measurements["clip_count"] == 2.0

    deflick_out = tmp_path / "deflick.mp4"
    df_res = finish_ops.deflicker_clip(a, deflick_out)
    assert deflick_out.is_file() and df_res.measurements["flicker_reduced"] == 1.0
    assert _op_verdict(df_res) == QualityVerdict.PASS

    vrep = visual_seam_check.check_visual_seams([a, b], join_relations=["continuous_action"])
    assert vrep["verdict"] == "FAIL"
    assert "shot_match" in vrep["seams"][0]["recommendations"]

    # Audio click/pop transient detection at t=1.0s
    wav_path = tmp_path / "click.wav"
    sr = 16000
    t_arr = np.linspace(0, 2.0, sr * 2, endpoint=False)
    sig = 0.05 * np.sin(2 * np.pi * 220 * t_arr)
    sig[sr] = 0.95  # sharp click right at cut boundary t=1.0s
    pcm = (np.clip(sig, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    arep = audio_seam_check.check_seams(wav_path, [1.0])
    assert arep["seams"][0]["click_detected"] is True
    assert arep["verdict"] == "WARN"
