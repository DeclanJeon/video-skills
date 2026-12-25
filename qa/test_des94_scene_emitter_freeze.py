"""DES-94 acceptance: scene emitter output must survive the real QA4/freeze/production path.

This is deliberately not a sidecar-shaped toy fixture. The compiler output is checked by the
real prompt batch linter, the real reference-plan checker, and the real GMF freeze/compile-state
path. No provider call is made.
"""
from __future__ import annotations

import csv
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

import prompt_batch_check  # noqa: E402
import refplan_check  # noqa: E402
from previs_v2v import bundle as bundle_mod  # noqa: E402
import scene_prompt_compile as spc  # noqa: E402
from generation_manifest import compile_state, freeze_gmf  # noqa: E402
from production.gmf import load_gmf  # noqa: E402
from production.contracts import validate_state  # noqa: E402
from production.upstream import verify_scope  # noqa: E402

CUTS = ("S01-C01", "S01-C02", "S01-C03")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, payload) -> None:
    write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def register_file(artifacts: dict, root: Path, artifact: str, rel: str) -> None:
    history = artifacts.setdefault(artifact, [])
    if history:
        history[-1]["status"] = "superseded"
    path = root / rel
    history.append({
        "version": (history[-1]["version"] + 1 if history else 1),
        "path": rel,
        "sha256": sha(path),
        "consumes": [],
        "status": "current",
    })


def write_ledger(root: Path, artifacts: dict) -> None:
    write_json(root / "ledger.json", {"schema_version": 1, "artifacts": artifacts})


def current_record(artifacts: dict, artifact: str) -> dict:
    return next(item for item in artifacts[artifact] if item["status"] == "current")


def ledger_pin(artifacts: dict, artifact: str) -> dict:
    rec = current_record(artifacts, artifact)
    return {"id": artifact, "version": str(rec["version"]), "sha256": rec["sha256"], "path": rec["path"]}


def _board_rows() -> list[dict]:
    base = dict.fromkeys(
        "speakers_onscreen speakers_offscreen wardrobe location props lighting performance ambience sfx vfx continuity".split(),
        "none(테스트)",
    )
    rows = []
    for cut, start, end, dialogue, panels, render_mode in (
        ("S01-C01", "0", "2", "D001", "S01-C01-P1", ""),
        ("S01-C02", "2", "4", "none(무대사)", "S01-C02-P1", ""),
        ("S01-C03", "4", "6", "none(무대사)", "S01-C03-P1", "previs_v2v"),
    ):
        row = dict(
            base,
            cut=cut,
            t_start=start,
            t_end=end,
            beats="PLT@v1.B01",
            scene="SCR@v1.S01",
            dialogue=dialogue,
            dialogue_text='{"D001":"가자."}' if dialogue == "D001" else "{}",
            characters_visible="CHR-01",
            speakers_onscreen="CHR-01" if dialogue == "D001" else "none(테스트)",
            voice="none(무대사)",
            voice_ref="none(무대사)",
            wardrobe="WRD-01b",
            location="LOC-02",
            music="none(음악 없음)",
            camera="CAM-01",
            look="LOOK-01",
            transition_in="hardcut",
            transition_out="hardcut",
            panels=panels,
            scene_note="DNT@v1#S01",
            gen="GEN-01@v1",
            render_mode=render_mode,
            cut_audio_path="separate" if render_mode else "native",
            join_relation="time_elision" if cut == "S01-C03" else "",
            start_source="panel" if cut == "S01-C03" else "",
            join_exception="",
            action={
                "S01-C01": "서연이 벽을 짚고 선다.",
                "S01-C02": "서연이 골목 끝을 본다.",
                "S01-C03": "서연이 골목을 빠르게 지나간다.",
            }[cut],
            shot_size="MCU",
            camera_motion={
                "S01-C01": "slow push in",
                "S01-C02": "static",
                "S01-C03": "tracking",
            }[cut],
        )
        rows.append(row)
    return rows


def make_fixture(root: Path) -> dict:
    artifacts: dict = {}
    write_json(root / "04_board/index-header.json", {
        "runtime_s": 6.0,
        "aspect": "16:9",
        "fps": 24,
        "audio_path": "native",
    })
    rows = _board_rows()
    (root / "04_board").mkdir(parents=True, exist_ok=True)
    with (root / "04_board/index.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    scr = """## S01
- D001: 가자.
  meta: 서연 | normal | 결연

### speech-timing
```speech-timing
[{"ids":["D001"],"start":0.5,"end":1.5,"text":"가자.","lang":"ko"}]
```
"""
    write_text(root / "01_story/SCR.md", scr)
    write_text(root / "02_bible/CHR-01.md", "# CHR-01 — 서연\n\n## anchor\n17세 여고생. 단단한 눈빛과 짧은 검은 머리.\n")
    write_text(root / "02_bible/WRD-01b.md", "# WRD-01b — 서연 운동복\n\n## prompt\n낡은 남색 운동복과 흰 운동화.\n")
    write_text(root / "02_bible/LOC-02.md", "# LOC-02 — 네온 골목\n\n좁은 골목, 젖은 아스팔트, 희미한 네온 반사.\n")
    write_text(root / "05_sheet/SHT-01.md", "# SHT-01\n")
    write_json(root / "06_prompt/scene-direction.json", {
        "title": "밤 골목",
        "aspect": "16:9",
        "model": "seedance_2_6_flash",
        "host": "newtake",
        "models": {"PV-S01-C03": "hf_mult_motion_control"},
        "gens": {"GEN-01": {"handoff": "하드컷으로 연결된 연속 장면", "space": "네온 골목. 좁은 골목, 젖은 아스팔트, 희미한 네온 반사.", "end": "벽 앞 정지", "ban": "미소"}},
        "cuts": {
            "S01-C01": {"action": "서연이 벽을 짚고 선다.", "performance": "이를 악문다", "sfx": "벽 긁힘", "camera": "MCU 35mm push-in"},
            "S01-C02": {"action": "서연이 골목 끝을 본다.", "performance": "숨을 고른다", "sfx": "발소리", "camera": "MCU 35mm hold"},
            "S01-C03": {"action": "서연이 골목을 빠르게 지나간다.", "performance": "결연하다", "sfx": "발소리", "camera": "tracking shot"},
        },
    })

    binary_assets = {
        "05_sheet/REF/REF-CHR-01-front.png": b"png chr front",
        "05_sheet/REF/REF-LOC-02.png": b"png loc alley",
        "05_sheet/IMG/S01-C01-P1.png": b"png panel one",
        "05_sheet/IMG/S01-C02-P1.png": b"png panel two",
        "05_sheet/IMG/S01-C03-P1.png": b"png panel three",
        "05_sheet/REF/REF-CHR-01-rights.md": b"character rights fixture",
        "05_sheet/REF/REF-LOC-02-rights.md": b"location rights fixture",
        "05_sheet/REF/REF-SHT-01-rights.md": b"sheet rights fixture",
    }
    for rel, data in binary_assets.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    today = datetime.date.today().isoformat()
    verified = {"status": "verified", "source": "doc:des94-fixture", "verified_at": today}
    write_json(root / "model-facts/seedance_2_6_flash.json", {
        "ttl_days": 30,
        "facts": {
            "max_duration_s": {"value": 30, **verified},
            "aspects": {"value": ["16:9"], **verified},
            "native_audio": {"value": True, **verified},
            "dialogue_languages": {"value": ["ko"], **verified},
            "mode_reference_caps": {"value": {"r2v": {"images": 8, "videos": 1, "audio": 1}}, **verified},
        },
    })

    for artifact, rel in (
        ("SCR", "01_story/SCR.md"),
        ("CHR-01", "02_bible/CHR-01.md"),
        ("WRD-01b", "02_bible/WRD-01b.md"),
        ("LOC-02", "02_bible/LOC-02.md"),
        ("SHT-01", "05_sheet/SHT-01.md"),
        ("REF-CHR-01-front", "05_sheet/REF/REF-CHR-01-front.png"),
        ("REF-LOC-02", "05_sheet/REF/REF-LOC-02.png"),
        ("REF-S01-C01-P1", "05_sheet/IMG/S01-C01-P1.png"),
        ("REF-S01-C02-P1", "05_sheet/IMG/S01-C02-P1.png"),
        ("REF-S01-C03-P1", "05_sheet/IMG/S01-C03-P1.png"),
        ("REF-CHR-01-rights", "05_sheet/REF/REF-CHR-01-rights.md"),
        ("REF-LOC-02-rights", "05_sheet/REF/REF-LOC-02-rights.md"),
        ("REF-SHT-01-rights", "05_sheet/REF/REF-SHT-01-rights.md"),
    ):
        register_file(artifacts, root, artifact, rel)

    plate = root / "04_board/previs/S01-C03/plate_S01-C03.mp4"
    plate.parent.mkdir(parents=True, exist_ok=True)
    rendered = subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=2",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(plate),
    ], capture_output=True, text=True, timeout=30)
    assert rendered.returncode == 0, rendered.stderr
    costume = root / "04_board/previs/S01-C03/costume_ref.png"
    costume.write_bytes(b"png costume des94")
    register_file(artifacts, root, "REF-S01-C03-plate", "04_board/previs/S01-C03/plate_S01-C03.mp4")
    register_file(artifacts, root, "REF-WRD-01b-costume", "04_board/previs/S01-C03/costume_ref.png")
    write_ledger(root, artifacts)
    return artifacts


def write_previs_bundle(root: Path, artifacts: dict) -> None:
    cd = root / "04_board/previs/S01-C03"
    plate = cd / "plate_S01-C03.mp4"
    write_json(cd / "plate_meta.json", {
        "plate_sha256": sha(plate),
        "frames": 48,
        "fps": 24,
        "engine": "THREEJS",
    })
    prompt_text = (
        "Image 1 is the identity reference for Seoyeon. Use it only for identity and face.\n"
        "Image 2 is the costume reference. Use it only for the costume.\n"
        "Image 3 is the location reference. Use it only for background, lighting and color.\n"
        "The camera dollies forward in one continuous movement.\n"
        "The source video is a gray proxy: keep its camera motion, framing, positions and timing exactly, "
        "but replace the gray proxy look with the reference image.\n"
        "No on-screen text or logos, and no audio.\n"
    )
    write_text(cd / "v2v_prompt.txt", prompt_text)
    canon = current_record(artifacts, "REF-CHR-01-front")
    costume = current_record(artifacts, "REF-WRD-01b-costume")
    location = current_record(artifacts, "REF-LOC-02")
    write_json(cd / "motion-bundle.json", {
        "format": "motion-bundle/1",
        "cut": "S01-C03",
        "mode": "previs_v2v",
        "dropped": [],
        "panel_candidate": False,
        "motion": {
            "class": "M1",
            "camera_move": "dolly",
            "plate": {
                "path": plate.name,
                "sha256": sha(plate),
                "engine": "THREEJS",
                "spec": "CAM-01@v1",
            },
        },
        "refs": [{
            "slot": 1,
            "role": "identity_ref",
            "asset": "REF-CHR-01-front@v1",
            "path": canon["path"],
            "sha256": canon["sha256"],
            "subject": "CHR-01",
            "imports": ["identity", "face"],
            "excludes": ["costume", "background", "text"],
        }, {
            "slot": 2,
            "role": "costume_ref",
            "asset": "REF-WRD-01b-costume@v1",
            "path": costume["path"],
            "sha256": costume["sha256"],
            "subject": "WRD-01b",
            "imports": ["costume", "material", "color"],
            "excludes": ["identity", "face", "background", "text"],
        }, {
            "slot": 3,
            "role": "location_ref",
            "asset": "REF-LOC-02@v1",
            "path": location["path"],
            "sha256": location["sha256"],
            "subject": "LOC-02",
            "imports": ["background", "lighting", "color"],
            "excludes": ["identity", "face", "text"],
        }],
        "prompt": {"path": "v2v_prompt.txt", "sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()},
    })


def write_coverage(root: Path, artifacts: dict) -> None:
    requirements = []
    uses = []

    def requirement(req_id: str, cut: str, panel: str, modality: str = "video") -> None:
        requirements.append({"id": req_id, "shot": cut, "panels": [panel], "modality": modality, "locator": f"fixture/{req_id}"})

    requirement("shot:S01-C01", "S01-C01", "S01-C01-P1")
    requirement("panel:S01-C01-P1", "S01-C01", "S01-C01-P1")
    requirement("beat:S01-C01:PLT@v1.B01", "S01-C01", "S01-C01-P1")
    requirement("speech:D001", "S01-C01", "S01-C01-P1", "audio")
    requirement("shot:S01-C02", "S01-C02", "S01-C02-P1")
    requirement("panel:S01-C02-P1", "S01-C02", "S01-C02-P1")
    requirement("beat:S01-C02:PLT@v1.B01", "S01-C02", "S01-C02-P1")
    requirement("shot:S01-C03", "S01-C03", "S01-C03-P1")
    requirement("panel:S01-C03-P1", "S01-C03", "S01-C03-P1")
    requirement("beat:S01-C03:PLT@v1.B01", "S01-C03", "S01-C03-P1")

    for cut in CUTS:
        for artifact in ("CHR-01", "WRD-01b", "LOC-02", "SHT-01", "REF-CHR-01-front", "REF-LOC-02"):
            uses.append({"shot": cut, "pin": ledger_pin(artifacts, artifact)})
        panel_artifact = f"REF-{cut}-P1"
        uses.append({"shot": cut, "pin": ledger_pin(artifacts, panel_artifact)})
    uses.append({"shot": "S01-C03", "pin": ledger_pin(artifacts, "REF-S01-C03-plate")})
    uses.append({"shot": "S01-C03", "pin": ledger_pin(artifacts, "REF-WRD-01b-costume")})
    write_json(root / "production-coverage-v1.json", {
        "format": "production-coverage/1",
        "requirements": requirements,
        "asset_uses": uses,
        "deferred_post_cues": [],
    })
    write_json(root / "production-source-map-v1.json", {})


def test_scene_emitter_output_freezes_through_real_qa4_and_compiles_to_production_state(tmp_path):
    root = tmp_path
    artifacts = make_fixture(root)
    write_previs_bundle(root, artifacts)

    first = spc.compile_project(root)
    assert first["ok"], first
    assert any("register 06_prompt/GEN-01.json" in warning for warning in first["warnings"])
    # The compiler writes GEN-01.json content, but ledger registration is an explicit stage action.
    register_file(artifacts, root, "GEN-01", "06_prompt/GEN-01.json")
    write_ledger(root, artifacts)
    compiled = spc.compile_project(root)
    assert compiled["ok"], compiled

    write_coverage(root, artifacts)
    batch_path = root / "06_prompt/batch.json"
    qa_prompt_text = (root / "06_prompt/VPR-01.md").read_text(encoding="utf-8")
    assert "선다.. 이를" not in qa_prompt_text
    assert "본다.. 숨을" not in qa_prompt_text
    assert "네온 골목. 좁은 골목" in qa_prompt_text
    assert "벽 앞 정지. 금지: 미소" in qa_prompt_text

    batch_result = prompt_batch_check.check(root, batch_path)
    flat_findings = batch_result["batch"] + [f for rows in batch_result["packets"].values() for f in rows]
    assert [f for f in flat_findings if f["severity"] in ("error", "unverified")] == []

    refplan_path = root / "06_prompt/VPR-01.refplan.json"
    sidecar_path = root / "06_prompt/VPR-01.map.json"
    with (root / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as stream:
        board_rows = list(csv.DictReader(stream))
    sidecar_doc = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar_doc["fixed_block_baseline"] == "GEN-01@v1"
    rp_findings = refplan_check.check_refplan(
        json.loads(refplan_path.read_text(encoding="utf-8")),
        sidecar_doc,
        board_rows,
        project=root,
        prompt=(root / "06_prompt/VPR-01.md").read_text(encoding="utf-8"),
    )
    assert [f for f in rp_findings if f["severity"] == "error"] == []

    assert bundle_mod.check_bundle(root, "S01-C03") == []
    pv_sidecar = json.loads((root / "06_prompt/PV-S01-C03.map.json").read_text(encoding="utf-8"))
    pv_refplan = json.loads((root / "06_prompt/PV-S01-C03.refplan.json").read_text(encoding="utf-8"))
    assert pv_sidecar["previs_usage"] == "source_edit"
    assert pv_sidecar["target_model"] == "hf_mult_motion_control"
    assert pv_sidecar["target_host"] == "higgsfield"
    assert pv_sidecar["prompt_card"] == "hf_mult_motion_control"
    assert pv_sidecar["model_binding"] == {
        "prompt_card": "hf_mult_motion_control",
        "host": "higgsfield",
        "target_model": "hf_mult_motion_control",
        "status": "unverified",
        "evidence": "references/model-cards/cards/hf_mult_motion_control.json",
    }
    assert pv_refplan["elements"][0]["role"] == "camera_motion"
    assert pv_refplan["elements"][0]["slot_index"] == 1
    assert pv_refplan["uploads"][0]["kind"] == "video"
    assert pv_refplan["uploads"][0]["role"] == "camera_motion"
    assert pv_refplan["uploads"][0]["slot_index"] == 1
    pv_rp_findings = refplan_check.check_refplan(
        pv_refplan,
        pv_sidecar,
        board_rows,
        project=root,
        prompt=(root / "06_prompt/PV-S01-C03.md").read_text(encoding="utf-8"),
    )
    assert [f for f in pv_rp_findings if f["severity"] == "error"] == []
    batch_doc = json.loads(batch_path.read_text(encoding="utf-8"))
    assert [packet["gen"] for packet in batch_doc["packets"]] == ["GEN-01"]

    result = freeze_gmf(root, batch_path)
    assert result["ok"]
    gmf = load_gmf(root)
    assert [g.gen for g in gmf.gens] == ["GEN-01", "PV-S01-C03"]
    normal = next(g for g in gmf.gens if g.gen == "GEN-01")
    assert normal.target_model == "seedance_2_6_flash"
    assert normal.host == "newtake"
    assert normal.prompt_card == "seedance_2_6_flash"
    assert normal.compiled_path == "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt"
    assert normal.compiled_sha256 == sha(root / normal.compiled_path)

    state = compile_state(root)
    validate_state(state)
    verify_scope(state, root)
    assert [clip.id for clip in state.batch.clips] == ["GEN-01", "PV-S01-C03"]
    assert state.batch.edit_order == ("GEN-01", "PV-S01-C03")
    normal_clip = state.batch.clips[0]
    assert normal_clip.prompt.sha256 == normal.compiled_sha256
    assert normal_clip.provider_params["target_model"] == "seedance_2_6_flash"
    assert normal_clip.provider_params["host"] == "newtake"
    assert normal_clip.provider_params["prompt_card"] == "seedance_2_6_flash"
    assert {pin.id for pin in normal_clip.assets} == {
        "REF-CHR-01-front", "REF-LOC-02", "REF-S01-C01-P1", "REF-S01-C02-P1",
    }
    previs = next(g for g in gmf.gens if g.gen == "PV-S01-C03")
    assert previs.target_model == "hf_mult_motion_control"
    assert previs.host == "higgsfield"
    assert previs.prompt_card == "hf_mult_motion_control"
    assert previs.compiled_path == "06_prompt/PV-S01-C03.hf_mult_motion_control.compiled.txt"
    assert previs.compiled_sha256 == sha(root / previs.compiled_path)
    assert previs.map_path == "06_prompt/PV-S01-C03.map.json"
    assert previs.refplan_path == "06_prompt/PV-S01-C03.refplan.json"

    previs_clip = state.batch.clips[1]
    assert previs_clip.prompt.sha256 == previs.compiled_sha256
    assert previs_clip.provider_params["generation_mode"] == "video_edit"
    assert previs_clip.provider_params["previs_usage"] == "source_edit"
    assert previs_clip.provider_params["target_model"] == "hf_mult_motion_control"
    assert previs_clip.provider_params["host"] == "higgsfield"
    assert previs_clip.provider_params["prompt_card"] == "hf_mult_motion_control"
    assert previs_clip.provider_params["model_binding"]["target_model"] == "hf_mult_motion_control"
    assert previs_clip.provider_params["model_binding"]["evidence"] == "references/model-cards/cards/hf_mult_motion_control.json"
    assert previs_clip.provider_params["host_capability"]["target_model"] == "hf_mult_motion_control"
    assert previs_clip.provider_params["host_capability"]["video_reference_semantics"] == "edit_source"
    assert previs_clip.provider_params["host_capability"]["verified"] is False
    assert "REF-S01-C03-plate" in {pin.id for pin in previs_clip.assets}


def test_dialogue_spanning_normal_and_previs_is_post_owned_in_every_generation_unit(tmp_path):
    root = tmp_path
    artifacts = make_fixture(root)
    write_previs_bundle(root, artifacts)

    board_path = root / "04_board/index.csv"
    with board_path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
        fields = list(rows[0])
    for row in rows:
        row["dialogue"] = "D001"
        row["dialogue_text"] = '{"D001":"가자."}'
        row["speakers_onscreen"] = "CHR-01"
    with board_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    scr_path = root / "01_story/SCR.md"
    scr_path.write_text(scr_path.read_text(encoding="utf-8").replace('"start":0.5,"end":1.5', '"start":0.5,"end":5.0'), encoding="utf-8")
    current_record(artifacts, "SCR")["sha256"] = sha(scr_path)
    write_ledger(root, artifacts)

    res = spc.compile_project(root)

    assert res["errors"] == []
    normal_compiled = (root / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    assert "가자." not in normal_compiled
    assert "생성 오디오로 말하지 않는다" in normal_compiled
    previs_compiled = (root / "06_prompt/PV-S01-C03.hf_mult_motion_control.compiled.txt").read_text(encoding="utf-8")
    assert "가자." not in previs_compiled

    normal_sidecar = json.loads((root / "06_prompt/VPR-01.map.json").read_text(encoding="utf-8"))
    previs_sidecar = json.loads((root / "06_prompt/PV-S01-C03.map.json").read_text(encoding="utf-8"))
    assert all(shot["cut_audio_path"] == "separate" for shot in normal_sidecar["shots"])
    assert all(shot["cut_audio_path"] == "separate" for shot in previs_sidecar["shots"])
    assert any("D001" in (segment.get("dialogue") or []) for shot in normal_sidecar["shots"] for segment in shot["segments"])
    assert any("D001" in (segment.get("dialogue") or []) for shot in previs_sidecar["shots"] for segment in shot["segments"])
