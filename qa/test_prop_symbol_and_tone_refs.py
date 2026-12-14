"""DES-62 E10: prop symbols (PS01-PS04) and genre tone references (TN01-TN04)."""
import csv
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts")]

import bible_blocks  # noqa: E402
import prop_symbol_check as ps  # noqa: E402
import tone_refs_check as tr  # noqa: E402

PRE = _ROOT / "video-preproduction-skills"
REGISTRY = {r["source_id"] for r in csv.DictReader((_ROOT / "references/knowledge-source-registry.csv").open(encoding="utf-8"))}
COLS = ["prop_kind", "common_meanings", "culture_notes", "cliche_risk", "payoff_patterns", "readable_shot_min", "readable_duration_s", "avoid", "confidence", "evidence_refs"]


# ---------------------------------------------------------------- convention table
def test_matrix_shape_every_meaning_is_a_candidate_with_culture_notes():
    m = list(csv.DictReader((PRE / "production-designer/references/prop-symbol-matrix.csv").open(encoding="utf-8")))
    assert list(m[0]) == COLS and {r["prop_kind"] for r in m} == {"ring", "umbrella", "necklace", "key", "clock", "photo", "letter", "phone", "cup"}
    for r in m:
        assert r["culture_notes"].strip() and r["confidence"] == "I" and r["readable_shot_min"] in ps.SIZE_ORDER
        assert set(r["evidence_refs"].split("|")) <= REGISTRY
    c = ps.candidates("ring")
    assert c["status"] == "candidate" and c["culture_notes"] and c["confidence"] == "I"
    assert ps.candidates("unicorn") is None


def test_a_row_without_culture_notes_is_unverified_and_never_suggested():
    matrix = {"ring": {**ps.load_matrix()["ring"], "culture_notes": " "}}
    assert ps.candidates("ring", matrix) is None


# ---------------------------------------------------------------- symbol block
SYM = {"meaning": "약속의 철회", "prop_kind": "ring", "introduced_cut": "S01-C01", "readable_cuts": ["S01-C02"],
       "transformations": [{"cut": "S01-C03", "state": "내려놓음", "meaning_shift": "철회"}], "payoff_cut": "S01-C04"}


def board(sizes=("cu", "cu", "ecu", "ecu"), durs=(2, 2, 2, 2), states=None):
    rows, t = [], 0
    for i, (s, d) in enumerate(zip(sizes, durs)):
        rows.append({"cut": f"S01-C{i + 1:02d}", "t_start": str(t), "t_end": str(t + d), "shot_size": s, "props_state": (states or [""] * 4)[i]})
        t += d
    return rows


def codes(f):
    return sorted(x["code"] for x in f)


def test_symbol_validation():
    assert ps.validate_symbol(SYM) == []
    bad = " ".join(ps.validate_symbol({"payoff_cut": "C4", "readable_cuts": "x", "transformations": [{}], "prop_kind": "unicorn"}))
    assert "meaning is required" in bad and "introduced_cut is required" in bad and "S01-C03" in bad and "readable_cuts" in bad and "needs cut and state" in bad and "convention table" in bad


def test_a_clean_design_has_no_findings():
    assert ps.check_board(board(), {"PRP-01": SYM}) == []


def test_ps01_payoff_needs_an_earlier_exposure():
    sym = {**SYM, "introduced_cut": "S01-C04", "readable_cuts": []}                        # introduced only at the payoff cut
    assert codes(ps.check_board(board(), {"PRP-01": sym})) == ["PS01"]
    assert "not on the board" in ps.check_board(board(), {"PRP-01": {**SYM, "payoff_cut": "S01-C99"}})[0]["message"]


def test_ps02_payoff_cut_must_be_readable_in_size_and_time():
    f = ps.check_board(board(sizes=("cu", "cu", "ecu", "ms"), durs=(2, 2, 2, 0.5)), {"PRP-01": SYM})
    assert codes(f) == ["PS02", "PS02"] and any("needs ecu" in x["message"] for x in f) and any("under the" in x["message"] for x in f)
    assert ps.check_board(board(), {"PRP-01": {k: v for k, v in SYM.items() if k != "prop_kind"}}) == []    # no kind: no size/time claim


def test_ps03_state_change_needs_a_transformation():
    states = ["PRP-01=worn", "PRP-01=worn", "PRP-01=removed", "PRP-01=removed"]
    assert ps.check_board(board(states=states), {"PRP-01": SYM}) == []                    # C03 is declared
    f = ps.check_board(board(states=["PRP-01=worn", "PRP-01=broken", "PRP-01=broken", "PRP-01=broken"]), {"PRP-01": SYM})
    assert codes(f) == ["PS03"] and f[0]["cut"] == "S01-C02"


def test_ps04_only_when_the_motif_list_is_given():
    sym = {**SYM, "audio_link": {"mus_motif": "MUS-09"}}
    assert ps.check_board(board(), {"PRP-01": sym}) == []
    f = ps.check_board(board(), {"PRP-01": sym}, known_motifs={"MUS-01"})
    assert [(x["code"], x["severity"]) for x in f] == [("PS04", "info")]


def test_invalid_block_is_skipped_with_an_info_not_checked_blindly():
    f = ps.check_board(board(), {"PRP-01": {"meaning": "x"}})
    assert [(x["code"], x["severity"]) for x in f] == [("PS01", "info")]


def prp_doc(body):
    return f"# PRP-01\n\n## symbol\n\n```json\n{body}\n```\n"


def test_prp_symbol_section_is_validated_by_the_bible_lint():
    assert bible_blocks.validate("PRP", "# PRP\n\nno section") == []
    assert bible_blocks.validate("PRP", prp_doc(json.dumps(SYM))) == []
    assert any("meaning is required" in e for e in bible_blocks.validate("PRP", prp_doc("{}")))
    assert ps.read_symbols({"PRP-01": prp_doc(json.dumps(SYM)), "PRP-02": "# PRP-02\n"}) == {"PRP-01": SYM}


# ---------------------------------------------------------------- tone references
def ref(**kw):
    return {"ref": "BMK-01", "role": "tone", "axes_taken": ["pacing"], "axes_rejected": ["dialogue"], "borrow_limit": "원칙만", **kw}


def bmk(url="URL: https://example.com/v", pub="게시일: 2026-01-02", col="수집일: 2026-12-01", cond="비교 조건: 한국어 쇼츠 30초 전후"):
    return f"# BMK-01\n\n## 출처\n\n{url}\n{pub}\n{col}\n{cond}\n\n## 관측\n\nx\n"


def test_observation_needs_every_source_field():
    assert tr.observation(bmk()) == {"status": "observed", "missing": []}
    assert tr.observation(bmk(pub="")) ["missing"] == ["게시일"]
    assert tr.observation(bmk(url="URL: 없음"))["status"] == "unknown"
    assert tr.observation(None)["status"] == "unknown"
    assert tr.observation("# BMK\n\n## 출처\n\nURL / 게시일 / 수집일 / 플랫폼·규모 비교 조건\n")["status"] == "unknown"     # the bare template is not an observation


def test_tn01_count():
    refs = [ref(ref="BMK-01"), ref(ref="BMK-02")]
    texts = {"BMK-01": bmk(), "BMK-02": bmk()}
    assert tr.check(refs, texts) == []
    assert codes(tr.check([ref()], {"BMK-01": bmk()})) == ["TN01"]
    assert codes(tr.check([ref(ref=f"BMK-0{i}") for i in range(1, 5)], {f"BMK-0{i}": bmk() for i in range(1, 5)})) == ["TN01"]


def test_tn02_every_reference_declares_axes_and_a_limit():
    f = tr.check([ref(axes_taken=[]), ref(ref="BMK-02", axes_rejected=None, borrow_limit="", role="mood")], {"BMK-01": bmk(), "BMK-02": bmk()})
    assert codes(f) == ["TN02"] * 4


def test_tn03_a_bare_url_is_unknown_never_observed():
    f = tr.check([ref(), ref(ref="https://example.com/x")], {"BMK-01": bmk()})
    assert [(x["code"], x["severity"]) for x in f] == [("TN03", "info")] and "unknown, not observed" in f[0]["message"]
    f = tr.check([ref(), ref(ref="BMK-02")], {"BMK-01": bmk(), "BMK-02": bmk(col="")})
    assert [(x["code"], x["severity"]) for x in f] == [("TN03", "warning")] and "수집일" in f[0]["message"]


def test_tn04_only_combinations_that_no_single_reference_hits():
    a = ref(selection={"production_method": "stickman_method"})
    b = ref(ref="BMK-02", selection={"direction": {"texture": "photoreal"}})
    texts = {"BMK-01": bmk(), "BMK-02": bmk()}
    f = tr.check([a, b], texts)
    assert codes(f) == ["TN04"] and f[0]["rule"] == "C001"
    assert tr.check([a, ref(ref="BMK-02", selection={"direction": {"texture": "retro"}})], texts) == []


def test_brf_section_parsing_and_bor_draft():
    brf = "# BRF\n\n## tone_refs\n\n```json\n" + json.dumps({"tone_refs": [ref(), ref(ref="BMK-02", role="structure")]}, ensure_ascii=False) + "\n```\n"
    refs = tr.read_refs(brf)
    assert len(refs) == 2 and tr.read_refs("# BRF\n\nnone") == []
    draft = tr.bor_draft(refs)
    assert draft.startswith("> 초안: 확정은 작성자") and "| structure | BMK-02 | pacing | dialogue | 원칙만 |" in draft
    with pytest.raises(ValueError):
        tr.read_refs("# BRF\n\n## tone_refs\n\n```json\n{\"tone_refs\": 3}\n```\n")


def test_attach_structure_is_idempotent_and_states_its_limits():
    measure = {"duration": 21.5, "n_shots": 9, "first_cut_s": 1.4, "asl_s": 2.3, "cuts_by_window": {"0-3": 2}, "loudness_lufs": -14.4, "audio": {"first_sound_s": 0.1}}
    once = tr.attach_structure(bmk(), measure, "m.json")
    twice = tr.attach_structure(once, {**measure, "duration": 30.0}, "m2.json")
    assert "## 구조 수치" in once and "21.5초" in once and "원본 영상은 저장소 밖" in once and "관측이지 규칙이 아니다" in once
    assert twice.count("## 구조 수치") == 1 and "30.0초" in twice and "21.5초" not in twice and "## 출처" in twice
