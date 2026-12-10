"""Generation Manifest guard (DES-37): production may only send what preproduction froze."""
import json

import pytest
from conftest import require
from production.models import Binding, ContractError

SCOPE = "scope-1"


def native(seed):
    asset = seed.batch.clips[0].assets[0]
    return Binding(pin=asset, role="asset", modality="image", imports=("identity",),
                   native_asset_id="local-fixture-asset", native_reference_id="local-fixture-ref", ready=True)


def write_gmf(root, seed, *, gen="C1", planned=None, approved=None, vpr_sha=None, compiled_sha=None, scope=SCOPE):
    clip = seed.batch.clips[0]
    planned = [(clip.assets[0].id, clip.assets[0].sha256)] if planned is None else planned
    approved = sorted({sha for _, sha in planned}) if approved is None else approved
    manifest = dict(
        format="generation-manifest/1", batch_id="B1", scope_revision=scope,
        gens=[dict(gen=gen, vpr_path=clip.prompt.path, vpr_sha256=vpr_sha or clip.prompt.sha256,
                   compiled_path="VPR-01.compiled.txt" if compiled_sha else None,
                   compiled_sha256=compiled_sha,
                   map_path="VPR-01.map.json", map_sha256="1" * 64,
                   refplan_path="VPR-01.refplan.json", refplan_sha256="2" * 64, duration_s=clip.duration_s,
                   audio_path="separate", reference_assets=[list(p) for p in planned])],
        approved_asset_sha256=approved, lint={"prompt_lint": 0, "refplan": 0, "prompt_batch": 0})
    (root / "generation-manifest-v1.json").write_text(json.dumps(manifest), encoding="utf-8")


def prepare(seed, capability, authority, tmp_path):
    return require("bindings", "prepare_request")(seed, "C1", capability, authority, (native(seed),), tmp_path)


def test_legacy_project_without_a_manifest_is_not_affected(seed, capability, authority, tmp_path):
    assert prepare(seed, capability, authority, tmp_path).clip_id == "C1"


def test_matching_manifest_passes(seed, capability, authority, tmp_path):
    write_gmf(tmp_path, seed)
    assert prepare(seed, capability, authority, tmp_path).clip_id == "C1"


def test_latch_without_manifest_blocks(seed, capability, authority, tmp_path):
    # Deleting the manifest must not unlock the project once projection declared it required.
    (tmp_path / "production-source-map-v1.json").write_text(json.dumps({"gmf_required": True}), encoding="utf-8")
    with pytest.raises(ContractError, match="gmf_missing"):
        prepare(seed, capability, authority, tmp_path)


def test_batch_from_another_scope_blocks(seed, capability, authority, tmp_path):
    write_gmf(tmp_path, seed, scope="scope-other")
    with pytest.raises(ContractError, match="gmf_scope_mismatch"):
        prepare(seed, capability, authority, tmp_path)


def test_clip_missing_from_manifest_is_undesigned(seed, capability, authority, tmp_path):
    write_gmf(tmp_path, seed, gen="C9")
    with pytest.raises(ContractError, match="undesigned_generation"):
        prepare(seed, capability, authority, tmp_path)


def test_prompt_edited_after_qa4_blocks(seed, capability, authority, tmp_path):
    write_gmf(tmp_path, seed, vpr_sha="f" * 64)
    with pytest.raises(ContractError, match="prompt_not_qa4_approved"):
        prepare(seed, capability, authority, tmp_path)


def test_reference_made_after_qa4_is_undesigned(seed, capability, authority, tmp_path):
    # Same asset id, different bytes: a regenerated face is not the approved face.
    write_gmf(tmp_path, seed, planned=[("face.txt", "a" * 64)])
    with pytest.raises(ContractError, match="undesigned_generation"):
        prepare(seed, capability, authority, tmp_path)


def test_approved_asset_planned_for_another_gen_is_a_mismatch(seed, capability, authority, tmp_path):
    face = seed.batch.clips[0].assets[0]
    write_gmf(tmp_path, seed, planned=[("other.png", "b" * 64)], approved=["b" * 64, face.sha256])
    with pytest.raises(ContractError, match="refplan_mismatch"):
        prepare(seed, capability, authority, tmp_path)


def test_dropping_a_planned_reference_is_an_unapproved_downgrade(seed, capability, authority, tmp_path):
    face = seed.batch.clips[0].assets[0]
    write_gmf(tmp_path, seed, planned=[(face.id, face.sha256), ("costume.png", "c" * 64)])
    with pytest.raises(ContractError, match="delivery_downgrade_unapproved"):
        prepare(seed, capability, authority, tmp_path)


def test_credit_report_must_be_bound_to_this_manifest(seed, capability, authority, tmp_path):
    import hashlib
    write_gmf(tmp_path, seed)
    report = tmp_path / "credit-estimate-v1.json"
    report.write_text(json.dumps({"gate": "AP-VID", "gmf_sha256": "0" * 64}), encoding="utf-8")
    with pytest.raises(ContractError, match="gmf_credit_unbound"):
        prepare(seed, capability, authority, tmp_path)
    digest = hashlib.sha256((tmp_path / "generation-manifest-v1.json").read_bytes()).hexdigest()
    report.write_text(json.dumps({"gate": "AP-VID", "gmf_sha256": digest}), encoding="utf-8")
    assert prepare(seed, capability, authority, tmp_path).clip_id == "C1"


def test_explicit_override_unlocks_with_a_warning(seed, capability, authority, tmp_path, monkeypatch, capsys):
    write_gmf(tmp_path, seed, gen="C9")
    monkeypatch.setenv("CP2_GMF_LOCK", "off")
    assert prepare(seed, capability, authority, tmp_path).clip_id == "C1"
    assert "generation manifest lock disabled" in capsys.readouterr().err


def test_compiled_prompt_sha_takes_precedence_when_present(seed, capability, authority, tmp_path):
    clip = seed.batch.clips[0]
    write_gmf(tmp_path, seed, compiled_sha=clip.prompt.sha256)
    assert prepare(seed, capability, authority, tmp_path).clip_id == "C1"
    write_gmf(tmp_path, seed, compiled_sha="e" * 64)  # the VPR still matches, but the compiled text decides
    with pytest.raises(ContractError, match="prompt_not_qa4_approved"):
        prepare(seed, capability, authority, tmp_path)


def test_a_vpr_edited_after_the_freeze_is_refused_even_when_the_compiled_prompt_matches(seed, capability, authority, tmp_path):
    clip = seed.batch.clips[0]
    write_gmf(tmp_path, seed, vpr_sha="f" * 64, compiled_sha=clip.prompt.sha256)
    with pytest.raises(ContractError, match="the VPR changed after the QA4 freeze"):
        prepare(seed, capability, authority, tmp_path)
