import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

from cp2.ledger import Ledger  # noqa: E402
from production.upstream import CoverageEnvelope, derive_asset_uses, derive_coverage  # noqa: E402
from project_pre_to_pro import project_pre_to_pro  # noqa: E402


def _setup_project(tmp_path: Path, *, lcut: bool = False, hybrid: bool = False):
    board = tmp_path / "04_board"
    board.mkdir()
    book = Ledger.load(tmp_path)
    header = {
        "BMK": [],
        "bmk_unknown_reason": "fixture",
        "runtime_s": 4.0,
        "aspect": "16:9",
        "fps": 24,
        "audio_path": "hybrid" if hybrid else "native",
    }
    if hybrid:
        header["hybrid_strategy"] = "cut_level"
        header["production_tier"] = "hybrid_still_i2v"

    docs = {
        "BRF": "# BRF\n",
        "BOR": "# BOR\n",
        "SYN": "# SYN\n",
        "PLT": "## B01\n",
        "SCR": "## S01\n- D001: 잠깐만요.\n",
        "DNT": "## S01\n",
        "WLD": "# WLD\n",
        "SND": "# SND\n",
        "LOOK-01": "# LOOK\n",
        "CAM-01": "# CAM\n",
        "CHR-01": "## anchor\nHero\n",
        "VOC-01": "# VOC\n",
        "MUS-01": "# BGM\n",
    }
    for key, text in docs.items():
        p = tmp_path / f"{key}.md"
        p.write_text(text, encoding="utf-8")
        book.register(key, p, 1, [])
        if key in ("BRF", "BOR", "SYN", "PLT", "SCR", "DNT", "WLD", "SND"):
            header[key] = f"{key}@v1"
        elif key == "LOOK-01":
            header["LOOK"] = ["LOOK-01@v1"]

    vref = tmp_path / "REF-CHR-01-voice.wav"
    vref.write_bytes(b"RIFF-voice")
    book.register("REF-CHR-01-voice", vref, 1, [])

    base = dict.fromkeys(
        "speakers_onscreen speakers_offscreen wardrobe location props lighting performance ambience sfx vfx continuity".split(),
        "none(테스트)",
    )
    rows = [
        dict(
            base,
            cut="S01-C01",
            t_start="0",
            t_end="2",
            beats="PLT@v1.B01",
            scene="SCR@v1.S01",
            dialogue="D001",
            dialogue_text='{"D001":"잠깐만요."}',
            characters_visible="CHR-01@v1",
            speakers_onscreen="CHR-01@v1",
            voice="VOC-01@v1",
            voice_ref="REF-CHR-01-voice@v1",
            music="MUS-01@v1(post_only)",
            camera="CAM-01@v1",
            look="LOOK-01@v1",
            transition_in="hardcut",
            transition_out="hardcut",
            panels="S01-C01-P1",
            scene_note="DNT@v1#S01",
            render_mode="i2v" if hybrid else "",
            cut_audio_path="native" if hybrid else "",
        )
    ]
    if lcut:
        rows[0]["segments"] = "lcut:D001>S01-C02"
        rows.append(
            dict(
                base,
                cut="S01-C02",
                t_start="2",
                t_end="4",
                beats="PLT@v1.B01",
                scene="SCR@v1.S01",
                dialogue="D001",
                dialogue_text='{"D001":"잠깐만요."}',
                characters_visible="CHR-01@v1",
                speakers_onscreen="CHR-01@v1",
                voice="VOC-01@v1",
                voice_ref="REF-CHR-01-voice@v1",
                music="MUS-01@v1(post_only)",
                camera="CAM-01@v1",
                look="LOOK-01@v1",
                transition_in="hardcut",
                transition_out="hardcut",
                panels="S01-C02-P1",
                scene_note="DNT@v1#S01",
                segments="lcut:D001>S01-C02",
            )
        )
    else:
        rows.append(
            dict(
                base,
                cut="S01-C02",
                t_start="2",
                t_end="4",
                beats="PLT@v1.B01",
                scene="SCR@v1.S01",
                dialogue="none(무대사)",
                dialogue_text="{}",
                characters_visible="CHR-01@v1",
                voice="none(무대사)",
                voice_ref="none(무대사)",
                music="MUS-01@v1(post_only)",
                camera="CAM-01@v1",
                look="LOOK-01@v1",
                transition_in="hardcut",
                transition_out="hardcut",
                panels="S01-C02-P1",
                scene_note="DNT@v1#S01",
                render_mode="still_motion" if hybrid else "",
                cut_audio_path="silent" if hybrid else "",
            )
        )

    (board / "index-header.json").write_text(json.dumps(header), encoding="utf-8")
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def test_standard_project_projection_defers_bgm_and_binds_voice(tmp_path: Path) -> None:
    _setup_project(tmp_path)
    code, res = project_pre_to_pro(tmp_path)
    assert code == 0, res
    assert res["projection_mode"] == "project"
    assert res["deferred_post_cue_count"] == 1

    cov_path = tmp_path / "production-coverage-v1.json"
    env = CoverageEnvelope.model_validate_json(cov_path.read_bytes())
    assert env.origin is not None
    assert env.origin.path == "production-input-v1.json"
    assert {c.id for c in env.deferred_post_cues} == {"MUS-01"}
    assert all("MUS-01" not in r.id for r in env.requirements)
    assert any(u.pin.id == "REF-CHR-01-voice" for u in env.asset_uses)
    assert derive_coverage(tmp_path / env.origin.path) == env.requirements
    assert derive_asset_uses(tmp_path / env.origin.path) == env.asset_uses


def test_lcut_projection_uses_coverage_envelope(tmp_path: Path) -> None:
    _setup_project(tmp_path, lcut=True)
    code, res = project_pre_to_pro(tmp_path)
    assert code == 0, res
    assert res["projection_mode"] == "coverage_envelope_lcut"
    env = CoverageEnvelope.model_validate_json((tmp_path / "production-coverage-v1.json").read_bytes())
    speech_ids = {r.id for r in env.requirements if r.modality == "audio"}
    assert speech_ids == {"speech:S01-C01:D001", "speech:S01-C02:D001"}


def test_hybrid_projection_records_still_manifest_in_source_map(tmp_path: Path) -> None:
    _setup_project(tmp_path, hybrid=True)
    hm_dir = tmp_path / "07_takes" / "hybrid_stills"
    hm_dir.mkdir(parents=True)
    (hm_dir / "hybrid-still-manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "clips": [{"cut": "S01-C02", "output_path": "STILL-S01-C02.mp4", "output_sha256": "a" * 64}],
            }
        ),
        encoding="utf-8",
    )
    code, res = project_pre_to_pro(tmp_path)
    assert code == 0, res
    smap = json.loads((tmp_path / "production-source-map-v1.json").read_text(encoding="utf-8"))
    assert smap["production_tier"] == "hybrid_still_i2v"
    assert smap["cuts"][1]["render_mode"] == "still_motion"
    assert smap["cuts"][1]["still_motion_clip"]["output_sha256"] == "a" * 64


def test_guards_block_lint_errors_and_combined_ledger(tmp_path: Path) -> None:
    _setup_project(tmp_path)
    # Break index-header.json -> exit 2, no output written
    hdr = json.loads((tmp_path / "04_board" / "index-header.json").read_text(encoding="utf-8"))
    del hdr["SYN"]
    (tmp_path / "04_board" / "index-header.json").write_text(json.dumps(hdr), encoding="utf-8")
    code, res = project_pre_to_pro(tmp_path)
    assert code == 2
    assert res["ok"] is False
    assert not (tmp_path / "production-input-v1.json").exists()

    # Combined ledger with production namespace -> exit 2
    raw = json.loads((tmp_path / "ledger.json").read_text(encoding="utf-8"))
    raw["production"] = {}
    (tmp_path / "ledger.json").write_text(json.dumps(raw), encoding="utf-8")
    code, res = project_pre_to_pro(tmp_path)
    assert code == 2
    assert res["blockers"][0]["code"] == "combined_ledger_production_namespace"


def test_narration_cut_projects_with_reserved_narrator_token(tmp_path: Path) -> None:
    """NAR is a voice-only speaker: it must not be resolved as a CHR record, and its voice ref stays in the closure."""
    _setup_project(tmp_path)
    book = Ledger.load(tmp_path)
    narrator = tmp_path / "REF-NAR-voice.wav"
    narrator.write_bytes(b"RIFF-narrator")
    book.register("REF-NAR-voice", narrator, 1, [])

    index = tmp_path / "04_board" / "index.csv"
    with index.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rows[0].update(speakers_onscreen="none(테스트)", speakers_offscreen="NAR", voice_ref="REF-NAR-voice@v1")
    with index.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    code, res = project_pre_to_pro(tmp_path)
    assert code == 0, res
    env = CoverageEnvelope.model_validate_json((tmp_path / "production-coverage-v1.json").read_bytes())
    assert any(u.pin.id == "REF-NAR-voice" and u.shot == "S01-C01" for u in env.asset_uses)
    assert not any(u.pin.id == "NAR" for u in env.asset_uses)


def test_projection_latches_the_manifest_requirement_when_prompts_exist(tmp_path: Path) -> None:
    """Skipping `generation_manifest.py freeze` must not leave production unguarded (DES-37)."""
    _setup_project(tmp_path)
    (tmp_path / "06_prompt").mkdir()
    (tmp_path / "06_prompt" / "VPR-01.md").write_text("[B1]\nprompt\n", encoding="utf-8")
    code, res = project_pre_to_pro(tmp_path)
    assert code == 0, res
    smap = json.loads((tmp_path / "production-source-map-v1.json").read_text(encoding="utf-8"))
    assert smap["gmf_required"] is True


def test_projection_without_generation_prompts_needs_no_manifest(tmp_path: Path) -> None:
    _setup_project(tmp_path)
    code, res = project_pre_to_pro(tmp_path)
    assert code == 0, res
    smap = json.loads((tmp_path / "production-source-map-v1.json").read_text(encoding="utf-8"))
    assert smap.get("gmf_required") is not True


def test_latched_projection_blocks_prepare_until_a_manifest_is_frozen(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT / "video-production-skills"))
    from production.gmf import armed
    _setup_project(tmp_path)
    (tmp_path / "06_prompt").mkdir()
    (tmp_path / "06_prompt" / "VPR-01.md").write_text("[B1]\nprompt\n", encoding="utf-8")
    project_pre_to_pro(tmp_path)
    assert armed(tmp_path) is True and not (tmp_path / "generation-manifest-v1.json").exists()
