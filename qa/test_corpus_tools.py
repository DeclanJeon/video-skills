"""DES-62 E0: corpus collection and relevance tools are reproducible, gated and honest about what they do not know."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "corpus"))
import collect_youtube_shorts as cy  # noqa: E402
import relevance_label as rl  # noqa: E402


def rows(n_per=12):
    out = []
    for tag in ("숏드라마", "사이다"):
        for i in range(n_per):
            out.append({"id": f"{tag[:1]}{i:02d}", "tag": tag, "title": f"t{i}", "duration": 16 + (i % 3) * 14})
    return out


def test_length_bucket_edges():
    assert [cy.length_bucket(x) for x in (14.9, 15, 24.9, 25, 44.9, 45, 60, 60.1, None)] == [None, "15-25", "15-25", "25-45", "25-45", "45-60", "45-60", None, None]


def test_hashtag_url_is_percent_encoded():
    assert cy.hashtag_url("#숏드라마").endswith("/hashtag/%EC%88%8F%EB%93%9C%EB%9D%BC%EB%A7%88/shorts")


def test_stratified_sample_is_seed_stable_and_order_independent():
    a, short = cy.stratified_sample(rows(), 3, seed=7)
    b, _ = cy.stratified_sample(list(reversed(rows())), 3, seed=7)
    c, _ = cy.stratified_sample(rows(), 3, seed=8)
    assert [r["id"] for r in a] == [r["id"] for r in b] and [r["id"] for r in a] != [r["id"] for r in c]
    assert all(r["stratum"].count("|") == 1 for r in a) and len(a) == 12 and short == {}   # 2 tags x 2 buckets x 3


def test_shortfall_is_reported_and_unknown_duration_is_excluded_not_guessed():
    data = [{"id": "a", "tag": "t", "duration": 20}, {"id": "b", "tag": "t", "duration": None}, {"id": "c", "tag": "t", "duration": 20, "enrich_error": True}]
    sel, short = cy.stratified_sample(data, 3, seed=1)
    assert [r["id"] for r in sel] == ["a"] and short == {"t|15-25": 2}


def test_manifest_records_seed_bias_notes_and_counts():
    sel, short = cy.stratified_sample(rows(), 2, seed=3)
    m = cy.build_manifest(sel, short, seed=3, per_stratum=2, tags=["숏드라마", "사이다"], now=0)
    assert m["format"] == "short-corpus-selection/1" and m["seed"] == 3 and m["n_selected"] == len(sel) and m["bias_notes"]
    assert sum(m["strata"].values()) == len(sel) and m["collected_at"] == "1970-01-01T00:00:00Z"


def test_list_and_enrich_use_the_injected_runner():
    def run(cmd):
        if "--flat-playlist" in cmd:
            return 0, json.dumps({"entries": [{"id": "x1", "title": "T"}, {"title": "no id"}]}), ""
        return 0, json.dumps({"title": "T2", "duration": 33, "uploader": "U", "view_count": 5}), ""
    got = cy.list_hashtag(run, "yt", "#사이다")
    assert got == [{"id": "x1", "tag": "사이다", "title": "T", "duration": None}]
    assert cy.enrich(run, "yt", got[0])["duration"] == 33
    assert cy.enrich(lambda c: (1, "", "boom"), "yt", got[0])["enrich_error"] is True


def test_download_requires_approval_and_is_idempotent(tmp_path):
    with pytest.raises(PermissionError):
        cy.download(lambda c: (0, "", ""), "yt", "a", tmp_path)
    (tmp_path / "a.mp4").write_bytes(b"x")
    assert cy.download(lambda c: 1 / 0, "yt", "a", tmp_path, approved=True) == "exists"    # runner never called

    def run(cmd):
        (tmp_path / "b.mp4").write_bytes(b"x")
        return 0, "", ""
    assert cy.download(run, "yt", "b", tmp_path, approved=True) == "ok"


def test_prefilter_explains_each_rejection():
    ok, why = rl.prefilter({"duration": 30, "title": "사이다 반전", "tag": ""})
    assert ok and why == []
    ok, why = rl.prefilter({"duration": 200, "title": "블랙박스", "tag": "x"})
    assert not ok and len(why) == 2
    assert rl.prefilter({"duration": None, "title": "복수"})[1] == ["no duration (enrich first)"]


def test_label_schema_and_coverage():
    good = [{"id": "a", "label": "non_drama", "labeler": "agent:pi", "basis": "dashcam footage"}]
    assert rl.validate_labels(good, ["a"]) == []
    bad = [{"id": "a", "label": "maybe", "labeler": "", "basis": ""}, {"id": "a", "label": "ai_drama", "labeler": "x", "basis": "y"}]
    errs = rl.validate_labels(bad, ["a", "b"])
    assert any("label must be" in e for e in errs) and any("duplicate" in e for e in errs) and any("no label" in e for e in errs)


def test_report_gives_non_drama_share_and_kept_strata():
    sel = [{"id": "a", "stratum": "s|15-25"}, {"id": "b", "stratum": "s|15-25"}, {"id": "c", "stratum": "s|25-45"}]
    labels = [{"id": i, "label": l, "labeler": "x", "basis": "y"} for i, l in (("a", "scripted_drama"), ("b", "non_drama"), ("c", "ai_drama"))]
    r = rl.report(labels, sel)
    assert r["non_drama_share"] == 0.333 and r["kept"] == 2 and r["kept_by_stratum"] == {"s|15-25": 1, "s|25-45": 1}


def test_make_sheet_writes_a_three_frame_image(tmp_path):
    clip = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=90x160:r=24:d=2", "-pix_fmt", "yuv420p", str(clip)], check=True, capture_output=True, timeout=60)
    png = rl.make_sheet(clip, tmp_path / "s.png", width=90)
    import cv2
    assert cv2.imread(str(png)).shape[1] == 270
