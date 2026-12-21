"""DES-89 Movie & Anime Review Mode (`R-REVIEW`) unit & real FFmpeg E2E tests."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
CAP_SCRIPTS = ROOT / "video-postproduction-skills" / "caption-direction" / "scripts"
CAP_ASSETS = ROOT / "video-postproduction-skills" / "caption-direction" / "assets"
for p in (SCRIPTS, PRE_SCRIPTS, CAP_SCRIPTS, CAP_ASSETS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_ass  # noqa: E402
from caption_design.profiles import CaptionStyleProfile, load_profile  # noqa: E402
import genre_profile as gp  # noqa: E402
import project_home  # noqa: E402
import review_fairuse_lint as rfu  # noqa: E402
import review_mode as rm  # noqa: E402
import stage_bridge  # noqa: E402


# ─────────────────────── 1. Routing & Taxonomy ───────────────────────

def test_review_mode_routing_and_submodes() -> None:
    g_movie = gp.build("영화 기생충 결말 해석 리뷰 영상 편집해줘")
    assert g_movie["route"] == "R-REVIEW"
    assert g_movie["question"] is None
    assert "review_submode:review_critique" in g_movie["notes"]

    g_anime = gp.build("진격의 거인 애니메이션 리뷰 영상 만들어줘")
    assert g_anime["route"] == "R-REVIEW"
    assert g_anime["question"] is None

    g_shorts = gp.build("주술회전 떡밥 해석 쇼츠 60초 만들어줘")
    assert g_shorts["route"] == "R-REVIEW"
    assert "review_submode:review_shorts" in g_shorts["notes"]
    assert g_shorts["delivery"]["vertical_mode"] == "native_9x16"

    g_summary = gp.build("영화 기생충 결말 포함 요약 리뷰 만들어줘")
    assert g_summary["route"] == "R-REVIEW"
    assert "review_submode:review_summary" in g_summary["notes"]

    # Non-regression: existing movie_recap catalog phrase and generic anime question stay intact.
    g_recap = gp.build("소재로 영화 요약 영상 1인칭 시점 유튜브 쇼츠 세로 네이티브 9:16 60초 만들어줘 (기획까지)")
    assert g_recap["route"] == "R-NARRATION"
    g_gen_anime = gp.build("애니메이션 3분 판타지")
    assert g_gen_anime["question"] is not None and g_gen_anime["question"]["axis"] == "medium_family"


def test_folder_bucket_and_stage_bridge_for_review(tmp_path: Path) -> None:
    cls = project_home.classify("영화 기생충 결말 해석 리뷰 영상 편집해줘")
    assert cls["bucket"] == "28_리뷰-해설"

    proj = tmp_path / "rev_proj"
    (proj / "00_review").mkdir(parents=True)
    (proj / "00_review" / "review-intake-v1.json").write_text('{"version":1}', encoding="utf-8")
    payload = stage_bridge.build_bridge_payload(project=proj, stage="S0", goal="final", genre=None)
    assert payload["route"] == "R-REVIEW"
    assert any("review_mode.py" in c for c in payload["mandatory_commands"])
    assert any("review_fairuse_lint.py" in c for c in payload["mandatory_commands"])


# ─────────────────────── 2. Review Caption Profiles ───────────────────────

def test_review_caption_profiles_validate_and_compile_ass() -> None:
    pdir = ROOT / "references" / "review-caption-profiles"
    expected = ("longform-ko-review-hud.json", "longform-ko-review-dual.json", "shorts-ko-review-impact.json")
    for fname in expected:
        fp = pdir / fname
        assert fp.is_file(), fname
        prof = CaptionStyleProfile.model_validate_json(fp.read_text(encoding="utf-8"))
        loaded = load_profile(fp)
        assert loaded.name == prof.name
        cues = {
            "pages": [
                {"start": 0.0, "end": 2.4, "lines": ["첫 장면이 결말이었다"], "emph": ["결말이었다"]},
            ]
        }
        ass_text, _ = build_ass.build_ass_text(cues, loaded, mode="vo")
        assert "Dialogue:" in ass_text
        assert "결말이었다" in ass_text


# ─────────────────────── 3. RFU01–RFU10 Fair-Use Gate ───────────────────────

def _base_edl(submode: str = "review_critique", rights_status: str = "fair_use_critique") -> dict:
    return {
        "version": 1,
        "route": "R-REVIEW",
        "submode": submode,
        "media_kind": "live_film",
        "rights_status": rights_status,
        "spoiler_policy": "partial_split",
        "approval_state": "approved",
        "approved_by": "reviewer",
        "canvas": [1920, 1080],
        "fps": 30.0,
        "duration_s": 12.0,
        "vo_segments": [{"id": "S1", "start_s": 0.0, "end_s": 10.0, "text": "해설 내레이션"}],
        "attribution": {
            "copyright_holder": "Studio X",
            "description_notice": "비평·해석 인용 안내",
            "onscreen_credit": "© Studio X",
        },
        "events": [
            {"event_id": "E1", "kind": "chapter_card", "tl_start_s": 0.0, "tl_end_s": 2.0},
            {"event_id": "E2", "kind": "source_clip", "tl_start_s": 2.0, "tl_end_s": 4.5, "source_id": "SRC-01", "src_in_s": 10.0, "src_out_s": 12.5, "mute_source_audio": True},
            {"event_id": "E3", "kind": "citation_card", "tl_start_s": 4.5, "tl_end_s": 7.0},
            {"event_id": "E4", "kind": "dx_quote", "tl_start_s": 7.0, "tl_end_s": 9.0, "source_id": "SRC-01", "src_in_s": 30.0, "src_out_s": 32.0, "vocal_band_filter": True, "vo_paused": True},
            {"event_id": "E5", "kind": "grid_montage", "tl_start_s": 9.0, "tl_end_s": 12.0},
        ],
    }


def test_rfu_passes_on_compliant_edl() -> None:
    rep = rfu.lint_review_edl(_base_edl())
    assert rep["ok"] is True, rep["findings"]
    assert rep["block_count"] == 0


def test_rfu_blocks_every_violation_code() -> None:
    # RFU01: overly long raw clip
    e1 = _base_edl()
    e1["events"][1]["tl_end_s"] = 10.0
    assert any(f["code"] == "RFU01" and f["severity"] == "BLOCK" for f in rfu.lint_review_edl(e1)["findings"])

    # RFU03: unmuted source clip
    e3 = _base_edl()
    e3["events"][1]["mute_source_audio"] = False
    assert any(f["code"] == "RFU03" and f["severity"] == "BLOCK" for f in rfu.lint_review_edl(e3)["findings"])

    # RFU04: dx_quote too long / missing vocal band filter / VO collision
    e4 = _base_edl()
    e4["events"][3]["tl_end_s"] = 12.0
    e4["events"][3]["vocal_band_filter"] = False
    e4["events"][3]["vo_paused"] = False
    codes4 = [f["code"] for f in rfu.lint_review_edl(e4)["findings"] if f["severity"] == "BLOCK"]
    assert codes4.count("RFU04") == 3

    # RFU06: insufficient transformative coverage
    e6 = _base_edl()
    e6["vo_segments"] = []
    e6["events"] = [
        {"event_id": "A", "kind": "source_clip", "tl_start_s": 0.0, "tl_end_s": 4.0, "source_id": "SRC-01", "src_in_s": 0.0, "src_out_s": 4.0, "mute_source_audio": True},
        {"event_id": "B", "kind": "source_clip", "tl_start_s": 4.0, "tl_end_s": 8.0, "source_id": "SRC-01", "src_in_s": 20.0, "src_out_s": 24.0, "mute_source_audio": True},
        {"event_id": "C", "kind": "source_clip", "tl_start_s": 8.0, "tl_end_s": 12.0, "source_id": "SRC-01", "src_in_s": 40.0, "src_out_s": 44.0, "mute_source_audio": True},
    ]
    assert any(f["code"] == "RFU06" and f["severity"] == "BLOCK" for f in rfu.lint_review_edl(e6)["findings"])

    # RFU08: 5 consecutive chronological source clips
    e8 = _base_edl()
    e8["duration_s"] = 15.0
    e8["vo_segments"] = [{"id": "S1", "start_s": 0.0, "end_s": 15.0, "text": "VO"}]
    e8["events"] = [
        {"event_id": f"C{i}", "kind": "source_clip", "tl_start_s": i * 2.0, "tl_end_s": (i + 1) * 2.0,
         "source_id": "SRC-01", "src_in_s": i * 2.5, "src_out_s": i * 2.5 + 2.0, "mute_source_audio": True}
        for i in range(5)
    ]
    assert any(f["code"] == "RFU08" and f["severity"] == "BLOCK" for f in rfu.lint_review_edl(e8)["findings"])

    # RFU09: unverified rights_status
    e9 = _base_edl(rights_status="unverified")
    assert any(f["code"] == "RFU09" and f["severity"] == "BLOCK" for f in rfu.lint_review_edl(e9)["findings"])

    # RFU10: mirror_flip + excessive crop + extreme speed
    e10 = _base_edl()
    e10["events"][1].update({"mirror_flip": True, "crop_loss_pct": 28.0, "speed": 1.6})
    f10 = [f for f in rfu.lint_review_edl(e10)["findings"] if f["code"] == "RFU10" and f["severity"] == "BLOCK"]
    assert len(f10) == 3

    # Licensed with valid hash relaxes RFU01 but STILL blocks RFU03 & RFU10!
    elic = _base_edl(rights_status="licensed")
    elic["license_evidence_sha256"] = hashlib.sha256(b"license").hexdigest()
    elic["events"][1]["tl_end_s"] = 10.0
    elic["events"][1]["mute_source_audio"] = False
    rep_lic = rfu.lint_review_edl(elic)
    assert rep_lic["licensed_relaxed"] is True
    assert any(f["code"] == "RFU01" and f["severity"] == "INFO" for f in rep_lic["findings"])
    assert any(f["code"] == "RFU03" and f["severity"] == "BLOCK" for f in rep_lic["findings"])


# ─────────────────────── 4. Real FFmpeg E2E Pipeline ───────────────────────

def _make_fixture_clip(path: Path, color: str, dur_s: float = 8.0, freq: int = 330) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c={color}:s=1280x720:r=30:d={dur_s}",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={dur_s}:sample_rate=48000",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", str(path),
        ],
        capture_output=True, check=True, timeout=60,
    )
    return path


def _make_fixture_wav(path: Path, dur_s: float = 9.0, freq: int = 440) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={dur_s}:sample_rate=48000",
            "-ac", "2", "-c:a", "pcm_s24le", str(path),
        ],
        capture_output=True, check=True, timeout=30,
    )
    return path


@pytest.mark.parametrize("submode,exp_w,exp_h", [
    ("review_critique", 1920, 1080),
    ("review_shorts", 1080, 1920),
])
def test_review_mode_real_ffmpeg_e2e(tmp_path: Path, submode: str, exp_w: int, exp_h: int) -> None:
    src1 = _make_fixture_clip(tmp_path / "src1.mp4", "#224488", dur_s=8.0, freq=260)
    src2 = _make_fixture_clip(tmp_path / "src2.mp4", "#884422", dur_s=8.0, freq=390)
    vo_wav = _make_fixture_wav(tmp_path / "vo.wav", dur_s=8.5, freq=420)
    bgm_wav = _make_fixture_wav(tmp_path / "bgm.wav", dur_s=12.0, freq=180)
    poster = tmp_path / "poster.png"
    Image.new("RGB", (600, 900), (60, 90, 140)).save(poster)

    proj = tmp_path / f"proj_{submode}"
    rm.intake(
        proj, [src1, src2], stills=[poster],
        rights_status="fair_use_critique", submode=submode,
        media_kind="anime" if submode == "review_shorts" else "live_film",
        spoiler_policy="partial_split",
        work_title="테스트 영화", copyright_holder="Test Studio",
        director_or_studio="감독 A", year=2026,
        ott_links=["https://example.com/watch"],
    )

    script = {
        "submode": submode,
        "spoiler_policy": "partial_split",
        "segments": [
            {"id": "S1", "kind": "vo", "chapter": "도입 훅", "text": "첫 장면의 구도가 마지막 반전을 미리 예고합니다.", "emph": ["반전을"], "est_duration_s": 3.0},
            {"id": "S2", "kind": "dx_quote", "chapter": "명대사 인용", "text": "여기서 끝이 아니야", "est_duration_s": 1.6, "source_id": "SRC-01", "src_in_s": 1.0, "src_out_s": 2.6},
            {"id": "S3", "kind": "vo", "chapter": "핵심 분석", "text": "카메라 거리와 조명이 캐릭터의 심리를 선명하게 드러냅니다.", "emph": ["심리를"], "est_duration_s": 3.0},
            {"id": "S4", "kind": "vo", "chapter": "평결", "text": "다음 편에서 숨겨진 복선을 계속 분석합니다.", "est_duration_s": 2.5},
        ],
    }
    sp = proj / "01_script" / "review-script-v1.json"
    sp.parent.mkdir(parents=True, exist_ok=True)
    sp.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    sl = rm.script_lint(proj)
    assert sl["ok"] is True, sl["findings"]

    al = rm.align_narration(proj, vo_wav)
    assert al["status"] == "VOICE_LOCKED"

    edl = rm.match_beats(proj, bgm_path=bgm_wav)
    assert edl["approval_state"] == "proposal"

    # Unapproved render MUST fail closed
    with pytest.raises(PermissionError, match="approved"):
        rm.render(proj)

    # Approve -> fairuse-lint -> render -> package
    rm.approve_edl(proj, "human-qa")
    receipt = rm.render(proj)
    assert receipt["fairuse_ok"] is True
    assert receipt["non_silent"]["ok"] is True
    assert receipt["probe"]["width"] == exp_w
    assert receipt["probe"]["height"] == exp_h
    assert Path(receipt["master_mp4"]).is_file()
    assert Path(receipt["contact_sheet"]).is_file()
    assert Path(receipt["timeline_edl"]).is_file()

    pack = rm.package(proj)
    assert len(pack["titles"]) == 3
    assert pack["description"]["chapters"]
    assert pack["description"]["fair_use_and_contact"]
    assert Path(pack["thumbnail_spec"]["preview_path"]).is_file()
    assert (proj / "05_out" / "PACKAGING.md").is_file()
