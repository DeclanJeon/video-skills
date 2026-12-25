"""DES-99: Preproduction 95%+ mastery — spatial_metaphor (SL19), self_deception/ensemble_threads (SL20),
2D floorplan SVG & 180-deg linter (FP01/FP02), non-destructive panel annotations (PA01-PA03),
commercial 3/6-cut storyboard PDF with Rev badge & 5-field meta strip, silence pass 4b & QA1 R17.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, PngImagePlugin

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
sys.path.insert(0, str(PRE / "scripts"))

import floorplan_svg as fp  # noqa: E402
import panel_annotations as pa  # noqa: E402
import story_lint as sl  # noqa: E402
from storyboard_document_inputs import sheets_body  # noqa: E402

BASE_CORE = {
    "story_contract": 2,
    "logline": "막내가 회의록 한 장으로 공을 가로채는 팀장의 판을 뒤집는다",
    "logline_check": {"irony": "가장 약한 사람의 종이 한 장", "picture": "회의실의 회의록", "audience": "직장인"},
    "controlling_idea": {"value": "존엄", "charge": "+", "cause": "증거를 스스로 내밀 때"},
    "protagonist": {
        "id": "CHR-01", "want": "공을 되찾는다", "need": "스스로를 믿기", "flaw": "참기만 한다",
        "decision_rule": "증거가 없으면 말하지 않는다",
        "self_deception": {"lie_believed": "참으면 알아준다", "cracks_at": ["B02"], "collapse_beat": "B04"},
    },
    "opposition": {"kind": "person", "ref": "CHR-02", "wants_same": "같은 성과", "on_screen": "팀장"},
    "stakes": {"STK": "자리", "visible_as": "CHR-01의 빈 책상"},
    "ending": {"type": "up", "value_shift": "존엄: - → +"},
    "spatial_metaphor": {
        "motif": "수직 계단", "axis": "elevation", "high_pole": "30층 임원실", "low_pole": "지하 서버실",
        "turning_prop": "PRP-01 사원증", "inversion_scene": "S03",
    },
    "bookends": {"opening_image": "넘겨지는 보고서", "final_image": "빈 회의실", "relation": "opposite"},
}

BASE_PLT = """# PLT
## B01
function: hook
scene: S01
t: 0-5
## B02
function: escalation
scene: S01
t: 5-25
value: 신뢰 + → ±
conflict: CHR-01 >< CHR-02 (보고서)
link: therefore
## B03
function: turn
scene: S02
t: 25-40
value: 신뢰 ± → -
conflict: CHR-01 >< CHR-02 (회의록)
turn: action — PRP-01 을 내려놓는다
link: but
## B04
function: climax
scene: S03
t: 40-54
value: 존엄 - → +
conflict: CHR-01 >< CHR-02 (결판)
choice: 이름을 걸고 읽는다
link: therefore
## B05
function: button
scene: S03
t: 54-58

## ensemble_threads
| 스레드 ID | 중심 인물군 | 독립 목표 | 교차 구간 | 수렴 회차/씬 |
|---|---|---|---|---|
| ENS-A | CHR-01 | 증거 확보 | S02 | S03 |
| ENS-B | CHR-02 | 은폐 시도 | S02 | S03 |
| ENS-C | CHR-03 | 진실 목격 | S02 | S03 |
"""

BASE_SCR = """# SCR
## S01
목표: 공을 지킨다
장애: 팀장
전환: B02 (신뢰 + → ±)
- D001: 확인했습니다.
## S02
목표: 증거 제출
장애: 침묵
전환: B03 (신뢰 ± → -)
- D002: 회의록입니다.
## S03
목표: 결판
장애: 압박
전환: B04 (존엄 - → +)
- D003: 여기 날짜를 보십시오.
"""


def _make_story(tmp: Path, core=None, plt=BASE_PLT, scr=BASE_SCR) -> Path:
    (tmp / "01_story").mkdir(parents=True, exist_ok=True)
    (tmp / "00_brief").mkdir(exist_ok=True)
    syn = "# SYN\n\n## story_core\n\n```json\n" + json.dumps(core or copy.deepcopy(BASE_CORE), ensure_ascii=False, indent=1) + "\n```\n"
    (tmp / "01_story/SYN.md").write_text(syn, encoding="utf-8")
    (tmp / "01_story/PLT.md").write_text(plt, encoding="utf-8")
    (tmp / "01_story/SCR.md").write_text(scr, encoding="utf-8")
    (tmp / "00_brief/index.json").write_text(json.dumps({"story_mode": "drama", "serial": False}), encoding="utf-8")
    (tmp / "00_brief/GPR.json").write_text(json.dumps({"axes": {"duration_s": {"value": 120}}}), encoding="utf-8")
    return tmp


def test_sl19_and_sl20_clean_and_defect_cases(tmp_path):
    clean_res = sl.lint(_make_story(tmp_path / "clean"))
    assert not [f for f in clean_res["findings"] if f["code"] in ("SL19", "SL20")], clean_res["findings"]

    # Missing inversion_scene & missing turning_prop -> SL19 x2
    bad_core = copy.deepcopy(BASE_CORE)
    bad_core["spatial_metaphor"]["inversion_scene"] = "S99"
    bad_core["spatial_metaphor"]["turning_prop"] = "PRP-77 열쇠"
    # Missing collapse_beat -> SL20
    bad_core["protagonist"]["self_deception"]["collapse_beat"] = "B99"
    # Unconverged isolated ensemble threads -> SL20
    bad_plt = BASE_PLT.replace("| ENS-A | CHR-01 | 증거 확보 | S02 | S03 |", "| ENS-A | CHR-01 | 증거 확보 | S02 | S01 |")
    bad_plt = bad_plt.replace("| ENS-B | CHR-02 | 은폐 시도 | S02 | S03 |", "| ENS-B | CHR-02 | 은폐 시도 | S02 | S02 |")
    res = sl.lint(_make_story(tmp_path / "bad", core=bad_core, plt=bad_plt))
    sl19 = [f for f in res["findings"] if f["code"] == "SL19"]
    sl20 = [f for f in res["findings"] if f["code"] == "SL20"]
    assert len(sl19) == 2
    assert len(sl20) == 2


def test_floorplan_svg_and_180_axis_linter(tmp_path):
    valid_fp = {
        "schema": "floorplan-v1",
        "scene": "S01",
        "title": "구형 사무실 · 낮",
        "bounds_m": [8.0, 6.0],
        "axis_line": [[2.0, 3.0], [6.0, 3.0]],
        "fixtures": [{"kind": "door", "pos": [0.0, 1.5], "size": [0.9, 0.2], "label": "출입문"}],
        "actors": [
            {"id": "CHR-01", "label": "서연", "start": [2.2, 3.0], "end": [2.2, 3.0]},
            {"id": "CHR-02", "label": "박팀장", "start": [5.8, 3.0], "end": [4.5, 3.0]},
        ],
        "cameras": [
            {"cut": "S01-C01", "pos": [4.0, 4.8], "aim_deg": 270, "fov_deg": 45, "lens_mm": 50},
            {"cut": "S01-C02", "pos": [2.8, 4.5], "aim_deg": 240, "fov_deg": 35, "lens_mm": 85},
        ],
    }
    assert fp.check_floorplan(valid_fp)["ok"] is True
    svg = fp.render_floorplan_svg(valid_fp)
    assert svg.startswith("<svg") and "180° AXIS" in svg and "S01-C01 50mm" in svg and "출입문" in svg

    # Crossing 180-deg line without axis_cross_reason -> FP01, out-of-bounds -> FP02
    bad_fp = copy.deepcopy(valid_fp)
    bad_fp["cameras"][1]["pos"] = [2.8, 1.2]
    bad_fp["actors"][0]["end"] = [9.5, 3.0]
    chk = fp.check_floorplan(bad_fp)
    codes = {f["code"] for f in chk["findings"]}
    assert codes == {"FP01", "FP02"}

    # Declaring axis_cross_reason clears FP01
    bad_fp["cameras"][1]["axis_cross_reason"] = "인물이 문으로 걸어가며 새 축 형성"
    bad_fp["actors"][0]["end"] = [2.5, 3.0]
    assert fp.check_floorplan(bad_fp)["ok"] is True


def test_panel_annotations_validator_and_svg():
    ann = {
        "schema": "panel-annotations-v1",
        "panels": {
            "S01-C01-P1": {
                "aspect_guide": "2.39:1",
                "overlays": [
                    {"kind": "camera_move", "from": [0.15, 0.5], "to": [0.45, 0.5], "label": "DOLLY IN"},
                    {"kind": "actor_move", "from": [0.75, 0.6], "to": [0.55, 0.6], "label": "접근"},
                    {"kind": "gaze_vector", "from": [0.3, 0.35], "to": [0.7, 0.38]},
                    {"kind": "vfx_zone", "box": [0.6, 0.1, 0.95, 0.45], "label": "홀로그램"},
                ],
            }
        },
    }
    chk = pa.validate_annotations(ann)
    assert chk["ok"] is True and chk["clean"] is True
    svg = pa.render_overlay_svg(ann["panels"]["S01-C01-P1"], panel_id="S01-C01-P1")
    assert "DOLLY IN" in svg and "VFX: 홀로그램" in svg and "2.39:1" in svg

    bad = {
        "schema": "panel-annotations-v1",
        "panels": {
            "S01-C01-P1": {
                "aspect_guide": "4:3-unknown",
                "overlays": [
                    {"kind": "camera_move", "from": [-0.1, 0.5], "to": [1.2, 0.5]},
                    {"kind": "unknown_kind"},
                ],
            }
        },
    }
    res = pa.validate_annotations(bad)
    assert res["ok"] is False
    assert {"PA01", "PA02", "PA03"} <= {f["code"] for f in res["findings"]}


def _make_sheet(root: Path) -> Path:
    specs = [
        ("S01-C01-P1", "S01", "S01-C01", ["첫 컷"]),
        ("S01-C02-P1", "S01", "S01-C02", ["둘째 컷"]),
        ("S02-C01-P1", "S02", "S02-C01", ["셋째 컷"]),
    ]
    sheet = root / "SHT-01.png"
    im = Image.new("RGB", (240, 70), "white")
    bounds, trace = [], []
    for i, (pid, sc, cid, cap) in enumerate(specs):
        box = [10 + i * 70, 15, 60 + i * 70, 55]
        im.paste(Image.new("RGB", (50, 40), (30 + i * 50, 40, 90)), (box[0], box[1]))
        bounds.append({"panel_id": pid, "bounds": box})
        trace.append({"panel_id": pid, "scene_id": sc, "cut_id": cid, "caption": cap})
    meta = PngImagePlugin.PngInfo()
    meta.add_text("storyboard_sheet.sheet_index", "1")
    meta.add_text("storyboard_sheet.sheet_count", "1")
    meta.add_text("storyboard_sheet.panel_ids", ",".join(s[0] for s in specs))
    meta.add_text("storyboard_sheet.panel_bounds", json.dumps(bounds))
    meta.add_text("storyboard_sheet.panel_traceability", json.dumps(trace, ensure_ascii=False))
    im.save(sheet, pnginfo=meta)
    return sheet


def test_sheets_body_supports_3_and_6_cut_layouts_with_floorplan_overlay_and_meta(tmp_path):
    sheet = _make_sheet(tmp_path)
    fp_dir = tmp_path / "floorplans"
    fp_dir.mkdir()
    (fp_dir / "S01.json").write_text(json.dumps({
        "schema": "floorplan-v1", "scene": "S01", "title": "회의실",
        "bounds_m": [6, 5], "actors": [{"id": "CHR-01", "start": [2, 2]}], "cameras": [{"cut": "S01-C01", "pos": [3, 4], "aim_deg": 270}],
    }, ensure_ascii=False), encoding="utf-8")
    ann_path = tmp_path / "annotations.json"
    ann_path.write_text(json.dumps({
        "schema": "panel-annotations-v1",
        "panels": {"S01-C01-P1": {"aspect_guide": "2.39:1", "overlays": [{"kind": "camera_move", "from": [0.1, 0.5], "to": [0.4, 0.5], "label": "PAN R"}]}},
    }, ensure_ascii=False), encoding="utf-8")
    idx_path = tmp_path / "index.csv"
    idx_path.write_text(
        "cut,t_start,t_end,panel_scale,camera,dialogue_text,sfx,ambience,music,vfx\n"
        "S01-C01,0.0,3.2,MCU,DOLLY IN,확인했습니다,종이 스침,사무실 룸톤,none,홀로그램\n",
        encoding="utf-8",
    )
    html_3 = sheets_body([sheet], panels_per_page=3, floorplans_dir=fp_dir, annotations_path=ann_path, board_index_path=idx_path)
    assert 'class="spread density-3"' in html_3
    assert "floorplan-svg" in html_3 and "회의실" in html_3
    assert "panel-overlay-svg" in html_3 and "PAN R" in html_3
    assert "meta-strip" in html_3 and "3.2s" in html_3 and "홀로그램" in html_3

    html_6 = sheets_body([sheet], panels_per_page=6)
    assert 'class="spread density-6"' in html_6


def test_skill_and_qa1_documents_include_des99_rules():
    assert "4b." in (PRE / "story-writer/SKILL.md").read_text(encoding="utf-8")
    assert "R17" in (PRE / "docs/design/04-qa1-audience-reaction.md").read_text(encoding="utf-8")
    assert "R17" in (PRE / "audience-reaction-qa/assets/QAR-1-template.md").read_text(encoding="utf-8")
    assert "floorplan_svg.py" in (PRE / "assistant-director/assets/CNT-template.md").read_text(encoding="utf-8")
    assert "panel_annotations.py" in (PRE / "storyboard-artist/SKILL.md").read_text(encoding="utf-8")
    assert (ROOT / "docs/plans/2026-12-25-des99-preprod-95pct-work-order.md").is_file()
