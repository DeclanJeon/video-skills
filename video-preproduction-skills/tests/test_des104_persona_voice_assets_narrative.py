"""Tests for DES-104: layered character persona (CP01-CP04), portable voice design & 4-provider compiler
(VD01-VD04), per-episode asset audit & season inheritance (EA01-EA05), and universal serial narrative
foreshadowing/domino-hook engine across 2 distinct genres (NA01-NA10)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
ROOT_SCRIPTS = REPO_ROOT / "scripts"
for _p in (str(PRE_SCRIPTS), str(ROOT_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import acting_planner  # noqa: E402
import character_persona_lint as cpl  # noqa: E402
import checkpoint_report  # noqa: E402
import episode_asset_audit as eaa  # noqa: E402
import narrative_arc_engine as nae  # noqa: E402
import rough_board_anchors  # noqa: E402
import series_bible  # noqa: E402
import stage_bridge  # noqa: E402
import voice_design_compiler as vdc  # noqa: E402


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _write_png(path: Path, size: tuple[int, int] = (512, 512), color: tuple[int, int, int] = (40, 80, 120)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")
    return path


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_voice_spec(
    voc_id: str,
    chr_ref: str,
    *,
    gender: str = "female",
    age: str = "18-21",
    f0: list[int] | None = None,
    timbre: list[str] | None = None,
    prohibitions: list[str] | None = None,
    audition_lines: dict[str, str] | None = None,
) -> dict:
    return {
        "format": "voice-design/1",
        "voc_id": voc_id,
        "character_ref": chr_ref,
        "language": "ko",
        "demographics": {"gender_presentation": gender, "apparent_age_range": age},
        "acoustics": {
            "register": "low_mezzo_alto" if gender == "female" else "smooth_baritone",
            "f0_hz_range": f0 or ([195, 245] if gender == "female" else [110, 155]),
            "timbre_tags": timbre or (["dry", "crisp", "lightly_husky"] if gender == "female" else ["velvet", "composed", "resonant"]),
            "resonance": "chest_forward_neutral",
            "breathiness": "low",
            "roughness": "subtle",
        },
        "delivery": {
            "baseline_wpm_ko": 250,
            "baseline_wpm_en": 145,
            "cadence": "짧고 명료한 평서문, 감탄사 절제",
            "nonverbal_quirks": ["호기심이 터질 때 짧은 들숨"],
        },
        "emotion_modulation": {
            "forbidden_ceiling": "히스테릭한 고음 비명 금지",
        },
        "prohibitions": prohibitions if prohibitions is not None else ["실존 성우·배우 모방 금지"],
        "audition_lines": audition_lines
        if audition_lines is not None
        else {
            "neutral": "이 백분에는 수은 성분이 섞여 있습니다. 향이 은은해 보여도 아이가 들이마신 순간 이미 독이 퍼지기 시작해요.",
            "peak": "잠깐, 이 혀끝의 미세한 저림과 쓴맛은 서역산 뿌리를 저온에서 오래 우려낸 희귀 독약의 흔적이 틀림없어요.",
            "crisis": "지금 당장 그 잔을 내려놓지 않으면 오늘 밤 안에 이 후궁 전체가 돌이킬 수 없는 혼란에 빠지게 될 겁니다.",
        },
    }


def _palace_mystery_graph() -> dict:
    """6-episode palace-mystery arc (Apothecary Diaries structural archetype)."""
    return {
        "format": "series-narrative-graph/1",
        "doc": "DES-104",
        "series_title": "후궁의 약초 탐정",
        "planned_episodes": 6,
        "macro_arcs": [
            {"id": "ARC-01", "title": "후궁 연쇄 독살과 내전 음모", "climax_ep": "EP06"},
            {"id": "ARC-02", "title": "약초 소녀의 혈통과 환관의 진짜 신분", "climax_ep": "EP05"},
        ],
        "foreshadows": [
            {"id": "FS-S01", "horizon": "short", "summary": "백분 속 납독 성분", "planted_ep": "EP01", "clue_beats": [], "payoff_ep": "EP02", "feeds_macro_arc": "ARC-01"},
            {"id": "FS-M01", "horizon": "mid", "summary": "독을 공급한 외부 상단의 인장", "planted_ep": "EP01", "clue_beats": [{"ep": "EP02", "clue": "약재함 바닥의 낯선 낙인"}], "payoff_ep": "EP04", "feeds_macro_arc": "ARC-01"},
            {
                "id": "FS-L01",
                "horizon": "long",
                "summary": "친부는 궁의 핵심 군사·장기 고수, 친모는 바둑 고수",
                "planted_ep": "EP01",
                "clue_beats": [
                    {"ep": "EP02", "clue": "독약 배합을 바둑 정석에 빗대어 단번에 간파"},
                    {"ep": "EP04", "clue": "고위 군사가 소녀의 손버릇을 보고 굳어짐"},
                ],
                "payoff_ep": "EP05",
                "feeds_macro_arc": "ARC-02",
            },
        ],
        "episodes": [
            {
                "ep": "EP01", "inciting_trigger_id": "TRIG-INIT",
                "micro_case": "황제의 아이 연쇄 사망 원인 규명",
                "case_resolution": "백분 속 독성을 간파해 익명 경고 서신 투척",
                "unintended_fallout": "서신을 남기다 미남 환관에게 들켜 전속 시녀로 스카우트됨",
                "next_ep_trigger_id": "TRIG-EP02", "feeds_macro_arc": "ARC-01",
                "opened_questions": ["Q-L01", "Q-M01", "Q-S01"], "answered_questions": [],
                "knowledge_shifts": [{"secret_id": "SEC-EUNUCH", "actor": "audience", "from": "unknown", "to": "suspected"}],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 2},
            },
            {
                "ep": "EP02", "inciting_trigger_id": "TRIG-EP02",
                "micro_case": "후궁 연회 독미 감별 테스트",
                "case_resolution": "독 내성으로 독이 든 그릇을 식별하고 범인 시녀 적발",
                "unintended_fallout": "배후의 낙인이 발견되며 상급 비빈의 경계를 삼",
                "next_ep_trigger_id": "TRIG-EP03", "feeds_macro_arc": "ARC-01",
                "opened_questions": ["Q-S02"], "answered_questions": ["Q-S01"],
                "knowledge_shifts": [{"secret_id": "SEC-PROTAG-SKILL", "actor": "partner", "from": "unknown", "to": "partial"}],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 4},
            },
            {
                "ep": "EP03", "inciting_trigger_id": "TRIG-EP03",
                "micro_case": "미남 환관의 야간 밀회 감시 임무",
                "case_resolution": "암살용 향로 트릭을 해체하고 환관을 구출",
                "unintended_fallout": "환관의 가슴 상처와 비정상적 무술 실력을 목격",
                "next_ep_trigger_id": "TRIG-EP04", "feeds_macro_arc": "ARC-02",
                "opened_questions": ["Q-S03"], "answered_questions": ["Q-S02"],
                "knowledge_shifts": [{"secret_id": "SEC-EUNUCH", "actor": "protagonist", "from": "unknown", "to": "suspected"}],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 5},
            },
            {
                "ep": "EP04", "inciting_trigger_id": "TRIG-EP04",
                "micro_case": "외부 약재 상단과 고위 군사의 연루 추적",
                "case_resolution": "독 공급 루트와 내전 자금줄을 특정",
                "unintended_fallout": "군사가 소녀의 정체를 눈치채고 인질로 지목",
                "next_ep_trigger_id": "TRIG-EP05", "feeds_macro_arc": "ARC-01",
                "opened_questions": ["Q-S04"], "answered_questions": ["Q-M01", "Q-S03"],
                "knowledge_shifts": [{"secret_id": "SEC-LINEAGE", "actor": "antagonist", "from": "unknown", "to": "known"}],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 7},
            },
            {
                "ep": "EP05", "inciting_trigger_id": "TRIG-EP05",
                "micro_case": "주근깨 분장을 지운 연회 잠입과 혈통 대면",
                "case_resolution": "친부와의 장기·바둑 수싸움 끝에 내전 날짜를 확보",
                "unintended_fallout": "환관이 왕족 신분을 드러내며 소녀를 구출, 전면 내전 발발",
                "next_ep_trigger_id": "TRIG-EP06", "feeds_macro_arc": "ARC-02",
                "opened_questions": ["Q-S05", "Q-REBELLION"], "answered_questions": ["Q-L01", "Q-S04"],
                "knowledge_shifts": [{"secret_id": "SEC-EUNUCH", "actor": "protagonist", "from": "suspected", "to": "known"}],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 9},
            },
            {
                "ep": "EP06", "inciting_trigger_id": "TRIG-EP06",
                "micro_case": "후궁 내전 독안개 저지 결전",
                "case_resolution": "해독제 살포와 역전 계략으로 반란군 진압",
                "unintended_fallout": "",
                "next_ep_trigger_id": "", "feeds_macro_arc": "ARC-01",
                "opened_questions": [], "answered_questions": ["Q-S05", "Q-REBELLION"],
                "knowledge_shifts": [{"secret_id": "SEC-REBELLION", "actor": "audience", "from": "partial", "to": "known"}],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 10},
            },
        ],
    }


def _sf_thriller_graph() -> dict:
    """6-episode modern SF corporate thriller proving universal genre-agnostic engine."""
    g = nae.scaffold_graph("네오서울 메모리 감사관", episodes=6)
    g["macro_arcs"][0]["title"] = "기억 조작 클라우드 독점 음모"
    g["macro_arcs"][1]["title"] = "주인공의 삭제된 과거와 AI 감사관의 진짜 기원"
    return g


def test_w1_character_persona_lint_cp01_to_cp04(tmp_path: Path) -> None:
    proj = tmp_path / "persona_ok"
    _write_png(proj / "02_bible/refs/CHR-01-disguised.png")
    _write_png(proj / "02_bible/refs/CHR-01-trueface.png")
    _write(proj / "series-narrative-graph.json", json.dumps(_palace_mystery_graph(), ensure_ascii=False))

    chr1_arch = {
        "role": "lead",
        "surface_mask": {"public_role": "후궁 하녀", "concealment_method": "주근깨 분장", "survival_goal": "2년만 버티고 나가기"},
        "true_core": {"hidden_capabilities": ["독 감별", "추리"], "irresistible_obsession": "희귀 독과 미스터리"},
        "internal_paradox": {"pole_a": "조용히 생존", "pole_b": "호기심과 독 집착"},
        "lineage_secrets": [{"id": "LIN-01", "fact": "군사 친부·바둑 고수 친모", "foreshadow_id": "FS-L01"}],
        "state_variants": [
            {"variant_id": "disguised", "ref_image": "02_bible/refs/CHR-01-disguised.png", "default": True},
            {"variant_id": "trueface", "ref_image": "02_bible/refs/CHR-01-trueface.png", "trigger_ep": "EP05"},
        ],
        "chemistry_tracks": [
            {
                "partner": "CHR-02",
                "asymmetry_hook": "절대 미모가 주인공에게만 안 통함",
                "stages": [
                    {"ep_range": "EP01-EP02", "stage": "curiosity", "temperature": 2},
                    {"ep_range": "EP03-EP05", "stage": "trust", "temperature": 7},
                ],
            }
        ],
    }
    chr2_arch = {
        "role": "lead",
        "surface_mask": {"public_role": "후궁 환관", "survival_goal": "후궁 암투 감시"},
        "true_core": {"hidden_capabilities": ["정치 첩보", "검술"], "irresistible_obsession": "자신에게 흔들리지 않는 소녀의 정체"},
        "internal_paradox": {"pole_a": "가짜 환관 신분 유지", "pole_b": "소녀를 보호하려는 본심"},
    }
    _write(proj / "02_bible/CHR-01.md", f"# CHR-01 — 묘묘\n\n## anchor\n18-20세 여성.\n\n## persona-architecture\n```json\n{json.dumps(chr1_arch, ensure_ascii=False)}\n```\n")
    _write(proj / "02_bible/CHR-02.md", f"# CHR-02 — 진시\n\n## anchor\n22-25세 남성.\n\n## persona-architecture\n```json\n{json.dumps(chr2_arch, ensure_ascii=False)}\n```\n")

    res_ok = cpl.lint_project(proj)
    assert res_ok["finding_count"] == 0, res_ok

    # Defective cast triggers CP01, CP02, CP03, CP04
    bad_proj = tmp_path / "persona_bad"
    _write(bad_proj / "series-narrative-graph.json", json.dumps(_palace_mystery_graph(), ensure_ascii=False))
    bad_arch = {
        "role": "lead",
        "surface_mask": {"public_role": "하녀"},  # missing survival_goal -> CP01
        "lineage_secrets": [{"id": "LIN-99", "fact": "비밀", "foreshadow_id": "FS-UNKNOWN"}],  # -> CP03
        "state_variants": [{"variant_id": "missing_var", "ref_image": "02_bible/refs/NOPE.png"}],  # -> CP02
        "chemistry_tracks": [],  # -> CP04
    }
    _write(bad_proj / "02_bible/CHR-01.md", f"# CHR-01 — A\n\n## persona-architecture\n```json\n{json.dumps(bad_arch, ensure_ascii=False)}\n```\n")
    _write(bad_proj / "02_bible/CHR-02.md", "# CHR-02 — B\n\n## anchor\n평면 캐릭터.\n")
    codes = {f["code"] for f in cpl.lint_project(bad_proj)["findings"]}
    assert {"CP01", "CP02", "CP03", "CP04"} <= codes, codes


def test_w2_portable_voice_design_compiler_and_acting_planner_wiring(tmp_path: Path) -> None:
    proj = tmp_path / "voice_proj"
    _write(proj / "01_story/SCR.md", "# SCR\n\n## S01\n- D001: 독이 들었습니다.\n  meta: 묘묘 | 빠름 | 차분\n- D002: 흥미롭군.\n  meta: 진시 | 느림 | 호기심\n")
    _write(proj / "02_bible/CHR-01.md", "# CHR-01 — 묘묘\n\n## anchor\n18-20세 여성.\n")
    _write(proj / "02_bible/CHR-02.md", "# CHR-02 — 진시\n\n## anchor\n22-25세 남성.\n")
    _write(
        proj / "02_bible/bible-inventory.json",
        json.dumps({"entries": [{"entity": "묘묘", "kind": "CHR", "ref": "CHR-01@v1"}, {"entity": "진시", "kind": "CHR", "ref": "CHR-02@v1"}]}, ensure_ascii=False),
    )
    _write(proj / "02_bible/voices/VOC-01.voice-design.json", json.dumps(_make_voice_spec("VOC-01", "CHR-01@v1", gender="female"), ensure_ascii=False))
    _write(proj / "02_bible/voices/VOC-02.voice-design.json", json.dumps(_make_voice_spec("VOC-02", "CHR-02@v1", gender="male"), ensure_ascii=False))

    chk = vdc.lint_project(proj)
    assert chk["ok"] is True and chk["finding_count"] == 0, chk

    compiled = vdc.compile_project(proj, provider="all", write=True)
    assert compiled["voice_count"] == 2
    v1 = compiled["voices"]["VOC-01"]
    assert set(v1.keys()) == {"elevenlabs", "fish_audio", "typecast", "native_video"}
    assert 20 <= len(v1["elevenlabs"]["voice_description"]) <= 1000
    assert len(v1["elevenlabs"]["sample_text"]) >= 100
    assert v1["typecast"]["synthesis_defaults"]["pitch"] != -3
    assert "low mezzo alto" in v1["native_video"]["anchor_ko"]

    # acting_planner automatically prioritizes VOC-01.voice-design.json over generic heuristics!
    plan = acting_planner.plan_scene(proj, model_id="seedance_2_6_flash", host="newtake")
    assert "low mezzo alto" in plan["character_anchors"]["묘묘"]["voice_timbre"]

    # Trigger VD01 (missing speaking CHR), VD02 (short audition), VD03 (F0 overlap), VD04 (celebrity likeness / no prohibition)
    bad = tmp_path / "voice_bad"
    _write(bad / "01_story/SCR.md", "# SCR\n\n## S01\n- D001: 안녕.\n  meta: 누락화자 | 보통 | 평정\n")
    _write(bad / "02_bible/bible-inventory.json", json.dumps({"entries": [{"entity": "누락화자", "kind": "CHR", "ref": "CHR-09@v1"}]}, ensure_ascii=False))
    _write(
        bad / "02_bible/voices/VOC-01.voice-design.json",
        json.dumps(
            _make_voice_spec("VOC-01", "CHR-01@v1", f0=[200, 220], timbre=["soft", "warm"], prohibitions=[], audition_lines={"neutral": "짧다"}),
            ensure_ascii=False,
        ),
    )
    _write(
        bad / "02_bible/voices/VOC-02.voice-design.json",
        json.dumps(
            _make_voice_spec("VOC-02", "CHR-02@v1", f0=[205, 225], timbre=["soft", "warm"], prohibitions=["실존 배우 모방 금지"]),
            ensure_ascii=False,
        ),
    )
    bad_codes = {f["code"] for f in vdc.lint_project(bad)["findings"]}
    assert {"VD01", "VD02", "VD03", "VD04"} <= bad_codes, bad_codes


def test_w3_episode_asset_audit_season_inheritance_ea01_to_ea05(tmp_path: Path) -> None:
    season = tmp_path / "s1"
    s_bible = season / "00_season_bible"
    ep01 = season / "ep01"

    # Season shared CHR-01 + ref PNG
    _write(s_bible / "CHR-01.md", "# CHR-01 — 묘묘\n\n## anchor\n18세 여성.\n\n## persona-architecture\n```json\n" + json.dumps({
        "state_variants": [{"variant_id": "banquet_trueface", "ref_image": "02_bible/refs/CHR-01-banquet.png", "trigger_ep": "EP01"}]
    }) + "\n```\n")
    _write_png(s_bible / "refs/CHR-01.png")

    # EP01 script introduces speaker 묘묘 + prop 독약병 + LOC-01
    _write(ep01 / "01_story/SCR.md", "# SCR\n\n## S01 후궁 정원\n소품: 독약병, 익명 서신\n- D001: 이건 연분이야.\n  meta: 묘묘 | 빠름 | 확신\n")
    _write(ep01 / "02_bible/LOC-01.md", "# LOC-01 — 후궁 정원\n")
    _write(ep01 / "02_bible/PRP-01.md", "# PRP-01 — 독약병\n")
    _write_png(ep01 / "02_bible/refs/LOC-01.png")
    # Intentionally: PRP-01 ref missing (EA02), 익명 서신 missing (EA01), banquet variant missing (EA03),
    # local CHR-01 modified copy (EA04), no visual QA pass (EA05)
    _write(ep01 / "02_bible/CHR-01.md", "# CHR-01 — 묘묘 (drifted local edit)\n")
    _write(
        ep01 / "02_bible/bible-inventory.json",
        json.dumps(
            {
                "entries": [
                    {"entity": "묘묘", "kind": "CHR", "ref": "CHR-01@v1"},
                    {"entity": "후궁 정원", "kind": "LOC", "ref": "LOC-01@v1"},
                    {"entity": "독약병", "kind": "PRP", "ref": "PRP-01@v1"},
                ]
            },
            ensure_ascii=False,
        ),
    )

    rep = eaa.reconcile_and_audit(ep01, episode="EP01", write=True)
    assert rep["ok"] is False
    assert "CHR-01" in rep["inherited_from_season"]
    assert "PRP-01" in rep["episode_new_assets"]
    codes = {f["code"] for f in rep["findings"]}
    assert {"EA01", "EA02", "EA03", "EA04", "EA05"} <= codes, codes

    # Fix all issues -> 0 errors & 0 warnings!
    (ep01 / "02_bible/CHR-01.md").unlink()  # inherit cleanly from 00_season_bible
    _write(ep01 / "02_bible/PRP-02.md", "# PRP-02 — 익명 서신\n")
    _write_png(ep01 / "02_bible/refs/PRP-01.png")
    _write_png(ep01 / "02_bible/refs/PRP-02.png")
    _write_png(ep01 / "02_bible/refs/CHR-01-banquet.png")
    _write(
        ep01 / "02_bible/bible-inventory.json",
        json.dumps(
            {
                "entries": [
                    {"entity": "묘묘", "kind": "CHR", "ref": "CHR-01@v1"},
                    {"entity": "후궁 정원", "kind": "LOC", "ref": "LOC-01@v1"},
                    {"entity": "독약병", "kind": "PRP", "ref": "PRP-01@v1"},
                    {"entity": "익명 서신", "kind": "PRP", "ref": "PRP-02@v1"},
                ]
            },
            ensure_ascii=False,
        ),
    )
    _write(
        ep01 / "02_bible/asset-qa-locks.json",
        json.dumps({
            "assets": {k: {"status": "pass"} for k in ("CHR-01", "LOC-01", "PRP-01", "PRP-02")}
        }),
    )
    clean_rep = eaa.reconcile_and_audit(ep01, episode="EP01")
    assert clean_rep["ok"] is True and clean_rep["finding_count"] == 0, clean_rep


def test_w4_universal_narrative_arc_engine_two_genres_and_all_na_rules(tmp_path: Path) -> None:
    # 1. Palace Mystery 6-episode arc -> high binge_score, 0 warnings!
    res_palace = nae.evaluate_graph(_palace_mystery_graph())
    assert res_palace["ok"] is True
    assert res_palace["warning_count"] == 0, res_palace["findings"]
    assert res_palace["binge_score"] >= 95

    # 2. Modern SF Corporate Thriller 6-episode arc -> universal genre-agnostic pass!
    res_sf = nae.evaluate_graph(_sf_thriller_graph())
    assert res_sf["ok"] is True
    assert res_sf["warning_count"] == 0, res_sf["findings"]
    assert res_sf["binge_score"] >= 95

    # 3. Defective graph triggers NA02..NA10!
    bad_graph = {
        "format": "series-narrative-graph/1",
        "series_title": "결함 테스트",
        "macro_arcs": [{"id": "ARC-01", "title": "메인 아크"}],
        "foreshadows": [
            {"id": "FS-NEGLECTED", "horizon": "long", "planted_ep": "EP01", "clue_beats": [], "payoff_ep": "EP05"},  # NA02
            {"id": "FS-UNPAID", "horizon": "mid", "planted_ep": "EP01", "clue_beats": [], "payoff_ep": None},  # NA03
        ],
        "episodes": [
            {
                "ep": "EP01", "inciting_trigger_id": "T1", "micro_case": "c1", "case_resolution": "r1",
                "unintended_fallout": "", "next_ep_trigger_id": "",  # NA05
                "feeds_macro_arc": "",  # filler 1
                "opened_questions": ["Q1"], "answered_questions": [],  # NA06 (<2)
                "knowledge_shifts": [],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 2},
            },
            {
                "ep": "EP02", "inciting_trigger_id": "T2", "micro_case": "c2", "case_resolution": "r2",
                "unintended_fallout": "f2", "next_ep_trigger_id": "T3",
                "feeds_macro_arc": "",  # NA04 (2 consecutive fillers)
                "opened_questions": ["Q2", "Q3", "Q4", "Q5"], "answered_questions": [],  # NA07 (5 > 4)
                "knowledge_shifts": [],  # NA08 (2 consecutive 0 shifts)
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 2},  # stagnant 1
            },
            {
                "ep": "EP03", "inciting_trigger_id": "T3", "micro_case": "c3", "case_resolution": "r3",
                "unintended_fallout": "f3", "next_ep_trigger_id": "T4",
                "feeds_macro_arc": "ARC-01",
                "opened_questions": [], "answered_questions": ["Q2", "Q3", "Q4"],
                "knowledge_shifts": [],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 2},  # stagnant 2
            },
            {
                "ep": "EP04", "inciting_trigger_id": "T4", "micro_case": "c4", "case_resolution": "r4",
                "unintended_fallout": "", "next_ep_trigger_id": "",
                "feeds_macro_arc": "ARC-01",
                "opened_questions": [], "answered_questions": ["Q1", "Q5"],
                "knowledge_shifts": [],
                "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 2},  # NA09 (3 consecutive stagnant)
            },
        ],
    }
    res_bad = nae.evaluate_graph(bad_graph)
    bad_codes = {f["code"] for f in res_bad["findings"]}
    assert {"NA02", "NA03", "NA04", "NA05", "NA06", "NA07", "NA08", "NA09", "NA10"} <= bad_codes, bad_codes
    assert res_bad["binge_score"] < 80

    # NA01 schema error on malformed graph
    assert nae.evaluate_graph({"format": "wrong"})["findings"][0]["code"] == "NA01"


def test_w5_cp_pre_series_bible_and_stage_bridge_integration(tmp_path: Path) -> None:
    proj = tmp_path / "full_104"
    _write(proj / "00_brief/index.json", json.dumps({"route": "R-LIVE", "ready": True, "serial": True, "preprod_mode": "frame_driven", "autonomy_mode": "checkpoint_3"}))
    _write(proj / "00_brief/GPR.json", json.dumps({"route": "R-LIVE", "axes": {"episode_structure": "serial_episode"}}))
    _write(proj / "01_story/SYN.md", "# SYN\n약초 탐정 소녀의 후궁 미스터리.\n")
    _write(proj / "01_story/SCR.md", "# SCR\n\n## S01\n- D001: 이 백분은 독이야.\n  meta: 묘묘 | 빠름 | 단정\n")
    _write(proj / "02_bible/CHR-01.md", "# CHR-01 — 묘묘\n\n## anchor\n18세 여성.\n")
    _write(proj / "02_bible/bible-inventory.json", json.dumps({"entries": [{"entity": "묘묘", "kind": "CHR", "ref": "CHR-01@v1"}]}, ensure_ascii=False))
    _write_png(proj / "02_bible/refs/CHR-01.png")
    _write(proj / "02_bible/voices/VOC-01.voice-design.json", json.dumps(_make_voice_spec("VOC-01", "CHR-01@v1"), ensure_ascii=False))
    _write(proj / "series-narrative-graph.json", json.dumps(_palace_mystery_graph(), ensure_ascii=False))
    rough_board_anchors.build_rough_board(proj, write=True)

    # 1. CP-PRE report embeds des104_craft_audit (persona, voice_design, episode_assets, narrative_arc + binge_score)
    rep = checkpoint_report.build_pre_report(proj)
    d104 = rep["des104_craft_audit"]
    assert d104["voice_design"]["voice_count"] == 1
    assert d104["narrative_arc"]["binge_score"] >= 95
    md = checkpoint_report.render_markdown(rep)
    assert "DES-104 품질 감사" in md

    # 2. series_bible.check_series_bible merges narrative_graph summary
    sb = series_bible.check_series_bible(proj)
    assert sb["narrative_graph"]["binge_score"] >= 95

    # 3. stage_bridge surfaces DES-104 checks on P1 (serial) and P2
    p1 = stage_bridge.build_bridge_payload(project=proj, stage="P1", goal="final", genre="drama")
    assert any("narrative_arc_engine.py" in c for c in p1["mandatory_commands"])
    p2 = stage_bridge.build_bridge_payload(project=proj, stage="P2", goal="final", genre="drama")
    assert any("voice_design_compiler.py" in c for c in p2["mandatory_commands"])
    assert any("episode_asset_audit.py" in c for c in p2["mandatory_commands"])
