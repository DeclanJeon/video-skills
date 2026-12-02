from pathlib import Path
import sys
from PIL import Image
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import thumb_benchmark as tb


def test_parse_flucto_videos_uses_videos_key_dedup_and_duration_filter():
    payloads = [
        {
            "videos": [
                {"id": "short1", "title": "Short", "view_count": 999999, "duration": 45, "uploader": "A"},
                {"id": "v1", "title": "Long 1", "view_count": 50000, "duration": 320, "uploader": "B"},
                {"id": "v2", "title": "Long 2", "view_count": 200000, "duration": 610, "uploader": "C"},
            ]
        },
        {
            "videos": [
                {"id": "v2", "title": "Duplicate", "view_count": 9999999, "duration": 610, "uploader": "C"},
                {"id": "v3", "title": "Long 3", "view_count": 120000, "duration": 180, "uploader": "D"},
            ]
        },
    ]
    rows = tb.parse_flucto_videos(payloads, min_duration=180, target=10)
    assert [r["id"] for r in rows] == ["v2", "v3", "v1"]


def test_build_contact_sheet_and_qa(tmp_path: Path):
    thumbs_dir = tmp_path / "thumbs"
    thumbs_dir.mkdir()
    img_path = thumbs_dir / "001_abc.jpg"
    Image.new("RGB", (1280, 720), (20, 40, 80)).save(img_path)

    rows = [
        {"rank": 1, "id": "abc", "view_count": 150000, "duration": 517, "uploader": "MoneyEngine"},
        {"rank": 2, "id": "missing", "view_count": 20000, "duration": 240, "uploader": "TestCh"},
    ]
    sheet_out = tmp_path / "sheet.jpg"
    tb.build_contact_sheet(rows, thumbs_dir, sheet_out, count=2, cols=2)
    assert sheet_out.exists() and sheet_out.stat().st_size > 1000

    qa_out = tmp_path / "qa.jpg"
    res = tb.evaluate_thumbnail_qa(
        img_path,
        qa_out,
        timestamp="08:37",
        aspect="16:9",
        title="클로드 코드로 수익화하는 완벽한 6단계 로드맵",
        thumb_text="월 2만원 100만뷰 9배 차이",
    )
    assert res["ok"] is True
    assert res["under_2mb"] is True
    assert res["aspect_ok"] is True
    assert res["title_thumb_overlap"] < 0.50
    assert qa_out.exists()


def test_validate_real_thumbnail_cards():
    res = tb.validate_thumbnail_cards()
    assert res["ok"] is True, res["errors"]
    assert res["count"] >= 3


def test_delivery_aspect_maps_to_thumbnail_aspect():
    import thumb_benchmark as tb
    assert tb.aspect_for_delivery("r9_16") == "9:16"
    assert tb.aspect_for_delivery("r16_9") == "16:9"
    assert tb.aspect_for_delivery(None) is None
    with pytest.raises(ValueError):
        tb.aspect_for_delivery("r1_1")
