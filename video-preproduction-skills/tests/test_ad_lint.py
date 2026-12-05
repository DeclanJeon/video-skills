"""DES-40 ad rhythm lint tests (and proof that DES-31 drama rules are not applied)."""
import csv
import json
from pathlib import Path

import ad_lint
import drama_rhythm_lint as drama

KB = Path(__file__).resolve().parents[1] / "ad-kb"


def board(durs, sizes=None):
    rows, t = [], 0.0
    for i, d in enumerate(durs):
        rows.append({"cut": f"C{i+1:02d}", "t_start": f"{t:.3f}", "t_end": f"{t+d:.3f}", "shot_size": (sizes or ["MS"] * len(durs))[i]})
        t += d
    return rows


def bp(code="A2", dur=30.0, closing_start=26.0, closing_dur=4.0):
    return {"archetype": {"primary": code}, "duration_s": dur, "product_first_s": 1.0, "brand_first_s": closing_start,
            "closing": {"start_s": closing_start, "duration_s": closing_dur, "elements": ["lockup"]}}


def codes(rep, kind="warnings"):
    return {f["code"] for f in rep[kind]}


def test_in_range_board_has_no_warnings():
    rep = ad_lint.lint(board([1.2] * 21 + [4.0, 0.8]), bp(dur=30.0, closing_start=26.0))
    assert rep["verdict"] == "PASS"
    assert not codes(rep)


def test_al01_asl_outside_range():
    rep = ad_lint.lint(board([8.0, 8.0, 7.0, 7.0]), bp("A2", dur=30.0, closing_start=23.0, closing_dur=7.0))
    assert "AL01" in codes(rep)


def test_al02_short_closing_hold():
    rows = board([1.0] * 29 + [1.0])
    assert "AL02" in codes(ad_lint.lint(rows, bp(dur=30.0, closing_start=26.0, closing_dur=4.0)))


def test_al03_too_many_sub_second_cuts():
    rows = board([0.5] * 50 + [4.0])
    assert "AL03" in codes(ad_lint.lint(rows, bp(dur=29.0, closing_start=25.0)))


def test_al04_blueprint_time_outside_runtime():
    b = bp(); b["brand_first_s"] = 99.0
    assert "AL04" in codes(ad_lint.lint(board([2.0] * 13 + [4.0]), b))


def test_al06_runtime_mismatch():
    assert "AL06" in codes(ad_lint.lint(board([2.0] * 5), bp(dur=30.0, closing_start=8.0, closing_dur=2.0)))


def test_al07_morph_skips_asl_and_checks_beats():
    b = bp("A8", dur=30.0, closing_start=26.0)
    b["beats"] = [{"t": 0, "event": "a"}, {"t": 25, "event": "b"}]
    rep = ad_lint.lint(board([13.0, 13.0, 4.0]), b)
    assert "AL01" not in codes(rep) and "AL07" in codes(rep) and "AL07" in codes(rep, "info")


def test_wide_heavy_board_is_not_judged_as_drama():
    sizes = ["WS"] * 10 + ["CU"] * 2
    rows = board([2.2] * 11 + [5.6], sizes)
    rep = ad_lint.lint(rows, bp("A3", dur=30.0, closing_start=24.4, closing_dur=5.6))
    assert rep["verdict"] == "PASS" and not (codes(rep) & {"DR03", "DR04"})
    # the same board fails the drama profile: ad lint must be used for format=cf
    drama_rows = [{**r, "t_start": r["t_start"], "t_end": r["t_end"], "dialogue": "none", "cut": r["cut"]} for r in rows]
    d = drama.lint_board(drama_rows, profile_name="short_drama")
    assert any(e["code"] == "DR06" for e in d["errors"]) or any(e["code"] == "DR02" for e in d["errors"])


def test_cli(tmp_path):
    b = tmp_path / "index.csv"
    with b.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "shot_size"]); w.writeheader(); w.writerows(board([1.2] * 21 + [4.0, 0.8]))
    p = tmp_path / "bp.json"; p.write_text(json.dumps(bp()))
    assert ad_lint.main(["--board", str(b), "--blueprint", str(p)]) == 0
    assert ad_lint.main(["--board", str(tmp_path / "x.csv"), "--blueprint", str(p)]) == 2


def test_al09_over_dense_dialogue_is_flagged(tmp_path):
    rows = board([1.2] * 21 + [3.0, 1.8])
    rows[0]["dialogue"] = "D001"
    speech = [{"ids": ["D001"], "start": 0, "end": 1.2, "text": "이 대사는 아주 길어서 한 컷 안에 말하기 어렵습니다", "lang": "ko"}]
    rep = ad_lint.lint(rows, bp(dur=30.0, closing_start=27.0), speech)
    assert "AL09" in codes(rep)
    ok = [{"ids": ["D001"], "start": 0, "end": 1.2, "text": "네 알겠습니다", "lang": "ko"}]
    assert "AL09" not in codes(ad_lint.lint(rows, bp(dur=30.0, closing_start=27.0), ok))


def test_a2_a3_reference_board_fixtures_stay_in_archetype_ranges():
    fixtures = {
        "A2": (board([1.2] * 21 + [4.0, 0.8]), bp("A2", dur=30.0, closing_start=26.0, closing_dur=4.0)),
        "A3": (board([2.2] * 11 + [5.6], ["WS"] * 10 + ["CU"] * 2), bp("A3", dur=30.0, closing_start=24.4, closing_dur=5.6)),
    }
    data = json.loads((KB / "ad_archetypes.json").read_text(encoding="utf-8"))["archetypes"]
    for archetype, (rows, blueprint) in fixtures.items():
        rep = ad_lint.lint(rows, blueprint)
        rng = data[archetype]["ranges"]
        assert rep["verdict"] == "PASS" and not codes(rep)
        assert rng["asl_s"]["min"] <= rep["metrics"]["asl_s"] <= rng["asl_s"]["max"]
        assert rng["duration_s"]["min"] <= rep["metrics"]["runtime_s"] <= rng["duration_s"]["max"]
