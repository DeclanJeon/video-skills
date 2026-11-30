"""Continuity chaining and native-audio-first enforcement (design 2026-11-30)."""
import pytest
from pydantic import ValidationError

from production.contracts import validate_batch
from production.models import ContractError, JoinPlan, Reference

CHAIN = ("continuous_action", "angle_change", "reaction", "spatial_move")
NON_CHAIN = ("time_elision", "cross_cut", "flashback", "intentional_discontinuity")


def _with_join(seed, relation, **extra):
    join = seed.batch.joins[0].model_copy(update={"relation": relation, "exception": None, "start_source": "panel", **extra})
    return seed.batch.model_copy(update={"joins": (join, seed.batch.joins[1].model_copy(update={"relation": "time_elision"}))})


def _chain_ref(source="C1"):
    return Reference(source_clip=source, role="tail_frame", modality="video", imports=("pose", "gaze"))


def test_join_relation_when_label_is_not_in_the_eight_kinds_is_rejected(seed):
    with pytest.raises(ValidationError):
        JoinPlan(id="J9", before="C1", after="C2", relation="vibes", reveal_order=("a",), locator="board#x")


@pytest.mark.parametrize("relation", CHAIN)
def test_chain_join_when_no_reference_and_no_exception_is_rejected(seed, relation):
    with pytest.raises(ContractError) as err:
        validate_batch(_with_join(seed, relation))
    assert err.value.code == "join"


@pytest.mark.parametrize("relation", CHAIN)
def test_chain_join_when_after_clip_references_before_clip_passes(seed, relation):
    batch = _with_join(seed, relation, start_source="prev_tail")
    clips = tuple(c.model_copy(update={"references": (_chain_ref(),)}) if c.id == "C2" else c for c in batch.clips)
    validate_batch(batch.model_copy(update={"clips": clips}))


@pytest.mark.parametrize("relation", CHAIN)
def test_chain_join_when_exception_reason_is_recorded_passes(seed, relation):
    validate_batch(_with_join(seed, relation, exception="provider has no end-frame input; new composition on purpose"))


@pytest.mark.parametrize("relation", NON_CHAIN)
def test_non_chain_join_never_requires_a_reference(seed, relation):
    validate_batch(_with_join(seed, relation))


def test_start_source_prev_tail_when_reference_is_missing_is_rejected(seed):
    with pytest.raises(ContractError) as err:
        validate_batch(_with_join(seed, "time_elision", start_source="prev_tail"))
    assert err.value.code == "join"


def test_silent_cut_when_no_basis_is_rejected(seed):
    clips = tuple(c.model_copy(update={"cut_audio_path": "silent", "audio_path": "hybrid", "hybrid_strategy": "cut_level"}) if c.id == "C3" else c for c in seed.batch.clips)
    with pytest.raises(ContractError) as err:
        validate_batch(seed.batch.model_copy(update={"clips": clips}))
    assert err.value.code == "audio"


@pytest.mark.parametrize("basis", ("user_request", "scripted_silence", "user_approved_fallback"))
def test_silent_cut_when_basis_is_recorded_passes(seed, basis):
    clips = tuple(c.model_copy(update={"cut_audio_path": "silent", "audio_path": "hybrid", "hybrid_strategy": "cut_level", "silent_basis": basis}) if c.id == "C3" else c for c in seed.batch.clips)
    validate_batch(seed.batch.model_copy(update={"clips": clips}))


def test_silent_basis_when_unknown_value_is_rejected(seed):
    with pytest.raises(ValidationError):
        seed.batch.clips[0].model_copy(update={"silent_basis": "agent_preference"}).model_validate(
            seed.batch.clips[0].model_dump() | {"silent_basis": "agent_preference"})


def test_default_clip_hash_payload_when_silent_basis_unset_is_unchanged(seed):
    from production.models import clip_hash_payload
    assert "silent_basis" not in clip_hash_payload(seed.batch.clips[0])


def test_unwanted_speech_when_defect_is_never_conditional():
    from production.quality import NON_CONDITIONAL_DEFECTS
    assert {"unwanted_speech", "unwanted_bgm", "voice_drift"} <= set(NON_CONDITIONAL_DEFECTS)


@pytest.mark.parametrize("label", ("continuous_scene_cut", "continuous_subclip", "hard_cut_scene_transition"))
def test_legacy_relation_when_new_batch_is_rejected_but_history_batch_is_readable(seed, label):
    join = seed.batch.joins[0].model_copy(update={"relation": label})
    batch = seed.batch.model_copy(update={"joins": (join, seed.batch.joins[1].model_copy(update={"relation": "time_elision"}))})
    with pytest.raises(ContractError) as err:
        validate_batch(batch)
    assert err.value.code == "join"
    validate_batch(batch, allow_legacy=True)
