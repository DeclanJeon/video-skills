import copy
import json
from pathlib import Path

import pytest
import yaml

import profile_check

ROOT = Path(__file__).resolve().parents[2]
REAL_PROFILE = ROOT / "genre-kb" / "profiles" / "romance_fantasy.yaml"
SECOND_PROFILE = ROOT / "genre-kb" / "profiles" / "micro_drama_hidden_heiress.yaml"
REAL_CORPUS = ROOT / "docs" / "research" / "evidence" / "2026-12-16-awarded-corpus" / "corpus-profile.json"


def load_real_profile():
    return yaml.safe_load(REAL_PROFILE.read_text(encoding="utf-8"))


def write_profile(tmp_path, profile):
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(profile, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


def run_single(tmp_path, capsys, profile, extra=None):
    path = write_profile(tmp_path, profile)
    args = ["--profile", str(path), "--corpus-profile", str(REAL_CORPUS), "--json"]
    if extra:
        args.extend(extra)
    rc = profile_check.main(args)
    payload = json.loads(capsys.readouterr().out)
    return rc, payload


def error_codes(payload):
    return {err["code"] for err in payload["errors"]}


def test_all_profiles_pass(capsys):
    rc = profile_check.main(["--all", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0, payload
    assert payload["ok"] is True
    assert "romance_fantasy" in payload["profiles"]
    assert "hidden_heiress_revenge" in payload["profiles"]
    assert payload["errors"] == []


def test_second_profile_passes_and_declares_bands(capsys):
    assert SECOND_PROFILE.is_file()
    data = yaml.safe_load(SECOND_PROFILE.read_text(encoding="utf-8"))
    assert data["profile_id"] == "hidden_heiress_revenge"
    assert data["status"] == "seed"
    assert data["match"]["format"] == ["micro_drama"]
    assert data["match"]["aspect"] == ["r9_16"]
    assert "romance" in data["match"]["genre"]
    assert "포맷" in data["caveat"] or "9:16" in data["caveat"]
    for metric, band in data["bands"].items():
        assert band.get("n", 0) >= 1, metric
        assert band.get("source"), metric
        assert band.get("cohort"), metric
    rc = profile_check.main(["--profile", str(SECOND_PROFILE), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0, payload
    assert payload["ok"] is True
    assert payload["profiles"] == ["hidden_heiress_revenge"]


def test_single_profile_json_passes(tmp_path, capsys):
    rc, payload = run_single(tmp_path, capsys, load_real_profile())
    assert rc == 0, payload
    assert payload["ok"] is True
    assert payload["profiles"] == ["romance_fantasy"]


def test_band_order_and_target_outside_rejected(tmp_path, capsys):
    profile = load_real_profile()
    profile["bands"]["cuts_per_min"]["band"] = [25.0, 15.0]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "BAND_ORDER" in error_codes(payload)

    profile = load_real_profile()
    profile["bands"]["cuts_per_min"]["target"] = 30.0
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "BAND_TARGET_OUTSIDE" in error_codes(payload)


def test_missing_required_key_rejected(tmp_path, capsys):
    profile = load_real_profile()
    del profile["schema"]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "REQUIRED_KEY" in error_codes(payload)


def test_empty_evidence_rejected(tmp_path, capsys):
    profile = load_real_profile()
    profile["color_light_notes"][0]["evidence"] = []
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "EVIDENCE_EMPTY" in error_codes(payload)


def test_unsupported_o_rejected(tmp_path, capsys):
    profile = load_real_profile()
    profile["color_light_notes"][0]["confidence"] = "O"
    profile["color_light_notes"][0]["evidence"] = ["GDC-genre.romance.D04"]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "CONFIDENCE_O_UNSUPPORTED" in error_codes(payload)

    # Observed/measured evidence makes O valid.
    profile = load_real_profile()
    profile["color_light_notes"][0]["confidence"] = "O"
    profile["color_light_notes"][0]["evidence"] = ["CR-AWARDED-2026:color"]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 0, payload


def test_seed_evidence_confidence_mismatch_rejected(tmp_path, capsys):
    profile = load_real_profile()
    profile["structure"]["turn"]["confidence"] = "O"
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "SEED_CONFIDENCE" in error_codes(payload)


def test_missing_cards_key_and_unresolved_card_rejected(tmp_path, capsys):
    profile = load_real_profile()
    del profile["cards"]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "REQUIRED_KEY" in error_codes(payload)

    profile = load_real_profile()
    profile["cards"].append("GDC-genre.does_not_exist")
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "CARD_UNRESOLVED" in error_codes(payload)


def test_evidence_backed_conditions_rejected(tmp_path, capsys):
    profile = load_real_profile()
    profile["status"] = "evidence_backed"
    profile["bands"]["asl_s"]["n"] = 5
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "EVIDENCE_BACKED_N" in error_codes(payload)

    profile = load_real_profile()
    profile["status"] = "evidence_backed"
    profile["bands"]["asl_s"]["source"] = "NOT-A-KNOWN-SOURCE"
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "EVIDENCE_BACKED_SOURCE" in error_codes(payload)


def test_unconstrained_band_must_match_corpus_and_constraint_allows(tmp_path, capsys):
    profile = load_real_profile()
    profile["bands"]["cuts_per_min"]["band"] = [17.0, 23.8025]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "BAND_CORPUS_MISMATCH" in error_codes(payload)

    profile = load_real_profile()
    profile["bands"]["cuts_per_min"]["band"] = [17.0, 23.8025]
    profile["bands"]["cuts_per_min"]["constraint"] = "test fixture constraint"
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 0, payload


def test_unknown_band_metric_and_optional_metric_rejected(tmp_path, capsys):
    profile = load_real_profile()
    profile["bands"]["not_a_metric"] = copy.deepcopy(profile["bands"]["asl_s"])
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "BAND_UNKNOWN_METRIC" in error_codes(payload)

    profile = load_real_profile()
    profile["bands"]["wpm_over_video"] = {
        "target": 0.5,
        "band": [0.4, 0.6],
        "n": 6,
        "source": "CR-AWARDED-2026",
        "cohort": "fixture",
    }
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "BAND_OPTIONAL_METRIC" in error_codes(payload)


def test_invalid_match_axis_and_value_rejected(tmp_path, capsys):
    profile = load_real_profile()
    profile["match"]["bogus_axis"] = ["x"]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "MATCH_AXIS_INVALID" in error_codes(payload)

    profile = load_real_profile()
    profile["match"]["romance_concept"] = ["rofan"]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "MATCH_VALUE_INVALID" in error_codes(payload)


def test_zero_value_size_mix_omitted_keys_no_keyerror(tmp_path, capsys):
    corpus = json.loads(REAL_CORPUS.read_text(encoding="utf-8"))
    # Remove cu_share from metrics so the validator derives it from films.
    corpus["metrics"].pop("cu_share", None)
    # Non-zero ECU/CU but MCU key omitted (zero-value class omitted) -> cu_share = 1/2 = 0.5.
    corpus["films"] = [
        {"id": "fixture", "rhythm": {"shot_count": 2}, "size_mix": {"ECU/CU": 1}},
    ]
    corpus_path = tmp_path / "corpus-profile.json"
    corpus_path.write_text(json.dumps(corpus), encoding="utf-8")

    profile = load_real_profile()
    profile["bands"]["cu_share"] = {
        "target": 0.5,
        "band": [0.5, 0.5],
        "n": 20,
        "source": "CR-AWARDED-2026",
        "cohort": "awarded_corpus_wide",
    }
    path = write_profile(tmp_path, profile)
    rc = profile_check.main(
        ["--profile", str(path), "--corpus-profile", str(corpus_path), "--json"]
    )
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0, payload
    assert payload["ok"] is True


def test_duplicate_profile_ids_rejected(tmp_path, capsys):
    profiles_dir = tmp_path / "profiles"
    profiles_dir.mkdir()
    src = REAL_PROFILE.read_text(encoding="utf-8")
    (profiles_dir / "a.yaml").write_text(src, encoding="utf-8")
    (profiles_dir / "b.yaml").write_text(src, encoding="utf-8")
    rc = profile_check.main(["--all", "--profiles-dir", str(profiles_dir), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert "PROFILE_ID_DUPLICATE" in error_codes(payload)


def test_optional_metrics_fixed_to_wpm_and_band_rejected_regardless(tmp_path, capsys):
    profile = load_real_profile()
    profile["optional_metrics"] = []
    profile["bands"]["wpm_over_video"] = {
        "target": 80,
        "band": [70, 90],
        "n": 20,
        "source": "CR-AWARDED-2026",
        "cohort": "x",
        "constraint": "test",
    }
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "BAND_OPTIONAL_METRIC" in error_codes(payload)

    profile = load_real_profile()
    profile["optional_metrics"] = ["mean_luma"]
    rc, payload = run_single(tmp_path, capsys, profile)
    assert rc == 2
    assert "OPTIONAL_METRIC_INVALID" in error_codes(payload)
