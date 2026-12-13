"""DES-60 P5: a compiled PV-<cut> clip goes through production take -> selection -> handoff and is admitted by post intake,
in one test, next to an ordinary GEN clip (closes the 'verified in two halves' limit)."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "video-postproduction-skills"), str(_ROOT / "video-postproduction-skills" / "tests")]

from test_previs_e2e_vertical_slice import CUT, slice_project, _run  # noqa: E402,F401
from test_previs_e2e_vertical_slice import (  # noqa: E402
    FakeAdapter, Fake, Ledger, add_join_columns, apply_previs_plan, clean_batch, compile_state, freeze_gmf, lay_out,
    project, project_pre_to_pro, shot,
)
from production.approval import clip_configuration_hash, requested_audio  # noqa: E402
from production.contracts import fingerprint  # noqa: E402
from production.handoff import build_handoff, selection_hash  # noqa: E402
from production.models import (  # noqa: E402
    ApprovedConfig, Authority, FlowReview, JoinReview, Pin, Playback, Review, Verdict, SourceRange, Take,
)
from production.quality import accept_supplied  # noqa: E402
from production.render import RenderManifest, render_review, slices  # noqa: E402
from support import json_pin, pin  # noqa: E402


def _compiled_state(project):
    apply_previs_plan.apply(project, write=True)
    host, fake = FakeAdapter(), Fake()
    assert _run(project, "plate", fake, host)["status"] == "ok" and _run(project, "bundle", fake, host)["status"] == "ok"
    cd = project / "04_board/previs" / CUT
    Ledger.load(project).register(f"REF-{CUT}-plate", next(cd.glob("plate_*.mp4")), 1, [])
    add_join_columns(project, relation="time_elision", start="panel")
    code, result = project_pre_to_pro.project_pre_to_pro(project, force=True)
    assert code == 0, result
    freeze_gmf(project, lay_out(project, [("GEN-02", [shot("S01-C02", 0, 2)], False, ())]), batch_check=clean_batch)
    return compile_state(project)


def _source(root, name, seconds, color):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={color}:s=160x90:r=24:d={seconds}", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(root / name)], check=True, capture_output=True, timeout=60)
    return pin(root, name)


def test_compiled_previs_clip_reaches_post_intake_through_production_handoff(slice_project):
    root = slice_project
    state = _compiled_state(root)
    assert [c.id for c in state.batch.clips] == [f"PV-{CUT}", "GEN-02"]
    evidence = pin(root, "reuse-approval.txt", "fixture: explicit local reuse of exact files/ranges, not generation authority")
    for clip, color in zip(state.batch.clips, ("red", "green")):
        asset = _source(root, f"src-{clip.id}.mp4", int(clip.duration_s), color)
        frames = int(clip.duration_s) * 24
        sr = SourceRange(start=0, end=frames)
        grant = ApprovedConfig(clip_id=clip.id, scope_revision=state.batch.scope_revision, coverage_hash=state.coverage_source.sha256,
                               clip_hash=clip_configuration_hash(clip), duration_s=clip.duration_s, width=160, height=90,
                               audio_requested=requested_audio(state, clip.id), reuse_source=asset, reuse_range=sr)
        auth = Authority(id=f"AP-{clip.id}", clips=(clip.id,), allowed_hashes=(asset.sha256,), configurations=(grant,), account="offline",
                         model="supplied", transport="local", mode="reuse", reuse=True, evidence=evidence)
        take = Take(id=f"T-{clip.id}", clip_id=clip.id, attempt_id=None, origin="approved_reuse", asset=asset, frame_count=frames, fps=24,
                    cfr=True, width=160, height=90, has_audio=False, decode_evidence="real ffmpeg source", source_range=sr,
                    fingerprint=fingerprint(state, clip.id))
        review = Review(verdict=Verdict.ACCEPTED, fulfilled=clip.requirements,
                        playback=Playback(asset_hash=asset.sha256, source_range=sr, reviewer="fixture", evidence="reported fixture review",
                                          video_watched=True, audio_listened=False))
        state = accept_supplied(state, take, review, auth, root)
    selected = {s.take.clip_id: s for s in state.selections}
    reports = tuple(JoinReview(join_id=j.id, before_take=selected[j.before].take.id, after_take=selected[j.after].take.id,
                               before_revision=selected[j.before].acceptance_revision, after_revision=selected[j.after].acceptance_revision,
                               before_range_revision=1, after_range_revision=1, reveal_order=j.reveal_order, passed=True,
                               evidence="reported boundary QA", continuous_playback=True) for j in state.batch.joins)
    state = state.model_copy(update={"join_reviews": reports})
    rendered = render_review(state, root, "review-only.mp4")
    flow = FlowReview(review_render=rendered, selection_hash=selection_hash(state), clip_order=state.batch.edit_order, passed=True,
                      evidence="reported flow", continuous_playback=True, audio_listened=False)
    handoff = build_handoff(state, flow, "fixture-post", "fixture rights", root)
    assert [s.take.clip_id for s in handoff.selections] == [f"PV-{CUT}", "GEN-02"]          # the previs clip is in the handoff
    snapshot = pin(root, "snapshot.json", state.model_dump_json())
    hp = pin(root, "handoff.json", handoff.model_dump_json())
    schema = pin(root, "upstream-schema.py.txt", (_ROOT / "video-production-skills/production/models.py").read_bytes())
    profile = json_pin(root, "profile.json", {"id": "m", "width": 160, "height": 90, "fps": {"num": 24, "den": 1}, "sample_rate": 48000,
                                              "channels": 2, "container": "mp4", "video_codec": "h264", "audio_codec": "aac"})
    brief = json_pin(root, "brief.json", {"project_id": "p", "intent": "keep approved events", "required_assets": [], "required_stems": []})
    grant = pin(root, "edit-grant.txt", "fixture only")
    auth = json_pin(root, "edit-authority.json", {"id": "AP-POST", "project_id": "p", "receiver": "fixture-post", "handoff_digest": hp.sha256,
                                                  "scope_revision": state.batch.scope_revision, "brief_digest": brief.sha256,
                                                  "profile_digest": profile.sha256, "allowed_changes": [], "evidence": grant.model_dump()})
    (root / "request.json").write_text(json.dumps({"project_id": "p", "snapshot": snapshot.model_dump(), "handoff": hp.model_dump(),
                                                   "schema": schema.model_dump(), "brief": brief.model_dump(), "authority": auth.model_dump(),
                                                   "profile": profile.model_dump(), "upstream": [], "anchors": [],
                                                   "audio_path": handoff.audio_path,
                                                   "clip_audio_paths": [c.model_dump() for c in handoff.clip_audio_paths],
                                                   "post_deferred_cues": [c.model_dump(mode="json") for c in handoff.post_deferred_cues]}))
    from postproduction.intake import load_intake
    intake = load_intake(root, root / "request.json")
    assert [s.source.clip_id for s in intake.sources] == [f"PV-{CUT}", "GEN-02"]
    previs = next(c for c in intake.snapshot.batch.clips if c.id == f"PV-{CUT}")
    assert previs.provider_params["generation_mode"] == "video_edit" and "speech:D001" in previs.requirements
