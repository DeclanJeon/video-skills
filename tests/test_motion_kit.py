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
    audit_sources,
    build_ambient_bed,
    build_bgm_silence_filter,
    build_sfx_track,
    check_no_emojis,
    compile_storyboard,
    draw_archive_doc,
    draw_broll_graded,
    draw_broll_split_panel,
    draw_highlighter_sweep,
    draw_infographic_bar_chart,
    draw_infographic_donut_gauge,
    draw_infographic_network_spread,
    draw_infographic_timeline_bar,
    draw_monitor_inset,
    draw_reference_card,
    draw_rgba_card,
    draw_single_headline_hud,
    draw_split_collage,
    draw_stamp_slam,
    draw_text_in_box,
    draw_text_safe,
    apply_cut_transition,
    sanitize_caption_text,
    export_ass,
    export_rhythm_sheet,
    extract_silence_windows,
    font_mono_safe,
    lint_rhythm_sheet,
    load_style_bible,
    load_taxonomy,
    load_wav_envelope,
    make_backdrop,
    recommend_genre_blueprint,
    select_techniques_for_beats,
    wrap_text,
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


def test_storyboard_compiler_and_rhythm_export():
    tl = [
        {"i": 0, "start": 0.0, "end": 2.5, "text": "첫 문장입니다."},
        {"i": 1, "start": 2.6, "end": 6.0, "text": "둘째 문장입니다."},
        {"i": 2, "start": 6.1, "end": 12.0, "text": "셋째 문장입니다."},
        {"i": 3, "start": 12.1, "end": 22.0, "text": "넷째 문장입니다."},
        {"i": 4, "start": 22.1, "end": 25.0, "text": "다섯째 문장입니다."},
        {"i": 5, "start": 25.1, "end": 125.0, "text": "여섯째 문장입니다."},
    ]
    scenes_def = [
        {"scene_id": "S01", "title": "도입", "cuts": [
            {"units": [0, 0], "beat_type": "hit", "mode": "broll_full"},
            {"units": [1, 1], "beat_type": "proof", "mode": "monitor_inset"},
            {"units": [2, 2], "beat_type": "expand", "mode": "motion_data"},
        ]},
        {"scene_id": "S02", "title": "전개", "cuts": [
            {"units": [3, 3], "beat_type": "expand", "mode": "archive_doc"},
            {"units": [4, 4], "beat_type": "breath", "mode": "breath_card", "params": {"silence_ms": 300}},
            {"units": [5, 5], "beat_type": "expand", "mode": "broll_full"},
        ]},
    ]
    sb = compile_storyboard(tl, scenes_def, fps=30)
    assert sb["total_frames"] == 125 * 30
    assert sum(s["nframes"] for s in sb["scenes"]) == sb["total_frames"]
    rs = export_rhythm_sheet(sb, project="test-ep")
    res = lint_rhythm_sheet(rs)
    assert res["ok"] is True, res["errors"]

    with pytest.raises(ValueError):
        compile_storyboard(tl, [{"scene_id": "S01", "cuts": [{"units": [0, 1]}]}])


def test_source_audit_and_new_primitives(tmp_path: Path):
    sdir = tmp_path / "06_sources"
    (sdir / "images").mkdir(parents=True)
    (sdir / "clips").mkdir(parents=True)
    # Create valid image + low-res image
    Image.new("RGB", (800, 1000), (40, 80, 120)).save(sdir / "images" / "poster.jpg")
    Image.new("RGB", (200, 200), (10, 10, 10)).save(sdir / "images" / "tiny.png")

    manifest = audit_sources(sdir)
    assert manifest["ok"] is True
    assert len(manifest["images"]) == 2
    assert any("low_res" in w for w in manifest["warnings"])
    assert (sdir / "images_preview.jpg").exists()

    # Primitives: font_mono_safe, reference_card, broll_graded, archive_doc, split_collage
    f_ko = font_mono_safe(24, "한글 포함 테스트")
    f_en = font_mono_safe(24, "ASCII_ONLY_123")
    assert f_ko is not None and f_en is not None

    sb = load_style_bible("investigative_docu")
    canvas = make_backdrop(1920, 1080, 0.0, sb)
    ref_im = Image.new("RGB", (600, 900), (180, 40, 40))
    box = draw_reference_card(
        canvas, ref_im, "WarGames (1983)", ["감독: 존 배덤", "주연: 매슈 브로더릭"],
        sb, source_label="ARCHIVE · MGM / 1983", highlight_quote="\"Shall we play a game?\""
    )
    assert box[3] < 865  # leaves y>=900 clear for subtitles
    draw_archive_doc(canvas, "MEMO", "Line 1\nLine 2", stamp="CLASSIFIED", stamp_alpha=0.9)
    draw_split_collage(canvas, ["A", "B", "C"], 1.0, sb, title="Split")
    graded = draw_broll_graded(np.full((720, 1280, 3), 128, dtype=np.uint8), grade="red_alert")
    assert graded.size == (1920, 1080)


def test_captions_orphan_scrim_and_ambient_bed(tmp_path: Path):
    # Orphan guard avoids leaving tiny <=3 char word alone on line 2
    lines = wrap_text("오늘 아침 여러분은 AI에게 뭘 시켰나요?", max_chars=22, orphan_guard=True)
    assert len(lines) == 2
    assert len(lines[1].strip("?!.")) > 3

    pages = [
        {"start": 0.0, "end": 2.0, "lines": ["이것은 테스트입니다."]},
        {"start": 2.1, "end": 4.0, "lines": ['"미안하지만, 안 됩니다."']},
    ]
    ass_out = tmp_path / "scrim.ass"
    export_ass(pages, ass_out, scrim=True, quote_style=True, accent_words=["테스트"], danger_words=["안 됩니다"])
    txt = ass_out.read_text(encoding="utf-8")
    assert "BorderStyle" in txt and ",3,13," in txt
    assert "Style: Quote,NanumMyeongjo" in txt
    assert r"{\c&H6AFF39&}" in txt and r"{\c&H5C5CFF&}" in txt

    amb_wav = tmp_path / "amb.wav"
    build_ambient_bed(4.0, amb_wav, silence_windows=[(1.5, 2.5)])
    with wave.open(str(amb_wav), "rb") as wf:
        assert wf.getnchannels() == 2 and wf.getframerate() == 48000
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).reshape(-1, 2)
    # Center of silence window (1.8s..2.2s) must be ~0
    mid_slice = pcm[int(1.8 * 48000):int(2.2 * 48000)]
    assert np.max(np.abs(mid_slice)) == 0


def test_overflow_proof_textbox_and_dynamic_motion_fx():
    sb = load_style_bible("investigative_docu")
    canvas = make_backdrop(1920, 1080, 1.0, sb)
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Long Korean string must fit strictly inside a narrow box (0px overflow)
    box = (100, 100, 420, 260)
    from motion_kit.primitives import load_font
    sz, rendered = draw_text_in_box(
        draw, box,
        "1983년 영화 속에서는 방 안의 10대가 세계 멸망을 막았고 2017년 현실에서는 22세가 세계를 구했다",
        lambda s: load_font(s, True),
        fill=(255, 255, 255), max_size=40, min_size=14, pad_x=16, pad_y=12,
    )
    assert rendered[0] >= box[0] and rendered[2] <= box[2] + 2
    assert rendered[1] >= box[1] and rendered[3] <= box[3] + 2
    assert sz <= 40

    # Stamp Slam + micro shake + highlighter sweep + 4 infographics + split panel + transition
    dx, dy = draw_stamp_slam(canvas, (960, 540), "LEAKED", t_local=0.28, trigger_t=0.10)
    assert isinstance(dx, int) and isinstance(dy, int)
    draw_highlighter_sweep(canvas, (300, 300, 900, 350), t_local=0.6)
    draw_infographic_bar_chart(canvas, [("NHS UK", 33, "%"), ("Deutsche Bahn", 18, "%")], t_local=0.8, style=sb, title="피해 현황")
    draw_infographic_donut_gauge(canvas, 84.0, "협박 선택률", t_local=0.9, style=sb, sub_label="CLAUDE OPUS 4")
    draw_infographic_network_spread(canvas, t_local=1.5, dur=4.0, style=sb, title="35초 자가전파")
    draw_infographic_timeline_bar(canvas, [("03.14", "패치", 0.0), ("04.14", "유출", 0.5), ("05.12", "대란", 1.0)], t_local=2.0, dur=4.0, style=sb, gap_badge="59 DAYS")
    split_im = draw_broll_split_panel(np.full((720, 1280, 3), 80, dtype=np.uint8), "핵심 요약", ["항목 1", "항목 2"], t_local=1.2, style=sb, stamp="ALERT")
    assert split_im.size == (1920, 1080)
    tr_im = apply_cut_transition(split_im, f_local=2, kind="punch")
    assert tr_im.size == (1920, 1080)

    assert sanitize_caption_text("`iuqerfsodp.com` **테스트**") == "iuqerfsodp.com 테스트"


def test_taxonomy_csv_and_content_adaptive_technique_selector():
    entries = load_taxonomy()
    assert len(entries) == 61
    ids = [e.id for e in entries]
    assert len(set(ids)) == 61
    assert sum(1 for e in entries if e.domain == "motion_graphics") == 37
    assert sum(1 for e in entries if e.domain == "infographic") == 24

    # All sfx_technique values must exist in motion_sfx_grammar.yaml
    from motion_kit import load_sfx_grammar
    valid_sfx = set(load_sfx_grammar()["techniques"].keys())
    for e in entries:
        assert e.sfx_technique in valid_sfx, f"{e.id} invalid sfx_technique={e.sfx_technique}"

    sample_beats = [
        {"id": "B01", "intent": "hook", "beat_type": "hit"},
        {"id": "B02", "intent": "document_proof", "beat_type": "proof"},
        {"id": "B03", "intent": "number_stat", "beat_type": "hit"},
        {"id": "B04", "intent": "timeline", "beat_type": "expand"},
        {"id": "B05", "intent": "causal_spread", "beat_type": "expand"},
        {"id": "B06", "intent": "film_ref", "beat_type": "proof"},
        {"id": "B07", "intent": "comparison", "beat_type": "hit"},
        {"id": "B08", "intent": "reveal", "beat_type": "breath"},
        {"id": "B09", "intent": "everyday_link", "beat_type": "proof"},
        {"id": "B10", "intent": "closing", "beat_type": "breath"},
    ]
    docu = select_techniques_for_beats(sample_beats, genre="investigative_docu", fmt="longform", implemented_only=True)
    essay = select_techniques_for_beats(sample_beats, genre="cultural_essay", fmt="longform")
    shorts = select_techniques_for_beats(sample_beats, genre="shorts_viral", fmt="shorts")

    # Anti-monotony: zero consecutive identical infographic or motion
    assert docu["metrics"]["max_consecutive_ig"] == 1
    assert docu["metrics"]["max_consecutive_mg"] == 1
    assert docu["metrics"]["unique_infographics"] >= 5
    assert docu["metrics"]["stamp_enabled_beats"] >= 3
    # Cultural essay keeps stamp_baseline=False
    assert essay["metrics"]["stamp_enabled_beats"] == 0
    # Shorts has transitions on all beats
    assert all(b["transition"] is not None for b in shorts["plan"])
    # Genre differentiation: docu and essay produce different motion plans
    assert [b["motion"]["id"] for b in docu["plan"]] != [b["motion"]["id"] for b in essay["plan"]]

    bp = recommend_genre_blueprint("finance_biz")
    assert len(bp["top_infographics"]) == 8 and len(bp["top_motions"]) == 10


def test_w11_easing_and_caption_lead_frames(tmp_path: Path):
    from motion_kit.style_loader import ease_in_expo, ease_out_elastic, ease_spring, EASING_FUNCTIONS
    from motion_kit.forced_captions import export_ass

    for name in ("ease_in_expo", "ease_out_elastic", "ease_spring"):
        assert name in EASING_FUNCTIONS
        fn = EASING_FUNCTIONS[name]
        assert abs(fn(0.0)) < 1e-6
        assert abs(fn(1.0) - 1.0) < 1e-6

    assert ease_in_expo(0.5) < 0.1
    assert ease_out_elastic(0.4) > 1.0  # elastic overshoot
    assert ease_spring(0.25) > 1.0  # spring overshoot

    pages = [
        {"start": 0.50, "end": 1.40, "lines": ["첫 번째 자막"]},
        {"start": 1.60, "end": 2.50, "lines": ["강조 단어 테스트"]},
    ]
    ass_path = export_ass(
        pages,
        tmp_path / "lead.ass",
        play_res=(1080, 1920),
        scrim=True,
        lead_frames=-3,
        fps=30.0,
        primary_hex="#EAF0F2",
        accent_hex="#F6C453",
        accent_words=["강조"],
        kinetic_pop=True,
    )
    txt = ass_path.read_text(encoding="utf-8")
    # 0.50s + (-3/30) = 0.40s -> 0:00:00.40
    assert "Dialogue: 0,0:00:00.40,0:00:01.40" in txt
    # #F6C453 -> BGR &H0053C4F6
    assert "&H0053C4F6" in txt
    assert r"\fscx92\fscy92" in txt
