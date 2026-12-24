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


# ─────────────────────── 5. v2.0 Korean Movie Review Engine ───────────────────────

def test_plan_story_four_korean_archetypes_and_flucto_md_quotes(tmp_path: Path) -> None:
    md = tmp_path / "sample_flucto.md"
    md.write_text(
        "# 샘플 영화\n"
        "## [00:35]\n"
        "해설 문장입니다. >> 더 급한 것은 너무 늦었어. 계속 진행됩니다.\n"
        "## [02:10]\n"
        ">> 우리가 알고 있던 건 절반뿐이었어!\n",
        encoding="utf-8",
    )
    quotes = rm.parse_flucto_md_quotes(md)
    assert len(quotes) == 2
    assert quotes[0]["time_label"] == "00:35"
    assert "더 급한 것은 너무 늦었어" in quotes[0]["quote"]

    schema = json.loads((ROOT / "references" / "schemas" / "review-script-v1.schema.json").read_text(encoding="utf-8"))
    req_keys = set(schema["required"])
    valid_archs = set(schema["properties"]["archetype"]["enum"])

    for arch in ("kr_story_walkthrough", "kr_ending_thesis", "kr_promo_cliffhanger", "kr_concept_explainer", "kr_shorts_hook_loop"):
        proj = tmp_path / f"ps_{arch}"
        doc = rm.plan_story(proj, archetype=arch, work_title="호프", transcript_md=md)
        assert req_keys <= set(doc.keys())
        assert doc["archetype"] in valid_archs
        assert doc["candidate_quotes"]
        sl = rm.script_lint(proj)
        assert sl["ok"] is True, (arch, sl["findings"])
        if arch == "kr_promo_cliffhanger":
            assert doc["ending_withheld"] is True
            assert doc["spoiler_policy"] == "none"
        if arch in ("kr_story_walkthrough", "kr_promo_cliffhanger", "kr_shorts_hook_loop"):
            assert doc["clip_only_story"] is True

    # genre_profile archetype hints
    g_default = gp.build("영화 호프 리뷰 영상 만들어줘")
    assert g_default["route"] == "R-REVIEW"
    assert "review_submode:review_summary" in g_default["notes"]
    assert "review_archetype:kr_story_walkthrough" in g_default["notes"]
    g_promo = gp.build("영화 호프 무스포 홍보형 리뷰 만들어줘")
    assert g_promo["route"] == "R-REVIEW"
    assert "review_archetype:kr_promo_cliffhanger" in g_promo["notes"]
    g_concept = gp.build("영화 빅쇼트 현실 비교 쉽게 설명 리뷰 만들어줘")
    assert "review_archetype:kr_concept_explainer" in g_concept["notes"]
    g_thesis = gp.build("영화 호프 결말 해석 리뷰 영상 편집해줘")
    assert "review_archetype:kr_ending_thesis" in g_thesis["notes"]


def test_korean_phrase_chunker_zero_truncation_and_no_midword_split(tmp_path: Path) -> None:
    long_text = (
        "나홍진 감독은 영화가 끝나기 직전까지 외계인의 말에 자막을 붙이지 않았는데, "
        "그 짧은 몇 줄이 화면에 뜨는 순간 괴물이라 부르던 모든 장면이 완전히 다른 얼굴로 돌아옵니다."
    )
    assert len(long_text) > 85
    chunks = rm.chunk_korean_caption_phrases(long_text, target_chars=18, max_chars=24)
    assert len(chunks) >= 4
    # Zero character/word loss
    assert " ".join(chunks) == " ".join(long_text.split())
    # Every chunk obeys single-line breath cap
    assert all(len(c) <= 24 for c in chunks)

    # Verify ASS output has speaker-separated DX_QUOTE and SPOILER_BADGE with zero dropped tail words
    edl = {
        "canvas": [1920, 1080],
        "duration_s": 12.0,
        "caption_profile": str(ROOT / "references" / "review-caption-profiles" / "longform-ko-review-dual.json"),
        "hud": {"work_label": "호프", "show_chapter": True, "show_shot_counter": True},
        "attribution": {"onscreen_credit": "© Plus M"},
        "vo_segments": [
            {"id": "S1", "kind": "vo", "start_s": 0.0, "end_s": 8.0, "text": long_text, "emph": ["괴물이라"]},
            {"id": "S2", "kind": "dx_quote", "start_s": 8.2, "end_s": 10.0, "text": "더 급한 것은 너무 늦었어", "speaker": "범석"},
        ],
        "events": [
            {"event_id": "E1", "kind": "source_clip", "tl_start_s": 0.0, "tl_end_s": 8.0, "chapter": "도입", "shot_number": 1, "spoiler_badge": True},
            {"event_id": "E2", "kind": "dx_quote", "tl_start_s": 8.2, "tl_end_s": 10.0, "chapter": "대사", "shot_number": 2},
        ],
    }
    ass_path = tmp_path / "review.ass"
    rm._build_review_ass(edl, ass_path)
    ass_txt = ass_path.read_text(encoding="utf-8")
    assert "돌아옵니다." in ass_txt
    assert "[범석] “더 급한 것은 너무 늦었어”" in ass_txt
    assert "SPOILER_BADGE" in ass_txt
    assert "여기서부터 결말 스포일러 주의" in ass_txt


def test_dynamic_rhythm_reframe_cutins_and_spotlight_freeze(tmp_path: Path) -> None:
    src1 = _make_fixture_clip(tmp_path / "s1.mp4", "#335577", dur_s=10.0, freq=250)
    src2 = _make_fixture_clip(tmp_path / "s2.mp4", "#775533", dur_s=10.0, freq=350)
    vo_wav = _make_fixture_wav(tmp_path / "vo_long.wav", dur_s=28.0, freq=420)

    proj = tmp_path / "proj_rhythm"
    rm.intake(
        proj, [src1, src2],
        rights_status="fair_use_critique", submode="review_critique",
        archetype="kr_ending_thesis", spoiler_policy="partial_split",
        work_title="호프", copyright_holder="Plus M",
    )
    script = {
        "version": 1,
        "route": "R-REVIEW",
        "archetype": "kr_ending_thesis",
        "submode": "review_critique",
        "spoiler_policy": "partial_split",
        "segments": [
            {"id": "S1", "kind": "vo", "phase": "hook", "chapter": "도입", "text": "첫 장면이 모든 해석을 뒤집습니다.", "est_duration_s": 4.0},
            {"id": "S2", "kind": "vo", "phase": "setup", "chapter": "설정", "text": "그런데 초반의 작은 단서가 계속 반복됩니다.", "est_duration_s": 8.0},
            {"id": "S3", "kind": "vo", "phase": "escalation", "chapter": "분석", "text": "하지만 이 대사를 다시 보면 전혀 다른 뜻이 됩니다.", "intercut": "spotlight_freeze", "est_duration_s": 10.0},
            {"id": "S4", "kind": "vo", "phase": "climax", "chapter": "반전", "text": "결국 진짜 문제는 우리의 시선이었습니다.", "spoiler_zone": True, "est_duration_s": 4.0},
            {"id": "S5", "kind": "vo", "phase": "outro", "chapter": "결론", "text": "여러분은 어떻게 보셨나요?", "est_duration_s": 3.0},
        ],
    }
    sp = proj / "01_script" / "review-script-v1.json"
    sp.parent.mkdir(parents=True, exist_ok=True)
    sp.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    rm.align_narration(proj, vo_wav)
    edl = rm.match_beats(proj)
    raw_clips = [e for e in edl["events"] if e["kind"] == "source_clip"]
    assert raw_clips
    assert any(e.get("reframe_mode") in ("push_in", "tight_cu") for e in raw_clips)
    assert all(float(e.get("crop_loss_pct") or 0.0) <= 12.0 for e in raw_clips)
    assert any(e["kind"] == "spotlight_freeze" for e in edl["events"])
    assert any(e.get("spoiler_badge") is True for e in edl["events"])
    assert any(e.get("transition_in") == "dip_to_black" for e in edl["events"])

    rep = rfu.lint_review_edl(edl, intake=rm._read_json(proj / "00_review" / "review-intake-v1.json"))
    codes = {f["code"]: f["severity"] for f in rep["findings"]}
    assert "RFU12" not in codes, rep["findings"]
    assert codes.get("RFU13") != "BLOCK", rep["findings"]


def test_rfu11_to_rfu14_and_rsl06_to_rsl09_gates(tmp_path: Path) -> None:
    # RFU11: promo_cliffhanger with full_spoiler AND >85% feature ending tail
    edl11 = _base_edl(submode="review_summary", rights_status="promo_cliffhanger")
    edl11["archetype"] = "kr_promo_cliffhanger"
    edl11["spoiler_policy"] = "full_spoiler"
    edl11["events"][1].update({"src_in_s": 265.0, "src_out_s": 270.0})
    intake11 = {"sources": [{"source_id": "SRC-01", "probe": {"duration_s": 300.0}}]}
    f11 = [f for f in rfu.lint_review_edl(edl11, intake=intake11)["findings"] if f["code"] == "RFU11" and f["severity"] == "BLOCK"]
    assert len(f11) == 2

    # RFU12: metronomic 5 uniform consecutive cut durations
    edl12 = _base_edl()
    edl12["duration_s"] = 12.0
    edl12["vo_segments"] = [{"id": "S1", "start_s": 0.0, "end_s": 12.0, "text": "VO"}]
    edl12["events"] = [
        {"event_id": f"M{i}", "kind": "source_clip" if i % 2 == 0 else "spotlight_freeze",
         "tl_start_s": i * 2.0, "tl_end_s": (i + 1) * 2.0,
         "source_id": "SRC-01", "src_in_s": i * 10.0, "src_out_s": i * 10.0 + 2.0, "mute_source_audio": True}
        for i in range(6)
    ]
    assert any(f["code"] == "RFU12" and f["severity"] == "WARN" for f in rfu.lint_review_edl(edl12)["findings"])

    # RFU13: 25s timeline with >60% static text cards -> BLOCK
    edl13 = _base_edl()
    edl13["duration_s"] = 25.0
    edl13["vo_segments"] = [{"id": "S1", "start_s": 0.0, "end_s": 25.0, "text": "VO"}]
    edl13["events"] = [
        {"event_id": "T1", "kind": "chapter_card", "tl_start_s": 0.0, "tl_end_s": 10.0},
        {"event_id": "T2", "kind": "citation_card", "tl_start_s": 10.0, "tl_end_s": 18.0},
        {"event_id": "V1", "kind": "source_clip", "tl_start_s": 18.0, "tl_end_s": 21.0, "source_id": "SRC-01", "src_in_s": 1.0, "src_out_s": 4.0, "mute_source_audio": True},
        {"event_id": "G1", "kind": "grid_montage", "tl_start_s": 21.0, "tl_end_s": 25.0},
    ]
    assert any(f["code"] == "RFU13" and f["severity"] == "BLOCK" for f in rfu.lint_review_edl(edl13)["findings"])

    # RFU14: back-to-back dx_quote segments (<1.5s gap)
    edl14 = _base_edl()
    edl14["events"].append({
        "event_id": "E6", "kind": "dx_quote", "tl_start_s": 9.8, "tl_end_s": 11.2,
        "source_id": "SRC-01", "src_in_s": 50.0, "src_out_s": 51.4, "vocal_band_filter": True, "vo_paused": True,
    })
    assert any(f["code"] == "RFU14" and f["severity"] == "BLOCK" for f in rfu.lint_review_edl(edl14)["findings"])

    # RSL06-RSL09 script lint codes
    proj_sl = tmp_path / "proj_sl"
    long_vo = "가" * 190
    segs = [
        {"id": "S1", "kind": "vo", "text": long_vo, "est_duration_s": 30.0},
        {"id": "S2", "kind": "vo", "text": "인물이 걸어간다.", "est_duration_s": 3.0},
        {"id": "S3", "kind": "vo", "text": "문을 열고 들어간다.", "est_duration_s": 3.0},
        {"id": "S4", "kind": "vo", "text": "밥을 먹고 나온다.", "est_duration_s": 3.0},
        {"id": "S5", "kind": "vo", "text": "버스를 타고 이동한다.", "est_duration_s": 3.0},
        {"id": "S6", "kind": "vo", "text": "친구와 대화를 나눈다.", "est_duration_s": 3.0},
        {"id": "S7", "kind": "vo", "text": "집으로 돌아와 잠이 든다.", "est_duration_s": 3.0},
        {"id": "S8", "kind": "vo", "text": "최종 결말은 범인이 옆집 남자였다.", "est_duration_s": 4.0},
    ]
    sp = proj_sl / "01_script" / "review-script-v1.json"
    sp.parent.mkdir(parents=True, exist_ok=True)
    sp.write_text(json.dumps({
        "archetype": "kr_promo_cliffhanger",
        "submode": "review_summary",
        "spoiler_policy": "full_spoiler",
        "ending_withheld": True,
        "segments": segs,
    }, ensure_ascii=False), encoding="utf-8")
    sl_rep = rm.script_lint(proj_sl)
    sl_codes = {f["code"] for f in sl_rep["findings"]}
    assert {"RSL06", "RSL07", "RSL08", "RSL09"} <= sl_codes
    assert sl_rep["ok"] is False


def test_promo_cliffhanger_real_ffmpeg_e2e(tmp_path: Path) -> None:
    src1 = _make_fixture_clip(tmp_path / "trailer1.mp4", "#1d3557", dur_s=9.0, freq=260)
    src2 = _make_fixture_clip(tmp_path / "trailer2.mp4", "#e63946", dur_s=9.0, freq=340)
    vo_wav = _make_fixture_wav(tmp_path / "vo_promo.wav", dur_s=10.0, freq=430)
    bgm_wav = _make_fixture_wav(tmp_path / "bgm_promo.wav", dur_s=14.0, freq=170)

    proj = tmp_path / "proj_promo"
    rm.intake(
        proj, [src1, src2],
        rights_status="promo_cliffhanger", submode="review_summary",
        archetype="kr_promo_cliffhanger", media_kind="live_film",
        spoiler_policy="none", work_title="호프",
        copyright_holder="Plus M", director_or_studio="나홍진", year=2026,
        ott_links=["https://www.netflix.com/"],
    )
    rm.plan_story(proj, archetype="kr_promo_cliffhanger", work_title="호프")
    sl = rm.script_lint(proj)
    assert sl["ok"] is True, sl["findings"]

    rm.align_narration(proj, vo_wav)
    edl = rm.match_beats(proj, bgm_path=bgm_wav)
    assert edl["rights_status"] == "promo_cliffhanger"
    assert edl["archetype"] == "kr_promo_cliffhanger"

    rm.approve_edl(proj, "human-qa")
    receipt = rm.render(proj)
    assert receipt["fairuse_ok"] is True
    assert receipt["non_silent"]["ok"] is True
    assert receipt["probe"]["width"] == 1920
    assert receipt["probe"]["height"] == 1080
    assert Path(receipt["master_mp4"]).is_file()
    ass_txt = Path(receipt["captions_ass"]).read_text(encoding="utf-8")
    assert "[주인공] “우리가 알고 있던 사실은 전부 틀렸어”" in ass_txt

    pack = rm.package(proj)
    assert pack["spoiler_policy"] == "none"
    assert (proj / "05_out" / "PACKAGING.md").is_file()


def test_story_walkthrough_clip_only_semantic_scene_matching_e2e(tmp_path: Path) -> None:
    black_slate = _make_fixture_clip(tmp_path / "black_slate.mp4", "#020202", dur_s=6.0, freq=120)
    village = _make_fixture_clip(tmp_path / "village.mp4", "#4a6fa5", dur_s=8.0, freq=260)
    forest = _make_fixture_clip(tmp_path / "forest.mp4", "#2d6a4f", dur_s=8.0, freq=340)
    vo_wav = _make_fixture_wav(tmp_path / "vo_story.wav", dur_s=10.5, freq=430)
    bgm_wav = _make_fixture_wav(tmp_path / "bgm_story.wav", dur_s=16.0, freq=180)

    proj = tmp_path / "proj_story"
    rm.intake(
        proj, [black_slate, village, forest],
        rights_status="press_kit", submode="review_summary",
        archetype="kr_story_walkthrough", media_kind="live_film",
        spoiler_policy="full_spoiler", work_title="호프",
        copyright_holder="Plus M", director_or_studio="나홍진", year=2026,
    )
    cat_res = rm.catalog_scenes(proj, cols=4, rows=2, reset=True)
    assert cat_res["total_scenes"] >= 3
    assert Path(cat_res["sheets"][0]).is_file()

    cat_path = proj / "00_review" / "scene-catalog-v1.json"
    cat_doc = json.loads(cat_path.read_text(encoding="utf-8"))
    black_keys = {s["key"] for s in cat_doc["scenes"] if s["source_id"] == "SRC-01"}
    assert all(not s["usable_story_footage"] for s in cat_doc["scenes"] if s["source_id"] == "SRC-01")

    for s in cat_doc["scenes"]:
        if s["source_id"] == "SRC-02":
            s["tags"] = ["village", "opening"]
        elif s["source_id"] == "SRC-03":
            s["tags"] = ["forest", "chase"]
    cat_path.write_text(json.dumps(cat_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    village_sc = next(s for s in cat_doc["scenes"] if s["source_id"] == "SRC-02")
    forest_sc = next(s for s in cat_doc["scenes"] if s["source_id"] == "SRC-03")
    script = {
        "version": 1,
        "route": "R-REVIEW",
        "archetype": "kr_story_walkthrough",
        "submode": "review_summary",
        "spoiler_policy": "full_spoiler",
        "clip_only_story": True,
        "segments": [
            {
                "id": "S01", "kind": "vo", "phase": "hook", "chapter": "호포항의 아침",
                "text": "고요한 마을 호포항에 기괴한 흔적이 발견됩니다.",
                "scene_tags": ["village"],
                "matched_scenes": [{"source_id": "SRC-02", "scene_id": village_sc["scene_id"], "src_in_s": 0.2, "src_out_s": 2.4}],
                "est_duration_s": 3.5,
            },
            {
                "id": "S02", "kind": "dx_quote", "phase": "escalation", "chapter": "경고",
                "text": "지금 당장 산으로 가지 마!", "speaker": "범석",
                "source_id": "SRC-03", "src_in_s": 0.5, "src_out_s": 2.0,
                "est_duration_s": 1.5,
            },
            {
                "id": "S03", "kind": "vo", "phase": "escalation", "chapter": "숲속 추적",
                "text": "하지만 사냥꾼들은 안개 낀 숲속으로 끝까지 추적합니다.",
                "scene_tags": ["forest", "chase"],
                "matched_scenes": [{"source_id": "SRC-03", "scene_id": forest_sc["scene_id"], "src_in_s": 3.2, "src_out_s": 5.5}],
                "est_duration_s": 3.5,
            },
            {
                "id": "S04", "kind": "vo", "phase": "outro", "chapter": "결말",
                "text": "결국 살아남은 사람들은 무너진 마을 위로 다시 걸음을 내딛습니다.",
                "scene_tags": ["village"],
                "est_duration_s": 3.2,
            },
        ],
    }
    sp = proj / "01_script" / "review-script-v1.json"
    sp.parent.mkdir(parents=True, exist_ok=True)
    sp.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    sl = rm.script_lint(proj)
    assert sl["ok"] is True, sl["findings"]
    rm.align_narration(proj, vo_wav)
    edl = rm.match_beats(proj, bgm_path=bgm_wav)
    assert edl["clip_only_story"] is True
    assert all(ev["kind"] in ("source_clip", "dx_quote") for ev in edl["events"]), edl["events"]
    assert all(f"{ev.get('source_id')}#{ev.get('scene_id')}" not in black_keys for ev in edl["events"])
    assert any(ev.get("source_id") == "SRC-02" for ev in edl["events"])
    assert any(ev.get("source_id") == "SRC-03" for ev in edl["events"])

    rep = rfu.lint_review_edl(edl, intake=rm._read_json(proj / "00_review" / "review-intake-v1.json"))
    assert rep["ok"] is True, rep["findings"]
    assert rep["clip_only_story"] is True
    assert rep["metrics"]["text_card_ratio"] == 0.0
    assert not any(f["code"] in ("RFU02", "RFU07") for f in rep["findings"])

    rm.approve_edl(proj, "human-qa")
    receipt = rm.render(proj)
    assert receipt["fairuse_ok"] is True
    assert receipt["non_silent"]["ok"] is True
    assert receipt["probe"]["width"] == 1920
    assert receipt["probe"]["height"] == 1080
    pack = rm.package(proj)
    assert pack["titles"][0]["formula"] == "story_incident_hook"
