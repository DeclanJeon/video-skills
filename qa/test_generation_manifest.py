"""freeze -> compile-state on a real projection: preprocessed truth in, one frozen manifest and a valid State out."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

from cp2.ledger import Ledger  # noqa: E402
from generation_manifest import (  # noqa: E402
    GmfError, compile_state, freeze_gmf, main, stamp_credit_report, verify_gmf,
)
from production.contracts import validate_state  # noqa: E402
from production.gmf import enforce_prepare, load_gmf  # noqa: E402
from production.models import Binding, ContractError  # noqa: E402
from production.upstream import verify_scope  # noqa: E402
from project_pre_to_pro import project_pre_to_pro  # noqa: E402
from test_project_pre_to_pro import _setup_project  # noqa: E402

MARKERS = {f"B{i}": f"[B{i}]" for i in range(1, 9)}
PROMPT = "\n".join(f"[B{i}]\n{'Hero' if i == 3 else 'text'}" for i in range(1, 9))  # B3 carries the CHR-01 anchor sentence
CAPS = {"mode_reference_caps": {"value": {"r2v": {"images": 4, "videos": 1, "audio": 2}}, "status": "verified",
                                "source": "doc:fixture", "verified_at": __import__("datetime").date.today().isoformat()}}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def clean_batch(root, manifest):  # stands in for prompt_batch_check.check, which lints full VPRs
    return {"batch": [], "packets": {}}


def failing_batch(root, manifest):
    return {"batch": [{"code": "PBG02", "message": "board mismatch", "severity": "error"}], "packets": {}}


def unverified_batch(root, manifest):
    return {"batch": [], "packets": {"GEN-01": [{"code": "L5", "message": "baseline not pinned", "severity": "unverified"}]}}


def refplan_for(gen, cuts_voice, shots=()):
    elements = [
        dict(element="face", design="CHR-01@v1#anchor", delivery="reference", asset="REF-CHR-01-front@v1",
             role="identity_ref", imports=["identity", "face"], excludes=["costume", "background"]),
        dict(element="no music", design="MUS-01@v1", delivery="not_applicable", reason="post_only"),
    ]
    if cuts_voice:
        elements += [
            dict(element="voice", design="VOC-01@v1", delivery="reference", asset="REF-CHR-01-voice@v1",
                 role="voice_sample", imports=["audio_voice"], excludes=["face"]),
        ]
    panel_plan = [dict(cut=x["cut"], panel=f'{x["cut"]}-P1', decision="not_applicable",
                       reason="fixture: identity reference carries the take") for x in shots]
    return dict(gen=gen, vpr=f"VPR-0{gen[-1]}@v1", model="m", mode="r2v",
                slot_budget=dict(images=2, videos=1, audio=1), elements=elements, panel_plan=panel_plan)


def sidecar(gen, shots, *, voice, extra_refs=()):
    refs = [dict(ref="REF-CHR-01-front", role="identity_ref", imports=["identity", "face"], excludes=["costume", "background"]),
            *extra_refs]
    side = dict(gen=gen, block_markers=MARKERS, audio_path="native", hybrid_strategy=None, shots=shots,
                references=refs, model_facts=CAPS, duration_s=sum(s["t"][1] - s["t"][0] for s in shots))
    if voice:
        side["voice_references"] = {"CHR-01": dict(kind="voice_sample", ref="REF-CHR-01-voice@v1", sha256="")}
    return side


def shot(cut, t0, t1, dialogue=(), **extra):
    return dict(cut=cut, cut_audio_path="native", has_speech=bool(dialogue), t=[t0, t1],
                segments=[dict(seg=f"{cut}.b1", t=[t0, t1], dialogue=list(dialogue), speaker="CHR-01", onscreen=True)], **extra)


@pytest.fixture
def project(tmp_path):
    _setup_project(tmp_path)
    book = Ledger.load(tmp_path)
    front = tmp_path / "REF-CHR-01-front.png"
    front.write_bytes(b"PNG-front")
    book.register("REF-CHR-01-front", front, 1, [])
    code, result = project_pre_to_pro(tmp_path)
    assert code == 0, result
    return tmp_path


def lay_out(root: Path, gens: list[tuple[str, list[dict], bool, tuple]]) -> Path:
    """gens: (GEN id, shots, has_voice, extra sidecar refs)."""
    voice_sha = sha(root / "REF-CHR-01-voice.wav")
    packets = []
    for gen, shots, voice, extra in gens:
        n = gen[-2:]
        side = sidecar(gen, shots, voice=voice, extra_refs=extra)
        if voice:
            side["voice_references"]["CHR-01"]["sha256"] = voice_sha
        write(root / f"06_prompt/VPR-{n}.md", PROMPT)
        write(root / f"06_prompt/VPR-{n}.map.json", side)
        write(root / f"06_prompt/VPR-{n}.refplan.json", refplan_for(gen, voice, shots))
        packets.append(dict(map=f"06_prompt/VPR-{n}.map.json", prompt=f"06_prompt/VPR-{n}.md"))
    manifest = root / "batch.json"
    write(manifest, dict(index="04_board/index.csv", runtime_s=4.0, packets=packets))
    return manifest


def single_gen(root):
    return lay_out(root, [("GEN-01", [shot("S01-C01", 0, 2, ("D001",)), shot("S01-C02", 2, 4)], True, ())])


def bindings_for_frozen_gen(root, gen_id, pins):
    """Build prepare bindings exactly as real production does: semantics copied from the frozen refplan.

    production.gmf.enforce_prepare rejects any binding whose role/imports/excludes/modality differ from
    the QA4-frozen reference contract, so tests must not invent semantics — they derive them. The refplan
    artifact is read directly (never the gmf index), because negative tests delete or rewrite the manifest
    while the QA4-approved refplan bytes stay on disk.
    """
    plan = None
    candidates = sorted((root / "06_prompt").glob("*.refplan.json")) + sorted((root / "04_board").glob("previs/*/gen-refplan.json"))
    for cand in candidates:
        data = json.loads(cand.read_text(encoding="utf-8"))
        if data.get("gen") == gen_id:
            plan = data
            break
    assert plan is not None, f"no refplan artifact with gen={gen_id} under 06_prompt or 04_board/previs"
    elements = {
        str(el.get("asset") or "").split("(", 1)[0].strip().split("@", 1)[0]: el
        for el in (plan.get("elements") or [])
        if isinstance(el, dict) and el.get("delivery") == "reference" and el.get("asset")
    }
    uploads = {
        str(up.get("asset") or "").split("(", 1)[0].strip().split("@", 1)[0]: up
        for up in (plan.get("uploads") or [])
        if isinstance(up, dict) and up.get("asset")
    }

    def modality_for(pin_id, role):
        upload = uploads.get(pin_id)
        if upload is not None and upload.get("kind"):
            return str(upload["kind"])
        if role == "voice_sample":
            return "audio"
        if role in ("motion_ref", "camera_motion", "speech_video"):
            return "video"
        return "image"

    out = []
    for p in pins:
        el = elements.get(p.id)
        assert el is not None, f"{p.id} is not a reference element in the frozen refplan for {gen_id}"
        role = str(el.get("role"))
        out.append(Binding(pin=p, role=role, modality=modality_for(p.id, role),
                           imports=tuple(el.get("imports") or ()), excludes=tuple(el.get("excludes") or ()),
                           native_asset_id=p.id, native_reference_id=p.id, ready=True))
    return tuple(out)


def add_join_columns(root: Path, relation="continuous_action", start="prev_tail"):
    index = root / "04_board/index.csv"
    with index.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for i, row in enumerate(rows):
        row.update(join_relation="" if i == 0 else relation, start_source="" if i == 0 else start, join_exception="")
    with index.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def two_gens(root):
    tail = (dict(ref="GEN-01", role="start_continuity", attach="prev_tail", imports=["pose"], excludes=["face"]),)
    add_join_columns(root)
    return lay_out(root, [("GEN-01", [shot("S01-C01", 0, 2, ("D001",))], True, ()),
                          ("GEN-02", [shot("S01-C02", 0, 2)], False, tail)])


def test_freeze_writes_manifest_with_planned_references(project):
    manifest = single_gen(project)
    result = freeze_gmf(project, manifest, batch_check=clean_batch)
    gmf = load_gmf(project)
    assert result["ok"] and result["gmf_sha256"] == hashlib.sha256((project / "generation-manifest-v1.json").read_bytes()).hexdigest()
    assert gmf.scope_revision.startswith("gmf-") and [g.gen for g in gmf.gens] == ["GEN-01"]
    planned = dict(gmf.gens[0].reference_assets)
    assert planned == {"REF-CHR-01-front": sha(project / "REF-CHR-01-front.png"),
                       "REF-CHR-01-voice": sha(project / "REF-CHR-01-voice.wav")}
    assert set(planned.values()) == set(gmf.approved_asset_sha256)
    assert gmf.gens[0].vpr_sha256 == sha(project / "06_prompt/VPR-01.md")


def test_freeze_uses_batch_default_target_model(project):
    manifest = single_gen(project)
    plan = json.loads(manifest.read_text())
    plan["target_model"] = "kling-3.0"
    write(manifest, plan)
    freeze_gmf(project, manifest, batch_check=clean_batch)
    gmf = load_gmf(project)
    assert gmf.target_model == "kling-3.0"
    assert gmf.gens[0].target_model == "kling-3.0"


def test_freeze_rejects_packet_model_override_without_exact_compiled_bytes(project):
    manifest = single_gen(project)
    plan = json.loads(manifest.read_text())
    plan["packets"][0]["target_model"] = "happywan-video-edit"
    write(manifest, plan)
    with pytest.raises(GmfError, match="compiled_txt"):
        freeze_gmf(project, manifest, batch_check=clean_batch)
    assert not (project / "generation-manifest-v1.json").exists()


def test_freeze_unknown_batch_model_requires_exact_compiled_bytes(project):
    manifest = single_gen(project)
    plan = json.loads(manifest.read_text())
    plan["target_model"] = "host-internal-video-model"
    write(manifest, plan)
    with pytest.raises(GmfError, match="exact compiled_txt"):
        freeze_gmf(project, manifest, batch_check=clean_batch)
    assert not (project / "generation-manifest-v1.json").exists()


def test_freeze_latches_production_so_deleting_the_manifest_does_not_unlock(project):
    freeze_gmf(project, single_gen(project), batch_check=clean_batch)
    assert json.loads((project / "production-source-map-v1.json").read_text())["gmf_required"] is True


def test_freeze_honors_packet_compiled_bytes_and_model_binding(project):
    manifest = single_gen(project)
    compiled = project / "06_prompt/VPR-01.compiled.txt"
    compiled.write_text("EXACT HOST-SPECIFIC PROMPT\n", encoding="utf-8")
    expected_compiled_sha = sha(compiled)
    payload = project / "06_prompt/VPR-01.payload.json"
    write(payload, {"negative_prompt": "no extra people", "provider_params": {"resolution": "480p"}})
    expected_payload_sha = sha(payload)
    plan = json.loads(manifest.read_text())
    plan["packets"][0].update({
        "compiled_txt": "06_prompt/VPR-01.compiled.txt",
        "payload_json": "06_prompt/VPR-01.payload.json",
        "target_model": "happywan-video-edit",
        "host": "gflow",
        "prompt_card": "hf_mult_motion_control",
    })
    write(manifest, plan)
    freeze_gmf(project, manifest, batch_check=clean_batch)
    frozen = load_gmf(project).gens[0]
    assert frozen.compiled_path == "06_prompt/VPR-01.compiled.txt"
    assert frozen.compiled_sha256 == expected_compiled_sha
    assert frozen.payload_path == "06_prompt/VPR-01.payload.json"
    assert frozen.payload_sha256 == expected_payload_sha
    assert frozen.target_model == "happywan-video-edit"
    assert frozen.host == "gflow" and frozen.prompt_card == "hf_mult_motion_control"
    state = compile_state(project)
    clip = state.batch.clips[0]
    assert clip.prompt.sha256 == expected_compiled_sha
    assert clip.negative_prompt == "no extra people" and clip.provider_params["resolution"] == "480p"
    assert clip.provider_params["target_model"] == "happywan-video-edit"
    assert clip.provider_params["host"] == "gflow" and clip.provider_params["prompt_card"] == "hf_mult_motion_control"


@pytest.mark.parametrize("checker", [failing_batch, unverified_batch])
def test_freeze_refuses_unless_qa4_checks_are_clean(project, checker):
    with pytest.raises(GmfError, match="QA4"):
        freeze_gmf(project, single_gen(project), batch_check=checker)
    assert not (project / "generation-manifest-v1.json").exists()


def test_freeze_refuses_a_bad_reference_plan(project):
    manifest = single_gen(project)
    plan = json.loads((project / "06_prompt/VPR-01.refplan.json").read_text())
    plan["elements"][0]["delivery"] = "improvise"
    write(project / "06_prompt/VPR-01.refplan.json", plan)
    with pytest.raises(GmfError, match="RP0"):
        freeze_gmf(project, manifest, batch_check=clean_batch)


def test_freeze_does_not_overwrite_without_force(project):
    manifest = single_gen(project)
    freeze_gmf(project, manifest, batch_check=clean_batch)
    with pytest.raises(GmfError, match="force"):
        freeze_gmf(project, manifest, batch_check=clean_batch)
    assert freeze_gmf(project, manifest, batch_check=clean_batch, force=True)["ok"]


def test_verify_detects_a_prompt_edited_after_freeze(project):
    freeze_gmf(project, single_gen(project), batch_check=clean_batch)
    assert verify_gmf(project) == []
    write(project / "06_prompt/VPR-01.md", PROMPT + "\nextra")
    assert any("VPR-01.md" in p for p in verify_gmf(project))


def test_stamp_credit_report_binds_the_estimate_and_voids_old_approval(project):
    freeze_gmf(project, single_gen(project), batch_check=clean_batch)
    with pytest.raises(GmfError, match="credit"):
        stamp_credit_report(project)
    report = project / "credit-estimate-v1.json"
    write(report, {"gate": "AP-VID", "estimate": {"status": "unknown"}})
    before = sha(report)
    digest = stamp_credit_report(project)
    assert json.loads(report.read_text())["gmf_sha256"] == digest and sha(report) != before


def test_compile_state_is_a_valid_batch_for_the_projection(project):
    freeze_gmf(project, single_gen(project), batch_check=clean_batch)
    state = compile_state(project)
    validate_state(state)
    verify_scope(state, project)
    clip = state.batch.clips[0]
    assert clip.id == "GEN-01" and clip.shots == ("S01-C01", "S01-C02") and clip.duration_s == 4.0
    assert {p.id for p in clip.assets} == {"REF-CHR-01-front", "REF-CHR-01-voice"}
    assert "CHR-01" in {p.id for p in clip.dependencies}
    assert "speech:D001" in clip.requirements and clip.has_speech and clip.audio_path == "native"
    assert [(v.character_id, v.kind) for v in clip.character_voice_refs] == [("CHR-01", "voice_sample")]
    assert [c.id for c in clip.post_deferred_cues] == ["MUS-01"]
    assert state.batch.scope_revision == load_gmf(project).scope_revision
    frozen = load_gmf(project).gens[0]
    # DES-47: with no model chosen the prompt is restructured with the generic profile, and the
    # compiled text (not the audit VPR) is what production submits
    assert clip.prompt.sha256 == (frozen.compiled_sha256 or frozen.vpr_sha256)


def test_compiled_clip_passes_the_guard_and_a_swapped_asset_does_not(project):
    freeze_gmf(project, single_gen(project), batch_check=clean_batch)
    state = compile_state(project)
    clip = state.batch.clips[0]
    bindings = bindings_for_frozen_gen(project, clip.id, clip.assets)
    enforce_prepare(state, clip, bindings, project)
    (project / "REF-CHR-01-front.png").write_bytes(b"regenerated during production")
    new_pin = clip.assets[0].model_copy(update={"sha256": sha(project / "REF-CHR-01-front.png")})
    swapped = (bindings[0].model_copy(update={"pin": new_pin}), *bindings[1:])
    with pytest.raises(ContractError, match="undesigned_generation"):
        enforce_prepare(state, clip, swapped, project)


def test_two_gens_chain_through_the_previous_tail(project):
    freeze_gmf(project, two_gens(project), batch_check=clean_batch)
    state = compile_state(project)
    validate_state(state)
    first, second = state.batch.clips
    assert (first.id, second.id) == ("GEN-01", "GEN-02")
    assert [(r.source_clip, r.role, r.modality) for r in second.references] == [("GEN-01", "start_continuity", "image")]
    join = state.batch.joins[0]
    assert (join.before, join.after, join.relation, join.start_source) == ("GEN-01", "GEN-02", "continuous_action", "prev_tail")
    assert "speech:D001" in first.requirements and "speech:D001" not in second.requirements


def test_compile_requires_a_declared_join_between_gens(project):
    freeze_gmf(project, two_gens(project), batch_check=clean_batch)
    add_join_columns(project, relation="")
    with pytest.raises(GmfError, match="join_relation"):
        compile_state(project)


def test_cli_freeze_uses_the_real_qa4_checker_and_refuses_a_toy_prompt(project, capsys):
    manifest = single_gen(project)
    # The real prompt_batch_check rejects the toy sidecar (blocked or input error): either way nothing is frozen.
    assert main(["freeze", "--project", str(project), "--manifest", str(manifest)]) in (1, 2)
    assert not (project / "generation-manifest-v1.json").exists()
    capsys.readouterr()


def test_cli_compile_and_check_after_freeze(project, capsys):
    freeze_gmf(project, single_gen(project), batch_check=clean_batch)
    assert main(["check", "--project", str(project)]) == 0
    assert main(["compile-state", "--project", str(project)]) == 0
    assert (project / "production-state-v1.json").is_file()
    assert main(["compile-state", "--project", str(project)]) == 2        # no overwrite
    capsys.readouterr()
