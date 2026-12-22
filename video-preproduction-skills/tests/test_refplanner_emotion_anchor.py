"""DES-92 Task 3: identity references follow the dominant emotion of the GEN."""
from __future__ import annotations

from cp2.refplanner import plan_references

CAPS = dict(images=6, videos=0, audio=0)


def row(cut: str, t0: float, t1: float, emotion_id: str = "", emotion_family: str = "") -> dict:
    return dict(
        cut=cut, t_start=str(t0), t_end=str(t1), characters_visible="CHR-01@v1", location="",
        props="", panels=f"{cut}-P1", has_speech="false", emotion_id=emotion_id, emotion_family=emotion_family,
    )


def asset(name: str, state: str, emotion_id: str = "", emotion_family: str = "") -> dict:
    out = dict(
        asset=f"{name}@v1", element=name, kind="image", role="identity_ref", subject="CHR-01",
        design="CHR-01@v1", imports=["identity", "face"], excludes=["costume", "background"],
        path=f"refs/{name}.png", emotion_state=state, anchor_state=state,
    )
    if emotion_id:
        out["emotion_id"] = emotion_id
    if emotion_family:
        out["emotion_family"] = emotion_family
    return out


def catalog(*assets: dict) -> dict:
    return dict(assets=list(assets), elements=[])


def identity_elements(plan: dict) -> list[dict]:
    return [e for e in plan["elements"] if e.get("role") == "identity_ref"]


def test_exact_emotion_anchor_beats_first_legacy_calm_anchor() -> None:
    rows = [row("S02-C07", 0, 3, "EMO-05")]
    calm = asset("REF-CHR-01-calm", "calm")
    panic = asset("REF-CHR-01-panic", "panic_fear", "EMO-05", "panic")
    out = plan_references("GEN-01", rows, catalog(calm, panic), CAPS, panel_assets={})
    identities = identity_elements(out)
    assert len(identities) == 1
    assert identities[0]["asset"] == "REF-CHR-01-panic@v1"
    assert identities[0]["emotion_state"] == "panic_fear"
    assert identities[0]["emotion_id"] == "EMO-05"
    assert "emotion_anchor:CHR-01:panic_fear" in out["planner"]["notes"]


def test_catalog_without_emotion_metadata_keeps_legacy_first_identity_asset() -> None:
    rows = [row("S01-C01", 0, 3)]
    first = asset("REF-CHR-01-front", "calm")
    second = asset("REF-CHR-01-side", "calm_side")
    out = plan_references("GEN-01", rows, catalog(first, second), CAPS, panel_assets={})
    identities = identity_elements(out)
    assert identities[0]["asset"] == "REF-CHR-01-front@v1"
    assert not any(note.startswith("emotion_anchor:CHR-01") for note in out["planner"]["notes"])


def test_mixed_exact_emotions_use_dominant_emotion_and_advise_split() -> None:
    rows = [
        row("S02-C07", 0, 4, "EMO-05"),
        row("S02-C08", 4, 5, "EMO-18"),
    ]
    calm = asset("REF-CHR-01-calm", "calm")
    panic = asset("REF-CHR-01-panic", "panic_fear", "EMO-05", "panic")
    kinetic = asset("REF-CHR-01-action", "kinetic_action", "EMO-18", "action")
    out = plan_references("GEN-01", rows, catalog(calm, kinetic, panic), CAPS, panel_assets={})
    assert identity_elements(out)[0]["asset"] == "REF-CHR-01-panic@v1"
    assert any("split" in note and "EMO-05" in note and "EMO-18" in note for note in out["planner"]["notes"])


def test_family_anchor_is_fallback_when_no_exact_emotion_anchor_exists() -> None:
    rows = [row("S02-C07", 0, 3, "EMO-05", "panic")]
    calm = asset("REF-CHR-01-calm", "calm")
    family = asset("REF-CHR-01-fear", "fear_close", emotion_family="panic")
    out = plan_references("GEN-01", rows, catalog(calm, family), CAPS, panel_assets={})
    assert identity_elements(out)[0]["asset"] == "REF-CHR-01-fear@v1"
    assert "emotion_anchor:CHR-01:fear_close" in out["planner"]["notes"]
