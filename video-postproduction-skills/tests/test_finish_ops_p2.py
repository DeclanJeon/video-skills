"""P2 finish ops: dialogue chain, room tone, stems, conform, retime, crossfade/J-L, trim suggestions."""
import hashlib
import subprocess
from pathlib import Path

import pytest

from conftest import require

ERR = None


def err():
    return require("errors", "ContractError")


def gen(path: Path, *args: str) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, str(path)], check=True)
    return path


def probe(path: Path, entries: str, stream: str) -> str:
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", f"stream={entries}",
                           "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip()


def frames(path: Path) -> int:
    return int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                               "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
                              capture_output=True, text=True, check=True).stdout.strip().rstrip(","))


def samples(path: Path) -> int:
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-f", "s16le", "-ac", "1",
                          "-ar", "48000", "-"], capture_output=True, check=True).stdout
    return len(out) // 2


def voice(path: Path, seconds: int = 4) -> Path:
    # loud sibilant-ish voice proxy: tone + bright noise bursts, hot peaks
    return gen(path, "-f", "lavfi", "-i", f"sine=f=220:d={seconds}:r=48000", "-f", "lavfi", "-i",
               f"anoisesrc=d={seconds}:c=white:r=48000:a=0.6", "-filter_complex",
               "[1]highpass=f=5000,volume='if(lt(mod(t,1),0.2),1,0.1)':eval=frame[n];[0]volume=0.9[s];"
               "[s][n]amix=inputs=2:normalize=0,aformat=channel_layouts=stereo", "-c:a", "pcm_s24le")


# ---- T1 dialogue chain -------------------------------------------------------

def test_dialogue_chain_limits_true_peak_and_hits_loudness(tmp_path):
    chain = require("finish_ops", "dialogue_chain")
    result = chain(voice(tmp_path / "vo.wav"), tmp_path / "vo_out.wav", target_lufs=-16.0, true_peak=-1.5)
    m = result.measurements
    assert m["output_tp"] <= -1.5 + 0.2
    assert abs(m["output_i"] - (-16.0)) <= 1.0
    assert m["input_tp"] > m["output_tp"]
    assert "deesser" in " ".join(result.command) and "alimiter" in " ".join(result.command)
    assert samples(tmp_path / "vo_out.wav") == samples(tmp_path / "vo.wav")


def test_dialogue_chain_rejects_missing_input(tmp_path):
    with pytest.raises(err()):
        require("finish_ops", "dialogue_chain")(tmp_path / "none.wav", tmp_path / "o.wav")


# ---- T2 room tone / stem sum ---------------------------------------------------

def rms(path: Path, start: float, end: float) -> float:
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), "-to", str(end), "-i", str(path),
                          "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    import array
    a = array.array("f"); a.frombytes(out)
    return (sum(x * x for x in a) / max(1, len(a))) ** 0.5


def test_room_tone_fill_fills_only_gaps_with_exact_length(tmp_path):
    fill = require("finish_ops", "room_tone_fill")
    dx = gen(tmp_path / "dx.wav", "-f", "lavfi", "-i", "sine=f=300:d=4:r=48000", "-af",
             "volume='if(between(t,1,2),0,0.5)':eval=frame", "-ac", "2", "-c:a", "pcm_s24le")
    tone = gen(tmp_path / "tone.wav", "-f", "lavfi", "-i", "anoisesrc=d=0.5:c=pink:r=48000:a=0.02", "-ac", "2")
    result = fill(dx, tone, tmp_path / "o.wav", gaps=((1.0, 2.0),))
    out = tmp_path / "o.wav"
    assert samples(out) == samples(dx)
    assert rms(out, 1.1, 1.9) > 0.001          # gap now has room tone
    assert abs(rms(out, 2.5, 3.5) - rms(dx, 2.5, 3.5)) < 0.01   # dialogue untouched
    assert result.measurements["gaps"] == 1.0


def test_room_tone_fill_rejects_gap_outside_file(tmp_path):
    dx = gen(tmp_path / "dx.wav", "-f", "lavfi", "-i", "sine=d=2:r=48000")
    tone = gen(tmp_path / "t.wav", "-f", "lavfi", "-i", "anoisesrc=d=0.5:r=48000:a=0.02")
    with pytest.raises(err()):
        require("finish_ops", "room_tone_fill")(dx, tone, tmp_path / "o.wav", gaps=((1.5, 3.0),))


def test_verify_stem_sum_accepts_true_sum_and_rejects_missing_stem(tmp_path):
    verify = require("finish_ops", "verify_stem_sum")
    a = gen(tmp_path / "a.wav", "-f", "lavfi", "-i", "sine=f=220:d=2:r=48000", "-af", "volume=0.3", "-ac", "2")
    b = gen(tmp_path / "b.wav", "-f", "lavfi", "-i", "sine=f=660:d=2:r=48000", "-af", "volume=0.3", "-ac", "2")
    mix = gen(tmp_path / "mix.wav", "-i", str(a), "-i", str(b), "-filter_complex", "amix=inputs=2:normalize=0",
              "-c:a", "pcm_f32le")
    ok = verify((a, b), mix)
    assert ok.measurements["residual_db"] < -40
    with pytest.raises(err()):
        verify((a,), mix)


# ---- T3 conform ---------------------------------------------------------------

@pytest.mark.parametrize("size,rate,audio", [("640x480", 30, True), ("1280x720", 25, False), ("720x1280", 24, True)])
def test_conform_clip_to_profile_size_rate_and_audio(tmp_path, size, rate, audio):
    conform = require("finish_ops", "conform_clip")
    args = ["-f", "lavfi", "-i", f"testsrc2=s={size}:r={rate}:d=2"]
    if audio:
        args += ["-f", "lavfi", "-i", "sine=d=2:r=44100", "-c:a", "aac"]
    src = gen(tmp_path / "in.mp4", *args, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest")
    # .mov intermediate carries PCM so audio stays sample-exact (AAC adds encoder padding)
    result = conform(src, tmp_path / "o.mov", width=1920, height=1080, fps=24)
    out = tmp_path / "o.mov"
    assert probe(out, "width,height,sample_aspect_ratio,r_frame_rate", "v:0") == "1920,1080,1:1,24/1"
    assert frames(out) == 48
    assert probe(out, "sample_rate,channels", "a:0") == "48000,2"
    assert samples(out) == 96000
    assert result.measurements["frames"] == 48.0 and result.measurements["silent_audio_added"] == (0.0 if audio else 1.0)


# ---- T4 retime ----------------------------------------------------------------

def base_clip(tmp_path, seconds=2, rate=24):
    return require("finish_ops", "conform_clip")(
        gen(tmp_path / "raw.mp4", "-f", "lavfi", "-i", f"testsrc2=s=320x240:r={rate}:d={seconds}", "-f", "lavfi",
            "-i", f"sine=f=440:d={seconds}:r=48000", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            "-shortest"), tmp_path / "base.mov", width=320, height=240, fps=rate) and tmp_path / "base.mov"


@pytest.mark.parametrize("speed,expected_frames", [(50, 96), (200, 24), (125, 38)])
def test_retime_clip_changes_length_within_one_frame_and_keeps_audio_in_sync(tmp_path, speed, expected_frames):
    retime = require("finish_ops", "retime_clip")
    src = base_clip(tmp_path)
    result = retime(src, tmp_path / "o.mov", speed_percent=speed, fps=24)
    out = tmp_path / "o.mov"
    assert abs(frames(out) - expected_frames) <= 1
    assert abs(samples(out) - frames(out) * 2000) <= 1
    assert result.measurements["speed_percent"] == float(speed)


def test_retime_clip_rejects_out_of_range_speed(tmp_path):
    with pytest.raises(err()):
        require("finish_ops", "retime_clip")(base_clip(tmp_path), tmp_path / "o.mov", speed_percent=5, fps=24)


# ---- T5 crossfade / J-L ---------------------------------------------------------

def colored(tmp_path, name, color, freq, seconds=2):
    raw = gen(tmp_path / f"{name}.mp4", "-f", "lavfi", "-i", f"color={color}:s=160x120:r=24:d={seconds}", "-f",
              "lavfi", "-i", f"sine=f={freq}:d={seconds}:r=48000", "-c:v", "libx264", "-pix_fmt", "yuv420p",
              "-c:a", "aac", "-shortest")
    out = tmp_path / f"{name}.mov"
    require("finish_ops", "conform_clip")(raw, out, width=160, height=120, fps=24)
    return out


def mean_rgb(path, t):
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-vf",
                          "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return tuple(out[:3])


def test_crossfade_join_total_length_and_blend(tmp_path):
    join = require("finish_ops", "crossfade_join")
    a, b = colored(tmp_path, "a", "red", 300), colored(tmp_path, "b", "blue", 700)
    result = join(a, b, tmp_path / "o.mov", overlap_frames=12, fps=24)
    out = tmp_path / "o.mov"
    assert frames(out) == 48 + 48 - 12
    assert samples(out) == (48 + 48 - 12) * 2000
    r0, _, b0 = mean_rgb(out, 0.2)
    r1, _, b1 = mean_rgb(out, 1.75)   # middle of the 1.5..2.0s dissolve
    r2, _, b2 = mean_rgb(out, 3.2)
    assert r0 > 200 and b0 < 50 and b2 > 200 and r2 < 50
    assert 40 < r1 < 220 and 40 < b1 < 220
    assert result.measurements["overlap_frames"] == 12.0


def test_l_cut_audio_leads_picture_boundary(tmp_path):
    join = require("finish_ops", "crossfade_join")
    a, b = colored(tmp_path, "a", "red", 300), colored(tmp_path, "b", "blue", 700)
    out = tmp_path / "j.mov"
    join(a, b, out, overlap_frames=0, fps=24, audio_lead_frames=12)
    assert frames(out) == 96 and samples(out) == 96 * 2000
    assert mean_rgb(out, 1.75)[0] > 200    # picture still A at 1.75s

    def dominant(t):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-t", "0.1", "-i", str(out), "-ac", "1",
                              "-af", "highpass=f=500", "-f", "f32le", "-"], capture_output=True, check=True).stdout
        import array
        x = array.array("f"); x.frombytes(raw)
        return (sum(v * v for v in x) / len(x)) ** 0.5
    assert dominant(1.7) > 0.05            # B's 700 Hz audio already playing under A's picture
    assert dominant(1.0) < 0.05


def test_crossfade_join_rejects_overlap_longer_than_clip(tmp_path):
    a, b = colored(tmp_path, "a", "red", 300), colored(tmp_path, "b", "blue", 700)
    with pytest.raises(err()):
        require("finish_ops", "crossfade_join")(a, b, tmp_path / "o.mov", overlap_frames=60, fps=24)


# ---- T6 trim suggestions --------------------------------------------------------

def test_suggest_trims_finds_black_head_frozen_tail_and_scene_cut(tmp_path):
    suggest = require("finish_ops", "suggest_trims")
    src = gen(tmp_path / "ai.mp4", "-f", "lavfi", "-i", "color=black:s=160x120:r=24:d=0.5",
              "-f", "lavfi", "-i", "testsrc2=s=160x120:r=24:d=1.5", "-f", "lavfi", "-i", "color=red:s=160x120:r=24:d=1",
              "-f", "lavfi", "-i", "color=blue:s=160x120:r=24:d=1.5",
              "-filter_complex", "[0][1][2][3]concat=n=4:v=1:a=0", "-c:v", "libx264", "-pix_fmt", "yuv420p")
    report = suggest(src, fps=24)
    kinds = {p.kind for p in report.proposals}
    assert {"black", "frozen", "scene_cut"} <= kinds
    black = next(p for p in report.proposals if p.kind == "black")
    assert black.start_frame == 0 and 10 <= black.end_frame <= 14
    assert report.adopted is False
    cuts = [p.start_frame for p in report.proposals if p.kind == "scene_cut"]
    assert any(abs(c - 48) <= 2 for c in cuts)
