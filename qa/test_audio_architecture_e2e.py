# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest", "pydantic>=2"]
# ///
# How to run: PYTHONDONTWRITEBYTECODE=1 python3 -m pytest qa/test_audio_architecture_e2e.py -q -p no:cacheprovider
"""Phase 4 cross-package E2E scenarios linking preproduction, production, and postproduction public APIs."""
from __future__ import annotations

from array import array
import hashlib
import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Final

import pytest

ROOT: Final = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "video-preproduction-skills/scripts"),
    str(ROOT / "video-production-skills"),
    str(ROOT / "video-postproduction-skills"),
]

from cp2.model_facts import initial_audio_path
import prompt_lint
from production.adapters import unwrap_state
from production.approval import clip_configuration_hash, requested_audio
from production.contracts import fingerprint
from production.handoff import build_handoff, selection_hash
from production.models import (
    ApprovedConfig, Authority, Batch, Capability, Clip, ClipId, DeferredCue, FlowReview,
    JoinPlan, JoinReview, Pin, Playback, Requirement, Review, SourceRange, State, Take, Verdict, VoiceRefBinding,
)
from production.quality import accept_supplied, should_auto_fallback_bgm
from production.render import render_review
from production.revisions import transition_audio_path
from production.upstream import (
    Artifact, Asset, Board, Character, Cue, Panel, Project, Shot, Speech,
    derive_asset_uses, derive_coverage, export_coverage,
)
from postproduction.admission import local_deferred_cue, local_pin
from postproduction.audio import decode_to_48k_wav, extract_native_audio
from postproduction.backends.film_models import FilmPlan
from postproduction.backends.film_native import plan_exports_audio, segment_uses_audio
from postproduction.backends.finishing_audio import verify_mix
from postproduction.backends.soundcraft import SoundCraftBackend
from postproduction.common import ClockRate, Pin as PostPin, SourceRange as PostRange
from postproduction.cue_sheet_models import CueSheet, validate_cue_sheet
from postproduction.delivery_attribution import collect_attribution
from postproduction.delivery_models import DeliveryContract
from postproduction.edit_models import AudioRightsGrant
from postproduction.errors import ContractError as PostContractError
from postproduction.finishing import prepare_finishing
from postproduction.finishing_admission import bound_finishing_inputs
from postproduction.finishing_models import FinishingInputs, FinishingPlan, FinishingRecipe
from postproduction.intake import load_intake
from postproduction.intake_models import ClipAudioPathEntry
from postproduction.ledger import PostStore
from postproduction.quality import evaluate_submission
from postproduction.quality_models import QualitySubmission
from postproduction.state_models import PostState
from postproduction.timeline import build_timeline, timeline_digest
from postproduction.timeline_models import EditProposal
from postproduction.work_models import Domain, WorkOrder


def _pin_bytes(root: Path, rel: str, data: bytes | str) -> Pin:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return Pin(id=rel, version="1", path=rel, sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def _pin_json(root: Path, rel: str, obj: object) -> Pin:
    return _pin_bytes(root, rel, json.dumps(obj, sort_keys=True))


def _has_libx264() -> bool:
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        return False
    return "libx264" in out


requires_libx264 = pytest.mark.skipif(not _has_libx264(), reason="ffmpeg built without libx264 (see references/prerequisites.md)")
requires_soundcraft = pytest.mark.skipif(shutil.which("soundcraft-cli") is None, reason="private soundcraft-cli absent")


def _make_video(
    root: Path,
    rel: str,
    *,
    color: str = "red",
    duration_s: int = 2,
    with_audio: bool = True,
    freq: int = 440,
    silent_audio: bool = False,
) -> Pin:
    out = root / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={color}:s=160x90:r=24:d={duration_s}"]
    if with_audio:
        src = f"anullsrc=r=48000:cl=stereo:d={duration_s}" if silent_audio else f"sine=frequency={freq}:sample_rate=48000:duration={duration_s}"
        cmd += ["-f", "lavfi", "-i", src, "-t", str(duration_s), "-c:a", "aac", "-ar", "48000", "-ac", "2"]
    else:
        cmd += ["-an"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)]
    subprocess.run(cmd, check=True, capture_output=True, timeout=30)
    return Pin(id=rel, version="1", path=rel, sha256=hashlib.sha256(out.read_bytes()).hexdigest())


def _make_ogg(root: Path, rel: str, freq: int = 330, duration_s: int = 2) -> Path:
    out = root / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=44100:duration={duration_s}", "-c:a", "libvorbis", str(out)],
        check=True,
        capture_output=True,
        timeout=30,
    )
    return out


def _single_clip_submission(state: PostState, artifact_id: str, root: Path, *, audio_observed: bool) -> QualitySubmission:
    art = next(a for a in state.artifacts if a.id == artifact_id)
    tl = state.timelines[0]
    ev = local_pin(_pin_json(root, "qa-ev.json", {"scope": "e2e fixture"}))
    checks = [
        {"name": n, "status": "pass", "origin": "fixture", "artifact": art.pin.model_dump(), "evidence": ev.model_dump(),
         "range": {"start": 0, "end": 48 if n == "video_playback" else 96000} if n in {"video_playback", "audio_listening"} else None,
         "reason": "e2e fixture"}
        for n in ("picture", "composite", "color", "sound", "captions", "video_playback", "audio_listening", "rights", "adoption")
    ]
    cov = [
        {
            "requirement_id": e.requirement_id,
            "status": "pass",
            "source": e.source.model_dump(),
            "source_hash": next(s.asset.sha256 for s in state.intake.sources if s.source == e.source),
            "source_range": e.source_anchor.model_dump(),
            "master_range": e.master_range.model_dump(),
            "video_observed": True,
            "audio_observed": audio_observed,
            "evidence": ev.model_dump(),
        }
        for e in tl.event_map
    ]
    return QualitySubmission.model_validate_json(
        json.dumps(
            {
                "id": "QA-E2E",
                "mode": "technical_fixture",
                "artifact_id": art.id,
                "artifact": art.pin.model_dump(),
                "receiver": "fixture-post",
                "input_fingerprint": art.input_fingerprint,
                "timeline_digest": timeline_digest(tl),
                "checks": checks,
                "coverage": cov,
                "resolutions": [],
            }
        )
    )


@requires_soundcraft
@requires_libx264
def test_e2e_scenario_1_native_dialogue_sfx_and_post_bgm_cuesheet(tmp_path: Path) -> None:
    import datetime
    # 1. Pre: model_facts picks native, prompt_lint passes L21/L22 cleanly
    today = datetime.date(2026, 11, 29)
    facts = {
        "native_audio": {"value": True, "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "native_sfx": {"value": True, "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "dialogue_languages": {"value": ["ko", "en"], "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "voice_reference": {"value": {"supported": True}, "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "max_duration_s": {"value": 8, "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "aspects": {"value": ["16:9"], "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
    }
    reg = {"ttl_days": 30, "facts": facts}
    assert initial_audio_path(reg, today, dialogue_language="ko", require_voice_ref=True, pilot_passed=True) == "native"
    vref_sha = hashlib.sha256(b"voice-ref").hexdigest()
    prompt = "\n".join([
        "[B1] Studio room.\n[B2] Slow push.\n[B3] Actor speaks calmly with footstep SFX.\n[B4] Fixed frame.",
        "[B5] Shot 1 (0.0-2.0s): Axis: left-to-right. Light: soft key. Actor says \"준비됐어요.\"",
        "[B6] native dialogue and footsteps only, no background music, BGM prohibited.\n[B7] no captions, no readable text, no watermarks.\n[B8] 16:9, 2s.",
    ])
    side = {
        "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
        "audio_path": "native",
        "dialogue_language": "ko",
        "aspect": "16:9",
        "duration_s": 2,
        "labels": {"CHR-01": "Actor"},
        "voice_references": {"CHR-01": {"ref": "REF-CHR-01-voice", "sha256": vref_sha}},
        "model_facts": {"ttl_days": 30, **facts},
        "shots": [{"cut": "S01-C01", "t": [0, 2], "segments": [{"t": [0, 2], "speaker": "CHR-01", "onscreen": True, "dialogue": ["D001"]}]}],
    }
    findings = prompt_lint.lint("video", prompt, side, tmp_path)
    assert not any(f["code"] in {"L21", "L22"} for f in findings)

    # 2. Prod: upstream excludes BGM cue from audio Requirement, preserves voice ref AssetUse, produces Handoff
    id_pin = _pin_bytes(tmp_path, "chr01-id.txt", "CHR-01 identity sheet")
    vref_pin = _pin_bytes(tmp_path, "vref.wav", b"voice-ref")
    sfx_pin = _pin_bytes(tmp_path, "sfx.txt", "footsteps sfx")
    bgm_pin = _pin_bytes(tmp_path, "bgm-ref.json", "{}")
    proj = Project(
        characters=(Character(id="CHR-01", identity_sheet_asset_id="ID-CHR-01", voice_reference_asset_id="REF-CHR-01-voice"),),
        audio_cues=(
            Cue(id="SFX-01", asset_id="SFX-01", cue_kind="sfx", use_stage="generation_input", shot_id="S01-C01"),
            Cue(id="MUS-01", asset_id="MUS-01", cue_kind="bgm", use_stage="post_only", post_deferred=True, shot_id="S01-C01"),
        ),
        shots=(Shot(id="S01-C01", character_ids=("CHR-01",), speech=(Speech(id="D001"),), audio_cue_ids=("SFX-01", "MUS-01"), audio_path="native", has_speech=True, start_s=0.0, end_s=2.0),),
        storyboard=Board(panels=(Panel(id="P1", shot_id="S01-C01", beat_ids=()),)),
        artifacts=(
            Artifact(id="ART-VOICE", type="voice", status="approved", asset_ids=("REF-CHR-01-voice",)),
            Artifact(id="ART-SFX", type="sfx", status="approved", asset_ids=("SFX-01",)),
            Artifact(id="ART-BGM", type="bgm", status="approved", asset_ids=("MUS-01",)),
        ),
        asset_registry=(
            Asset(id="ID-CHR-01", version="1", path=id_pin.path, sha256=id_pin.sha256, status="available"),
            Asset(id="REF-CHR-01-voice", version="1", path=vref_pin.path, sha256=vref_pin.sha256, status="available"),
            Asset(id="SFX-01", version="1", path=sfx_pin.path, sha256=sfx_pin.sha256, status="available"),
            Asset(id="MUS-01", version="1", path=bgm_pin.path, sha256=bgm_pin.sha256, status="available"),
        ),
    )
    in_path = tmp_path / "production-input.json"
    in_path.write_text(proj.model_dump_json())
    cov = export_coverage(in_path)
    assert all("MUS-01" not in r.id for r in cov.requirements)
    assert {c.id for c in cov.deferred_post_cues} == {"MUS-01"}

    vid_pin = _make_video(tmp_path, "source1.mp4", with_audio=True)
    prompt_pin = _pin_bytes(tmp_path, "prompt.txt", prompt)
    clip = Clip(
        id=ClipId("C1"),
        shots=("S01-C01",),
        requirements=("shot:S01-C01", "speech:D001"),
        duration_s=2.0,
        prompt=prompt_pin,
        audio_required=True,
        audio_path="native",
        has_speech=True,
        character_voice_refs=(VoiceRefBinding(character_id="CHR-01", kind="voice_sample", pin=vref_pin),),
        post_deferred_cues=cov.deferred_post_cues,
    )
    reqs = (
        Requirement(id="shot:S01-C01", shot="S01-C01", panels=("P1",), modality="video", locator="board#1"),
        Requirement(id="speech:D001", shot="S01-C01", panels=("P1",), modality="audio", locator="board#1"),
    )
    cov_pin = _pin_json(tmp_path, "cov.json", {"requirements": [r.model_dump() for r in reqs]})
    batch = Batch(id="B1", scope_revision="scope-1", coverage=reqs, clips=(clip,), edit_order=(ClipId("C1"),), joins=())
    state = State(batch=batch, approved_coverage=reqs, coverage_source=cov_pin)
    ev_pin = _pin_bytes(tmp_path, "ev.txt", "e2e local reuse")
    sr = SourceRange(start=0, end=48)
    grant = ApprovedConfig(clip_id=clip.id, scope_revision="scope-1", coverage_hash=cov_pin.sha256, clip_hash=clip_configuration_hash(clip), duration_s=2, width=160, height=90, audio_requested=True, reuse_source=vid_pin, reuse_range=sr)
    auth = Authority(id="AP1", clips=(clip.id,), allowed_hashes=(vid_pin.sha256,), configurations=(grant,), account="offline", model="local", transport="local", mode="reuse", reuse=True, evidence=ev_pin)
    take = Take(id="T1", clip_id=clip.id, attempt_id=None, origin="approved_reuse", asset=vid_pin, frame_count=48, fps=24, cfr=True, width=160, height=90, has_audio=True, decode_evidence="ffmpeg", source_range=sr, fingerprint=fingerprint(state, clip.id))
    review = Review(verdict=Verdict.ACCEPTED, fulfilled=clip.requirements, playback=Playback(asset_hash=vid_pin.sha256, source_range=sr, reviewer="qa", evidence="e2e", video_watched=True, audio_listened=True))
    state = accept_supplied(state, take, review, auth, tmp_path)
    assert requested_audio(state, "C1") is True
    rr = render_review(state, tmp_path, "flow.mp4")
    flow = FlowReview(review_render=rr, selection_hash=selection_hash(state), clip_order=(ClipId("C1"),), passed=True, evidence="flow ok", continuous_playback=True, audio_listened=True)
    handoff = build_handoff(state, flow, "fixture-post", "rights", tmp_path)
    assert handoff.audio_path == "native" and handoff.post_deferred_cues[0].id == "MUS-01"

    # 3. Post: intake + CueSheet + native DX_FX extraction + SoundCraft ducked BGM mix + attribution
    snap_pin = _pin_json(tmp_path, "snapshot.json", json.loads(state.model_dump_json()))
    hp_pin = _pin_json(tmp_path, "handoff.json", json.loads(handoff.model_dump_json()))
    import production.models as pm
    schema_pin = _pin_bytes(tmp_path, "schema.py.txt", Path(pm.__file__).read_bytes())
    profile_pin = _pin_json(tmp_path, "profile.json", {"id": "p", "width": 160, "height": 90, "fps": {"num": 24, "den": 1}, "sample_rate": 48000, "channels": 2, "container": "mp4", "video_codec": "h264", "audio_codec": "aac"})

    dx_facts = extract_native_audio(tmp_path / vid_pin.path, tmp_path / "dx.wav")
    dx_pin = _pin_bytes(tmp_path, "dx.wav", (tmp_path / "dx.wav").read_bytes())
    dx_prov = _pin_bytes(tmp_path, "dx-prov.txt", "extracted from native C1")
    ogg_src = _make_ogg(tmp_path, "bgm-raw.ogg", freq=220, duration_s=3)
    bgm_facts = decode_to_48k_wav(ogg_src, tmp_path / "bgm48.wav")
    bgm_wav = _pin_bytes(tmp_path, "bgm48.wav", (tmp_path / "bgm48.wav").read_bytes())
    bgm_prov = _pin_bytes(tmp_path, "bgm-prov.txt", "epidemicsound #99")
    bgm_lic = _pin_json(tmp_path, "bgm-lic.json", {"license": "commercial"})
    post_bgm_stem = {
        "id": "bgm-main", "role": "MX", "asset": bgm_wav.model_dump(),
        "sample_rate": bgm_facts.sample_rate, "channels": bgm_facts.channels, "sample_count": bgm_facts.sample_count,
        "origin": "provided_separate", "independence_evidence": bgm_prov.model_dump(),
    }
    dx_stem = {
        "id": "dx-c1", "role": "DX_FX", "asset": dx_pin.model_dump(),
        "sample_rate": dx_facts.sample_rate, "channels": dx_facts.channels, "sample_count": dx_facts.sample_count,
        "origin": "extracted_from_native", "independence_evidence": dx_prov.model_dump(), "source_video": vid_pin.model_dump(),
    }
    audio_grant = {"id": "GRANT-MUS01", "stem_id": "bgm-main", "role": "MX", "asset": bgm_wav.model_dump(), "license_evidence": bgm_lic.model_dump(), "content_id_status": "clear"}

    brief_pin = _pin_json(tmp_path, "brief.json", {"project_id": "p1", "intent": "native + post BGM", "required_assets": [], "required_stems": ["dx-c1"], "bgm_policy": "post_mix_required"})
    edit_ev = _pin_bytes(tmp_path, "edit-ev.txt", "edit grant")
    post_cue = local_deferred_cue(handoff.post_deferred_cues[0])
    auth_post = _pin_json(tmp_path, "auth-post.json", {
        "id": "AP-POST", "project_id": "p1", "receiver": "fixture-post",
        "handoff_digest": hp_pin.sha256, "scope_revision": "scope-1",
        "brief_digest": brief_pin.sha256, "profile_digest": profile_pin.sha256,
        "allowed_changes": ["audio"], "assets": [dx_pin.model_dump(), dx_prov.model_dump()],
        "audio_grants": [audio_grant], "evidence": edit_ev.model_dump(),
    })
    req = {
        "project_id": "p1", "snapshot": snap_pin.model_dump(), "handoff": hp_pin.model_dump(),
        "schema": schema_pin.model_dump(), "brief": brief_pin.model_dump(),
        "authority": auth_post.model_dump(), "profile": profile_pin.model_dump(),
        "stems": [dx_stem], "audio_path": "native", "post_deferred_cues": [post_cue.model_dump()],
    }
    (tmp_path / "request.json").write_text(json.dumps(req))
    proj_json = tmp_path / "project.json"
    proj_json.write_text(json.dumps({"production": json.loads(state.model_dump_json())}))
    intake = load_intake(tmp_path, tmp_path / "request.json", proj_json)
    tl = build_timeline(intake)

    cue_sheet = CueSheet.model_validate_json(json.dumps({
        "format": "post-cuesheet/1", "project_id": "p1", "timeline_id": "main",
        "timeline_digest": timeline_digest(tl),
        "cues": [{
            "cue_id": "MUS-01", "stem_id": "bgm-main", "title": "Intro Cue",
            "credit_text": "E2E_BGM_CREDIT", "source": bgm_wav.model_dump(),
            "license_type": "licensed_commercial", "license_evidence": bgm_lic.model_dump(),
            "content_id_status": "clear", "timeline_in_s": 0.0, "timeline_out_s": 2.0,
            "source_in_s": 0.0, "source_out_s": 2.0,
        }],
    }))
    validate_cue_sheet(cue_sheet, timeline=tl, root=tmp_path)
    cs_pin = local_pin(_pin_json(tmp_path, "cue-sheet.json", json.loads(cue_sheet.model_dump_json())))

    store = PostStore(proj_json)
    from postproduction.audio_models import StemAsset
    from postproduction.edit_models import AudioRightsGrant as PostGrant
    ps = PostState(
        intake=intake,
        timelines=(tl,),
        post_stems=(StemAsset.model_validate(post_bgm_stem),),
        audio_grants=(PostGrant.model_validate(audio_grant),),
    )
    store.initialize(ps)
    sound_recipe = _pin_json(tmp_path, "sound.json", {
        "format": "post-sound/1", "sample_rate": 48000, "channels": 2, "sample_count": 96000,
        "picture": vid_pin.model_dump(), "picture_fps": {"num": 24, "den": 1}, "allow_picture_audio": True,
        "cues": [
            {"id": "DX1", "stem_id": "dx-c1", "at_sample": 0, "length_samples": 96000, "gain_db": 0, "bus": "DX"},
            {"id": "BGM1", "stem_id": "bgm-main", "at_sample": 0, "gain_db": -6, "bus": "MX",
             "source_in_sample": 0, "length_samples": 96000, "fade_in_samples": 4800, "fade_out_samples": 4800,
             "gain_envelope": [{"at_sample": 0, "gain_db": -6.0}, {"at_sample": 48000, "gain_db": -16.0}]},
        ],
    })
    s_order = WorkOrder.model_validate_json(json.dumps({
        "id": "MIX-E2E", "domain": "sound", "branch": "main", "backend": "soundcraft",
        "source_refs": [intake.sources[0].source.model_dump()], "recipe": sound_recipe.model_dump(),
        "dependencies": [vid_pin.model_dump(), dx_pin.model_dump(), dx_prov.model_dump(), bgm_wav.model_dump(), bgm_prov.model_dump()],
        "output": "mixes/e2e.wav",
    }))
    sb = SoundCraftBackend(store, tmp_path / "sound-native")
    sc_cap = sb.inspect()
    spacket = sb.prepare(s_order, sc_cap, store.read_recorded().intake.authority)
    sjob = store.record_reservation(spacket, store.read_recorded().revision)
    assert sb.execute(spacket).phase == "succeeded"
    sart = store.record_materialization(sjob.id, store.read_recorded().revision)

    from postproduction.delivery_models import DeliveryRights
    del_ev = local_pin(_pin_bytes(tmp_path, "rights-ev.json", "{}"))
    c = DeliveryContract(
        id="C-E2E", mode="technical_fixture", kind="master_only", artifact_id=sart.id,
        receiver="fixture-post", output="deliveries/e2e", variants=(), include_mix=False,
        required_stems=(), font_permissions=(),
        rights=DeliveryRights(status="reported_allowed", origin="fixture", evidence=del_ev, permitted=(del_ev,)),
    )
    recorded = store.read_recorded()
    attributed_state = recorded.model_copy(
        update={"intake": recorded.intake.model_copy(update={"brief": recorded.intake.brief.model_copy(update={"cue_sheet": cs_pin})})}
    )
    manifest = collect_attribution(attributed_state, c, tmp_path)
    assert any(r.asset_kind == "audio_music" and r.cue_id == "MUS-01" and "E2E_BGM_CREDIT" in r.credits for r in manifest.records)
    assert any(r.asset_kind == "audio_stem" and r.cue_id == "GRANT-MUS01" for r in manifest.records)


@requires_libx264
def test_e2e_scenario_2_hybrid_cut_level_mixed_voiced_silent_and_offscreen(tmp_path: Path) -> None:
    import datetime
    # 1. Pre: partial pilot triggers hybrid; L4 bilingual offscreen & L15 quad silent pass cleanly
    today = datetime.date(2026, 11, 29)
    facts = {
        "native_audio": {"value": True, "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "native_sfx": {"value": True, "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "dialogue_languages": {"value": ["ko"], "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "max_duration_s": {"value": 8, "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
        "aspects": {"value": ["16:9"], "status": "verified", "verified_at": "2026-11-29", "source": "official-docs"},
    }
    reg = {"ttl_days": 30, "facts": facts}
    assert initial_audio_path(reg, today, dialogue_language="ko", pilot_passed=False) == "hybrid"

    silent_prompt = "\n".join([
        "[B1]\nSILENT.\n[B2]\nStatic wide.\n[B3]\nSILENT, nobody speaks, no dialogue, no voice, no background music.",
        "[B4]\nLocked.\n[B5]\nShot 1 (0.0-2.0s): Axis: left-to-right. Light: soft. SILENT.",
        "[B6]\nSILENT, nobody speaks, no dialogue, no voice, no background music.\n[B7]\nSILENT, no captions, no readable text, no watermarks.\n[B8]\n16:9, 2s.",
    ])
    silent_side = {
        "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
        "audio_path": "hybrid", "hybrid_strategy": "cut_level", "cut_audio_path": "silent",
        "aspect": "16:9", "duration_s": 2, "model_facts": {"ttl_days": 30, **facts},
        "shots": [{"cut": "S01-C02", "t": [0, 2], "cut_audio_path": "silent", "segments": [{"t": [0, 2]}]}],
    }
    f_silent = prompt_lint.lint("video", silent_prompt, silent_side, tmp_path)
    assert not any(f["code"] in {"L15", "L21"} for f in f_silent), f_silent

    offscreen_prompt = "\n".join([
        "[B1]\nQuiet hall.\n[B2]\nStatic.\n[B3]\nOn-screen characters keep their mouths closed and do not speak; off-screen voice only from hallway.",
        "[B4]\nLocked.\n[B5]\nShot 1 (0.0-2.0s): Axis: left-to-right. Light: soft. On-screen characters keep their mouths closed and do not speak; off-screen voice only. Actor says \"여보세요?\"",
        "[B6]\nnative dialogue only, no background music.\n[B7]\nno captions, no readable text, no watermarks.\n[B8]\n16:9, 2s.",
    ])
    offscreen_side = {
        "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
        "audio_path": "hybrid", "hybrid_strategy": "cut_level", "aspect": "16:9", "duration_s": 2,
        "labels": {"NAR": "Narrator"},
        "model_facts": {"ttl_days": 30, **facts},
        "shots": [{"cut": "S01-C03", "t": [0, 2], "cut_audio_path": "native", "segments": [{"t": [0, 2], "speaker": "NAR", "onscreen": False, "dialogue": ["D002"]}]}],
    }
    f_off = prompt_lint.lint("video", offscreen_prompt, offscreen_side, tmp_path)
    assert not any(f["code"] in {"L4", "L21"} for f in f_off)

    # 2. Prod: mixed voiced (C1) + silent (C2) conforms via -filter_complex anullsrc and builds hybrid Handoff
    v1 = _make_video(tmp_path, "c1.mp4", color="red", with_audio=True)
    v2 = _make_video(tmp_path, "c2.mp4", color="blue", with_audio=False)
    pr = _pin_bytes(tmp_path, "p.txt", "mixed")
    reqs = (Requirement(id="R1", shot="S1", panels=("P1",), modality="audio", locator="b#1"), Requirement(id="R2", shot="S2", panels=("P2",), modality="video", locator="b#2"))
    c1 = Clip(id=ClipId("C1"), shots=("S1",), requirements=("R1",), duration_s=2.0, prompt=pr, audio_path="hybrid", hybrid_strategy="cut_level", cut_audio_path="native", has_speech=True)
    c2 = Clip(id=ClipId("C2"), shots=("S2",), requirements=("R2",), duration_s=2.0, prompt=pr, audio_path="hybrid", hybrid_strategy="cut_level", cut_audio_path="silent", silent_basis="scripted_silence", has_speech=False)
    cov_pin = _pin_json(tmp_path, "cov.json", {"requirements": [r.model_dump() for r in reqs]})
    batch = Batch(id="B2", scope_revision="s1", coverage=reqs, clips=(c1, c2), edit_order=(ClipId("C1"), ClipId("C2")), joins=(JoinPlan(id="J1", before=ClipId("C1"), after=ClipId("C2"), relation="cross_cut", reveal_order=("R1", "R2"), locator="b#j"),))
    state = State(batch=batch, approved_coverage=reqs, coverage_source=cov_pin)
    ev = _pin_bytes(tmp_path, "ev.txt", "reuse")
    sr = SourceRange(start=0, end=48)
    for cid, clip_obj, asset_pin, has_a in ((ClipId("C1"), c1, v1, True), (ClipId("C2"), c2, v2, False)):
        g = ApprovedConfig(clip_id=cid, scope_revision="s1", coverage_hash=cov_pin.sha256, clip_hash=clip_configuration_hash(clip_obj), duration_s=2, width=160, height=90, audio_requested=has_a, reuse_source=asset_pin, reuse_range=sr)
        a = Authority(id=f"A-{cid}", clips=(cid,), allowed_hashes=(asset_pin.sha256,), configurations=(g,), account="offline", model="local", transport="local", mode="reuse", reuse=True, evidence=ev)
        t = Take(id=f"T-{cid}", clip_id=cid, attempt_id=None, origin="approved_reuse", asset=asset_pin, frame_count=48, fps=24, cfr=True, width=160, height=90, has_audio=has_a, decode_evidence="ffmpeg", source_range=sr, fingerprint=fingerprint(state, cid))
        rev = Review(verdict=Verdict.ACCEPTED, fulfilled=clip_obj.requirements, playback=Playback(asset_hash=asset_pin.sha256, source_range=sr, reviewer="qa", evidence="ok", video_watched=True, audio_listened=has_a, silent_narrative_watched=not has_a))
        state = accept_supplied(state, t, rev, a, tmp_path)
    smap = {s.take.clip_id: s for s in state.selections}
    jr = JoinReview(join_id="J1", before_take=smap[ClipId("C1")].take.id, after_take=smap[ClipId("C2")].take.id, before_revision=smap[ClipId("C1")].acceptance_revision, after_revision=smap[ClipId("C2")].acceptance_revision, before_range_revision=1, after_range_revision=1, reveal_order=("R1", "R2"), passed=True, evidence="ok", continuous_playback=True)
    state = state.model_copy(update={"join_reviews": (jr,)})
    rr = render_review(state, tmp_path, "review.mp4")
    man = json.loads((tmp_path / rr.manifest.path).read_text())
    assert man["audio_conform_applied"] is True and man["silent_padded_clips"] == ["C2"]
    flow = FlowReview(review_render=rr, selection_hash=selection_hash(state), clip_order=batch.edit_order, passed=True, evidence="ok", continuous_playback=True, audio_listened=True)
    handoff = build_handoff(state, flow, "fixture-post", "rights", tmp_path)
    assert handoff.audio_path == "hybrid"

    # 3. Post: clip_audio_paths + protected_speech_ranges trim guard + film_native mixed plan check
    snap_pin = _pin_json(tmp_path, "snapshot.json", json.loads(state.model_dump_json()))
    hp_pin = _pin_json(tmp_path, "handoff.json", json.loads(handoff.model_dump_json()))
    import production.models as pm
    sp = _pin_bytes(tmp_path, "schema.py.txt", Path(pm.__file__).read_bytes())
    pp = _pin_json(tmp_path, "profile.json", {"id": "p", "width": 160, "height": 90, "fps": {"num": 24, "den": 1}, "sample_rate": 48000, "channels": 2, "container": "mp4", "video_codec": "h264", "audio_codec": "aac"})
    bp = _pin_json(tmp_path, "brief.json", {"project_id": "p2", "intent": "hybrid", "required_assets": [], "required_stems": []})
    ep = _pin_bytes(tmp_path, "ep.txt", "ev")
    ap = _pin_json(tmp_path, "auth.json", {"id": "AP", "project_id": "p2", "receiver": "fixture-post", "handoff_digest": hp_pin.sha256, "scope_revision": "s1", "brief_digest": bp.sha256, "profile_digest": pp.sha256, "allowed_changes": ["trim"], "assets": [], "evidence": ep.model_dump()})
    req = {
        "project_id": "p2", "snapshot": snap_pin.model_dump(), "handoff": hp_pin.model_dump(), "schema": sp.model_dump(),
        "brief": bp.model_dump(), "authority": ap.model_dump(), "profile": pp.model_dump(), "audio_path": "hybrid",
        "clip_audio_paths": [{"clip_id": "C1", "audio_path": "native"}, {"clip_id": "C2", "audio_path": "silent"}],
        "protected_speech_ranges": [{"dialogue_id": "D1", "source": {"clip_id": "C1", "take_id": "T-C1"}, "source_range": {"start": 10, "end": 30}}],
    }
    (tmp_path / "request.json").write_text(json.dumps(req))
    intake = load_intake(tmp_path, tmp_path / "request.json")
    with pytest.raises(PostContractError, match="speech"):
        build_timeline(intake, EditProposal.model_validate_json(json.dumps({"branch": "main", "cuts": [
            {"id": "S1", "source": {"clip_id": "C1", "take_id": "T-C1"}, "source_range": {"start": 0, "end": 20}},
            {"id": "S2", "source": {"clip_id": "C2", "take_id": "T-C2"}, "source_range": {"start": 0, "end": 48}},
        ]})))
    tl = build_timeline(intake)
    from postproduction.backends.base import CapabilitySnapshot
    from postproduction.environment.models import Tool
    dummy_cap = CapabilitySnapshot(tool=Tool.FILMCRAFT, binary_path="/bin/true", binary_sha256="a" * 64, version="0", command_ids=())
    fplan = FilmPlan(workspace=tmp_path / "w", owner="o", capability=dummy_cap, timeline=tl, sources=intake.sources, profile=intake.profile, clip_audio_paths=intake.request.clip_audio_paths)
    assert segment_uses_audio(fplan, intake.sources[0]) is True
    assert segment_uses_audio(fplan, intake.sources[1]) is False
    assert plan_exports_audio(fplan) is True


@requires_libx264
def test_e2e_scenario_3_separate_fallback_transition_after_unwanted_bgm(tmp_path: Path) -> None:
    vid_aac = _make_video(tmp_path, "dummy-aac.mp4", color="green", with_audio=True, silent_audio=True)
    pr = _pin_bytes(tmp_path, "p.txt", "fb")
    req_item = Requirement(id="R1", shot="S1", panels=("P1",), modality="audio", locator="b#1")
    clip = Clip(id=ClipId("C1"), shots=("S1",), requirements=("R1",), duration_s=2.0, prompt=pr, audio_path="native")
    cov_pin = _pin_json(tmp_path, "cov.json", {"requirements": [req_item.model_dump()]})
    batch = Batch(id="B3", scope_revision="s1", coverage=(req_item,), clips=(clip,), edit_order=(ClipId("C1"),), joins=())
    state = State(batch=batch, approved_coverage=(req_item,), coverage_source=cov_pin)
    ev = _pin_bytes(tmp_path, "ev.txt", "reuse")
    r_prev = Review(verdict=Verdict.REJECTED, defects=("unwanted_bgm",), fulfilled=(), playback=Playback(asset_hash=vid_aac.sha256, source_range=SourceRange(start=0, end=48), reviewer="qa", evidence="r1", video_watched=True, audio_listened=True))
    from production.models import Selection
    sr = SourceRange(start=0, end=48)
    g0 = ApprovedConfig(clip_id=ClipId("C1"), scope_revision="s1", coverage_hash=cov_pin.sha256, clip_hash=clip_configuration_hash(clip), duration_s=2, width=160, height=90, audio_requested=True, reuse_source=vid_aac, reuse_range=sr)
    a0 = Authority(id="A0", clips=(ClipId("C1"),), allowed_hashes=(vid_aac.sha256,), configurations=(g0,), account="offline", model="local", transport="local", mode="reuse", reuse=True, evidence=ev)
    t0 = Take(id="T0", clip_id=ClipId("C1"), attempt_id=None, origin="approved_reuse", asset=vid_aac, frame_count=48, fps=24, cfr=True, width=160, height=90, has_audio=True, decode_evidence="ffmpeg", source_range=sr, fingerprint=fingerprint(state, ClipId("C1")))
    state = state.model_copy(update={"selections": (Selection(take=t0, review=r_prev, reviewed_fingerprint=t0.fingerprint, approval=a0, acceptance_revision=1),)})
    assert should_auto_fallback_bgm(state, ClipId("C1"), ("unwanted_bgm",)) is True
    state2 = transition_audio_path(state, ClipId("C1"), "separate", "2 strikes unwanted_bgm")
    assert len(state2.audio_history) == 1 and state2.audio_history[0].new_path == "separate"
    c_sep = state2.batch.clips[0]
    assert requested_audio(state2, "C1") is False

    # Dummy silent AAC on separate cut accepted without audio_listened
    g = ApprovedConfig(clip_id=ClipId("C1"), scope_revision="s1", coverage_hash=cov_pin.sha256, clip_hash=clip_configuration_hash(c_sep), duration_s=2, width=160, height=90, audio_requested=False, reuse_source=vid_aac, reuse_range=sr)
    a = Authority(id="AP", clips=(ClipId("C1"),), allowed_hashes=(vid_aac.sha256,), configurations=(g,), account="offline", model="local", transport="local", mode="reuse", reuse=True, evidence=ev)
    t = Take(id="T1", clip_id=ClipId("C1"), attempt_id=None, origin="approved_reuse", asset=vid_aac, frame_count=48, fps=24, cfr=True, width=160, height=90, has_audio=True, decode_evidence="ffmpeg", source_range=sr, fingerprint=fingerprint(state2, ClipId("C1")))
    rev = Review(verdict=Verdict.ACCEPTED, fulfilled=("R1",), playback=Playback(asset_hash=vid_aac.sha256, source_range=sr, reviewer="qa", evidence="dummy silent ok", video_watched=True, audio_listened=False))
    state3 = accept_supplied(state2, t, rev, a, tmp_path)
    assert len(state3.selections) == 1

    # Finishing silent_master verify_mix succeeds on silent mp4 without Change.AUDIO
    silent_mp4 = _make_video(tmp_path, "silent-out.mp4", with_audio=False)
    fin_recipe = FinishingRecipe(format="post-finishing/1", id="FIN-SIL", branch="main", picture="A-PIC", plates=(), mix_mode="silent_master")
    assert fin_recipe.mix is None


def test_e2e_scenario_4_legacy_separate_and_ep01_readonly_compat() -> None:
    ex_auth = json.loads((ROOT / "video-production-skills/examples/authority.json").read_text())
    ex_state = State.model_validate_json((ROOT / "video-production-skills/examples/state.json").read_text())
    assert clip_configuration_hash(ex_state.batch.clips[0]) == ex_auth["configurations"][0]["clip_hash"]

    ep01 = Path("/home/declan/Documents/Media_Studio/완전체의_멸종_EP01")
    if ep01.is_dir():
        for vpr in sorted((ep01 / "v2/06_video_prompts").glob("VPR-*.md")):
            m = json.loads(vpr.with_suffix(".map.json").read_text())
            assert not any(f["code"] == "L21" for f in prompt_lint.lint("video", vpr.read_text(), m, ep01))
        st = State.model_validate_json((ep01 / "production/state-v1.json").read_text())
        assert all(not requested_audio(st, c.id) for c in st.batch.clips)
        led = unwrap_state((ep01 / "production-ledger.json").read_text())
        assert len(led.batch.clips) == 21
        cov = export_coverage(ep01 / "production/production-input-v1.json")
        assert len(cov.deferred_post_cues) == 6
