"""DES-61 D7 pilot (no paid generation): intent -> emotion_id -> compile -> prompt -> expectations -> observation -> comparison -> ledger -> calibration/promotion.

Two projects: a 6-cut dialogue drama and a non-drama (comedy + awe) piece. The "take" is a synthetic video with a planted left key light, not a model output, so
this proves the chain is wired and honest about what it cannot decide; it says nothing about how well the clauses steer a real generator.
"""
import csv
import json
import shutil
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts"), str(_ROOT / "video-production-skills"), str(_ROOT / "qa")]

import direction_calibrate as cal  # noqa: E402
import direction_compare as dcmp  # noqa: E402
import direction_compile as dc  # noqa: E402
import direction_gate as dg  # noqa: E402
import direction_observe as do  # noqa: E402
import direction_synth as ds  # noqa: E402
import outcome_ledger as ol  # noqa: E402
import rule_promote as rp  # noqa: E402
from cp2.ledger import Ledger  # noqa: E402

FIELDS = ["cut", "t_start", "t_end", "dialogue", "emotion_id", "sg_rule", "speakers_onscreen", "location", "scene", "key_side"]
NIGHT = {"date": "2026-10-03", "local_time": "23:00", "utc_offset_h": 9, "latitude": 37.5, "longitude": 127.0, "weather": {"state": "rain"}, "wetness": {"surface": "wet"}, "practicals": [{"id": "desk_lamp", "on": True}]}
PROFILE = {"regulation_style": "suppress", "tells": [{"channel": "jaw", "trigger": "any", "amplitude": 0.3}], "forbidden_expressions": ["broad smile"]}
DRAMA = ["EMO-04", "EMO-09", "EMO-01", "EMO-07", "EMO-08", "EMO-30"]
NON_DRAMA = ["EMO-23", "EMO-24", "EMO-23"]


def block(heading, data):
    return f"# T\n\n## anchor\nx\n\n## {heading}\n\n```json\n{json.dumps(data)}\n```\n"


def make(tmp, name, emotions, dialogue=True):
    proj = tmp / name
    (proj / "04_board").mkdir(parents=True)
    book = Ledger.load(proj)
    for n, text in (("CHR-01", block("expression-profile", PROFILE)), ("ENV-01", block("state", NIGHT))):
        p = proj / f"{n}.md"
        p.write_text(text, encoding="utf-8")
        book.register(n, p, 1, [])
    with (proj / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for i, e in enumerate(emotions, 1):
            w.writerow({"cut": f"S01-C{i:02d}", "t_start": 3 * (i - 1), "t_end": 3 * i, "dialogue": "D001" if dialogue else "", "emotion_id": e,
                        "speakers_onscreen": "CHR-01@v1", "location": "ENV-01@v1", "scene": "S01", "key_side": "left" if i == 1 else ""})
    return proj


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    monkeypatch.delenv("CP2_DIRECTION", raising=False)


def compiled(side):
    import provider_doc_sync as doc_sync
    from cp2.prompt_compile import compile_for_model
    _, profile = doc_sync.resolve_provider("generic")
    vpr = "\n".join(f"[B{i}]\n{'Hero' if i == 3 else 'text'}" for i in range(1, 9))
    base = {"gen": "GEN-01", "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)}, "audio_path": "separate", "duration_s": 3.0}
    return compile_for_model(vpr, {**base, **side}, model_profile=profile, target_model="generic")["compiled_prompt"]


@pytest.mark.parametrize("name,emotions,dialogue", [("drama", DRAMA, True), ("nondrama", NON_DRAMA, False)])
def test_every_cut_gets_clauses_into_the_prompt_and_the_sidecar_hash(tmp_path, name, emotions, dialogue):
    proj = make(tmp_path, name, emotions, dialogue)
    dc.write_packet(proj)
    plain_len = []
    for i, e in enumerate(emotions, 1):
        cut = f"S01-C{i:02d}"
        side = proj / f"{cut}.map.json"
        side.write_text(json.dumps({"gen": f"GEN-{i:02d}", "shots": [{"cut": cut, "t": [0, 3]}]}), encoding="utf-8")
        plain = compiled({"shots": [{"cut": cut, "t": [0, 3]}]})
        rendered = dc.attach(proj, side)
        data = json.loads(side.read_text(encoding="utf-8"))
        out = compiled(data)
        assert rendered["text"] and data["direction_clauses"] == rendered["text"] and len(data["direction_packet_sha256"]) == 64
        assert rendered["text"].strip().rstrip(".") in out.replace("\n", " ") or all(part in out for part in rendered["text"].split(". ")[:1])
        assert 0 < rendered["chars"] <= dc.DEFAULT_BUDGET + 200                                     # the never-clauses ride on top of the budget
        plain_len.append((len(plain), len(out)))
    assert all(after > before for before, after in plain_len)                                      # the clauses are really in the prompt text


def test_the_drama_pilot_covers_expression_profile_physical_light_and_no_sound_injection(tmp_path):
    proj = make(tmp_path, "drama", DRAMA)
    packet = dc.compile_project(proj)["cuts"]
    first = packet["S01-C02"]                                                                       # EMO-09: its matrix light names a window, the ENV state says night + a lamp
    assert {"camera", "expression", "light", "environment"} <= set(first["clauses"]) and "desk_lamp" in first["clauses"]["light"]["text"]
    assert any(r["rule"] == "physical>matrix" for r in first["resolution"])
    assert first["never"][0] == "broad smile 금지" and "no fashion tears" in first["never"]
    assert all(p["sound"]["inject"] is False and "sound" not in p["clauses"] for p in packet.values() if "sound" in p)
    assert dg.evaluate(proj)["findings"] == [] or all(f["severity"] != "error" for f in dg.evaluate(proj)["findings"])


def test_non_drama_emotions_reach_the_same_layers(tmp_path):
    packet = dc.compile_project(make(tmp_path, "nondrama", NON_DRAMA, dialogue=False))["cuts"]
    assert all(p["emotion"]["source"] == "exact" and "expression" in p["clauses"] and "light" in p["clauses"] for p in packet.values())
    # pilot finding: a suppress profile used to flatten comedy and awe into one identical clause; the emotion name now keeps them apart
    assert packet["S01-C01"]["clauses"]["expression"]["text"] != packet["S01-C02"]["clauses"]["expression"]["text"]
    assert "유머" in packet["S01-C01"]["clauses"]["expression"]["text"] and "경이" in packet["S01-C02"]["clauses"]["expression"]["text"]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")
def test_take_chain_observe_compare_ledger_and_the_data_gates_stay_closed(tmp_path):
    proj = make(tmp_path, "drama", DRAMA)
    exps = dcmp.expect_project(proj)
    first = exps["cuts"][0]
    assert first["expect"]["light"]["key_side"] == "left" and first["expect"]["env"] == {"weather": "rain", "wetness": "wet"} and first["tolerance_basis"] == "uncalibrated"
    # a synthetic take whose key light is on the RIGHT: the comparison must flag it for a person, and must not reject
    video = ds.write_video(tmp_path / "take.mp4", ds.gradient("right"), audio=ds.tone(220, 2, 0.1))
    flat = do.flatten(do.observe(video))
    res = dcmp.compare(first, flat)
    assert any(m["code"] == "dir_light_side" for m in res["mismatches"]) and res["reject"] is False
    assert {"expression_polarity", "expression_frozen"} <= set(res["unmeasured"])               # no approved face tool: a person must look
    assert res["status"] == "checked" and all(m["severity"] in ("warning", "info") for m in res["mismatches"])
    # an unreviewed machine mismatch cannot become a defect
    with pytest.raises(PermissionError):
        dcmp.promote_to_rlm(next(m for m in res["mismatches"] if m["code"] == "dir_light_side"), None)
    # ledger: one reviewed take; the data gates stay closed with n=1
    rec = ol.from_review({"take_id": "T1", "verdict": "rejected", "reported_defects": ["rlm_light_flip"]}, res, flat, cut="S01-C01", model="veo", genre="drama", project_id="PILOT", rule_ids=["LCM-EMO-04"])
    assert ol.append(proj, rec) == "appended" and ol.append(proj, rec) == "duplicate"
    cal_res = cal.calibrate(ol.read(proj), "contrast_ratio_est")
    assert cal_res == [] or all(r["calibration"] == "deferred" and r["tolerance_basis"] == "uncalibrated" for r in cal_res)
    assert all(p["decision"] == "hold" for p in rp.propose(ol.read(proj)))


def test_legacy_project_without_direction_fields_compiles_to_nothing_new(tmp_path):
    proj = tmp_path / "legacy"
    (proj / "04_board").mkdir(parents=True)
    (proj / "04_board/index.csv").write_text("cut,t_start,t_end,dialogue\nS01-C01,0,3,D001\n", encoding="utf-8")
    c = dc.compile_project(proj)["cuts"]["S01-C01"]
    assert c["clauses"] == {} and c["emotion"]["source"] == "none"
    assert compiled({"shots": [{"cut": "S01-C01", "t": [0, 3]}], "direction_clauses": ""}) == compiled({"shots": [{"cut": "S01-C01", "t": [0, 3]}]})


def test_budget_follows_the_model_profile_limit_with_a_quarter_share(tmp_path):
    assert dc.budget_for_profile(None) == dc.DEFAULT_BUDGET and dc.budget_for_profile(0) == dc.DEFAULT_BUDGET and dc.budget_for_profile(True) == dc.DEFAULT_BUDGET
    assert dc.budget_for_profile(2000) == 500 and dc.budget_for_profile(100) == 120            # a quarter, never below the floor
    proj = make(tmp_path, "drama", DRAMA)
    dc.write_packet(proj)
    side = proj / "S01-C01.map.json"
    side.write_text(json.dumps({"gen": "G", "shots": [{"cut": "S01-C01", "t": [0, 3]}]}), encoding="utf-8")
    wide = dc.attach(proj, side)
    tight = dc.attach(proj, side, max_prompt_chars=1000)
    assert tight["chars"] < wide["chars"] and tight["dropped"] and not any(d.endswith(":camera:budget") for d in tight["dropped"])
