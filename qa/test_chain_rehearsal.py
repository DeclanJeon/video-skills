"""Full-chain rehearsal (no generation): prompt lint -> refplan -> freeze -> credit -> compile -> production prepare.

Every step runs the real CLI on one synthetic 4-cut scene (qa/chain_fixture.py). The three defects this rehearsal
found are pinned here as well as in their own unit tests: an ID-named reference could never pass the full prompt lint
(L8 vs L25), a plain 'no score' tripped the music lint (L21), and the cost notice named the facts file as the model.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

import chain_fixture as cf

REPO = cf.REPO
PRE = REPO / "video-preproduction-skills/scripts"
PRO = REPO / "video-production-skills"
ENV = {**os.environ, "CP2_STAGE_LOCK": "off", "CP2_CREDIT_GATE": "on"}
ENV.pop("CP2_GMF_LOCK", None)


EXPECTED_STEPS = ("index_lint", "prompt_lint", "prompt_batch", "refplan", "projection", "freeze", "credit_report", "credit_check_unapproved",
                  "credit_approve", "credit_check", "provider_select", "gmf_check", "compile", "init", "validate", "ready", "prepare", "reserve")


def cli(*args, cwd: Path = REPO, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=str(cwd), env=env or ENV)


def clean(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.startswith("warning:"))


def write_prepare_inputs(root: Path, *, drop_voice: bool = False) -> str:
    sys.path[:0] = [str(PRO)]
    from production.approval import clip_configuration_hash, requested_audio
    from production.models import ApprovedConfig, Authority, Binding, Capability, ModeReferenceCap, ModeReferenceCaps, Pin, State

    def evidence(name: str, text: str) -> Pin:
        path = root / "evidence" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return Pin(id=name, version="1", sha256=hashlib.sha256(path.read_bytes()).hexdigest(), path=f"evidence/{name}")

    state = State.model_validate_json((root / "production-state-v1.json").read_text(encoding="utf-8"))
    clip = state.batch.clips[0]
    cap = Capability(account="rehearsal-account", model="rehearsal-model", transport="offline-receipt", mode="r2v", observed_mode="r2v",
                     roles=("identity_ref", "location_ref", "voice_sample"), modalities=("image", "audio"), max_references=5, max_active=1,
                     durations=(30.0,), width=1920, height=1080, audio=True, voice_reference=True, dialogue_languages=("en",),
                     evidence=evidence("capability.txt", "rehearsal: synthetic capability, no provider was queried"),
                     mode_reference_caps=ModeReferenceCaps(r2v=ModeReferenceCap(images=4, videos=1, audio=2, entities=True)))
    is_voice = lambda p: "voice" in p.id
    bindings = [Binding(pin=p, role="voice_sample" if is_voice(p) else ("location_ref" if "LOC" in p.id else "identity_ref"),
                        modality="audio" if is_voice(p) else "image", imports=("audio_voice",) if is_voice(p) else ("identity", "face"),
                        excludes=("face",) if is_voice(p) else ("costume", "background"), native_asset_id=f"native-{p.id}",
                        native_reference_id=f"ref-{p.id}", ready=True) for p in clip.assets]
    if drop_voice:
        bindings = [b for b in bindings if b.role != "voice_sample"]
    grant = ApprovedConfig(clip_id=clip.id, scope_revision=state.batch.scope_revision, coverage_hash=state.coverage_source.sha256,
                           clip_hash=clip_configuration_hash(clip), duration_s=clip.duration_s, width=1920, height=1080,
                           audio_requested=requested_audio(state, clip.id), audio_path=clip.audio_path)
    auth = Authority(id="AP-rehearsal", clips=(clip.id,), allowed_hashes=tuple({clip.prompt.sha256, *[p.sha256 for p in clip.assets]}),
                     configurations=(grant,), account="rehearsal-account", model="rehearsal-model", transport="offline-receipt", mode="r2v",
                     upload=True, generation=True, evidence=evidence("authority.txt", "rehearsal: synthetic approval record"))
    (root / "capability.json").write_text(cap.model_dump_json(), encoding="utf-8")
    (root / "authority.json").write_text(auth.model_dump_json(), encoding="utf-8")
    (root / "bindings.json").write_text(json.dumps([json.loads(b.model_dump_json()) for b in bindings]), encoding="utf-8")
    return clip.id


def reserve(root: Path, packet: str, *, attempt: str = "A1", env: dict | None = None) -> subprocess.CompletedProcess:
    """The real credit enforcement point: persists a reservation, never submits."""
    (root / "packet.json").write_text(packet, encoding="utf-8")
    return cli(PRO / "scripts/production.py", "reserve", root / "production-ledger.json", root / "packet.json", attempt, "0", "0", cwd=PRO, env=env)


def prepare(root: Path, *, drop_voice: bool = False, env: dict | None = None) -> subprocess.CompletedProcess:
    clip = write_prepare_inputs(root, drop_voice=drop_voice)
    return cli(PRO / "scripts/production.py", "prepare", root / "production-ledger.json", clip, root / "capability.json",
               root / "authority.json", root / "bindings.json", cwd=PRO, env=env)


@pytest.fixture(scope="module")
def golden(tmp_path_factory) -> dict:
    root = tmp_path_factory.mktemp("rehearsal") / "proj"
    steps: dict[str, subprocess.CompletedProcess] = {}
    with mock.patch.dict(os.environ, {"CP2_STAGE_LOCK": "off"}):
        rehearsal = cf.Rehearsal(root)
        book = rehearsal.build()
        rehearsal.prompt_and_sidecar(book)
        rehearsal.refplan()
    manifest = root / "batch.json"
    sidecar, prompt, plan = root / "06_prompt/VPR-01.map.json", root / "06_prompt/VPR-01.md", root / "06_prompt/VPR-01.refplan.json"
    ledger = root / "production-ledger.json"
    expected_refusal = {"credit_check_unapproved"}
    pipeline = [
        ("index_lint", lambda: cli(PRE / "index_lint.py", "--project", root, "--stage", "prompt", "--json")),
        ("prompt_lint", lambda: cli(PRE / "prompt_lint.py", "--kind", "video", "--prompt", prompt, "--map", sidecar, "--project", root, "--json")),
        ("prompt_batch", lambda: cli(PRE / "prompt_batch_check.py", "--project", root, "--manifest", manifest, "--json")),
        ("refplan", lambda: cli(PRE / "refplan_check.py", "--project", root, "--refplan", plan, "--map", sidecar, "--prompt", prompt, "--json")),
        ("projection", lambda: cli(REPO / "scripts/project_pre_to_pro.py", "--project", root, "--json")),
        ("freeze", lambda: cli(REPO / "scripts/generation_manifest.py", "freeze", "--project", root, "--manifest", manifest)),
        ("credit_report", lambda: cli(REPO / "scripts/credit_estimate.py", "report", "--project", root)),
        ("credit_check_unapproved", lambda: cli(REPO / "scripts/credit_estimate.py", "check", "--project", root)),
        ("credit_approve", lambda: cli(REPO / "scripts/credit_estimate.py", "approve", "--project", root, "--statement", "예상 30 크레딧 확인했고 진행해")),
        ("credit_check", lambda: cli(REPO / "scripts/credit_estimate.py", "check", "--project", root)),
        ("provider_select", lambda: cli(REPO / "scripts/video_providers.py", "select", "--project", root, "--provider", "other", "--name", "rehearsal", "--quote", "리허설 프로바이더")),
        ("gmf_check", lambda: cli(REPO / "scripts/generation_manifest.py", "check", "--project", root)),
        ("compile", lambda: cli(REPO / "scripts/generation_manifest.py", "compile-state", "--project", root)),
        ("init", lambda: cli(PRO / "scripts/production.py", "init", ledger, root / "production-state-v1.json", cwd=PRO)),
        ("validate", lambda: cli(PRO / "scripts/production.py", "validate", ledger, cwd=PRO)),
        ("ready", lambda: cli(PRO / "scripts/production.py", "ready", ledger, cwd=PRO)),
        ("prepare", lambda: prepare(root)),
        ("reserve", lambda: reserve(root, steps["prepare"].stdout)),
    ]
    pre_reserve = root.parent / "pre_reserve"
    for name, run in pipeline:       # stop at the first broken step so the failure names it instead of crashing a later one
        if name == "reserve":        # a reservation makes the clip busy (correct), so tests copy the state from just before it
            shutil.copytree(root, pre_reserve)
        steps[name] = run()
        if steps[name].returncode != 0 and name not in expected_refusal:
            break
    if not pre_reserve.exists():     # the pipeline stopped early: keep the tests' copy source so they fail on the step, not on a missing path
        shutil.copytree(root, pre_reserve)
    return {"root": root, "pre_reserve": pre_reserve, "steps": steps}


@pytest.fixture
def project(golden, tmp_path) -> Path:
    copy = tmp_path / "proj"
    shutil.copytree(golden["pre_reserve"], copy)
    return copy


def test_the_chain_reaches_production_prepare_with_no_findings(golden):
    failed = {name: (done.returncode, clean(done.stderr or done.stdout)[-300:]) for name, done in golden["steps"].items()
              if name != "credit_check_unapproved" and done.returncode != 0}
    assert not failed, f"first broken step: {failed}; steps that never ran: {sorted(set(EXPECTED_STEPS) - set(golden['steps']))}"
    assert set(golden["steps"]) == set(EXPECTED_STEPS)
    assert golden["steps"]["credit_check_unapproved"].returncode == 2          # no approval yet: refused
    for name in ("index_lint", "prompt_lint"):
        assert json.loads(clean(golden["steps"][name].stdout)) == [], name
    batch = json.loads(clean(golden["steps"]["prompt_batch"].stdout))
    assert batch["batch"] == [] and all(not rows for rows in batch["packets"].values())


def test_projection_and_freeze_arm_the_guard_and_bind_the_estimate(golden):
    root = golden["root"]
    assert json.loads((root / "production-source-map-v1.json").read_text())["gmf_required"] is True
    report = json.loads((root / "credit-estimate-v1.json").read_text())
    gmf = hashlib.sha256((root / "generation-manifest-v1.json").read_bytes()).hexdigest()
    assert report["gmf_sha256"] == gmf and report["model"] == "rehearsal-model"          # the model, not 'model-facts'
    assert report["estimate"]["value"] == 30.0 and report["targets"]["cut_count"] == 4


def test_production_state_is_ready_and_prepare_binds_every_planned_reference(golden):
    assert json.loads(golden["steps"]["ready"].stdout)["ready"] == ["GEN-01"]
    packet = json.loads(golden["steps"]["prepare"].stdout)
    assert sorted(b["pin"]["id"] for b in packet["bindings"]) == sorted(
        ["REF-CHR-01-front", "REF-CHR-02-front", "REF-LOC-01-view-front", "REF-CHR-01-voice", "REF-CHR-02-voice"])
    assert packet["audio_path"] == "native" and packet["duration_s"] == 30.0 and "Shot 4" in packet["prompt_text"]


def test_reserve_persists_a_reservation_without_submitting(golden):
    done = golden["steps"]["reserve"]
    assert done.returncode == 0 and json.loads(clean(done.stdout)) == {"reserved": "A1", "submitted": False}


def test_reserve_is_refused_when_the_credit_report_has_no_current_approval(project):
    packet = prepare(project).stdout
    cli(REPO / "scripts/credit_estimate.py", "report", "--project", project, "--credits-per-clip", "45")      # a new estimate, never approved
    done = reserve(project, packet)
    assert done.returncode != 0 and "credit" in (done.stdout + done.stderr)


def test_reserve_is_refused_when_the_frozen_inputs_changed_after_the_approval(project):
    packet = prepare(project).stdout
    prompt = project / "06_prompt/VPR-01.md"
    prompt.write_text(prompt.read_text(encoding="utf-8").replace("layers, not from", "layer by layer, not from"), encoding="utf-8")
    assert cli(REPO / "scripts/generation_manifest.py", "freeze", "--project", project, "--manifest", project / "batch.json", "--force").returncode == 0
    done = reserve(project, packet)
    assert done.returncode != 0 and "generation manifest" in (done.stdout + done.stderr)


def test_the_prompt_never_contains_an_internal_id(golden):
    text = (golden["pre_reserve"] / "06_prompt/VPR-01.md").read_text(encoding="utf-8")
    for needle in ("REF-", "CHR-0", "S01-C", "D00"):
        assert needle not in text, needle


def test_unlabelled_id_named_references_cannot_pass_the_full_lint(tmp_path):
    # the defect behind the label field: L25 demands the reference name in B2, L8 forbids IDs in the prompt
    root = tmp_path / "proj"
    with mock.patch.dict(os.environ, {"CP2_STAGE_LOCK": "off"}):
        rehearsal = cf.Rehearsal(root)
        book = rehearsal.build()
        rehearsal.prompt_and_sidecar(book, with_label=False)
    done = cli(PRE / "prompt_lint.py", "--kind", "video", "--prompt", root / "06_prompt/VPR-01.md", "--map", root / "06_prompt/VPR-01.map.json",
               "--project", root, "--json")
    assert done.returncode == 1 and "L8" in done.stdout


def test_a_planned_reference_dropped_at_generation_time_is_refused(project):
    done = prepare(project, drop_voice=True)
    assert done.returncode == 2 and "delivery_downgrade_unapproved" in done.stdout


def test_a_prompt_edited_after_the_freeze_is_caught_by_check_and_by_prepare(project):
    with (project / "06_prompt/VPR-01.md").open("a", encoding="utf-8") as stream:
        stream.write("\n ")
    checked = cli(REPO / "scripts/generation_manifest.py", "check", "--project", project)
    assert checked.returncode == 1 and "changed after freeze" in checked.stdout
    assert prepare(project).returncode == 2


def test_deleting_the_manifest_does_not_switch_the_guard_off(project):
    (project / "generation-manifest-v1.json").unlink()
    done = prepare(project)
    assert done.returncode == 2 and "gmf_missing" in done.stdout


def test_the_explicit_override_is_loud_and_does_not_hide_the_base_checks(project):
    done = prepare(project, drop_voice=True, env={**ENV, "CP2_GMF_LOCK": "off"})
    assert "generation manifest lock disabled" in done.stderr
    assert done.returncode == 2 and "missing design asset" in done.stdout            # the older binding check still refuses


def test_a_regenerated_reference_cannot_be_compiled_into_a_batch(project):
    with mock.patch.dict(os.environ, {"CP2_STAGE_LOCK": "off"}):
        sys.path.insert(0, str(PRE))
        from cp2.ledger import Ledger
        (project / "05_refs/REF-CHR-01-front.png").write_bytes(b"PNG-man-REGENERATED")
        Ledger.load(project).register("REF-CHR-01-front", project / "05_refs/REF-CHR-01-front.png", 2, [])
    done = cli(REPO / "scripts/generation_manifest.py", "compile-state", "--project", project, "--force")
    assert done.returncode == 2 and "superseded" in done.stderr


def test_changing_the_frozen_inputs_voids_the_credit_approval_until_it_is_asked_again(project):
    freeze = lambda: cli(REPO / "scripts/generation_manifest.py", "freeze", "--project", project, "--manifest", project / "batch.json", "--force")
    credit = lambda *a: cli(REPO / "scripts/credit_estimate.py", *a, "--project", project)
    assert freeze().returncode == 0 and credit("check").returncode == 0          # identical inputs: the approval still stands
    prompt = project / "06_prompt/VPR-01.md"
    prompt.write_text(prompt.read_text(encoding="utf-8").replace("layers, not from", "layer by layer, not from"), encoding="utf-8")
    assert freeze().returncode == 0
    voided = credit("check")
    assert voided.returncode == 2 and "generation manifest" in voided.stdout
    stale = prepare(project)                                                      # the compiled state belongs to the old freeze
    assert stale.returncode == 2 and "gmf_scope_mismatch" in stale.stdout
    credit("report")
    assert credit("check").returncode == 2                                        # a new report alone is not an approval
    assert credit("approve", "--statement", "바뀐 내용으로 다시 승인").returncode == 0
    assert credit("check").returncode == 0
