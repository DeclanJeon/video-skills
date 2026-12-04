"""DES-35 PV01/PV02: index_lint support for render_mode=previs_v2v."""
from index_lint import lint_project
from test_hybrid_tier import _make_base_project, _write_board


def _project(tmp_path, *, tier=None, previs_ref="CAM-03@v2", mode="previs_v2v"):
    proj, root, _, header, rows = _make_base_project(tmp_path)
    for row in rows:
        row["previs_ref"] = ""
    rows[1]["render_mode"] = mode
    rows[1]["previs_ref"] = previs_ref
    rows[1]["gen"] = ""
    if tier:
        header["production_tier"] = tier
    _write_board(root, header, rows)
    return proj, root, header, rows


def _codes(proj, stage):
    return [(f["code"], f["target"]) for f in lint_project(proj, stage)]


def test_previs_v2v_requires_previs_ref(tmp_path):
    proj, *_ = _project(tmp_path, previs_ref="")
    assert ("IX16", "S01-C02.previs_ref") in _codes(proj, "board")


def test_previs_ref_format(tmp_path):
    for bad in ("CAM-3@v2", "CAM-03", "CAM-03@v0", "cam-03@v2"):
        sub = tmp_path / bad.replace("@", "_")
        sub.mkdir()
        proj, *_ = _project(sub, previs_ref=bad)
        assert ("IX16", "S01-C02.previs_ref") in _codes(proj, "board"), bad
    ok = tmp_path / "ok"
    ok.mkdir()
    proj, *_ = _project(ok, previs_ref="CAM-03@v2")
    assert not [c for c in _codes(proj, "board") if c[0] == "IX16"]


def test_previs_v2v_forbidden_in_silent_animatic(tmp_path):
    proj, *_ = _project(tmp_path, tier="silent_animatic")
    assert ("IX12", "S01-C02.render_mode") in _codes(proj, "board")


def test_previs_v2v_allowed_when_tier_omitted(tmp_path):
    proj, *_ = _project(tmp_path)
    assert lint_project(proj, "board") == []


def test_previs_v2v_not_required_gen_at_prompt_stage(tmp_path):
    proj, *_ = _project(tmp_path)
    assert not [c for c in _codes(proj, "prompt") if c == ("IX01", "S01-C02.gen")]


def test_previs_v2v_counts_toward_neither_hybrid_side(tmp_path):
    # hybrid tier with only i2v + previs_v2v: still_motion side is empty -> existing IX12
    proj, *_ = _project(tmp_path, tier="hybrid_still_i2v")
    assert ("IX12", "production_tier") in _codes(proj, "board")
