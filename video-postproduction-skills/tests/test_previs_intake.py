"""DES-60 P2: a previs (PV) clip is an ordinary production clip, so post admits it like any other source."""
import json

from conftest import require
from support import fixture


def test_previs_clip_flows_through_handoff_into_post_intake(tmp_path):
    fixture(tmp_path, previs_clip="C2")
    value = require("intake", "load_intake")(tmp_path, tmp_path / "request.json")
    assert [s.source.clip_id for s in value.sources] == ["C1", "C2", "C3"]
    assert [sel.take.clip_id for sel in value.handoff.selections] == ["C1", "C2", "C3"]
    previs = next(c for c in value.snapshot.batch.clips if c.id == "C2")
    assert previs.provider_params["generation_mode"] == "video_edit"      # provenance survives in the pinned snapshot
    assert value.handoff.handles == (("C1", 0, 0), ("C2", 0, 0), ("C3", 0, 0))


def test_previs_clip_order_follows_edit_order(tmp_path):
    fixture(tmp_path, order=(3, 2, 1), previs_clip="C2")
    value = require("intake", "load_intake")(tmp_path, tmp_path / "request.json")
    assert [s.take.clip_id for s in value.handoff.selections] == ["C3", "C2", "C1"]
    assert [s.source.clip_id for s in value.sources] == ["C3", "C2", "C1"]
