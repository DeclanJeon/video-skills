import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from resolve_flow_image_model import pick


def cat(*labels):
    return {"image": {"models": [
        {"name": f"M{i}", "label": l, "aliases": [f"a{i}"], "default": i == 0}
        for i, l in enumerate(labels)]}}


def test_picks_highest_version_skipping_lite_and_pro():
    r = pick(cat("Nano Banana 2.1 (labs last showed Nano Banana 2)", "Nano Banana Pro",
                 "Nano Banana 3 Lite", "Nano Banana 2"))
    assert r["version"] == "2.1"


def test_new_version_detected_without_code_change():
    assert pick(cat("Nano Banana 2.1", "Nano Banana 3"))["version"] == "3"


def test_falls_back_to_catalog_default():
    r = pick(cat("Something Else", "Imagen 4"))
    assert r["selected_by"] == "catalog-default"
