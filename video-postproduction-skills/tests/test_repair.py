"""C3 repair: locate a defect word, replace only that window, and refuse to claim what was not measured."""
import subprocess
import wave
from array import array

import pytest
from postproduction.errors import ContractError
from postproduction.repair import (
    measure_audio, plan_repair, qa_repair, splice_audio, splice_media,
)


def wav(path, frequency, seconds=1.0, rate=16000, channels=1, amplitude=0.2):
    frames = int(rate * seconds)
    values = array('h', (round(amplitude * 32767 * ((i * frequency) % rate < rate / 2 and 1 or -1))
                         for i in range(frames) for _ in range(channels)))
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(channels)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(values.tobytes())
    return path


ALIGNMENT = [
    {'word': '나는', 'start_s': 0.00, 'end_s': 0.20},
    {'word': '그를', 'start_s': 0.22, 'end_s': 0.44},
    {'word': '기다려', 'start_s': 0.46, 'end_s': 0.82},
    {'word': '서', 'start_s': 0.84, 'end_s': 0.92},
    {'word': '있었다', 'start_s': 0.94, 'end_s': 1.30},
]


def test_plan_pads_the_defect_word_and_locks_its_neighbours():
    plan = plan_repair(ALIGNMENT, '기다려')
    assert plan.window.start_s == pytest.approx(0.46 - 0.08)
    assert plan.window.end_s == pytest.approx(0.82 + 0.08)
    assert plan.locked_before == ('그를',)
    assert plan.locked_after == ('서',)
    assert plan.options[0] == 'reuse_take'
    assert plan.options[-1] == 'regenerate_segment'


def test_unknown_defect_word_is_rejected():
    with pytest.raises(ContractError) as error:
        plan_repair(ALIGNMENT, '없는말')
    assert error.value.stage == 'repair'


def test_defect_word_without_neighbour_evidence_is_rejected():
    with pytest.raises(ContractError):
        plan_repair(ALIGNMENT, '나는')


def test_splice_replaces_only_the_window(tmp_path):
    main = wav(tmp_path / 'main.wav', 440)
    patch = wav(tmp_path / 'patch.wav', 880, seconds=0.24)
    plan = plan_repair(ALIGNMENT, '기다려')
    out = splice_audio(main, patch, plan.window, tmp_path / 'out.wav', crossfade_ms=20)

    before = _samples(main)
    after = _samples(out)
    rate = 16000
    fade = int(0.02 * rate)
    start = int(round(plan.window.start_s * rate))
    end = int(round(plan.window.end_s * rate))
    assert before[:start - fade] == after[:start - fade]
    assert before[end + fade:] == after[end + fade:]
    assert len(after) == pytest.approx(len(before), abs=rate * 0.02)


def test_splice_replaces_the_audio_of_a_media_file_without_touching_video(tmp_path):
    main = tmp_path / 'main.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-f', 'lavfi', '-i',
                    'color=c=black:s=64x64:d=1.4', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1.4',
                    '-shortest', '-c:v', 'libx264', '-c:a', 'aac', '-y', str(main)], check=True)
    patch = wav(tmp_path / 'patch.wav', 880, seconds=0.24)
    plan = plan_repair(ALIGNMENT, '기다려')
    out = splice_media(main, patch, plan.window, tmp_path / 'out.mp4', crossfade_ms=20)
    assert out.exists() and out.stat().st_size > 0
    frames = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames',
                             '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', str(out)],
                            check=True, capture_output=True, text=True).stdout.strip()
    source = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames',
                             '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', str(main)],
                            check=True, capture_output=True, text=True).stdout.strip()
    assert frames == source


def test_qa_passes_a_clean_splice_and_names_what_it_did_not_measure(tmp_path):
    main = wav(tmp_path / 'main.wav', 440)
    patch = wav(tmp_path / 'patch.wav', 880, seconds=0.24)
    plan = plan_repair(ALIGNMENT, '기다려')
    out = splice_audio(main, patch, plan.window, tmp_path / 'out.wav')
    qa = qa_repair(main, out, plan.window, crossfade_ms=20)
    assert qa.verdict == 'PASS'
    assert not [m for m in qa.metrics if m.name == 'outside_window_unchanged' and not m.passed]
    assert set(qa.unverified) == {'asr_diff', 'f0_delta', 'lip_sync'}


def test_qa_fails_when_the_take_was_replaced_wholesale(tmp_path):
    main = wav(tmp_path / 'main.wav', 440)
    replacement = wav(tmp_path / 'out.wav', 880, seconds=1.4)
    plan = plan_repair(ALIGNMENT, '기다려')
    qa = qa_repair(main, replacement, plan.window, crossfade_ms=20)
    assert qa.verdict == 'FAIL'
    assert 'outside_window_unchanged' in qa.reasons


def test_measure_reports_duration_and_level(tmp_path):
    level = measure_audio(wav(tmp_path / 'a.wav', 440))
    assert level['duration_s'] == pytest.approx(1.0, abs=0.01)
    assert level['rms_dbfs'] < 0


def _samples(path):
    with wave.open(str(path), 'rb') as source:
        assert source.getsampwidth() == 2
        return list(array('h', source.readframes(source.getnframes())))
