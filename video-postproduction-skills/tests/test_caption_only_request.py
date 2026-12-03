"""CaptionOnlyRequest: PostIntake 없이 4개 입력만. 없는 문맥은 선언하게 만든다."""
from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT,):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from postproduction.caption_only_models import CaptionOnlyRequest  # noqa: E402
from postproduction.schema_catalog import SCHEMAS  # noqa: E402

SCHEMA = "caption-only-request.schema.json"
ABSENT = ("production_provenance", "cut_numbers", "characters", "director_intent")


def request(**changes):
    base = dict(
        video={"id": "final.mp4", "version": "1", "path": "out/final.mp4", "sha256": sha256(b"").hexdigest()},
        language="ko", delivery_platform="reels", style_tone="clean", transcript_source="asr",
        fps=24, absent_context=ABSENT,
    )
    base.update(changes)
    return base


def test_minimal_request_passes():
    value = CaptionOnlyRequest.model_validate(request())
    assert value.style_profile is None
    assert value.mode == "auto"


def test_empty_absent_context_is_rejected():
    with pytest.raises(ValidationError) as error:
        CaptionOnlyRequest.model_validate(request(absent_context=()))
    assert "absent_context" in str(error.value)


def test_supplied_transcript_is_required_when_source_is_supplied():
    with pytest.raises(ValidationError) as error:
        CaptionOnlyRequest.model_validate(request(transcript_source="supplied"))
    assert "transcript" in str(error.value)
    transcript = {"id": "t.json", "version": "1", "path": "out/t.json", "sha256": sha256(b"").hexdigest()}
    assert CaptionOnlyRequest.model_validate(
        request(transcript_source="supplied", transcript=transcript)).transcript is not None


@pytest.mark.parametrize("key, value", [
    ("handoff", {"id": "h", "version": "1", "path": "h.json", "sha256": "0" * 64}),
    ("request", "anything"),
    ("authority", "anything"),
])
def test_production_context_is_refused(key, value):
    with pytest.raises(ValidationError):
        CaptionOnlyRequest.model_validate(request(**{key: value}))


def test_unknown_platform_and_language_are_rejected():
    for changes in ({"delivery_platform": "netflix"}, {"language": "xx"}):
        with pytest.raises(ValidationError):
            CaptionOnlyRequest.model_validate(request(**changes))


def test_schema_file_matches_the_model_and_is_registered():
    assert SCHEMAS.get(SCHEMA) is CaptionOnlyRequest
    written = json.loads((ROOT / "schemas" / SCHEMA).read_text(encoding="utf-8"))
    assert written == CaptionOnlyRequest.model_json_schema()
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    assert f"schemas/{SCHEMA}" in manifest["schemas"]
