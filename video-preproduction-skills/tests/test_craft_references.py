"""DES-72 §2.5 / DES-75 §2.1-2.3: craft reference documents are short, four-line items with registered sources."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import pytest

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
REGISTRY = ROOT / "references" / "knowledge-source-registry.csv"
ARCHIVE = Path("/run/media/declan/Data/아카이브/45_책-강의/04_주제별-라이브러리")

STORY_DOCS = [PRE / "story-writer/references" / n for n in ("story-craft-core.md", "dialogue-craft.md", "adaptation.md", "argument-structure.md")]
VISUAL_DOCS = [
    PRE / "cinematographer/references/composition-craft.md",
    PRE / "storyboard-artist/references/panel-readability.md",
    PRE / "performance-director/references/animation-acting.md",
    PRE / "film-editor/references/animation-timing.md",
]
ALL_DOCS = STORY_DOCS + VISUAL_DOCS
BULLETS = ("- 무엇:", "- 언제:", "- 쓰지 않을 때:", "- 연결:")


def registry() -> dict[str, dict]:
    with REGISTRY.open(encoding="utf-8", newline="") as fh:
        return {r["source_id"]: r for r in csv.DictReader(fh)}


def items(text: str) -> list[tuple[str, list[str]]]:
    out = []
    for m in re.finditer(r"^### (.+)\n((?:- .*\n?)+)", text, re.M):
        out.append((m.group(1), [ln for ln in m.group(2).splitlines() if ln.startswith("- ")]))
    return out


def unverified_ids() -> set[str]:
    return {sid for sid, r in registry().items() if r["notes"].startswith(("사본 불완전", "사본 미확인"))}


@pytest.mark.parametrize("path", VISUAL_DOCS, ids=lambda p: p.name)
def test_visual_reference_docs_follow_the_format(path):
    check_format(path)


@pytest.mark.parametrize("path", STORY_DOCS, ids=lambda p: p.name)
def test_story_reference_docs_follow_the_format(path):
    check_format(path)


def check_format(path: Path) -> None:
    assert path.is_file(), path
    text = path.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 140, f"{path.name} too long"
    head = text.split("### ", 1)[0]
    assert "confidence: I" in head and len(head.splitlines()) <= 14
    parsed = items(text)
    assert parsed, f"{path.name} has no items"
    for title, bullets in parsed:
        assert len(bullets) == 4 and all(b.startswith(p) for b, p in zip(bullets, BULLETS)), f"{path.name}: {title}"
    reg = registry()
    for sid in set(re.findall(r"SRC-[A-Z0-9-]+", text)):
        assert sid in reg, f"{path.name}: unknown source {sid}"


def test_empty_copies_are_not_cited():
    bad = unverified_ids()
    for path in ALL_DOCS:
        for line in path.read_text(encoding="utf-8").splitlines():
            for sid in re.findall(r"SRC-[A-Z0-9-]+", line):
                if sid in bad:
                    assert "사본 확인 전" in line, f"{path.name} cites {sid} as evidence"


def test_argument_doc_cites_verified_minto_pyramid():
    text = (PRE / "story-writer/references/argument-structure.md").read_text(encoding="utf-8")
    assert "SRC-MINTO-PYRAMID" in text and "사본 확인 전" not in text
    assert "SRC-MINTO-PYRAMID" not in unverified_ids()


def test_adaptation_doc_has_rights_gate_first():
    text = (PRE / "story-writer/references/adaptation.md").read_text(encoding="utf-8")
    first = re.search(r"^### 1\. (.+)$", text, re.M)
    assert first and "권리" in first.group(1)
    assert "### 2." in text and text.index("### 1.") < text.index("### 2.")


def test_story_writer_skill_conditionally_loads_all_four():
    t = (PRE / "story-writer/SKILL.md").read_text(encoding="utf-8")
    for name in ("story-craft-core.md", "dialogue-craft.md", "adaptation.md", "argument-structure.md"):
        assert f"references/{name}" in t, name
    assert "story_mode=argument" in t and "원작" in t


def registered_archive_texts() -> list[Path]:
    """Archive copies named in the registry notes (`archive copy: 04_주제별-라이브러리/<rel>`)."""
    out = []
    for r in registry().values():
        m = re.match(r"archive copy: 04_주제별-라이브러리/(.+)$", r["notes"])
        if m and (ARCHIVE / m.group(1)).is_file():
            out.append(ARCHIVE / m.group(1))
    return out


def test_no_long_verbatim_overlap_with_archive_texts():
    if not ARCHIVE.is_dir():
        pytest.skip(f"archive not mounted: {ARCHIVE}")
    sources = registered_archive_texts()
    if not sources:
        pytest.skip("no registered archive texts found")
    blobs = [re.sub(r"\s+", "", p.read_text(encoding="utf-8", errors="ignore")) for p in sources]
    for path in ALL_DOCS:
        body = re.sub(r"\s+", "", re.sub(r"`[^`]*`", "", path.read_text(encoding="utf-8")))
        for i in range(0, max(len(body) - 30, 0), 15):
            chunk = body[i:i + 30]
            assert not any(chunk in blob for blob in blobs), f"{path.name}: 30+ chars match an archived book: {chunk}"


def test_qa3_sheet_has_value_grouping_and_eye_trace_checks():
    t = (PRE / "production-qa/references/qa3-sheet.md").read_text(encoding="utf-8")
    assert "명암 덩어리" in t and "주목점" in t and "eye_trace_cut" in t


def test_medium_contracts_link_animation_references():
    for n in ("25-motion-comic-contract.md", "26-anim-2d-contract.md", "27-anim-3d-contract.md"):
        t = (PRE / "docs/design" / n).read_text(encoding="utf-8")
        assert "animation-acting.md" in t and "animation-timing.md" in t, n


@pytest.mark.parametrize("dept,ref,marker", [
    ("cinematographer", "composition-craft.md", "9:16"),
    ("storyboard-artist", "panel-readability.md", "패널"),
    ("performance-director", "animation-acting.md", "2D"),
    ("film-editor", "animation-timing.md", "2D"),
])
def test_departments_load_their_reference_conditionally(dept, ref, marker):
    t = (PRE / dept / "SKILL.md").read_text(encoding="utf-8")
    line = next((ln for ln in t.splitlines() if f"references/{ref}" in ln), "")
    assert line and marker in line and "조건부" in line, f"{dept} must load {ref} conditionally ({marker})"


def test_animation_docs_state_what_the_model_decides():
    t = (PRE / "performance-director/references/animation-acting.md").read_text(encoding="utf-8")
    assert "지시 대상 아님" in t


def test_story_card_evidence_apply_only_adds_approved_and_is_idempotent(tmp_path):
    import sys
    import yaml
    sys.path.insert(0, str(PRE / "scripts"))
    import story_card_evidence_review as scr  # noqa: E402

    cards_dir = tmp_path / "cards"
    cards_dir.mkdir()
    sample = (
        "card_id: sample\n"
        "directives:\n"
        "- id: GDC-sample.D01\n"
        "  dept: story-writer\n"
        "  phase: P1\n"
        "  key: hook.first_second\n"
        "  strength: should\n"
        "  rule: 첫 컷 갈등\n"
        "  confidence: I\n"
        "  evidence:\n"
        "  - 관행 기반\n"
        "- id: GDC-sample.D02\n"
        "  dept: story-writer\n"
        "  phase: P1\n"
        "  key: story.trope_beat\n"
        "  strength: should\n"
        "  rule: 복선 회수\n"
        "  confidence: I\n"
        "  evidence:\n"
        "  - 관행 기반\n"
    )
    (cards_dir / "sample.yaml").write_text(sample, encoding="utf-8")
    review = tmp_path / "review.md"
    review.write_text(
        "| 지시 ID | 키 | 규칙(요약) | 현재 근거 | 제안 근거 | 판단 기준 | 승인 |\n"
        "|---|---|---|---|---|---|---|\n"
        "| GDC-sample.D01 | hook.first_second | 첫 컷 | 관행 | SRC-DES17 | DES-17 | Y |\n"
        "| GDC-sample.D02 | story.trope_beat | 복선 | 관행 | SRC-MCKEE-STORY | 맥키 |  |\n",
        encoding="utf-8",
    )
    s1 = scr.apply_review(review, cards_dir)
    assert s1["directives_updated"] == 1 and s1["ids_added"] == 1
    data = yaml.safe_load((cards_dir / "sample.yaml").read_text(encoding="utf-8"))
    d1, d2 = data["directives"]
    assert d1["evidence"] == ["관행 기반", "SRC-DES17"]
    assert d1["rule"] == "첫 컷 갈등" and d1["confidence"] == "I" and d1["strength"] == "should"
    assert d2["evidence"] == ["관행 기반"]
    # Idempotent second run
    s2 = scr.apply_review(review, cards_dir)
    assert s2["directives_updated"] == 0 and s2["ids_added"] == 0


def test_visual_matrix_evidence_review_excludes_incomplete_sources(tmp_path):
    import csv
    import sys
    sys.path.insert(0, str(PRE / "scripts"))
    import visual_matrix_evidence_review as vmr  # noqa: E402

    rows = vmr.build_review()
    assert len(rows) >= 50
    with (ROOT / "references/knowledge-source-registry.csv").open(encoding="utf-8") as fh:
        reg = {r["source_id"]: r for r in csv.DictReader(fh)}
    blocked = vmr.incomplete_sources()
    assert "SRC-MALKIEWICZ-LIGHTING" in blocked
    assert {"SRC-MINTO-PYRAMID", "SRC-MATEU-FRAMEDINK"}.isdisjoint(blocked)
    for r in rows:
        if r["suggested"] != "-":
            for sid in (s.strip() for s in r["suggested"].split(",")):
                assert sid in reg, sid
                assert sid not in blocked, sid
    out = tmp_path / "visual-review.md"
    out.write_text(vmr.render_markdown(rows), encoding="utf-8")
    assert "| 승인 |" in out.read_text(encoding="utf-8")


def test_visual_matrix_evidence_apply_is_idempotent(tmp_path):
    import sys
    sys.path.insert(0, str(PRE / "scripts"))
    import visual_matrix_evidence_review as vmr  # noqa: E402

    sy = tmp_path / "sg.yaml"
    sc = tmp_path / "sg.csv"
    ec = tmp_path / "emo.csv"
    sy.write_text(
        "version: 1\nshot_types: []\nrules:\n"
        "  - rule_id: SG-99\n    category: dialogue_conflict\n    slug: test\n"
        "    beat_name_ko: 테스트\n    beat_name_en: test\n    primary_shot_size: MCU\n"
        "    allowed_shot_sizes: [MCU]\n    forbidden_shot_sizes: [WS]\n    body_crop: chest\n"
        "    camera_angle: eye\n    lens_focal_mm: 50mm\n    depth_of_field: shallow\n"
        "    camera_motion: static\n    ai_prompt_prefix: x\n    subject_expression_cues: x\n"
        "    blocking_and_eyeline: x\n    environment_background_role: x\n    lighting_contrast_cue: x\n"
        "    vertical_916_rule: x\n    cut_transition_next: x\n    anti_patterns: x\n    keywords: [test]\n"
        '    sources: ["StudioBinder"]\n',
        encoding="utf-8",
    )
    ec.write_text(
        "emotion_id,emotion_ko,evidence_refs\n"
        "EMO-01,분노,SRC-DES57\n"
        "EMO-23,유머,SRC-DES61\n",
        encoding="utf-8",
    )
    rev = tmp_path / "rev.md"
    rev.write_text(
        "| 매트릭스 | 행 ID | 항목 | 현재 근거 | 제안 근거 | 판단 기준 | 승인 |\n"
        "|---|---|---|---|---|---|---|\n"
        "| shot-grammar | SG-99 | 테스트 | StudioBinder | SRC-KENWORTHY-MASTERSHOTS | 스테이징 | Y |\n"
        "| emotion-direction | EMO-01 | 분노 | SRC-DES57 | SRC-HOOKS-ACTING | 협상(동결) | Y |\n"
        "| emotion-direction | EMO-23 | 유머 | SRC-DES61 | SRC-HOOKS-ACTING, SRC-MALKIEWICZ-LIGHTING | 협상 | Y |\n",
        encoding="utf-8",
    )
    s1 = vmr.apply_review(rev, sy, sc, ec)
    assert s1 == {"approved_sg": 1, "sg_added": 1, "approved_emo": 2, "emo_added": 1}
    assert "SRC-KENWORTHY-MASTERSHOTS" in sc.read_text(encoding="utf-8")
    ec_text = ec.read_text(encoding="utf-8")
    assert "EMO-01,분노,SRC-DES57" in ec_text
    assert "SRC-HOOKS-ACTING" in ec_text and "SRC-MALKIEWICZ-LIGHTING" not in ec_text
    assert vmr.apply_review(rev, sy, sc, ec) == {"approved_sg": 1, "sg_added": 0, "approved_emo": 2, "emo_added": 0}
