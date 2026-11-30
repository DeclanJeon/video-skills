"""Contract tests for the still-only assembly route and optional webtoon-shorts profile boundary."""
from pathlib import Path
import re

from conftest import require

ROOT = Path(__file__).resolve().parents[1]
STILL_CONTRACT = ROOT / "references" / "still-only-assembly.md"
ENTRY = ROOT / "SKILL.md"


def test_still_only_assembly_contract_links_and_boundaries():
    assert STILL_CONTRACT.is_file()
    text = STILL_CONTRACT.read_text(encoding="utf-8")
    for link in re.findall(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)", text):
        if "://" not in link:
            assert (STILL_CONTRACT.parent / link).exists(), f"broken link: {link}"

    for required in (
        "storytelling-with-still-images",
        "video-production-skills",
        "proposed—not inspected",
        "UNVERIFIED",
        "FFmpeg",
        "FilmCraft",
        "no-clobber",
        "Handoff",
        "IntakeRequest",
    ):
        assert required in text, required


def test_still_only_contract_defines_webtoon_shorts_profile_boundary():
    text = STILL_CONTRACT.read_text(encoding="utf-8")
    assert "webtoon-shorts" in text
    assert "community-shorts-stills-pipeline" in text
    for boundary in (
        "9:16",
        "1080×1920",
        "target_duration_s=60",
        "setpts",
        "atempo",
        "자동 발행·업로드·외부 미러링 금지",
        "승인 없는 외부 생성 금지",
        "audio_listening_verified",
    ):
        assert boundary in text, boundary


def test_postproduction_entry_connects_still_only_and_preserves_package_contract():
    entry_text = ENTRY.read_text(encoding="utf-8")
    assert "disable-model-invocation: true" in entry_text
    assert "references/still-only-assembly.md" in entry_text
    assert "still-only" in entry_text

    # 병합 시점의 main 기준: 역할은 9개(`caption-direction` 포함)이고,
    # 아래 2건은 T11 이식 이전부터 존재하던 runtime schema drift다(별도 티켓, 이번 범위 아님).
    KNOWN_PREEXISTING = (
        "runtime schema drift: post-state.schema.json",
        "runtime schema drift: intake-revision.schema.json",
    )
    result = require("package_checks", "check_package")(ROOT)
    assert result.roles == 9
    assert not set(result.issues) - set(KNOWN_PREEXISTING), result.issues
