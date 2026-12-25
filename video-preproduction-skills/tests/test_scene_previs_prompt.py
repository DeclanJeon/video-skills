"""DES-94 W06/W07: pure guided/edit previs prompt renderer."""

import pytest

from scene_previs_prompt import colour_name, normalize_colour_key, render_edit_prompt, render_guided_previs_block


PROFILE = {
    "video_tag": "<<<video_1>>>",
    "image_tag_style": "@Image {n}",
    "source_semantics": "edit_source",
    "short_form": False,
    "verified": False,
}
GUIDED_PROFILE = {
    "video_tag": "@Video1",
    "image_tag_style": "@Image{n}",
    "camera_text_policy": "concise",
    "needs_colour_key": True,
    "forbidden_words": ["Blender", "render", "mannequin", "placeholder"],
    "blockout_negative_required": True,
    "video_reference_semantics": "guided_reference",
    "verified": False,
}
IMAGE_REFS = [
    {"tag": "@Image 1", "label": "Seoyeon", "role": "identity_ref", "imports": ["identity", "face"], "excludes": ["costume", "pose"]},
    {"tag": "@Image 2", "label": "Seoyeon", "role": "costume_ref", "imports": ["wardrobe", "material"], "excludes": []},
    {"tag": "@Image 3", "label": "", "role": "location_ref", "imports": ["architecture", "lighting", "palette"], "excludes": []},
]
BEATS = ["0.0–2.4s: Seoyeon opens the door.", "2.4–5.0s: Seoyeon walks toward frame right."]


def test_full_edit_prompt_is_a_deterministic_six_part_edit_task():
    prompt = render_edit_prompt(
        PROFILE,
        video_tag="<<<video_1>>>",
        image_refs=IMAGE_REFS,
        beats=BEATS,
        setting="fluorescent convenience store, wet floor reflections",
        performance="jaw clenched, hurried but controlled",
    )

    assert prompt == (
        "TASK\n"
        "Edit <<<video_1>>>. Replace every grey proxy/blockout subject and environment with the referenced characters, wardrobe, props and location. Preserve the source video exactly.\n"
        "\n"
        "ACTIVE REFERENCES\n"
        "@Image 1 is the identity/face reference for Seoyeon. Use it only for identity and face. Do not take costume or pose.\n"
        "@Image 2 is the costume reference for Seoyeon. Use it only for wardrobe and material.\n"
        "@Image 3 is the location reference. Use it only for architecture, lighting and palette.\n"
        "\n"
        "SOURCE VIDEO\n"
        "Everything else stays exactly as in <<<video_1>>>: body movement, positions, facing, camera movement, framing, cuts, timing and rhythm. Do not copy the grey proxy look.\n"
        "\n"
        "BEAT GUIDE\n"
        "0.0–2.4s: Seoyeon opens the door.\n"
        "2.4–5.0s: Seoyeon walks toward frame right.\n"
        "\n"
        "SETTING\n"
        "fluorescent convenience store, wet floor reflections\n"
        "\n"
        "EXPRESSION / PERFORMANCE\n"
        "jaw clenched, hurried but controlled\n"
        "\n"
        "AUDIO\n"
        "Generate no new music or dialogue. Any generated audio will be discarded; final speech and mix are separate."
    )
    assert prompt.index("TASK") < prompt.index("ACTIVE REFERENCES") < prompt.index("SOURCE VIDEO") < prompt.index("BEAT GUIDE") < prompt.index("SETTING") < prompt.index("EXPRESSION / PERFORMANCE") < prompt.index("AUDIO")
    assert "compose" not in prompt.lower() and "soundtrack" not in prompt.lower()


def test_short_edit_prompt_retains_the_four_required_invariants():
    prompt = render_edit_prompt(PROFILE, video_tag="<<<video_1>>>", image_refs=IMAGE_REFS[:2], beats=BEATS, short=True)

    assert "Preserve the source video exactly" in prompt
    assert "Do not copy the grey proxy or blockout look" in prompt
    assert "@Image 1 = Seoyeon identity/face only" in prompt
    assert "@Image 2 = Seoyeon wardrobe/material only" in prompt
    assert "Do not add people or objects" in prompt
    assert "Generate no new music or dialogue" in prompt


def test_guided_previs_block_locks_motion_semantics_colour_key_and_blockout_negative():
    block = render_guided_previs_block(
        GUIDED_PROFILE,
        video_tag="@Video1",
        colour_key=[
            {"subject": "CHR-01", "colour": "red", "shape": "capsule", "tag": "@Image1"},
            {"subject": "LOC-02", "colour": "blue", "shape": "block", "tag": "@Image4"},
        ],
    )

    assert block == (
        "[PREVIS VIDEO ROLE]\n"
        "@Video1 is a coarse-blockout reference. Follow it exactly for camera position, camera movement, lens perspective, timing, subject placement, size in frame, facing direction and when each subject moves. Do not copy how it looks.\n"
        "Colour key: the red capsule is @Image1 (CHR-01); the blue block is @Image4 (LOC-02).\n"
        "No coloured block, grey blockout geometry, checker floor, stripe or facing dot may appear in the result."
    )


def test_guided_previs_block_omits_colour_sentences_when_bundle_has_no_key():
    block = render_guided_previs_block(GUIDED_PROFILE, video_tag="@Video1", colour_key=[])

    assert "coarse-blockout reference" in block
    assert "Colour key" not in block
    assert block.endswith("may appear in the result.")


def test_guided_previs_block_honours_optional_blockout_negative_flag():
    profile = dict(GUIDED_PROFILE, blockout_negative_required=False)
    block = render_guided_previs_block(profile, video_tag="@Video1", colour_key=[])

    assert "checker floor" not in block


@pytest.mark.parametrize("rgba,expected", [
    ([1, 0, 0, 1], "red"),
    ([0, 0, 1, 1], "blue"),
    ([0, 1, 0, 1], "green"),
    ([1, 1, 0, 1], "yellow"),
    ([1, 0, 1, 1], "magenta"),
    ([0, 1, 1, 1], "cyan"),
    ([1, 0.5, 0, 1], "orange"),
    ([1, 1, 1, 1], "white"),
    ([0, 0, 0, 1], "black"),
])
def test_colour_name_maps_the_fixed_palette(rgba, expected):
    assert colour_name(rgba) == expected


def test_colour_name_rejects_unknown_grey_instead_of_guessing():
    assert colour_name([0.5, 0.5, 0.5, 1]) is None
    assert colour_name([0.75, 0.75, 0.75, 1]) is None


@pytest.mark.parametrize("rgba,expected", [
    ([0.85, 0.22, 0.22, 1], "red"),
    ([0.18, 0.42, 0.85, 1], "blue"),
    ([0.18, 0.68, 0.35, 1], "green"),
    ([0.88, 0.62, 0.14, 1], "orange"),
])
def test_colour_name_accepts_the_existing_pin_palette_swatches(rgba, expected):
    assert colour_name(rgba) == expected


def test_colour_name_rejects_purple_because_it_is_not_a_fixed_palette_colour():
    assert colour_name([0.5, 0.2, 0.7, 1]) is None


def test_normalize_colour_key_names_colours_and_preserves_subject_shape_and_tag():
    entries, errors = normalize_colour_key([
        {"subject": "CHR-01", "rgba": [1, 0, 0, 1], "shape": "capsule", "tag": "@Image1"},
        {"subject": "LOC-02", "rgba": [0, 0, 1, 1], "shape": "block", "tag": "@Image4"},
    ])

    assert errors == []
    assert entries == [
        {"subject": "CHR-01", "colour": "red", "shape": "capsule", "tag": "@Image1"},
        {"subject": "LOC-02", "colour": "blue", "shape": "block", "tag": "@Image4"},
    ]


def test_normalize_colour_key_rejects_duplicate_or_unknown_colours():
    duplicate, duplicate_errors = normalize_colour_key([
        {"subject": "CHR-01", "rgba": [1, 0, 0, 1], "shape": "capsule", "tag": "@Image1"},
        {"subject": "CHR-02", "rgba": [0.98, 0.02, 0.02, 1], "shape": "capsule", "tag": "@Image2"},
    ])
    unknown, unknown_errors = normalize_colour_key([
        {"subject": "CHR-01", "rgba": [0.5, 0.5, 0.5, 1], "shape": "capsule", "tag": "@Image1"},
    ])

    assert duplicate == []
    assert any("duplicate" in e for e in duplicate_errors)
    assert unknown == []
    assert any("unknown" in e for e in unknown_errors)


def test_normalize_colour_key_rejects_more_than_nine_entries_before_reusing_colours():
    raw = [
        {"subject": f"S{i:02d}", "rgba": [1, 0, 0, 1], "shape": "capsule", "tag": f"@Image{i}"}
        for i in range(10)
    ]

    entries, errors = normalize_colour_key(raw)

    assert entries == []
    assert any("at most 9" in e for e in errors)
