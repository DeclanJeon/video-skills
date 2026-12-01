"""Current reported-semantic gates, never job-success/metadata-based playback or human authentication."""
import pytest
from conftest import require
from quality_support import ready,submission


@pytest.fixture(scope="module")
def actual(tmp_path_factory):
    return ready(tmp_path_factory.mktemp("current-quality-native"))


def test_quality_when_actual_technical_master_and_reported_fixture_checks_are_current(actual):
    store,artifact=actual
    report=submission(store,artifact)
    result=require("quality","review_artifact")(store.read_recorded(),report,store.path)
    assert result.reviews[-1].scope_passed is True
    assert result.reviews[-1].acceptance_kind=="technical_fixture"
    assert next(a for a in result.artifacts if a.id==artifact.id).adopted is False


@pytest.mark.parametrize("name",["video_playback","audio_listening"])
def test_quality_when_playback_or_listening_unverified_cannot_be_final_pass(actual,name):
    store,artifact=actual;report=submission(store,artifact,id="NO-"+name)
    checks=tuple(c.model_copy(update={"status":require("quality_models","QualityVerdict").UNVERIFIED}) if c.name==name else c for c in report.checks)
    report=report.model_copy(update={"checks":checks})
    result=require("quality","review_artifact")(store.read_recorded(),report,store.path)
    assert result.reviews[-1].scope_passed is False
    assert next(g for g in result.reviews[-1].gates if g.id=="PG4").status=="unverified"


def test_quality_when_original_required_denominator_is_reduced_cannot_pass(actual):
    store,artifact=actual;report=submission(store,artifact,id="DROPPED")
    report=report.model_copy(update={"coverage":report.coverage[:-1]})
    result=require("quality","review_artifact")(store.read_recorded(),report,store.path)
    assert result.reviews[-1].scope_passed is False
    assert result.reviews[-1].required_total==len(store.read_recorded().timelines[0].required_coverage)


def test_quality_when_reencoded_or_other_preview_pin_cannot_cover_current_final(actual):
    store,artifact=actual;report=submission(store,artifact,id="OLD-PREVIEW")
    old=artifact.pin.model_copy(update={"sha256":"a"*64})
    report=report.model_copy(update={"checks":tuple(c.model_copy(update={"artifact":old}) for c in report.checks)})
    result=require("quality","review_artifact")(store.read_recorded(),report,store.path)
    assert result.reviews[-1].scope_passed is False


def test_quality_when_generic_transaction_cannot_forge_local_gate_reports(actual):
    store,artifact=actual;report=submission(store,artifact,id="FORGED-GENERIC")
    state=store.read_recorded()
    result=require("quality","review_artifact")(state,report,store.path)
    with pytest.raises(require("errors","ContractError")):
        with store.transaction(state.revision) as tx:tx.state=result


def test_quality_when_narrow_review_commit_preserves_foreign_and_job_facts(actual):
    import json
    store,artifact=actual;report=submission(store,artifact,id="NARROW-REVIEW")
    before=store.read_recorded()
    result=store.record_review(report,before.revision)
    assert result.scope_passed is True
    assert store.read_recorded().jobs==before.jobs
    assert json.loads(store.path.read_text())["foreign"]=={"owner":"preserve"}


def test_quality_when_source_lost_retains_succeeded_history_but_no_current_adoption(actual):
    store,artifact=actual;report=submission(store,artifact,id="LOST-SOURCE")
    source=store.path.parent/"source1.mp4";data=source.read_bytes();source.unlink()
    try:
        result=require("quality","review_artifact")(store.read_recorded(),report,store.path)
        assert result.reviews[-1].scope_passed is False
        assert result.jobs[-1].phase=="succeeded"
    finally:source.write_bytes(data)


def test_picture_trim_blocks_splitting_protected_speech_range(tmp_path):
    import json
    from support import fixture, modify_authority, pin

    request, _prod, _handoff = fixture(tmp_path)
    # Trim approved range [0..48] with Change.TRIM allowed, preserving anchor [12..36] while testing D001 [12..36] speech split guard.
    anchor_ev = pin(tmp_path, "speech-anchor.txt", "D001 protected speech observation")
    c1_source = {"clip_id": "C1", "take_id": "T1"}
    modify_authority(
        tmp_path,
        request,
        allowed_changes=["trim"],
        assets=[anchor_ev.model_dump()],
    )
    snap_doc = json.loads((tmp_path / "snapshot.json").read_text())
    c1_sel = next(s for s in snap_doc["selections"] if s["take"]["clip_id"] == "C1")
    request["upstream"] = [anchor_ev.model_dump()]
    request["anchors"] = [
        {
            "requirement_id": "R1",
            "source": c1_source,
            "source_range": {"start": 12, "end": 36},
            "asset_hash": c1_sel["take"]["asset"]["sha256"],
            "range_revision": c1_sel["take"]["range_revision"],
            "acceptance_revision": c1_sel["acceptance_revision"],
            "observer": "fixture-observer",
            "evidence": anchor_ev.model_dump(),
            "video_observed": True,
            "audio_observed": False,
            "protected_speech_ranges": [{"start": 12, "end": 36}],
        }
    ]
    request["protected_speech_ranges"] = [
        {"dialogue_id": "D001", "source": c1_source, "source_range": {"start": 12, "end": 36}}
    ]
    (tmp_path / "request.json").write_text(json.dumps(request))
    intake = require("intake", "load_intake")(tmp_path, tmp_path / "request.json")

    proposal_cls = require("timeline_models", "EditProposal")
    # Valid trim [10..40] preserves [12..36] whole
    whole_cuts = [
        {
            "id": f"S{i}",
            "source": s.source.model_dump(),
            "source_range": {"start": 10, "end": 40} if s.source.clip_id == "C1" else s.approved_range.model_dump(),
        }
        for i, s in enumerate(intake.sources, 1)
    ]
    tl = require("timeline", "build_timeline")(intake, proposal_cls.model_validate_json(json.dumps({"branch": "main", "cuts": whole_cuts})))
    assert tl.segments[0].source_range.start == 10 and tl.segments[0].source_range.end == 40

    # Invalid trim cuts mid-speech at frame 24 inside D001 [12..36]
    split_cuts = [
        {
            "id": f"S{i}",
            "source": s.source.model_dump(),
            "source_range": {"start": 0, "end": 24} if s.source.clip_id == "C1" else s.approved_range.model_dump(),
        }
        for i, s in enumerate(intake.sources, 1)
    ]
    with pytest.raises(require("errors", "ContractError"), match="speech"):
        require("timeline", "build_timeline")(intake, proposal_cls.model_validate_json(json.dumps({"branch": "main", "cuts": split_cuts})))


@pytest.mark.parametrize("measured,gate,expected",[
    ({"output_i":-14.1,"output_tp":-1.2,"target_i":-14.0,"target_tp":-1.0},"PG3","pass"),
    ({"output_i":-20.0,"output_tp":-1.2,"target_i":-14.0,"target_tp":-1.0},"PG3","fail"),
])
def test_quality_when_attached_finish_evidence_lowers_but_never_raises_gate(actual,measured,gate,expected):
    store,artifact=actual
    source=store.read_recorded().intake.sources[0].asset.sha256
    ev=require("finish_ops","OpResult")(op="normalize_loudness",input_sha256=source,output_sha256="e"*64,
                                        command=("ffmpeg",),measurements=measured)
    report=submission(store,artifact,id="EV-"+expected).model_copy(update={"finish_evidence":(ev,)})
    result=require("quality","evaluate_submission")(store.read_recorded(),report,store.path)
    assert next(g for g in result.gates if g.id==gate).status==expected
