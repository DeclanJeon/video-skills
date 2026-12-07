import json
import import_higgsfield_manifest as ih
import describe_awarded_corpus as dc


def write_summary(root, film, asl=2.5, shots=10):
    d = root / "09_merged" / film
    d.mkdir(parents=True)
    data = {"film": film, "shot_count": shots, "duration_s": 25.0, "vision_coverage": 1.0,
            "asl_s": asl, "distributions": {"shot_size": [{"value": "cu", "count": 5, "share": 0.5}],
            "lighting_key": [{"value": "low_key", "count": 5, "share": 0.5}],
            "lighting_contrast": [{"value": "high", "count": 5, "share": 0.5}],
            "color_temperature": [{"value": "warm", "count": 5, "share": 0.5}],
            "image_motion_class": [{"value": "static_or_locked_proxy", "count": 5, "share": 0.5}],
            "transition_proxy": [{"value": "hard_cut_proxy", "count": 5, "share": 0.5}]},
            "sound_global": {"silence_ratio": 0.2}, "transcript": {"segment_count": 3}}
    (d / "film-summary.json").write_text(json.dumps(data), encoding="utf-8")


def test_higgsfield_manifest_and_describe(tmp_path):
    write_summary(tmp_path, "a")
    write_summary(tmp_path, "b", asl=3.5)
    m = ih.build(tmp_path)
    assert m["corpus_type"] == "awarded_ai_film" and len(m["films"]) == 2
    mp = tmp_path / "m.json"; mp.write_text(json.dumps(m), encoding="utf-8")
    out = dc.describe(mp)
    assert out["film_count"] == 2
    assert out["metrics"]["asl_s"]["p50"] == 3.0
    assert out["publication_rule"].startswith("describe only")
