"""DES-61 D3-6: grade_intent rides the brief and is applied only when the authority allows colour changes."""
import json

from conftest import require
from postproduction.edit_models import Change, EditAuthority, EditBrief
from postproduction.grade_intent import applicability

from support import pin


def authority(tmp_path, changes):
    ev = pin(tmp_path, "ev.txt", "x")
    return EditAuthority(id="A", project_id="p", receiver="r", handoff_digest="0" * 64, scope_revision="s", brief_digest="0" * 64,
                         profile_digest="0" * 64, allowed_changes=changes, evidence=ev.model_dump())


def brief(**kw):
    return EditBrief(project_id="p", intent="keep approved events", **kw)


def test_no_grade_intent_means_nothing_to_apply_and_nothing_to_report(tmp_path):
    r = applicability(brief(), authority(tmp_path, (Change.COLOR,)))
    assert (r.applies, r.reason, r.reported) == (False, "no grade_intent in the brief", False)


def test_intent_without_colour_permission_is_ignored_and_reported(tmp_path):
    r = applicability(brief(grade_intent={"color_temp": "3200K-4300K"}), authority(tmp_path, (Change.TRIM,)))
    assert r.applies is False and r.reported is True and "does not allow colour" in r.reason


def test_intent_with_permission_applies_only_the_stated_targets(tmp_path):
    r = applicability(brief(grade_intent={"color_temp": "3200K-4300K", "contrast_ratio": "2:1-4:1"}), authority(tmp_path, (Change.COLOR,)))
    assert r.applies is True and r.targets == {"color_temp": "3200K-4300K", "contrast_ratio": "2:1-4:1"}
    assert applicability(brief(grade_intent={}), authority(tmp_path, (Change.COLOR,))).applies is False


def test_legacy_brief_json_without_the_field_still_loads_and_keeps_its_bytes_shape():
    b = EditBrief.model_validate_json(json.dumps({"project_id": "p", "intent": "x", "required_assets": [], "required_stems": []}))
    assert b.grade_intent is None
