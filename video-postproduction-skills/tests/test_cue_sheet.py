"""Music cue sheet validation: rights evidence, Content ID status, timecodes, and timeline_digest."""
import hashlib
import json

import pytest
from pydantic import ValidationError

from conftest import require
from support import fixture, json_pin, pin


def _post_timeline(root):
    fixture(root)
    intake = require("intake", "load_intake")(root, root / "request.json")
    return intake, require("timeline", "build_timeline")(intake)


def _valid_cue_payload(root, *, cue_id="MUS-01", content_id_status="clear", timeline_in_s=0.0, timeline_out_s=2.0, source_in_s=0.0, source_out_s=2.0):
    source = pin(root, f"{cue_id}.wav", b"RIFF-synthetic-bgm")
    evidence = json_pin(root, f"{cue_id}-license.json", {"license": "commercial_clear", "cue_id": cue_id})
    return {
        "cue_id": cue_id,
        "stem_id": "bgm-main",
        "title": "Opening Tension Cue",
        "credit_text": "Composer Kim — Epidemic Commercial License #1234",
        "source": source.model_dump(),
        "license_type": "licensed_commercial",
        "license_evidence": evidence.model_dump(),
        "content_id_status": content_id_status,
        "timeline_in_s": timeline_in_s,
        "timeline_out_s": timeline_out_s,
        "source_in_s": source_in_s,
        "source_out_s": source_out_s,
    }


def test_cue_sheet_validates_music_rights_content_id_timecodes_and_timeline_digest(tmp_path):
    cue_mod = require("cue_sheet_models", "CueSheet")
    validate = require("cue_sheet_models", "validate_cue_sheet")
    _, timeline = _post_timeline(tmp_path)
    digest = require("timeline", "timeline_digest")(timeline)
    payload = {
        "project_id": timeline.project_id,
        "timeline_id": timeline.branch,
        "timeline_digest": digest,
        "cues": [_valid_cue_payload(tmp_path)],
    }
    sheet = cue_mod.model_validate_json(json.dumps(payload))
    assert sheet.format == "post-cuesheet/1"
    validate(sheet, timeline=timeline, root=tmp_path)

    with pytest.raises(ValidationError):
        cue_mod.model_validate_json(json.dumps({**payload, "cues": [_valid_cue_payload(tmp_path, timeline_in_s=2.0, timeline_out_s=1.0)]}))
    with pytest.raises(ValidationError):
        cue_mod.model_validate_json(json.dumps({**payload, "cues": [_valid_cue_payload(tmp_path, source_in_s=3.0, source_out_s=2.0)]}))

    stale_digest = hashlib.sha256(b"stale-timeline").hexdigest()
    stale = sheet.model_copy(update={"timeline_digest": stale_digest})
    with pytest.raises(require("errors", "ContractError")):
        validate(stale, timeline=timeline, root=tmp_path)


@pytest.mark.parametrize("status", ["unknown", "blocked"])
def test_cue_sheet_blocks_unknown_or_blocked_license(tmp_path, status):
    # Round 15: a cue CLAIMING cleared rights with non-cleared Content ID
    # blocks at intake; an honestly-unverified cue may exist and surfaces
    # as a delivery-block finding instead (see test below).
    cue_mod = require("cue_sheet_models", "CueSheet")
    validate = require("cue_sheet_models", "validate_cue_sheet")
    _, timeline = _post_timeline(tmp_path)
    digest = require("timeline", "timeline_digest")(timeline)
    sheet = cue_mod.model_validate_json(
        json.dumps(
            {
                "project_id": timeline.project_id,
                "timeline_id": timeline.branch,
                "timeline_digest": digest,
                "cues": [{**_valid_cue_payload(tmp_path, cue_id=f"MUS-{status}", content_id_status=status),
                          "rights_status": "cleared"}],
            }
        )
    )
    with pytest.raises(require("errors", "ContractError")):
        validate(sheet, timeline=timeline, root=tmp_path)


def test_unverified_cue_exists_but_surfaces_at_delivery_gate(tmp_path):
    cue_mod = require("cue_sheet_models", "CueSheet")
    validate = require("cue_sheet_models", "validate_cue_sheet")
    findings_fn = require("cue_sheet_models", "cue_sheet_rights_findings")
    _, timeline = _post_timeline(tmp_path)
    digest = require("timeline", "timeline_digest")(timeline)
    sheet = cue_mod.model_validate_json(json.dumps({
        "project_id": timeline.project_id, "timeline_id": timeline.branch,
        "timeline_digest": digest,
        "cues": [_valid_cue_payload(tmp_path, cue_id="MUS-unverified", content_id_status="unknown")],
    }))
    validate(sheet, timeline=timeline, root=tmp_path)  # intake: allowed, honest label
    findings = findings_fn(sheet)
    assert any(f["severity"] == "delivery_block" for f in findings)
