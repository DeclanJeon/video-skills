"""DES-60 P4: spec drafts use only stated anchors and can never be consumed as a confirmed CAM spec."""
import json
import sys
from pathlib import Path

import pytest

from previs_v2v import planner, spec_draft

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import spatial_spec  # noqa: E402

INTENT = {"format": "previs-intent/1", "cut": "C1",
          "camera": {"move": "dolly", "from": [0, -6, 1.6], "to": [0, -3, 1.6], "target": [0, 0, 1.5], "lens_mm": 35},
          "spec_anchors": {"scene_id": "S01", "purpose": "reveal the door", "motion_reason": "pressure builds as we close in",
                           "subjects": [{"id": "CHR-01", "position": [0, 0, 0], "size_m": [0.5, 0.3, 1.7]}]}}


def draft(intent=INTENT, duration=5.0):
    return spec_draft.build_draft(intent, project_id="p", fps=24, resolution=(1280, 720), duration_s=duration, cut="C1")


def test_draft_validates_against_the_spatial_spec_schema():
    spec, missing = draft()
    assert missing == [] and spatial_spec.validate(spec) == []
    assert spec["shots"][0]["camera"]["keyframes"][-1]["frame"] == 119 and spec["status"] == "draft"


def test_draft_classifies_to_the_same_motion_as_the_intent():
    from previs_v2v import bundle
    spec, _ = draft()
    assert bundle.classify_motion(spec["shots"][0], None, fps=24)["camera_move"] == "dolly"


@pytest.mark.parametrize("drop", ["camera.from", "camera.target", "spec_anchors.purpose", "spec_anchors.scene_id"])
def test_missing_anchor_means_no_draft_and_names_the_gap(drop):
    data = json.loads(json.dumps(INTENT))
    scope, key = drop.split(".")
    data[scope].pop(key)
    spec, missing = draft(data)
    assert spec is None and drop in missing


def test_subject_without_size_is_reported():
    data = json.loads(json.dumps(INTENT))
    data["spec_anchors"]["subjects"][0].pop("size_m")
    assert draft(data)[0] is None


def test_draft_is_written_where_no_stage_reads_it_and_never_sets_previs_ref(tmp_path):
    spec, _ = draft()
    path = spec_draft.write_draft(tmp_path, "C1", spec, "CAM-01@v1")
    assert path.parent.name == "drafts" and not (tmp_path / "04_board/previs/specs/CAM-01@v1.json").exists()
    with pytest.raises(ValueError):
        spec_draft.write_draft(tmp_path, "C1", spec, "../escape")
