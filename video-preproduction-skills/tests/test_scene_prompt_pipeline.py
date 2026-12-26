"""DES-93 파이프라인: 카드 → 클립 나누기 → 참조 고르기 → 방식별 작성기 → 검사."""
import csv
import json
from pathlib import Path

import pytest

import model_cards as mc
import scene_prompt_compile as spc

FIELDS = ["cut", "t_start", "t_end", "scene", "gen", "location", "characters_visible", "wardrobe", "props",
          "panels", "dialogue", "dialogue_text", "speakers_onscreen", "speakers_offscreen"]
LINE = "가자."
COMPILABLE = [m for m, c in mc.load_cards().items()
              if c["status"] == "active" and mc.load_families()[c["family"]].get("compilable", True)]


def project(tmp_path: Path, model: str, *, cuts=2, seconds=3.0, dialogue=True, lcut=False, cast=1) -> Path:
    for d in ("01_story", "02_bible", "04_board", "05_sheet/REF", "05_sheet/IMG", "06_prompt"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    timing = [{"ids": ["D001"], "start": 0.5, "end": seconds - 0.5, "text": LINE}] if dialogue else []
    scr = ("- D001: 가자.\n  meta: 서연 | 빠름 | 단호 | 0.2s | ON\n\n" if dialogue else "") + \
        "```speech-timing\n" + json.dumps(timing, ensure_ascii=False) + "\n```\n"
    (tmp_path / "01_story/SCR.md").write_text(scr, encoding="utf-8")
    names = ["서연", "만복", "도윤"]
    for i in range(cast):
        (tmp_path / f"02_bible/CHR-0{i + 1}.md").write_text(f"# CHR-0{i + 1} — {names[i]}\n\n## anchor\n설명.\n", encoding="utf-8")
        (tmp_path / f"05_sheet/REF/REF-CHR-0{i + 1}-canon.png").write_bytes(b"p")
    (tmp_path / "05_sheet/REF/REF-LOC-02-alley.png").write_bytes(b"p")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for i in range(cuts):
            cid = f"S01-C{i + 1:02d}"
            (tmp_path / f"05_sheet/IMG/{cid}-P1.png").write_bytes(b"p")
            line = {"D001": LINE} if dialogue and (i == 0 or (lcut and i == 1)) else {}
            w.writerow({"cut": cid, "t_start": i * seconds, "t_end": (i + 1) * seconds, "scene": "S01", "gen": "GEN-01@v1",
                        "location": "LOC-02@v1", "characters_visible": ";".join(f"CHR-0{n + 1}@v1" for n in range(cast)),
                        "panels": f"{cid}-P1", "dialogue": ";".join(line), "speakers_onscreen": "CHR-01@v1" if line else "",
                        "dialogue_text": json.dumps(line, ensure_ascii=False) if line else ""})
    cut = {"camera": "MCU 35mm push-in", "action": "서연이 벽을 짚는다", "performance": "이를 악문다", "sfx": "벽 긁힘"}
    (tmp_path / "06_prompt/scene-direction.json").write_text(json.dumps({
        "model": model, "cuts": {f"S01-C{i + 1:02d}": cut for i in range(cuts)},
        "gens": {"GEN-01": {"handoff": "첫 장면", "space": "골목", "end": "정지", "ban": "미소"}}}, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def outputs(root: Path) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted((root / "06_prompt").glob("VPR-*.compiled.txt"))}


@pytest.mark.parametrize("model", COMPILABLE)
def test_every_compilable_card_runs_the_pipeline_in_sync(tmp_path, model):
    card = mc.resolve(model)
    fam = mc.load_families()[card["family"]]
    speaks = fam.get("audio", True) and not any(r["check"] == "languages" and "ko" not in r["value"] for r in fam["rules"])
    res = spc.compile_project(project(tmp_path, model, dialogue=speaks))
    assert res["errors"] == [], model
    texts = outputs(tmp_path)
    assert texts
    joined = "\n".join(texts.values())
    for cid in ("S01-C01", "S01-C02"):
        assert sum(t.count(cid + ",") + t.count(cid + "\n") for t in texts.values()) >= 1
    assert joined.count(LINE) == (1 if speaks else 0)


@pytest.mark.parametrize("model,needle", [
    ("seedance_2_6", "{가자.}"), ("seedance_2_6", "<벽 긁힘>"), ("seedance_2_6", "@Image1"),
    ("happy_wan", "{벽 긁힘}"), ("happy_wan", '"가자."'), ("wan3_0", "Image 1"), ("kling_4_5_preview", "<<<image_1>>>"),
    ("grok_video_v15", "<IMAGE_0>"), ("veo3_1", "[00:00"), ("flux_3_video", "image 1"),
])
def test_writer_dialects(tmp_path, model, needle):
    assert spc.compile_project(project(tmp_path, model))["errors"] == []
    assert needle in "\n".join(outputs(tmp_path).values())


def test_korean_language_is_marked(tmp_path):
    spc.compile_project(project(tmp_path, "seedance_2_6"))
    assert "speaks in Korean" in "".join(outputs(tmp_path).values())


def test_clips_split_by_card_limit_and_keep_shared_dialogue_together(tmp_path):
    res = spc.compile_project(project(tmp_path, "veo3_1", cuts=5, seconds=3.0, lcut=True))
    assert res["errors"] == []
    maps = [json.loads(p.read_text()) for p in sorted((tmp_path / "06_prompt").glob("VPR-*.map.json"))]
    assert [m["cuts"] for m in maps] == [["S01-C01", "S01-C02"], ["S01-C03", "S01-C04"], ["S01-C05"]]
    assert [m["duration_s"] for m in maps] == [6, 6, 4]
    assert [m["id"] for m in maps] == ["VPR-01a", "VPR-01b", "VPR-01c"]


def test_single_cut_longer_than_the_model_blocks(tmp_path):
    res = spc.compile_project(project(tmp_path, "veo3_1", cuts=1, seconds=12.0))
    assert not res["ok"] and "S01-C01" in res["errors"][0]
    assert not outputs(tmp_path)


def test_reference_selection_respects_caps_and_roles(tmp_path):
    res = spc.compile_project(project(tmp_path, "grok_video_v15", cuts=4, seconds=1.5, cast=3, dialogue=False))
    refs = json.loads((tmp_path / "06_prompt/VPR-01.map.json").read_text())["references"]
    assert len(refs) == 7 and sum("CHR-" in r["path"] for r in refs) == 3
    res = spc.compile_project(project(tmp_path / "v", "veo3_1", cast=3, dialogue=False))
    refs = json.loads((tmp_path / "v/06_prompt/VPR-01.map.json").read_text())["references"]
    assert [r["role"] for r in refs] == ["start_image"]
    assert any("CHR-01" in w for w in res["warnings"])


def test_blocked_cases(tmp_path):
    assert "languages" in spc.compile_project(project(tmp_path / "a", "kling2_6"))["errors"][0]
    assert not spc.compile_project(project(tmp_path / "b", "minimax_hailuo"))["ok"]
    assert not spc.compile_project(project(tmp_path / "c", "topaz_video"))["ok"]
    assert not spc.compile_project(project(tmp_path / "d", "no_such_model"))["ok"]


def test_resolution_outside_card_blocks(tmp_path):
    root = project(tmp_path, "seedance_2_6")
    path = root / "06_prompt/scene-direction.json"
    data = json.loads(path.read_text())
    data["resolution"] = "480p"
    path.write_text(json.dumps(data))
    assert any("480p" in e for e in spc.compile_project(root)["errors"])


def test_removed_model_blocks_and_rules_only_warn(tmp_path, monkeypatch):
    res = spc.compile_project(project(tmp_path, "magi_2"))
    assert res["ok"]
    real = mc.resolve
    monkeypatch.setattr(spc.mc, "resolve", lambda *a, **k: {**real(*a, **k), "status": "removed"})
    assert not spc.compile_project(project(tmp_path / "x", "magi_2"))["ok"]


def test_sync_verifier_catches_a_dropped_cut_and_changed_line():
    clips = [{"id": "VPR-01", "shots": [{"cuts": ["S01-C01"], "lines": {"D001": "다른 말"}, "end": 3}], "duration_s": 3,
              "text": "다른 말"}]
    errors = spc.verify_sync(clips, ["S01-C01", "S01-C02"], {"D001": {"text": "가자."}})
    assert any("S01-C02" in e for e in errors) and any("D001" in e for e in errors)


def test_panel_slots_go_to_the_longest_cuts(tmp_path):
    cuts = [{"cut": f"S01-C{i:02d}", "t_start": s, "t_end": e, "panels": f"S01-C{i:02d}-P1"}
            for i, (s, e) in enumerate([(0, 0.3), (0.3, 2.3), (2.3, 4.3)], 1)]
    (tmp_path / "05_sheet/IMG").mkdir(parents=True)
    for c in cuts:
        (tmp_path / f"05_sheet/IMG/{c['panels']}.png").write_bytes(b"p")
    spec = {"roles": {"image_references": {"max": 2}}}
    refs, _, _ = spc.select_refs(tmp_path, cuts, [], [], [], [], spec, str)
    assert [r["id"] for r in refs] == ["S01-C02-P1", "S01-C03-P1"]
