import json, shutil, subprocess
import pytest
from PIL import Image
import sample_sheets as ss

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg 필요")


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    """밝기가 뚜렷이 다른 5초 구간 6개(총 30초): 컷 5개. 밝기(luma)가 같은 색끼리는 scene 점수가 낮아 검출 못 하므로 밝기를 다르게 한다."""
    d = tmp_path_factory.mktemp("v"); out = d / "t.mp4"
    colors = ["black", "white", "0x808080", "black", "white", "0x404040"]
    inputs, flt = [], []
    for i, c in enumerate(colors):
        inputs += ["-f", "lavfi", "-t", "5", "-i", f"color=c={c}:s=320x180:r=10"]
        flt.append(f"[{i}:v]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", "".join(flt) + f"concat=n={len(colors)}:v=1[v]",
                    "-map", "[v]", "-c:v", "mpeg4", str(out)], check=True)
    return str(out)


def test_detects_cuts_and_builds_three_windows(video):
    cuts = ss.detect_cuts(video, 0, 30)
    assert len(cuts) == 5 and all(abs(c - 5 * (i + 1)) < 0.3 for i, c in enumerate(cuts))
    wins = ss.build_windows(video, duration=30.0, shots_per=10, span=12)
    assert [w["w"] for w in wins] == [0, 1, 2]
    assert all(s["end"] > s["start"] for w in wins for s in w["shots"])


def test_sheet_image_has_expected_size(video, tmp_path):
    shots = [{"start": 0.0, "end": 4.9}, {"start": 5.0, "end": 9.9}, {"start": 10.0, "end": 14.9}]
    p = ss.render_sheet(video, shots, tmp_path / "s.jpg")
    w, h = Image.open(p).size
    assert (w, h) == (320 * 3 * 2, 180 * 2)          # 2열 × 2행, 샷당 프레임 3장


def test_cli_end_to_end(video, tmp_path):
    assert ss.main([video, "--id", "t", "--out", str(tmp_path), "--shots", "4"]) == 0
    meta = json.loads((tmp_path / "t.windows.json").read_text())
    assert all((tmp_path / "sheets" / f"t_w{w['w']}.jpg").exists() for w in meta["windows"])


def test_frame_near_end_does_not_abort(video, tmp_path):
    """영상 끝(30.0s) 직전 시점의 프레임 요청도 시트 생성을 중단시키지 않는다."""
    shots = [{"start": 28.0, "end": 30.0}, {"start": 29.5, "end": 30.0}]
    p = ss.render_sheet(video, shots, tmp_path / "e.jpg")
    assert p.exists()
    assert ss.grab_frame(video, 29.99, tmp_path / "f.jpg", 320, 180)
