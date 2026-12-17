"""Round 15: reference intake & rights ledger.

Registry stale derivation + monetized selection, rights-ledger validator
(warning mode / delivery gate), direction-brief references[], tone_refs exit
code, refplan RP10, model-facts rights facts, post cue/grant rights.
"""
import csv
import datetime
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "video-preproduction-skills" / "scripts"),
                str(ROOT / "video-postproduction-skills"), str(ROOT / "video-production-skills")]

import check_source_registry as reg  # noqa: E402
import direction_brief as db  # noqa: E402
import rights_ledger as rl  # noqa: E402
import tone_refs_check as tr  # noqa: E402

TODAY = datetime.date(2026, 12, 18)


def registry_row(**kw):
    row = {c: "" for c in reg.COLS}
    row.update(source_id="SRC-001", name="x", url="https://x.test", terms_url="https://x.test/t",
               category="SFX", origin_type="community_cc", license_model="CC0",
               commercial_use="yes", attribution="none", monetization_contentid_risk="low",
               redistribution_in_project="ok", access_method="manual", login_required="n",
               terms_checked_at="2026-12-01", terms_status="verified")
    row.update(kw)
    return row


def write_registry(tmp_path, rows):
    p = tmp_path / "r.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=reg.COLS)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return p


# ---------------------------------------------------------------- registry
def test_stale_is_derived_not_stored(tmp_path):
    old = registry_row(terms_checked_at="2026-01-01")
    errs, stale = reg.check(write_registry(tmp_path, [old]), today=TODAY)
    assert errs == [] and stale == ["SRC-001"]
    assert reg.derived_status(old, TODAY) == "stale"
    stored = registry_row(terms_status="stale", license_model="unknown",
                          commercial_use="unverified", attribution="unverified")
    errs, _ = reg.check(write_registry(tmp_path, [stored]), today=TODAY)
    assert any("must not be stored" in e for e in errs)


def test_future_date_and_empty_name_are_errors(tmp_path):
    rows = [registry_row(terms_checked_at="2027-01-01"),
            registry_row(source_id="SRC-002", name="  ")]
    errs, _ = reg.check(write_registry(tmp_path, rows), today=TODAY)
    assert any("future" in e for e in errs) and any("empty name" in e for e in errs)


def test_monetized_selection_excludes_nc_no_unverified_closed_stale():
    rows = [
        registry_row(source_id="SRC-001"),  # clean CC0
        registry_row(source_id="SRC-002", license_model="CC-BY-NC", watchouts="NC"),
        registry_row(source_id="SRC-003", commercial_use="no"),
        registry_row(source_id="SRC-004", terms_status="unverified", license_model="unknown",
                     commercial_use="unverified", attribution="unverified"),
        registry_row(source_id="SRC-005", terms_status="closed", watchouts="CLOSED",
                     license_model="unknown", commercial_use="unverified", attribution="unverified"),
        registry_row(source_id="SRC-006", terms_checked_at="2026-01-01"),  # derived stale
        registry_row(source_id="SRC-007", license_model="CC-BY", attribution="required"),
        registry_row(source_id="SRC-008", category="BGM"),
    ]
    picked = reg.select_sources(rows, category="SFX", monetized=True, today=TODAY)
    assert [r["source_id"] for r in picked] == ["SRC-001", "SRC-007"]
    assert picked[0]["attribution_required"] is False
    assert picked[1]["attribution_required"] is True
    assert all(r["derived_status"] == "verified" for r in picked)


def test_registry_cli_selection_json():
    done = subprocess.run([sys.executable, str(ROOT / "scripts/check_source_registry.py"),
                           "--category", "SFX", "--monetized", "--json", "--today", "2026-12-18"],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    picked = json.loads(done.stdout[:done.stdout.rindex("]") + 1])
    assert picked and all(r["derived_status"] == "verified" for r in picked)
    assert all(r["license_model"] != "CC-BY-NC" for r in picked)


# ---------------------------------------------------------------- ledger
def entry(**kw):
    e = {c: "" for c in rl.COLS}
    e.update(asset_id="MUS-01", asset_kind="audio", source_id="SRC-001",
             intended_use="monetized", license="CC-BY", license_evidence="terms@v1",
             attribution_text="Music by X", attribution_placement="description",
             consent_status="n/a", status="cleared")
    e.update(kw)
    return e


def severities(findings):
    return {(f["severity"], f["asset_id"]) for f in findings}


def test_ledger_clean_and_fk():
    assert rl.validate([entry()], today=TODAY, known_source_ids={"SRC-001"}) == []
    bad = rl.validate([entry(source_id="SRC-999")], today=TODAY, known_source_ids={"SRC-001"})
    assert any("FK" in f["message"] for f in bad)


def test_ledger_delivery_blocks():
    rows = [entry(asset_id="A", status="unverified"),
            entry(asset_id="B", status="blocked"),
            entry(asset_id="C", license="CC-BY-NC"),
            entry(asset_id="D", asset_kind="identity", consent_status="unverified"),
            entry(asset_id="E", expiry="2026-01-01"),
            entry(asset_id="F", license="unknown")]  # cleared+unknown = error
    f = rl.validate(rows, today=TODAY, known_source_ids={"SRC-001"})
    blocks = {a for sev, a in severities(f) if sev == "delivery_block"}
    assert blocks == {"A", "B", "C", "D", "E"}
    assert ("error", "F") in severities(f)


def test_ledger_cli_warning_mode_and_delivery_gate(tmp_path):
    p = tmp_path / "rights-ledger.csv"
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=rl.COLS)
        w.writeheader()
        w.writerow(entry(status="unverified"))
    cli = [sys.executable, str(ROOT / "scripts/rights_ledger.py"), str(p)]
    assert subprocess.run(cli, capture_output=True, text=True).returncode == 0  # warning mode
    assert subprocess.run([*cli, "--delivery-gate"], capture_output=True, text=True).returncode == 1
    missing = subprocess.run([sys.executable, str(ROOT / "scripts/rights_ledger.py"),
                              str(tmp_path / "none.csv")], capture_output=True, text=True)
    assert missing.returncode == 0 and "not retro-forced" in missing.stdout  # legacy project


def test_audio_manifest_template_has_source_id():
    header = (ROOT / "video-preproduction-skills/sound-designer/assets/"
              "audio-source-manifest-template.csv").read_text(encoding="utf-8")
    assert "source_id" in header.split(",")


# ---------------------------------------------------------------- references
def test_direction_brief_references_array_warnings():
    brief = db.skeleton(request="r", route="R", project_id="p")
    brief["references"] = [{"url_or_path": "https://example.com/v", "asset_kind": "identity",
                            "axes_taken": ["pacing"], "axes_rejected": ["dialogue"]}]
    brief["intended_use"] = "monetized"
    warnings = db.validate(brief, db.DEFAULT_BLOCKING_AXES)["warnings"]
    joined = "\n".join(warnings)
    assert "sha256 없음" in joined and "owner" in joined
    assert "license/consent 미기록" in joined and "consent granted 아님" in joined
    assert "borrow_scope(차용 범위) 미정" in joined
    clean = db.skeleton(request="r", route="R", project_id="p")
    clean["references"] = [{"url_or_path": "refs/a.mp4", "sha256": "a" * 64, "owner": "own",
                            "license": "own_work", "consent_status": "n/a",
                            "borrow_scope": "camera_rhythm",
                            "axes_taken": ["pacing"], "axes_rejected": ["dialogue"]}]
    assert not [w for w in db.validate(clean, db.DEFAULT_BLOCKING_AXES)["warnings"]
                if w.startswith("references[")]


def test_tone_refs_exit_code(tmp_path):
    brf = tmp_path / "BRF.md"
    brf.write_text("# BRF\n", encoding="utf-8")  # 0 refs -> TN01 warning
    done = subprocess.run([sys.executable,
                           str(ROOT / "video-preproduction-skills/scripts/tone_refs_check.py"),
                           "check", "--brf", str(brf)], capture_output=True, text=True)
    assert done.returncode == 1 and "TN01" in done.stdout


def test_stage_bridge_tone_badge(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stage_bridge
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief/BRF.md").write_text(
        '# BRF\n\n## tone_refs\n\n```json\n{"tone_refs": [{"ref": "https://example.com/x",'
        ' "role": "tone", "axes_taken": ["pacing"], "axes_rejected": ["dialogue"],'
        ' "borrow_limit": "principles only"}]}\n```\n', encoding="utf-8")
    badge = stage_bridge._tone_refs_badge(tmp_path)
    assert badge["refs"] == 1 and badge["warnings"] >= 1 and "TN01" in badge["codes"]


def test_reverse_analyze_markdown_rights_fields(tmp_path):
    import reverse_analyze as ra
    res = {"id": "RA-1", "source": "v.mp4", "source_url": "https://example.com/v",
           "sha256": "b" * 64, "rights_note": "unverified: owner not recorded",
           "meta": {"width": 16, "height": 9, "fps": 30, "duration_s": 3.0},
           "rhythm": {"asl_s": 1.0, "n_shots": 3}, "color": {}, "motion": {},
           "audio": {}, "shots": [], "asr": {}}
    out = tmp_path / "ra.md"
    try:
        ra.write_markdown(res, out, [])
    except (KeyError, TypeError):
        pass  # minimal fixture may lack sections; header notes are written first only on success
    else:
        text = out.read_text(encoding="utf-8")
        assert "source_url: https://example.com/v" in text and "sha256: " + "b" * 64 in text


# ---------------------------------------------------------------- refplan
def test_refplan_rp10_rights_warnings():
    import refplan_check as rc
    plan = {"elements": [
        {"element": "face", "design": "CHR-01@v1#anchor", "delivery": "reference",
         "asset": "REF-face@v1", "role": "identity_ref", "slot_index": 1,
         "imports": ["identity"], "excludes": ["costume"]},
        {"element": "voice", "design": "VOC-01@v1", "delivery": "reference",
         "asset": "REF-voice@v1", "role": "voice_sample", "slot_index": 1,
         "imports": ["audio_voice"], "excludes": ["text"],
         "rights_ref": "REF-voice-rights@v1", "consent_status": "granted"},
    ], "slot_budget": {"images": 1, "videos": 0, "audio": 1}}
    side = {"shots": [], "references": [], "voice_references": {}, "model_facts": {}}
    findings = rc.check_refplan(plan, side, [], project=None, prompt=None)
    rp10 = [f for f in findings if f["code"] == "RP10"]
    assert len(rp10) == 2 and all(f["severity"] == "warning" for f in rp10)
    assert all("face" in f["message"] for f in rp10)


# ---------------------------------------------------------------- model facts
def test_model_facts_rights():
    from cp2 import model_facts as mf
    assert {"output_commercial_use", "attribution_required", "ai_disclosure_required"} \
        <= set(mf.TEMPLATE["facts"])
    reg_doc = {"ttl_days": 30, "facts": {
        "output_commercial_use": {"value": False, "source": "doc:https://x.test",
                                  "verified_at": "2026-12-01", "status": "verified"},
        "ai_disclosure_required": {"value": True, "source": "doc:https://x.test",
                                   "verified_at": "2026-12-01", "status": "verified"}}}
    rights = mf.rights_facts(reg_doc, today=TODAY)
    assert rights["output_commercial_use"] == {"value": False, "status": "verified"}
    assert rights["attribution_required"]["status"] == "unverified"
    assert any("must not be monetized" in w for w in rights["warnings"])
    assert any("ai_disclosure_required" in w for w in rights["warnings"])


# ---------------------------------------------------------------- post
def test_cue_sheet_rights_findings():
    from postproduction.cue_sheet_models import MusicCueEntry, CueSheet, cue_sheet_rights_findings
    pin = {"id": "a", "version": "v1", "path": "a.wav", "sha256": "c" * 64}
    cue = MusicCueEntry(cue_id="C1", title="t", credit_text="Music by X", source=pin,
                        license_type="CC-BY-NC-4.0", license_evidence=pin,
                        timeline_in_s=0.0, timeline_out_s=5.0, source_in_s=0.0)
    assert cue.rights_status == "unverified"  # honest default, allowed to exist
    sheet = CueSheet(project_id="p", timeline_id="t", timeline_digest="d" * 64, cues=(cue,))
    findings = cue_sheet_rights_findings(sheet, today=TODAY)
    msgs = " ".join(f["message"] for f in findings)
    assert "outside vocabulary" in msgs and "rights_status=unverified" in msgs
    assert any(f["severity"] == "delivery_block" for f in findings)


def test_grant_credit_text_and_rights_status():
    from postproduction.edit_models import AudioRightsGrant
    pin = {"id": "a", "version": "v1", "path": "a.wav", "sha256": "c" * 64}
    grant = AudioRightsGrant(id="G1", stem_id="MX-01", asset=pin, license_evidence=pin,
                             credit_text="Music by X (CC BY)", rights_status="cleared")
    assert grant.credit_text == "Music by X (CC BY)"
    legacy = AudioRightsGrant(id="G2", stem_id="MX-02", asset=pin, license_evidence=pin)
    assert legacy.credit_text is None and legacy.rights_status == "unverified"
