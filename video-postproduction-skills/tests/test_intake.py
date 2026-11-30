"""Actual upstream handoff/currentness and physically decoded source admission."""
import json
import shutil
import pytest
from conftest import require
from support import fixture,update_request


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    path=tmp_path_factory.mktemp("intake-source")
    fixture(path)
    return path


@pytest.fixture
def bundle(tmp_path,built):
    shutil.copytree(built,tmp_path,dirs_exist_ok=True)
    return tmp_path,json.loads((tmp_path/"request.json").read_text())


def load(root):
    return require("intake","load_intake")(root,root/"request.json")


def test_intake_when_real_local_sources_and_actual_production_handoff_match(bundle):
    root,request=bundle
    value=load(root)
    assert len(value.sources)==3
    assert value.sources[0].rate.num==24
    assert value.sources[0].frame_count==48
    assert value.handoff.handles == (("C1",0,0),("C2",0,0),("C3",0,0))
    assert value.snapshot.approved_coverage==value.snapshot.batch.coverage
    assert value.request.handoff.sha256==request["handoff"]["sha256"]


@pytest.mark.parametrize("key",["snapshot","handoff","schema","brief","authority","profile"])
def test_intake_when_required_physical_input_drifts(bundle,key):
    root,request=bundle
    (root/request[key]["path"]).write_text("changed")
    with pytest.raises(require("errors","ContractError")):
        load(root)


@pytest.mark.parametrize("mutation",["invalid","missing_source","approval","stale_review","scope","handles","missing_rough","missing_stem","schema","malformed"])
def test_intake_when_source_or_contract_cannot_be_adopted(bundle,mutation):
    root,request=bundle
    state=json.loads((root/"snapshot.json").read_text())
    if mutation=="missing_source":
        (root/"source1.mp4").unlink()
    elif mutation=="approval":
        (root/"reuse-approval.txt").write_text("replacement")
    elif mutation=="missing_rough":
        (root/"review-only.mp4").unlink()
    elif mutation=="missing_stem":
        brief=json.loads((root/"brief.json").read_text());brief["required_stems"]=["clean-dialogue"]
        update_request(root,request,"brief","brief.json",brief)
    elif mutation=="schema":
        update_request(root,request,"schema","upstream-schema.py.txt",{"not":"the active schema"})
    elif mutation=="malformed":
        update_request(root,request,"snapshot","snapshot.json",{"batch":"wrong"})
    elif mutation=="handles":
        handoff=json.loads((root/"handoff.json").read_text());handoff["handles"][0][1]=1
        update_request(root,request,"handoff","handoff.json",handoff)
    else:
        match mutation:
            case "invalid":state["selections"][0]["valid"]=False
            case "stale_review":state["selections"][0]["reviewed_fingerprint"]="a"*64
            case "scope":state["batch"]["scope_revision"]="unapproved-scope"
        update_request(root,request,"snapshot","snapshot.json",state)
    with pytest.raises(require("errors","ContractError")):
        load(root)


def test_intake_when_strict_record_is_serialized_and_reloaded(bundle):
    root,request=bundle
    value=load(root)
    restored=require("intake_models","PostIntake").model_validate_json(value.model_dump_json())
    assert restored==value
    assert restored.request.schema_pin.sha256==request["schema"]["sha256"]


def test_intake_when_namespace_snapshot_has_other_owners_fields(bundle):
    root,request=bundle
    original=json.loads((root/"snapshot.json").read_text())
    update_request(root,request,"snapshot","snapshot.json",{"production":original,"foreign":{"owner":"other-terminal"}})
    before=(root/"snapshot.json").read_bytes()
    value=load(root)
    assert value.snapshot.batch.id=="B1"
    assert (root/"snapshot.json").read_bytes()==before


def test_intake_when_request_parent_is_an_internal_symlink(bundle):
    root,request=bundle
    folder=root/"nested";folder.mkdir()
    shutil.copyfile(root/"request.json",folder/"request.json")
    (root/"alias").symlink_to(folder,target_is_directory=True)
    with pytest.raises(require("errors","ContractError")):
        require("intake","load_intake")(root,root/"alias/request.json")


def test_intake_when_mutable_ledger_is_proposed_as_snapshot(bundle):
    root,request=bundle
    with pytest.raises(require("errors","ContractError"),match="snapshot"):
        require("intake","load_intake")(root,root/"request.json",root/"snapshot.json")


def test_intake_when_source_is_a_symlink_even_with_matching_hash(bundle,tmp_path_factory):
    root,request=bundle
    outside=tmp_path_factory.mktemp("external-source")/"source.mp4"
    shutil.copyfile(root/"source1.mp4",outside)
    (root/"source1.mp4").unlink();(root/"source1.mp4").symlink_to(outside)
    with pytest.raises(require("errors","ContractError")):
        load(root)


def test_intake_accepts_frozen_clip_audio_paths_and_local_pin_deferred_cues(bundle):
    from pydantic import ValidationError
    from production.approval import clip_configuration_hash
    from production.contracts import fingerprint
    from production.handoff import build_handoff, selection_hash
    from production.models import (
        ApprovedConfig, Authority, Batch, Clip, ClipId, DeferredCue as ProductionDeferredCue,
        FlowReview, JoinReview, Playback, Review, SourceRange, State as ProductionState, Take, Verdict,
    )
    from production.quality import accept_supplied
    from production.render import RenderManifest, render_review, slices
    from audio_support import stem
    from support import json_pin, modify_authority, pin

    root, request = bundle
    local_deferred = require("admission", "local_deferred_cue")
    intake_mod = require("intake_models", "IntakeRequest")
    clip_entry_cls = require("intake_models", "ClipAudioPathEntry")
    state_cls = require("state_models", "PostState")

    cue_ref = json_pin(root, "bgm-cue-ref.json", {"cue": "MUS-01"})
    prod_cue = ProductionDeferredCue(id="MUS-01", cue_kind="bgm", use_stage="post_only", pin=cue_ref, shot_id="SH1")
    post_cue = local_deferred(prod_cue)
    assert post_cue.pin is not None and post_cue.pin.sha256 == cue_ref.sha256

    post_stem = stem(root, "post-bgm", role="MX")
    grant_ev = pin(root, "bgm-grant.txt", "post-sourced BGM license receipt")
    audio_grant = {
        "id": "GRANT-BGM-1",
        "stem_id": "post-bgm",
        "role": "MX",
        "asset": post_stem["asset"],
        "license_evidence": grant_ev.model_dump(),
        "content_id_status": "clear",
    }

    old_snap = ProductionState.model_validate_json((root / "snapshot.json").read_text())
    cov_pin = old_snap.coverage_source
    evidence = old_snap.selections[0].approval.evidence
    new_clips = tuple(
        c.model_copy(
            update={
                "audio_path": "separate",
                "cut_audio_path": "silent" if c.id == "C1" else "separate",
                "silent_basis": "scripted_silence" if c.id == "C1" else None,
                "post_deferred_cues": (prod_cue,) if c.id == "C1" else (),
            }
        )
        for c in old_snap.batch.clips
    )
    new_batch = old_snap.batch.model_copy(update={"clips": new_clips})
    snap_model = ProductionState(batch=new_batch, approved_coverage=old_snap.approved_coverage, coverage_source=cov_pin)
    for i, clip in enumerate(new_clips, 1):
        asset = pin(root, f"source{i}.mp4")
        sr = SourceRange(start=0, end=48)
        grant = ApprovedConfig(
            clip_id=clip.id,
            scope_revision="scope-1",
            coverage_hash=cov_pin.sha256,
            clip_hash=clip_configuration_hash(clip),
            duration_s=2,
            width=160,
            height=90,
            audio_requested=False,
            reuse_source=asset,
            reuse_range=sr,
        )
        auth = Authority(
            id=f"AP{i}-SILENT",
            clips=(clip.id,),
            allowed_hashes=(asset.sha256,),
            configurations=(grant,),
            account="offline",
            model="supplied",
            transport="local",
            mode="reuse",
            reuse=True,
            evidence=evidence,
        )
        take = Take(
            id=f"T{i}",
            clip_id=clip.id,
            attempt_id=None,
            origin="approved_reuse",
            asset=asset,
            frame_count=48,
            fps=24,
            cfr=True,
            width=160,
            height=90,
            has_audio=False,
            decode_evidence="synthetic real ffmpeg source",
            source_range=sr,
            fingerprint=fingerprint(snap_model, clip.id),
        )
        review = Review(
            verdict=Verdict.ACCEPTED,
            fulfilled=clip.requirements,
            playback=Playback(
                asset_hash=asset.sha256,
                source_range=sr,
                reviewer="synthetic-fixture",
                evidence="reported fixture semantics",
                video_watched=True,
                audio_listened=False,
                silent_narrative_watched=(clip.cut_audio_path == "silent"),
            ),
        )
        snap_model = accept_supplied(snap_model, take, review, auth, root)

    selected = {s.take.clip_id: s for s in snap_model.selections}
    joins = tuple(
        JoinReview(
            join_id=j.id,
            before_take=selected[j.before].take.id,
            after_take=selected[j.after].take.id,
            before_revision=selected[j.before].acceptance_revision,
            after_revision=selected[j.after].acceptance_revision,
            before_range_revision=1,
            after_range_revision=1,
            reveal_order=j.reveal_order,
            passed=True,
            evidence="synthetic reported boundary QA",
            continuous_playback=True,
        )
        for j in new_batch.joins
    )
    snap_model = snap_model.model_copy(update={"join_reviews": joins})
    rendered = render_review(snap_model, root, "review-only-silent.mp4")
    flow = FlowReview(
        review_render=rendered,
        selection_hash=selection_hash(snap_model),
        clip_order=new_batch.edit_order,
        passed=True,
        evidence="synthetic reported flow",
        continuous_playback=True,
        audio_listened=False,
    )
    rebuilt_handoff = build_handoff(snap_model, flow, "fixture-post", "fixture rights", root)
    update_request(root, request, "snapshot", "snapshot.json", json.loads(snap_model.model_dump_json()))
    update_request(root, request, "handoff", "handoff.json", json.loads(rebuilt_handoff.model_dump_json()))

    authority = json.loads((root / "edit-authority.json").read_text())
    modify_authority(
        root,
        request,
        handoff_digest=request["handoff"]["sha256"],
        assets=[*authority.get("assets", []), post_stem["asset"], post_stem["independence_evidence"], grant_ev.model_dump(), cue_ref.model_dump()],
        audio_grants=[audio_grant],
    )

    request["audio_path"] = "separate"
    request["clip_audio_paths"] = [
        {"clip_id": "C1", "audio_path": "silent"},
        {"clip_id": "C2", "audio_path": "separate"},
    ]
    request["post_deferred_cues"] = [post_cue.model_dump()]
    (root / "request.json").write_text(json.dumps(request))

    loaded = load(root)
    assert loaded.request.audio_path == "separate"
    assert isinstance(loaded.request.clip_audio_paths[0], clip_entry_cls)
    assert loaded.request.clip_audio_paths[0].audio_path == "silent"
    assert loaded.request.post_deferred_cues == (post_cue,)
    assert len(loaded.authority.audio_grants) == 1

    timeline = require("timeline", "build_timeline")(loaded)
    ps = state_cls.model_validate_json(
        json.dumps(
            {
                "intake": json.loads(loaded.model_dump_json()),
                "timelines": [json.loads(timeline.model_dump_json())],
                "post_stems": [post_stem],
                "audio_grants": [audio_grant],
            }
        )
    )
    assert len(ps.post_stems) == 1 and len(ps.audio_grants) == 1

    with pytest.raises(ValidationError):
        intake_mod.model_validate({**request, "clip_audio_paths": {"C1": "silent"}})
