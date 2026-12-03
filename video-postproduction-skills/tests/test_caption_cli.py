"""자막 단독 CLI: plan은 파일을 안 쓰고, render는 덮어쓰지 않고, check는 경계를 잡는다."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/postproduction.py"
for path in (ROOT / "caption-direction/assets", ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from postproduction.caption_only import cues_for, media_duration  # noqa: E402
from postproduction.caption_only_models import CaptionOnlyRequest  # noqa: E402
from postproduction.errors import ContractError  # noqa: E402

ABSENT = ("production_provenance", "cut_numbers", "characters", "director_intent")
TRUTH = {"pages": [
    {"start": 0.10, "end": 0.90, "lines": ["가나다라마", "바사아자차"]},
    {"start": 0.95, "end": 1.35, "lines": ["카타파하거너"]},
]}


def call(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], cwd=ROOT,
                          capture_output=True, text=True, timeout=120)


def project(tmp_path, *, truth=TRUTH, duration=1.4, **changes):
    media = tmp_path / "src.mp4"
    _media(media, duration)
    transcript = tmp_path / "transcript.json"
    transcript.write_text(json.dumps(truth, ensure_ascii=False), encoding="utf-8")
    spec = dict(video={"id": "src.mp4", "version": "1", "path": "src.mp4",
                       "sha256": sha256(media.read_bytes()).hexdigest()},
                language="ko", delivery_platform="shorts", style_tone="impact",
                transcript_source="supplied",
                transcript={"id": "transcript.json", "version": "1", "path": "transcript.json",
                            "sha256": sha256(transcript.read_bytes()).hexdigest()},
                fps=24, absent_context=ABSENT)
    spec.update(changes)
    path = tmp_path / "request.json"
    path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return tmp_path, path


def test_plan_reports_the_selection_without_writing_files(tmp_path):
    root, spec = project(tmp_path)
    before = {p.name for p in root.iterdir()}
    result = call("caption-plan", spec, "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["profile"] == "shorts-ko-impact-vo"
    assert data["pages"] == 2
    assert data["style_source"] == "tone"
    assert data["motion"].startswith("motion-") and data["template"].startswith("shorts-")
    assert {p.name for p in root.iterdir()} == before


def test_explicit_style_profile_wins_over_tone(tmp_path):
    root, spec = project(tmp_path, style_profile="shorts-ko-pastel-glow")
    result = call("caption-plan", spec, "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["profile"] == "shorts-ko-pastel-glow"
    assert data["style_source"] == "explicit"


def test_render_writes_once_and_refuses_to_overwrite(tmp_path):
    root, spec = project(tmp_path)
    out = root / "final.mp4"
    first = call("caption-render", spec, "--out", out)
    assert first.returncode == 0, first.stderr
    assert out.is_file() and out.stat().st_size > 0
    again = call("caption-render", spec, "--out", out)
    assert again.returncode == 1
    assert "overwrite" in again.stderr


def test_check_fails_when_a_caption_runs_past_the_media_end(tmp_path):
    late = {"pages": [{"start": 0.10, "end": 2.40, "lines": ["가나다라마", "바사아자차"]}]}
    root, spec = project(tmp_path, truth=late, duration=1.4)
    result = call("caption-check", spec, "--json")
    assert result.returncode == 1
    data = json.loads(result.stdout)
    assert data["verdict"] == "FAIL"
    assert "last_end_s" in data["reasons"]


def test_styles_lists_all_62_assets():
    result = call("caption-styles", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["totals"]["all"] == 62
    assert data["totals"]["profiles"] == 33
    assert data["totals"]["motions"] == 17
    assert data["totals"]["templates"] == 12
    assert len(data["unreachable_auto"]["profiles"]) == 8


def test_asr_without_a_transcriber_is_blocked_with_guidance(tmp_path):
    root, spec = project(tmp_path, transcript_source="asr")
    data = json.loads(spec.read_text())
    data.pop("transcript")
    spec.write_text(json.dumps(data), encoding="utf-8")
    request = CaptionOnlyRequest.model_validate_json(json.dumps(data))
    with pytest.raises(ContractError) as error:
        cues_for(request, root, transcriber="no-such-whisper", language="ko", fps=24)
    assert error.value.stage == "caption_only"
    assert "whisper" in error.value.detail


def test_asr_requests_word_timestamps_from_whisper(tmp_path):
    """단어 타이밍 없이 호출하면 긴 세그먼트가 모두 거부된다(실측: 18초 한국어 내레이션)."""
    root, spec = project(tmp_path, transcript_source="asr")
    data = json.loads(spec.read_text())
    data.pop("transcript")
    request = CaptionOnlyRequest.model_validate_json(json.dumps(data))
    argv_log = tmp_path / "argv.txt"
    fake = tmp_path / "fake-whisper"
    fake.write_text(
        "#!/usr/bin/env python3\n"
        "import sys, json, pathlib\n"
        f"pathlib.Path({str(argv_log)!r}).write_text(' '.join(sys.argv[1:]))\n"
        "out = pathlib.Path(sys.argv[sys.argv.index('--output_dir') + 1])\n"
        "words = [{'word': 'a', 'start': 0.1, 'end': 0.4}, {'word': 'b', 'start': 0.5, 'end': 0.9}]\n"
        "(out / 'x.json').write_text(json.dumps({'segments': [{'id': 0, 'words': words}]}))\n",
        encoding="utf-8")
    fake.chmod(0o755)
    cues = cues_for(request, root, transcriber=str(fake), language="ko", fps=24)
    argv = argv_log.read_text().split()
    assert argv[argv.index("--word_timestamps") + 1] == "True"
    assert cues["pages"]


def _media(path, duration):
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-y", "-f", "lavfi", "-i",
                    f"color=c=0x202028:s=270x480:d={duration}:r=24", "-f", "lavfi", "-i",
                    f"sine=frequency=440:duration={duration}", "-shortest", "-c:v", "libx264",
                    "-c:a", "aac", str(path)], check=True)
