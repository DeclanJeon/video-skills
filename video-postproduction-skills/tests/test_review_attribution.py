"""Supplied credit data must survive actual main/variant output delivery, not be replaced by an issuer-authenticity claim."""
import json
import pytest
import finishing_support
from conftest import require
from test_delivery import contract
from test_variant_delivery import branched
from quality_support import submission

CREDIT="REVIEW_REQUIRED_CREDIT_8291"


@pytest.fixture(scope="module")
def credited(tmp_path_factory):
    original=finishing_support.style_file
    def with_credit(root,**changes):
        changes["attribution"]=[CREDIT]
        return original(root,**changes)
    finishing_support.style_file=with_credit
    try:return branched.__wrapped__(tmp_path_factory)
    finally:finishing_support.style_file=original


@pytest.mark.parametrize("location",["main","variant"])
def test_delivery_when_supplied_consumed_credit_is_preserved_for_main_or_variant(credited,location):
    store,main,clean=credited
    artifact=main if location=="main" else clean
    variants=[] if location=="main" else [main.id]
    c=contract(store,artifact,id="CREDIT-"+location,variants=variants,output="deliveries/credits-"+location)
    bundle=require("delivery","build_delivery")(store.read_recorded(),c,store.path)
    root=store.path.parent/bundle.path
    assert any(CREDIT in p.read_text() for p in root.rglob("*.json"))


def test_delivery_when_on_screen_credit_is_explicit_cannot_be_satisfied_by_a_metadata_record(tmp_path):
    store,_,_,_=finishing_support.build(tmp_path,attribution=(CREDIT,),attribution_presentation="on_screen")
    state=store.read_recorded();artifact=store.record_materialization(state.jobs[-1].id,state.revision)
    report=store.record_review(submission(store,artifact,id="ONSCREEN-QA"),store.read_recorded().revision)
    assert report.scope_passed is False and next(g for g in report.gates if g.id=="PG6").status!="pass"
    c=contract(store,artifact,output="deliveries/not-burned-credit")
    with pytest.raises(require("errors","ContractError")) as raised:
        require("delivery","build_delivery")(store.read_recorded(),c,store.path)
    assert raised.value.stage=="delivery" and not (store.path.parent/c.output).exists()


def test_attribution_collects_soundcraft_and_bgm_credits_into_manifest(tmp_path):
    import test_soundcraft
    from support import json_pin, pin

    store, _backend, _packet, _value = test_soundcraft.rendered(tmp_path)
    recorded = store.read_recorded()
    sound_artifact = store.record_materialization(recorded.jobs[0].id, recorded.revision)
    state = store.read_recorded()
    timeline = next(t for t in state.timelines if t.branch == "main")
    digest = require("timeline", "timeline_digest")(timeline)
    cue_ev = json_pin(tmp_path, "cue-license.json", {"license": "commercial_clear", "cue_id": "MUS-01"})
    stem_pin = state.intake.request.stems[0].asset
    cue_sheet_payload = {
        "format": "post-cuesheet/1",
        "project_id": timeline.project_id,
        "timeline_id": timeline.branch,
        "timeline_digest": digest,
        "cues": [
            {
                "cue_id": "MUS-01",
                "stem_id": "toneA",
                "title": "Main Theme",
                "credit_text": "BGM_CREDIT_9910",
                "source": stem_pin.model_dump(),
                "license_type": "licensed_commercial",
                "license_evidence": cue_ev.model_dump(),
                "content_id_status": "clear",
                "timeline_in_s": 0.0,
                "timeline_out_s": 1.0,
                "source_in_s": 0.0,
                "source_out_s": 0.5,
            }
        ],
    }
    cue_pin = json_pin(tmp_path, "cue-sheet.json", cue_sheet_payload)
    grant_ev = require("admission", "local_pin")(pin(tmp_path, "toneb-grant.txt", "stem B license evidence"))
    audio_grant = require("edit_models", "AudioRightsGrant")(
        id="GRANT-TONEB",
        stem_id="toneB",
        role="MX",
        asset=state.intake.request.stems[1].asset,
        license_evidence=grant_ev,
        content_id_status="clear",
    )
    new_brief = state.intake.brief.model_copy(update={"bgm_policy": "post_mix_required", "cue_sheet": cue_pin})
    updated_state = state.model_copy(
        update={
            "intake": state.intake.model_copy(update={"brief": new_brief}),
            "audio_grants": (audio_grant,),
        }
    )

    c = contract(
        store,
        sound_artifact,
        id="BGM-CREDIT",
        output="deliveries/bgm-credit",
        include_mix=False,
    )
    manifest = require("delivery_attribution", "collect_attribution")(updated_state, c, tmp_path)
    manifest_json = json.loads(manifest.model_dump_json())
    assert manifest_json["format"] == "post-attributions/1"
    assert any(
        r.get("asset_kind") == "audio_music"
        and r.get("cue_id") == "MUS-01"
        and r.get("content_id_status") == "clear"
        and "BGM_CREDIT_9910" in r.get("credits", [])
        for r in manifest_json["records"]
    )
    assert any(
        r.get("asset_kind") == "audio_stem"
        and r.get("cue_id") == "GRANT-TONEB"
        and r.get("content_id_status") == "clear"
        for r in manifest_json["records"]
    )

    blocked_pin = json_pin(
        tmp_path,
        "cue-sheet-blocked.json",
        {**cue_sheet_payload, "cues": [{**cue_sheet_payload["cues"][0], "content_id_status": "blocked"}]},
    )
    blocked_state = updated_state.model_copy(
        update={"intake": updated_state.intake.model_copy(update={"brief": new_brief.model_copy(update={"cue_sheet": blocked_pin})})}
    )
    report = submission(store, sound_artifact, id="QA-BGM-BLOCKED")
    blocked_qa = require("quality", "evaluate_submission")(blocked_state, report, store.path)
    assert blocked_qa.scope_passed is False and next(g for g in blocked_qa.gates if g.id == "PG6").status.value == "fail"
    with pytest.raises(require("errors", "ContractError")):
        require("delivery_attribution", "collect_attribution")(blocked_state, c, tmp_path)
