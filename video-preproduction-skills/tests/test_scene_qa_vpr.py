"""DES-94 compact QA VPR renderer."""
import re

from cp2.prompt_parse import INTERNAL_ID, extract_quotes, normalized_hash, split_blocks
from cp2.references import render_reference_statements
from scene_qa_vpr import render_qa_vpr


def _reference_ir():
    return [
        {"artifact": "REF-CHR-01-canon", "asset": "REF-CHR-01-canon@v1", "path": "05_sheet/REF/REF-CHR-01-canon.png",
         "sha256": "0" * 64, "kind": "image", "role": "identity_ref", "label": "서연",
         "imports": ["identity", "face", "material"], "excludes": ["costume", "pose", "background", "text"],
         "design": "CHR-01@v1#anchor", "subject": "CHR-01", "slot_index": 1},
        {"artifact": "REF-LOC-02-alley", "asset": "REF-LOC-02-alley@v1", "path": "05_sheet/REF/REF-LOC-02-alley.png",
         "sha256": "1" * 64, "kind": "image", "role": "location_ref", "label": "네온 골목",
         "imports": ["background", "lighting", "color"], "excludes": ["identity", "face", "costume", "text"],
         "design": "LOC-02@v1", "subject": "LOC-02", "slot_index": 2},
    ]


def _clip():
    return {
        "id": "VPR-01", "duration_s": 3, "aspect": "16:9", "look": "실사 영화 톤",
        "space": "네온 골목, 벽은 화면 왼쪽", "end": "벽 앞에 멈춘다", "ban": "미소",
        "cast": [("CHR-01", "서연", "17세 여고생.")],
        "locks": ["- 의상: 연회색 후드집업.", "- 인물 복제 금지"],
        "shots": [{
            "ids": ["S01-C01"], "a": 0.0, "b": 3.0,
            "parts": [{
                "direction": {"camera": "MCU 35mm push-in", "action": "서연이 벽을 짚는다", "performance": "이를 악문다", "sfx": "벽 긁힘"},
                "dialogue": [], "lead": "", "panels": ["S01-C01-P1"],
            }],
            "lines": {"D001": "가자."},
        }],
    }


def test_golden_compact_blocks_reference_statements_dialogue_and_hashes():
    prompt, meta = render_qa_vpr(_clip(), _reference_ir(), _clip()["shots"], {"D001": {"speaker": "서연", "onscreen": True}})
    blocks = split_blocks(prompt, meta["block_markers"])

    assert list(blocks) == [f"B{i}" for i in range(1, 9)]
    assert "3s" in blocks["B1"] and "16:9" in blocks["B1"] and "실사 영화 톤" in blocks["B1"]
    for statement in render_reference_statements(_reference_ir(), "en"):
        assert statement in blocks["B2"]
    assert "17세 여고생." in blocks["B3"]
    assert "연회색 후드집업." in blocks["B3"]
    assert "인물 복제 금지" in blocks["B3"]
    assert extract_quotes(blocks["B5"]) == ["가자."]
    assert blocks["B5"].count('"가자."') == 1
    assert "MCU 35mm push-in" in blocks["B5"] and "이를 악문다" in blocks["B5"]
    assert "벽 긁힘" in blocks["B6"]
    assert re.search(r"\bno (?:subtitles?|captions?)\b", blocks["B7"], re.I)
    assert re.search(r"\bno (?:readable )?text\b", blocks["B7"], re.I)
    assert re.search(r"\bno watermarks?\b", blocks["B7"], re.I)
    assert "벽 앞에 멈춘다" in blocks["B8"]
    assert not INTERNAL_ID.search(prompt)
    for block in ("B1", "B3", "B4", "B6", "B7"):
        assert meta["fixed_block_hash"][block] == normalized_hash(blocks[block])


def test_reference_statement_order_is_preserved_exactly():
    prompt, meta = render_qa_vpr(_clip(), _reference_ir(), _clip()["shots"], {})
    body = split_blocks(prompt, meta["block_markers"])["B2"]
    expected = render_reference_statements(_reference_ir(), "en")
    positions = [body.index(s) for s in expected]
    assert positions == sorted(positions)


def test_internal_ids_in_direction_are_not_copied_to_qa_prompt():
    clip = _clip()
    clip["shots"][0]["parts"][0]["direction"]["action"] = "CHR-01이 D001을 듣고 움직인다"

    prompt, meta = render_qa_vpr(clip, _reference_ir(), clip["shots"], {})

    assert not INTERNAL_ID.search(prompt)


def test_without_dialogue_b5_has_no_quotes_and_b6_declares_no_dialogue():
    clip = _clip()
    clip["shots"][0]["lines"] = {}

    prompt, meta = render_qa_vpr(clip, _reference_ir(), clip["shots"], {})
    blocks = split_blocks(prompt, meta["block_markers"])

    assert extract_quotes(blocks["B5"]) == []
    assert re.search(r"no dialogue|대사\s*없음", blocks["B6"], re.I)
