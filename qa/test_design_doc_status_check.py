"""DES-62 §4.18: design-doc status lifecycle and approval records."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import design_doc_status_check as dd  # noqa: E402


def doc(tmp_path, status, rows=None, name="90-x.md"):
    body = f"# t\n\n- 문서 ID: `DES-90` · 상태: `{status}`\n"
    if rows is not None:
        body += "\n## 승인 기록\n\n| 날짜 | 전이 | 승인자 | 근거 | 비고 |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n"
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return dd.check_doc(p)


def codes(rec):
    return {f["code"] for f in rec["findings"]}


NEW = "| 2026-12-14 | (신규) → `draft` | agent | 요청 | |"
REV = "| 2026-12-14 | `draft` → `review` | agent | QA 보고서 | |"
APR = "| 2026-12-14 | `review` → `approved` | user | 사용자가 설계 승인 | |"
ACT = "| 2026-12-15 | `approved` → `active` | agent | 커밋 1a2b3c4d, 테스트 통과 | |"


def test_legacy_aliases_are_normalized():
    assert dd.normalize("draft-r3") == ("draft", 3) and dd.normalize("active-r5") == ("active", 5) and dd.normalize("active") == ("active", None)


def test_document_without_record_is_legacy_not_a_failure(tmp_path):
    r = doc(tmp_path, "active")
    assert r["legacy_unrecorded"] is True and r["findings"] == []
    assert doc(tmp_path, "draft-r1")["legacy_unrecorded"] is False


def test_unknown_status_is_a_warning(tmp_path):
    r = doc(tmp_path, "validated")
    assert codes(r) == {"DD01"} and r["findings"][0]["severity"] == "warning"


def test_complete_lifecycle_passes(tmp_path):
    assert doc(tmp_path, "active", [NEW, REV, APR, ACT])["findings"] == []
    assert doc(tmp_path, "approved", [NEW, REV, APR])["findings"] == []


def test_status_must_match_last_transition(tmp_path):
    assert "DD03" in codes(doc(tmp_path, "active", [NEW, REV, APR]))


def test_approved_without_any_transition_row_is_rejected(tmp_path):
    assert "DD02" in codes(doc(tmp_path, "approved", []))


def test_forbidden_and_discontinuous_transitions(tmp_path):
    skip = "| 2026-12-14 | `draft` → `active` | agent | 커밋 1a2b3c4d | |"
    assert "DD05" in codes(doc(tmp_path, "active", [NEW, skip]))
    gap = "| 2026-12-14 | `review` → `approved` | user | 승인 요지 | |"
    assert "DD05" in codes(doc(tmp_path, "approved", [NEW, gap]))


def test_active_needs_commit_or_report_evidence(tmp_path):
    bare = "| 2026-12-15 | `approved` → `active` | agent | 구현했음 | |"
    assert "DD04" in codes(doc(tmp_path, "active", [NEW, REV, APR, bare]))
    report = "| 2026-12-15 | `approved` → `active` | agent | docs/superpowers/plans/e-acceptance-report.md | |"
    assert "DD04" not in codes(doc(tmp_path, "active", [NEW, REV, APR, report]))


def test_superseded_needs_a_successor(tmp_path):
    act = [NEW, REV, APR, ACT]
    bad = "| 2026-12-20 | `active` → `superseded` | agent | 대체됨 | |"
    good = "| 2026-12-20 | `active` → `superseded` | agent | DES-95로 대체 | |"
    assert "DD06" in codes(doc(tmp_path, "superseded", act + [bad]))
    assert "DD06" not in codes(doc(tmp_path, "superseded", act + [good]))


def test_user_approval_row_needs_evidence(tmp_path):
    empty = "| 2026-12-14 | `review` → `approved` | user |  | |"
    assert "DD07" in codes(doc(tmp_path, "approved", [NEW, REV, empty]))


def test_rows_without_a_transition_are_ignored(tmp_path):
    note = "| 2026-12-14 | `review` 중 수정 | agent | QA 반영 | |"
    assert doc(tmp_path, "review", [NEW, REV, note])["findings"] == []


def test_real_design_docs_have_no_errors_and_index_lists_them(tmp_path):
    res = dd.check()
    assert res["errors"] == 0
    text = dd.index_text(res)
    assert "61-direction-realization-loop.md" in text and "62-shortform-planning-structure-and-delivery-gaps.md" in text
    assert any(line.startswith("| 61-direction-realization-loop.md | active") for line in text.splitlines())


ROOT = Path(__file__).resolve().parents[1]


# ---- DES-75 §2.4: duplicate document numbers (DD08) and status normalisation from each document's own declaration
def make_doc(root: Path, name: str, doc_id: str, status: str = "draft") -> None:
    d = root / "video-preproduction-skills/docs/design"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(f"# t\n\n- 문서 ID: `{doc_id}` · 상태: `{status}`\n", encoding="utf-8")


def dd08(result: dict) -> list[str]:
    return [d["doc"] for d in result["docs"] for f in d["findings"] if f["code"] == "DD08"]


def test_duplicate_number_without_suffix_warns_dd08(tmp_path):
    make_doc(tmp_path, "50-a.md", "DES-50")
    make_doc(tmp_path, "50-b.md", "DES-50")
    assert sorted(dd08(dd.check(tmp_path))) == ["50-a.md", "50-b.md"]
    sev = {f["severity"] for d in dd.check(tmp_path)["docs"] for f in d["findings"] if f["code"] == "DD08"}
    assert sev == {"warning"}


def test_suffixed_variants_do_not_warn(tmp_path):
    make_doc(tmp_path, "42-a.md", "DES-42")
    make_doc(tmp_path, "42-b.md", "DES-42-HOME")
    make_doc(tmp_path, "43-a.md", "DES-43")
    make_doc(tmp_path, "43-b.md", "DES-43-MULTISHOT")
    assert dd08(dd.check(tmp_path)) == []


def test_same_suffix_twice_warns(tmp_path):
    make_doc(tmp_path, "44-a.md", "DES-44-X")
    make_doc(tmp_path, "44-b.md", "DES-44-X")
    assert len(dd08(dd.check(tmp_path))) == 2


def test_documents_without_a_parsable_id_are_skipped(tmp_path):
    d = tmp_path / "video-preproduction-skills/docs/design"
    d.mkdir(parents=True)
    (d / "60-a.md").write_text("# no id here\n", encoding="utf-8")
    (d / "60-b.md").write_text("# no id here\n", encoding="utf-8")
    assert dd08(dd.check(tmp_path)) == []


def test_real_repository_has_no_dd08():
    assert dd08(dd.check()) == []


GOVERNANCE_REPORT = ROOT / "docs/qa/2026-12-19-design-doc-governance.md"
NORMALISED = {   # file -> (standard status now, snippet of the document's own original declaration that justifies it)
    "10-cut-continuity-contract.md": ("active", "2026-11-27 구현 반영"),
    "11-sound-sourcing-integration.md": ("active", "통합 구현 반영"),
    "22-voice-music-vfx-design-contract.md": ("review", "실제 작품 적용 검증 없음(UNVERIFIED)"),
    "41-branded-shorts-edit-route.md": ("active", "implemented(라우팅 계약)"),
    "46-bonedry-plate-and-complex-motion-contract.md": ("active", "2026-12-08 B1~B4 완료"),
}
LEFT = ["13-execution-safety-contract.md", "14a-nonverbal-case-study-atlas.md", "34-caption-only-entry.md", "42-longform-to-shorts-route.md",
        "43-dub-localize-route.md", "48-continuity-seam-and-jump-cut-mitigation.md", "49-reference-planner.md"]


def test_status_changes_are_backed_by_own_declaration():
    report = GOVERNANCE_REPORT.read_text(encoding="utf-8")
    docs = {d["doc"]: d for d in dd.check()["docs"]}
    for name, (status, quote) in NORMALISED.items():
        text = (ROOT / dd.DESIGN_DIR / name).read_text(encoding="utf-8")
        assert docs[name]["status"] == status, name
        assert f"원 표기:" in text and quote in text, name           # the original declaration survives next to the standard status
        assert name in report and quote in report, name              # and the report quotes it as the evidence


def test_governance_report_lists_all_remaining_documents():
    report = GOVERNANCE_REPORT.read_text(encoding="utf-8")
    for name in LEFT:
        assert name in report, name
    assert "left" in report and "applied" in report
    res = dd.check()
    assert res["errors"] == 0 and res["legacy_unrecorded"] == []
    docs = {d["doc"]: d for d in res["docs"]}
    for name in LEFT:
        assert docs[name]["status"] == "active" and docs[name]["findings"] == [], name


def test_root_skill_links_provider_doc_sync_as_des47():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "[DES-47](video-preproduction-skills/docs/design/47-provider-doc-sync-and-model-prompt-compiler.md)" in text
    assert "[DES-50](video-preproduction-skills/docs/design/47-" not in text


def test_des62_states_the_suffix_rule():
    t = (ROOT / dd.DESIGN_DIR / "62-shortform-planning-structure-and-delivery-gaps.md").read_text(encoding="utf-8")
    assert "DES-nn-SUFFIX" in t and "DD08" in t
