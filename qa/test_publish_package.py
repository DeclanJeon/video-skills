import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import publish_package  # noqa: E402


def test_missing_video_not_ready(tmp_path):
    package = publish_package.build(tmp_path, {"video": "08_final/master.mp4"})
    assert package["publish_ready"] is False and "video" in package["missing"]
    assert package["upload_permitted"] is False


def test_hashes_real_files(tmp_path):
    (tmp_path / "master.mp4").write_bytes(b"fake-video")
    package = publish_package.build(tmp_path, {"video": "master.mp4", "titles": ["t"], "hashtags": ["#a"]})
    assert package["publish_ready"] is True
    assert len(package["video"]["sha256"]) == 64 and package["video"]["bytes"] == 10


def test_write_package_roundtrip(tmp_path):
    (tmp_path / "v.mp4").write_bytes(b"x")
    out = publish_package.write_package(tmp_path, {"video": "v.mp4"})
    assert out.is_file() and json.loads(out.read_text())["publish_ready"] is True
