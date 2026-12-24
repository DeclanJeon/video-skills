"""DES-94 pure prompt renderer for previs generation units.

This module owns canonical prompt text only. It has no filesystem, ledger, host,
or provider access; callers supply already-resolved tags and reference metadata.
"""
from __future__ import annotations

import math

PALETTE = {
    "red": (1.0, 0.0, 0.0),
    "blue": (0.0, 0.0, 1.0),
    "green": (0.0, 1.0, 0.0),
    "yellow": (1.0, 1.0, 0.0),
    "magenta": (1.0, 0.0, 1.0),
    "cyan": (0.0, 1.0, 1.0),
    "orange": (1.0, 0.5, 0.0),
    "white": (1.0, 1.0, 1.0),
    "black": (0.0, 0.0, 0.0),
}
COLOUR_TOLERANCE = 0.30

ROLE_TEXT = {
    "identity_ref": ("identity/face reference", ["identity", "face"], "identity/face"),
    "costume_ref": ("costume reference", ["wardrobe", "material"], "wardrobe/material"),
    "location_ref": ("location reference", ["architecture", "lighting", "palette"], "architecture/lighting/palette"),
    "set_ref": ("set reference", ["architecture", "lighting", "palette"], "architecture/lighting/palette"),
    "prop_state": ("prop reference", ["shape", "state", "material"], "shape/state/material"),
    "start_continuity": ("storyboard reference", ["composition", "starting state", "overall look"], "composition/starting-state/look"),
    "style_ref": ("style reference", ["visual style"], "visual-style"),
    "env_ref": ("environment reference", ["time of day", "weather"], "time-of-day/weather"),
}
AUDIO_LINE = "Generate no new music or dialogue. Any generated audio will be discarded; final speech and mix are separate."


def _rgb(rgba: list[float] | tuple[float, ...]) -> tuple[float, float, float] | None:
    if not isinstance(rgba, (list, tuple)) or len(rgba) < 3:
        return None
    try:
        vals = [float(rgba[0]), float(rgba[1]), float(rgba[2])]
    except (TypeError, ValueError):
        return None
    if any(not math.isfinite(x) or x < 0 for x in vals):
        return None
    if max(vals) > 1.0:
        vals = [x / 255.0 for x in vals]
    return vals[0], vals[1], vals[2]


def colour_name(rgba: list[float] | tuple[float, ...]) -> str | None:
    """Nearest fixed-palette colour name, or None when the colour is not close enough to trust."""
    rgb = _rgb(rgba)
    if rgb is None:
        return None
    best = min(PALETTE.items(), key=lambda item: sum((rgb[i] - item[1][i]) ** 2 for i in range(3)))
    distance = math.sqrt(sum((rgb[i] - best[1][i]) ** 2 for i in range(3)))
    return best[0] if distance <= COLOUR_TOLERANCE else None


def normalize_colour_key(raw: object) -> tuple[list[dict], list[str]]:
    """Validate and normalize persisted plate colour mappings.

    Input entries carry ``subject``, ``rgba``, ``shape`` and ``tag``. Output entries
    replace ``rgba`` with its fixed palette ``colour`` name.
    """
    if not isinstance(raw, list):
        return [], ["colour_key must be a list"]
    if len(raw) > 9:
        return [], ["colour_key supports at most 9 entries; split the plate or use text anchors"]
    entries: list[dict] = []
    errors: list[str] = []
    used: dict[str, str] = {}
    for index, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            errors.append(f"colour_key entry {index} must be an object")
            continue
        subject = str(item.get("subject") or "").strip()
        shape = str(item.get("shape") or "").strip()
        tag = str(item.get("tag") or "").strip()
        if not subject or not shape or not tag:
            errors.append(f"colour_key entry {index} requires subject, shape and tag")
            continue
        colour = colour_name(item.get("rgba") or item.get("color_rgba") or [])
        if colour is None:
            errors.append(f"colour_key entry {index} ({subject}) has an unknown colour")
            continue
        if colour in used:
            errors.append(f"colour_key entries {used[colour]} and {subject} duplicate colour {colour}")
            continue
        used[colour] = subject
        entries.append({"subject": subject, "colour": colour, "shape": shape, "tag": tag})
    if errors:
        return [], errors
    return entries, []


def _and_list(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f" and {items[-1]}"


def _or_list(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    if len(items) == 2:
        return f"{items[0]} or {items[1]}"
    return ", ".join(items[:-1]) + f" or {items[-1]}"


def _role_text(ref: dict) -> tuple[str, list[str], str]:
    role = str(ref.get("role") or "reference")
    phrase, default_imports, short = ROLE_TEXT.get(role, (role.replace("_", " ") + " reference", [role.replace("_", " ")], role.replace("_", "-")))
    imports = [str(x) for x in (ref.get("imports") or default_imports)]
    return phrase, imports, short


def _reference_sentence(ref: dict) -> str:
    phrase, imports, _short = _role_text(ref)
    label = str(ref.get("label") or "").strip()
    owner = f" for {label}" if label else ""
    sentence = f"{ref['tag']} is the {phrase}{owner}. Use it only for {_and_list(imports)}."
    excludes = [str(x) for x in (ref.get("excludes") or [])]
    if excludes:
        sentence += f" Do not take {_or_list(excludes)}."
    return sentence


def render_guided_previs_block(profile: dict, *, video_tag: str, colour_key: list[dict]) -> str:
    """Render the guided-generation block inserted into an otherwise normal scene prompt."""
    lines = [
        "[PREVIS VIDEO ROLE]",
        f"{video_tag} is a coarse-blockout reference. Follow it exactly for camera position, camera movement, lens perspective, timing, subject placement, size in frame, facing direction and when each subject moves. Do not copy how it looks.",
    ]
    if colour_key:
        mapping = "; ".join(f"the {entry['colour']} {entry['shape']} is {entry['tag']} ({entry['subject']})" for entry in colour_key)
        lines.append(f"Colour key: {mapping}.")
    if profile.get("blockout_negative_required", True):
        lines.append("No coloured block, grey blockout geometry, checker floor, stripe or facing dot may appear in the result.")
    return "\n".join(lines)


def render_edit_prompt(profile: dict, *, video_tag: str, image_refs: list[dict], beats: list[str], setting: str = "",
                       performance: str = "", short: bool = False) -> str:
    """Render the canonical motion-transfer/edit prompt.

    ``short=True`` compresses the form but keeps source preservation, blockout rejection,
    single-role references and the no-added-people/objects invariant.
    """
    del profile  # profile selects family data at the caller boundary; the canonical text is intentionally host-neutral.
    if short:
        assignments = "; ".join(
            f"{ref['tag']} = {str(ref.get('label') or '').strip() + ' ' if str(ref.get('label') or '').strip() else ''}{_role_text(ref)[2]} only"
            for ref in image_refs
        )
        return (
            f"Edit {video_tag}. Preserve the source video exactly for body movement, positions, facing, camera movement, framing, cuts, timing and rhythm. "
            f"Replace every grey proxy/blockout subject and environment using these single-role references: {assignments}. "
            "Do not copy the grey proxy or blockout look. Do not add people or objects. "
            f"{AUDIO_LINE}"
        )

    sections = [
        ("TASK", f"Edit {video_tag}. Replace every grey proxy/blockout subject and environment with the referenced characters, wardrobe, props and location. Preserve the source video exactly."),
        ("ACTIVE REFERENCES", "\n".join(_reference_sentence(ref) for ref in image_refs)),
        ("SOURCE VIDEO", f"Everything else stays exactly as in {video_tag}: body movement, positions, facing, camera movement, framing, cuts, timing and rhythm. Do not copy the grey proxy look."),
        ("BEAT GUIDE", "\n".join(str(beat) for beat in beats)),
        ("SETTING", setting.strip()),
        ("EXPRESSION / PERFORMANCE", performance.strip()),
        ("AUDIO", AUDIO_LINE),
    ]
    return "\n\n".join(f"{heading}\n{body}" for heading, body in sections)
