"""Regression tests for W19 cross-stage genre_context, crosswalk, Wave1 promotion, and genre depth."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
PROD_ROOT = ROOT / "video-production-skills"
POST_ROOT = ROOT / "video-postproduction-skills"
ROOT_SCRIPTS = ROOT / "scripts"

for p in (PRE_SCRIPTS, PROD_ROOT, POST_ROOT, ROOT_SCRIPTS, ROOT / "qa"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)


def test_w19_01_genre_crosswalk_and_propagation(tmp_path: Path):
    import genre_crosswalk
    import project_pro_to_post
    from production.gmf import Gmf

    assert (ROOT / "references" / "genre-crosswalk.yaml").is_file()
    assert "genre_context" in Gmf.model_fields

    gpr = {
        "axes": {
            "genre": {"values": ["horror"]},
            "format": {"values": ["short_film"]},
            "medium_family": {"values": ["live_action"]},
        },
        "overlays": ["O-DARK"],
        "route": "R-LIVE",
    }
    ctx = genre_crosswalk.resolve_genre_context(gpr)
    assert ctx["rhythm_profile"] == "analog_horror"
    assert ctx["color_profile"]["look"] == "horror_cold"
    assert ctx["color_profile"]["max_clip_pct"] == 18.0
    assert "kling" in ctx["model_affinity"]

    # Pro -> Post propagates genre_context from GPR.json
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief" / "GPR.json").write_text(json.dumps(gpr), encoding="utf-8")
    (tmp_path / "production-ledger.json").write_text(
        json.dumps({"production": {"batch": {"id": "p1", "clips": []}, "selections": []}}),
        encoding="utf-8",
    )
    code, payload = project_pro_to_post.project_pro_to_post(tmp_path, allow_draft=True)
    assert payload["genre_context"]["color_profile"]["look"] == "horror_cold"
    assert "genre_context" not in payload["request"]
    assert (tmp_path / "genre-context-v1.json").is_file()


def test_w19_02_downstream_genre_color_caption_and_adapter(tmp_path: Path):
    import subprocess
    from postproduction import color_ops
    sys.path.insert(0, str(POST_ROOT / "caption-direction" / "assets"))
    from caption_design import selector  # type: ignore[import-not-found]
    import genre_dir

    # Low-key black frame clip: fails default 5% clipping, passes horror_cold 18% or look preset
    black_mp4 = tmp_path / "dark.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "lavfi",
            "-i", "color=c=black:s=160x120:r=24:d=0.5",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(black_mp4),
        ],
        check=True,
    )
    rep_default = color_ops.color_qa((black_mp4,))
    assert any(i.kind == "clip_low" for i in rep_default.issues)

    # Caption select_from_gpr resolves GPR genre -> ProductionKit
    kit = selector.select_from_gpr({"axes": {"genre": {"values": ["comedy"]}}}, format_kind="shorts")
    assert kit.profile.name == "shorts-ko-variety-speaker"

    # genre_dir recommends finance_biz & horror thumbnail
    rec = genre_dir._recommended_kits({"axes": {"subgenre": {"values": ["finance_biz"]}}, "route": "R-CODE-MOTION"})
    assert rec and "finance_biz.yaml" in rec["motion_preset"]


def test_w19_03_wave1_promotion_r_mv_and_cards():
    import yaml
    import genre_profile

    assert "R-MV" in genre_profile.ROUTE_CONTRACT
    comedy = yaml.safe_load((ROOT / "video-preproduction-skills/genre-cards/genre.comedy.yaml").read_text(encoding="utf-8"))
    romance = yaml.safe_load((ROOT / "video-preproduction-skills/genre-cards/genre.romance.yaml").read_text(encoding="utf-8"))
    assert any(d.get("confidence") == "O" and d.get("strength") in ("must", "never") for d in comedy["directives"])
    assert any(d.get("confidence") == "O" and d.get("strength") in ("must", "never") for d in romance["directives"])
    assert (ROOT / "video-preproduction-skills/thumbnail-cards/thumb.horror_dread.yaml").is_file()
