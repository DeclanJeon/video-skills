"""DES-60 P1: previs reuse needs camera QA PASS + matching bytes + human visual QA."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts"))
from previs_v2v import previs_import  # noqa: E402


def _setup(tmp_path, *, camera="PASS", visual="PASS", tamper=False):
    cd = tmp_path / "04_board" / "previs" / "C1"
    cd.mkdir(parents=True)
    clip = cd / "v2v_C1.final.mp4"
    clip.write_bytes(b"clip")
    sha = hashlib.sha256(b"clip").hexdigest()
    if tamper:
        clip.write_bytes(b"swapped")
    (cd / "previs-v2v-manifest.json").write_text(json.dumps({"v2v": {"output": {"path": clip.name, "sha256": sha}}, "camera_qa": {"verdict": camera}}))
    if visual:
        (cd / "visual-qa.json").write_text(json.dumps({"verdict": visual}))
    return tmp_path


def test_ready_with_all_three_evidences(tmp_path):
    r = previs_import.evaluate(_setup(tmp_path), "C1")
    assert r["status"] == "ready" and r["origin"] == "approved_reuse" and r["clip"].endswith("v2v_C1.final.mp4")


@pytest.mark.parametrize("kw,reason", [({"camera": "FAIL"}, "camera QA"), ({"tamper": True}, "bytes"), ({"visual": None}, "visual-QA")])
def test_pending_when_any_evidence_missing(tmp_path, kw, reason):
    r = previs_import.evaluate(_setup(tmp_path, **kw), "C1")
    assert r["status"] == "pending" and any(reason in x for x in r["reasons"])


def test_pending_without_manifest(tmp_path):
    assert previs_import.evaluate(tmp_path, "C1")["status"] == "pending"
