"""DES-18 documentation contract for the optional decision fallback chain."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_des18_records_gemini_decision_fallback_boundary():
    text = (ROOT / "video-preproduction-skills/docs/design/18-genre-profile-and-routing.md").read_text(encoding="utf-8")
    section = text[text.index("### 5.2"):text.index("## 6. 우선순위와 충돌")]
    for needle in (
        "OpenRouter Jev",
        "gemini-decision-2",
        "suggest_with_decisions.py",
        "외부 호출을 하지 않는다",
        "규칙 폴백",
    ):
        assert needle in section, needle


def test_readme_documents_key_location_without_secret_or_payment_detail():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "~/.config/video-skills/gemini-api-key" in text
    assert "scripts/suggest_with_decisions.py" in text
    assert "OpenRouter Jev → Gemini Decision 2 → 규칙 fallback" in text
    assert "AIza" not in text
