"""DES-74 §3.1: photosensitive-flash measurement (FS01-FS03, FS05) and design-time signals (FS04). Clips are rendered with ffmpeg."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import flash_safety_check as fs  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
THR_PATH = ROOT / "references/flash-safety-thresholds.yaml"


def render(tmp: Path, name: str, vf: str, seconds: float = 3.0, fps: int = 25, size: str = "128x72") -> Path:
    out = tmp / f"{name}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s={size}:r={fps}:d={seconds}", "-vf", vf,
           "-c:v", "libx264", "-preset", "ultrafast", "-crf", "6", "-pix_fmt", "yuv420p", str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    return out


def flicker(hz: float, extra: str = "") -> str:
    return f"geq=lum='255*lt(mod(floor(T*2*{hz}),2),1){extra}':cb=128:cr=128"


def run(path: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts/flash_safety_check.py"), "--video", str(path), "--json", *args], capture_output=True, text=True)


def result(path: Path, *args: str) -> dict:
    proc = run(path, *args)
    assert proc.returncode in (0, 1, 3), proc.stderr
    return json.loads(proc.stdout)


def codes(res: dict) -> list[str]:
    return [f["code"] for f in res["findings"]]


def test_full_screen_5hz_flicker_is_fs01(tmp_path):
    res = result(render(tmp_path, "f5", flicker(5)))
    assert res["measured"] is True and "FS01" in codes(res)
    flash = next(f for f in res["flashes"] if f["kind"] == "general")
    assert flash["max_per_s"] >= 4 and flash["max_area"] >= 0.99 and flash["end_s"] > flash["start_s"]


def test_2hz_flicker_is_clean(tmp_path):
    res = result(render(tmp_path, "f2", flicker(2)))
    assert res["measured"] is True and "FS01" not in codes(res) and "FS02" not in codes(res)


def test_3hz_is_at_the_limit_and_not_flagged(tmp_path):
    assert "FS01" not in codes(result(render(tmp_path, "f3", flicker(3))))


def test_single_hard_cut_is_not_a_flash(tmp_path):
    out = tmp_path / "cut.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=128x72:r=25:d=1", "-f", "lavfi", "-i", "color=c=white:s=128x72:r=25:d=2",
                    "-filter_complex", "[0][1]concat=n=2:v=1:a=0", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)], check=True, capture_output=True)
    assert codes(result(out)) == []


def test_small_area_high_rate_is_not_flagged(tmp_path):
    corner = "geq=lum='if(lt(X,W*0.3)*lt(Y,H*0.33),255*lt(mod(floor(T*12),2),1),0)':cb=128:cr=128"
    res = result(render(tmp_path, "corner", corner))
    assert "FS01" not in codes(res)


def test_red_flicker_is_fs02(tmp_path):
    vf = "geq=r='255*lt(mod(floor(T*10),2),1)':g=0:b=0"
    res = result(render(tmp_path, "red", vf))
    assert "FS02" in codes(res)
    assert any(f["kind"] == "red" for f in res["flashes"])


def test_gradual_fade_is_clean(tmp_path):
    assert codes(result(render(tmp_path, "fade", "geq=lum='255*T/3':cb=128:cr=128"))) == []


def test_stripes_candidate_is_fs03_info(tmp_path):
    res = result(render(tmp_path, "stripes", "geq=lum='255*lt(mod(floor(X/4),2),1)':cb=128:cr=128", seconds=2))
    got = [f for f in res["findings"] if f["code"] == "FS03"]
    assert got and got[0]["severity"] == "info" and res["patterns"]


def test_unreadable_video_is_fs05_unmeasured(tmp_path):
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(b"not a video at all" * 100)
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    for path in (junk, empty, tmp_path / "missing.mp4"):
        res = result(path)
        assert res["measured"] is False and "FS05" in codes(res) and res["reason"]


def test_result_contains_disclaimer_and_threshold_status(tmp_path):
    res = result(render(tmp_path, "ok", flicker(1)))
    assert "보장하지 않는다" in res["disclaimer"] and res["thresholds_status"] == "verified" and res["schema"] == "flash-safety-v1"
    assert res["fps"] == 25 and res["frames"] >= 70


def test_unverified_thresholds_never_fail_strict(tmp_path):
    clip = render(tmp_path, "f5", flicker(5))
    data = yaml.safe_load(THR_PATH.read_text(encoding="utf-8"))
    for v in data["thresholds"].values():
        v["status"] = "unverified"
        v["verified_at"] = None
    unverified = tmp_path / "unverified.yaml"
    unverified.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert run(clip, "--strict", "--thresholds", str(unverified)).returncode == 0
    proc = run(clip, "--strict")
    assert proc.returncode == 1 and json.loads(proc.stdout)["thresholds_status"] == "verified"
    assert any(f["severity"] == "error" for f in json.loads(proc.stdout)["findings"])
    assert run(clip).returncode == 0                                        # without --strict it only reports


def test_strict_unmeasured_exits_3(tmp_path):
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(b"xx")
    assert run(junk, "--strict").returncode == 3
    assert run(junk).returncode == 0


def test_thresholds_file_has_status_fields():
    data = yaml.safe_load(THR_PATH.read_text(encoding="utf-8"))
    for name, v in data["thresholds"].items():
        assert set(v) >= {"value", "source", "verified_at", "confidence", "status"}, name
        assert v["confidence"] == "I"
        if name in fs.VERIFIED_KEYS:
            assert v["status"] == "verified" and v["verified_at"] is not None and "https://www.w3.org/TR/WCAG22" in v["source"]
        else:
            assert v["status"] == "unverified" and v["verified_at"] is None


# ---- Task 3: design-time signals (FS04)
HEADER = "cut,t_start,t_end,vfx,lighting,look,scene_note,transition_in,transition_out"


def board(tmp: Path, rows: list[str], header: str = HEADER) -> Path:
    (tmp / "04_board").mkdir(parents=True, exist_ok=True)
    (tmp / "04_board/index.csv").write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return tmp


def design(tmp: Path) -> list[dict]:
    return fs.check_design(tmp)


def test_strobe_in_vfx_without_flash_plan_is_fs04(tmp_path):
    root = board(tmp_path, ["S01-C01,0,2,strobe light burst,,,,hardcut,hardcut", "S01-C02,2,4,none,,,,hardcut,hardcut"])
    got = design(root)
    assert [(f["code"], f["target"]) for f in got] == [("FS04", "S01-C01")]
    assert "초당 3회 미만" in got[0]["message"] and "vfx=strobe" in got[0]["message"]


def test_flash_plan_none_reduced_accepted_silences_fs04(tmp_path):
    h = HEADER + ",flash_plan"
    rows = [f"S01-C0{i},0,2,strobe,,,,,,{plan}" for i, plan in enumerate(("none", "reduced", "accepted"), 1)]
    assert design(board(tmp_path, rows, header=h)) == []
    assert [f["target"] for f in design(board(tmp_path / "b", ["S01-C01,0,2,strobe,,,,,,pending"], header=h))] == ["S01-C01"]


def test_flashback_is_not_a_flash_risk(tmp_path):
    assert design(board(tmp_path, ["S01-C01,0,2,none,플래시백 장면,,flashback to childhood,,"])) == []


@pytest.mark.parametrize("cell", ["번개 치는 밤", "경광등이 번쩍", "lightning behind the window", "muzzle flash at the door", "Police Lights sweep", "glitch transition"])
def test_korean_and_english_terms_hit(tmp_path, cell):
    got = design(board(tmp_path, [f'S01-C01,0,2,"{cell}",,,,,']))
    assert [f["code"] for f in got] == ["FS04"]


def test_english_terms_need_whole_tokens(tmp_path):
    assert design(board(tmp_path / "a", ["S01-C01,0,2,flashlight beam,,,,,"])) == []        # `flash` inside a longer word does not count
    assert [f["code"] for f in design(board(tmp_path / "b", ["S01-C01,0,2,a bright flash,,,,,"]))] == ["FS04"]


def test_prompt_files_are_scanned(tmp_path):
    root = board(tmp_path, ["S01-C01,0,2,none,,,,,"])
    (root / "06_prompt").mkdir()
    (root / "06_prompt/VPR-01.md").write_text("A police car with flashing police lights arrives.", encoding="utf-8")
    got = design(root)
    assert [(f["code"], f["target"]) for f in got] == [("FS04", "VPR-01.md")]


def test_missing_board_is_clean(tmp_path):
    assert design(tmp_path) == []


def test_transition_catalog_flash_risk_is_optional(tmp_path, monkeypatch):
    monkeypatch.setattr(fs, "ROOT", tmp_path / "empty-root")
    root = board(tmp_path, ["S01-C01,0,2,none,,,,whip_pan,hardcut"])
    assert design(root) == []                                         # no catalog: nothing to match, no crash
    cat = root / "video-preproduction-skills/film-editor/references"
    cat.mkdir(parents=True)
    (cat / "transition-catalog.yaml").write_text(yaml.safe_dump({"transitions": [{"id": "whip_pan", "flash_risk": True, "aliases": {"ad": ["T15"]}}]}), encoding="utf-8")
    assert [f["code"] for f in design(root)] == ["FS04"]
    root2 = board(tmp_path / "b", ["S01-C01,0,2,none,,,,T15,hardcut"])
    shutil.copytree(root / "video-preproduction-skills", root2 / "video-preproduction-skills")
    assert [f["code"] for f in design(root2)] == ["FS04"]
    monkeypatch.undo()
    real_root = board(tmp_path / "real", ["S01-C01,0,2,none,,,,whip_pan,hardcut"])
    assert [f["code"] for f in design(real_root)] == ["FS04"]


def test_design_cli_is_warning_mode(tmp_path):
    root = board(tmp_path, ["S01-C01,0,2,strobe,,,,,"])
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/flash_safety_check.py"), "--design", "--project", str(root), "--json"], capture_output=True, text=True)
    assert proc.returncode == 0 and json.loads(proc.stdout)["findings"][0]["code"] == "FS04"
    bad = subprocess.run([sys.executable, str(ROOT / "scripts/flash_safety_check.py"), "--design", "--project", str(tmp_path / "nope")], capture_output=True, text=True)
    assert bad.returncode == 2
