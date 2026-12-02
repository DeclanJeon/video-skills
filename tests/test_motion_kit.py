from pathlib import Path
import sys
import wave
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from motion_kit import (
    EASING_FUNCTIONS,
    align_clauses_to_wav,
    build_bgm_silence_filter,
    build_sfx_track,
    check_no_emojis,
    draw_monitor_inset,
    draw_rgba_card,
    draw_single_headline_hud,
    draw_text_safe,
    export_ass,
    extract_silence_windows,
    lint_rhythm_sheet,
    load_style_bible,
    load_wav_envelope,
    make_backdrop,
)


def test_style_loader_presets_easing_and_pillow_multiline():
    for preset in ("ai_tech_explainer", "investigative_docu", "cultural_essay"):
        sb = load_style_bible(preset)
        assert sb.name == preset
        assert sb.target_cut_cv_min >= 0.20
        for t in (0.0, 0.25, 0.5, 1.0):
            val = sb.easing(t)
            assert -0.2 <= val <= 1.2
        assert sb.easing(0.0) == pytest.approx(0.0, abs=1e-5)
        assert sb.easing(1.0) == pytest.approx(1.0, abs=1e-5)

    assert check_no_emojis("클린 텍스트 [경고]") == []
    assert check_no_emojis("경고 🚨 테스트") != []

    im = Image.new("RGB", (400, 200), (10, 14, 23))
    draw = ImageDraw.Draw(im)
    font = ImageFont.load_default()
    draw_text_safe(draw, (20, 20), "Single line", font=font, fill=(255, 255, 255), anchor="la")
    draw_text_safe(draw, (20, 60), "Line 1\nLine 2", font=font, fill=(255, 255, 255), anchor="la")


def test_rhythm_linter_pass_and_anti_robotic_failures():
    good_sheet = {
        "format": "longform",
        "beats": [
            {"id": "b1", "start": 0.0, "end": 3.0, "beat_type": "hit", "sfx_events": [{"ts": 0.1, "kind": "card_slam"}]},
            {"id": "b2", "start": 3.0, "end": 10.0, "beat_type": "proof", "broll_inset": True},
            {"id": "b3", "start": 10.0, "end": 26.0, "beat_type": "expand", "sfx_events": [{"ts": 12.0, "kind": "chart_draw"}]},
            {"id": "b4", "start": 26.0, "end": 29.5, "beat_type": "breath", "silence_ms": 350},
            {"id": "b5", "start": 29.5, "end": 32.5, "beat_type": "hit"},
            {"id": "b6", "start": 32.5, "end": 130.0, "beat_type": "expand"},
        ],
    }
    res_ok = lint_rhythm_sheet(good_sheet)
    assert res_ok["ok"] is True, res_ok["errors"]
    assert res_ok["stats"]["cut_cv"] >= 0.22

    # Robotic metronome: every cut identical 5.0s
    robotic = {
        "format": "longform",
        "beats": [
            {"id": f"r{i}", "start": i * 5.0, "end": (i + 1) * 5.0, "beat_type": "hit"}
            for i in range(6)
        ],
    }
    res_bad = lint_rhythm_sheet(robotic)
    assert res_bad["ok"] is False
    assert any("metronome" in e.lower() for e in res_bad["errors"])
    assert any("consecutive" in e.lower() for e in res_bad["errors"])

    # SFX spam + SFX inside silence window
    spam = {
        "format": "shorts",
        "beats": [
            {
                "id": "s1",
                "start": 0.0,
                "end": 6.0,
                "beat_type": "hit",
                "silence_ms": 400,
                "sfx_events": [
                    {"ts": 0.5, "kind": "pop"},
                    {"ts": 1.2, "kind": "pop"},
                    {"ts": 2.0, "kind": "pop"},
                    {"ts": 5.8, "kind": "thud"},
                ],
            },
            {"id": "s2", "start": 6.0, "end": 14.0, "beat_type": "proof"},
        ],
    }
    res_spam = lint_rhythm_sheet(spam)
    assert res_spam["ok"] is False
    assert any("density" in e.lower() for e in res_spam["errors"])
    assert any("silence window" in e.lower() for e in res_spam["errors"])


def test_sfx_engine_all_packs_no_nan_and_valid_wav(tmp_path: Path):
    events = [
        (0.2, "card_slam"),
        (1.0, "counter_roll"),
        (2.4, "chart_draw"),
        (3.8, "terminal_type"),
        (6.2, "warning_thud"),
        (8.0, "highlight_sweep"),
        (10.0, "act_transition"),
        (11.5, "micro_silence"),
    ]
    for pack in ("tech_editorial", "investigative_docu", "cultural_essay"):
        out_wav = tmp_path / f"sfx_{pack}.wav"
        build_sfx_track(13.0, events, out_wav, pack=pack, enforce_budget=True)
        assert out_wav.exists()
        with wave.open(str(out_wav), "rb") as wf:
            assert wf.getnchannels() == 2
            assert wf.getframerate() == 48000
            samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        assert len(samples) > 0
        assert np.max(np.abs(samples)) <= int(0.96 * 32767)
        assert np.any(samples != 0)


def test_forced_captions_alignment_and_emoji_guard(tmp_path: Path):
    sr = 16000
    t = np.linspace(0.0, 4.0, sr * 4, dtype=np.float32)
    # Two clear speech-like bursts
    env = ((t > 0.2) & (t < 1.8)) | ((t > 2.1) & (t < 3.7))
    wav_sig = (np.sin(2 * np.pi * 220 * t) * 0.4 * env.astype(np.float32))
    pcm = (wav_sig * 32767).astype(np.int16)
    wav_path = tmp_path / "speech.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setparams((1, 2, sr, len(pcm), "NONE", "not compressed"))
        wf.writeframes(pcm.tobytes())

    clauses = ["첫 번째 문장입니다.", "두 번째 문장도 정확히 정렬됩니다."]
    pages = align_clauses_to_wav(clauses, wav_path, max_chars=24)
    assert len(pages) == 2
    assert pages[0]["end"] <= pages[1]["start"]
    assert "".join(pages[0]["lines"]) == clauses[0]

    ass_path = tmp_path / "out.ass"
    export_ass(pages, ass_path)
    assert ass_path.exists() and "첫 번째 문장입니다." in ass_path.read_text(encoding="utf-8")

    with pytest.raises(ValueError):
        align_clauses_to_wav(["이모지 금지 🚨"], wav_path)


def test_primitives_zero_occlusion_and_hud(tmp_path: Path):
    sb = load_style_bible("ai_tech_explainer")
    canvas = make_backdrop(1920, 1080, 1.5, sb)
    assert canvas.size == (1920, 1080)

    draw_rgba_card(canvas, (60, 150, 240, 320), sb)
    broll = Image.new("RGB", (1280, 720), (42, 165, 98))
    ix0, iy0, ix1, iy1 = draw_monitor_inset(canvas, broll, sb, top_label="YouTube Studio Evidence")
    # Center pixel inside the monitor inset must remain exact B-roll color (0% occlusion)
    cx, cy = (ix0 + ix1) // 2, (iy0 + iy1) // 2
    assert canvas.getpixel((cx, cy)) == (42, 165, 98)

    draw_single_headline_hud(canvas, "ACT 1", "단일 포컬 헤드라인", 0.45, sb, rms_val=0.7, clock_str="01:24")


def test_silence_filter_and_genre_routing(tmp_path: Path):
    sheet = {
        "beats": [
            {"start": 0.0, "end": 4.0, "beat_type": "hit"},
            {"start": 4.0, "end": 7.0, "beat_type": "breath", "silence_ms": 350},
        ]
    }
    windows = extract_silence_windows(sheet)
    assert windows == [(6.65, 7.0)]
    flt = build_bgm_silence_filter(windows, floor_db=-36.0)
    assert "between(t,6.650,7.000)" in flt
    assert build_bgm_silence_filter([]) == "anull"

    sys.path.insert(0, str(REPO_ROOT / "video-preproduction-skills" / "scripts"))
    import genre_profile as gp
    import genre_dir as gd

    gpr = gp.build("유튜브 AI 수익화 비교 모션그래픽 롱폼이랑 피더 쇼츠 같이 만들어줘")
    assert gpr["route"] == "R-CODE-MOTION"
    assert "O-FUNNEL-PAIR" in gpr["overlays"]
    assert gpr["medium_gap"] is False

    idx = gd.build(gpr, tmp_path / "brief")
    assert idx["recommended_kits"]["motion_preset"].endswith("ai_tech_explainer.yaml")
    assert idx["recommended_kits"]["thumbnail_card"].endswith("thumb.kr_ai_money_explainer.yaml")
