"""gemflow music routing (DES-38): one provider, no auto-approval, no blind resubmission, no fake 'listened'."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "video-preproduction-skills" / "scripts")]

from cp2.ledger import Ledger  # noqa: E402
from music_prompt import render_gemflow_prompt  # noqa: E402
from music_route import (  # noqa: E402
    ACTIONS, RouteError, approve_plan, check_plan, classify, main, plan_sha256, prepare_call, record_result, set_duration,
)


def brief(**override):
    data = dict(
        mus_id="MUS-01@v1", role="under_dialogue", target_duration_s=dict(value=None, source="post:picture_lock"),
        spec=dict(function="hold a restrained unease under a quiet argument", genre="sparse chamber underscore",
                  instruments=["upright piano", "low string pad"], tempo_bpm=[60, 68], key_mode_hint=None,
                  dynamics="warm and restrained", ending="clean_tail",
                  density_curve=[dict(t=0.0, level=1), dict(t=20.0, level=3), dict(t=30.0, level=1)]),
        dialogue_overlap=[dict(cut="S01-C02", intent="duck under speech")], vocal="none", exclusions=["vocals"],
        mood_refs=[], extra_direction="", edit_plan=dict(strategy="trim_and_fade", loop_region_required=False),
        providers=dict(gemflow=dict(prompt="", clip=False, via=None)), rights_basis="UNVERIFIED", none_reason=None)
    data.update(override)
    data["providers"]["gemflow"]["prompt"] = render_gemflow_prompt(data)
    return data


@pytest.fixture
def project(tmp_path):
    book = Ledger.load(tmp_path)
    mus = tmp_path / "MUS-01.md"
    mus.write_text("# music design\n", encoding="utf-8")
    book.register("MUS-01", mus, 1, [])
    (tmp_path / "06_prompt").mkdir()
    path = tmp_path / "06_prompt" / "MPR-01.map.json"
    path.write_text(json.dumps(brief()), encoding="utf-8")
    set_duration(path, 32.0, "PL-1")
    return tmp_path


def mpr_path(project):
    return project / "06_prompt" / "MPR-01.map.json"


def result(**kw):
    base = dict(job_id="job-abc12345", status="succeeded", exit_code=0, files=[], route="gemini_web:main", detail="", approval=None)
    return {**base, **kw}


@pytest.mark.parametrize("payload,action", [
    (dict(status="succeeded", files=["/x/a.mp3"]), "audition"),
    (dict(status="succeeded", files=[]), "stop"),
    (dict(status="running", job_id="j1"), "wait"),
    (dict(status="queued", job_id="j1"), "wait"),
    (dict(status="needs_approval", approval=dict(model="lyria", usd_high=0.08)), "ask_user"),
    (dict(status="held", exit_code=21), "blocked_return_mpr"),
    (dict(status="failed", exit_code=3), "stop"),
    (dict(status="failed", exit_code=10), "stop"),
    (dict(status="failed", exit_code=23), "stop"),
    (dict(status="failed", exit_code=30), "stop"),
    (dict(status="failed", exit_code=40), "stop"),
    (dict(status="rejected", exit_code=2), "stop"),
    (dict(status="mystery"), "stop"),
    ({}, "stop"),
])
def test_classification_table(payload, action):
    decision = classify(payload)
    assert decision["action"] == action and decision["action"] in ACTIONS and decision["reason"]


def test_there_is_no_resubmit_action():
    assert "resubmit" not in ACTIONS and "approve" not in ACTIONS


def test_running_job_keeps_its_job_id_so_it_is_polled_not_resubmitted():
    assert classify(dict(status="running", job_id="j1"))["job_id"] == "j1"


def test_ask_user_carries_what_the_user_must_be_shown():
    decision = classify(dict(status="needs_approval", approval=dict(model="lyria", usd_high=0.08)))
    assert decision["show_user"] == dict(model="lyria", usd_high=0.08)


def test_plan_hash_changes_when_a_brief_changes(project):
    before = plan_sha256(project)
    data = json.loads(mpr_path(project).read_text())
    data["spec"]["dynamics"] = "bright"
    data["providers"]["gemflow"]["prompt"] = render_gemflow_prompt(data)
    mpr_path(project).write_text(json.dumps(data), encoding="utf-8")
    assert plan_sha256(project) != before


def test_prepare_needs_an_ap_mus_approval(project):
    with pytest.raises(RouteError, match="AP-MUS"):
        prepare_call(project, mpr_path(project))


def test_prepare_writes_the_exact_gemflow_call(project):
    approve_plan(project, "OK, use gemflow for the cue music")
    packet = prepare_call(project, mpr_path(project))
    saved = json.loads((project / "music" / "MUS-01.call.json").read_text())
    assert saved == packet
    assert packet["tool"] == "mcp__gemflow__gemflow_music"
    assert packet["arguments"] == dict(prompt=json.loads(mpr_path(project).read_text())["providers"]["gemflow"]["prompt"],
                                       clip=False)
    assert packet["target_duration_s"] == 32.0 and "approval_note" in packet


def test_prepare_is_idempotent_so_a_retry_cannot_create_a_second_job(project):
    approve_plan(project, "go")
    first = prepare_call(project, mpr_path(project))
    assert prepare_call(project, mpr_path(project)) == first


def test_approval_goes_stale_when_the_brief_changes(project):
    approve_plan(project, "go")
    data = json.loads(mpr_path(project).read_text())
    data["spec"]["genre"] = "sparse solo piano"
    data["providers"]["gemflow"]["prompt"] = render_gemflow_prompt(data)
    mpr_path(project).write_text(json.dumps(data), encoding="utf-8")
    assert check_plan(project)["ok"] is False
    with pytest.raises(RouteError, match="AP-MUS"):
        prepare_call(project, mpr_path(project))


def test_approval_needs_the_users_own_words(project):
    with pytest.raises(RouteError, match="statement"):
        approve_plan(project, "   ")


def test_prepare_blocks_a_brief_that_fails_lint(project):
    data = json.loads(mpr_path(project).read_text())
    data["providers"]["gemflow"]["prompt"] += " Make it epic."
    mpr_path(project).write_text(json.dumps(data), encoding="utf-8")
    approve_plan(project, "go")
    with pytest.raises(RouteError, match="M10"):
        prepare_call(project, mpr_path(project))


def test_prepare_needs_the_picture_lock_length(project):
    data = json.loads(mpr_path(project).read_text())
    data["target_duration_s"] = dict(value=None, source="post:picture_lock")
    mpr_path(project).write_text(json.dumps(data), encoding="utf-8")
    approve_plan(project, "go")
    with pytest.raises(RouteError, match="M11"):
        prepare_call(project, mpr_path(project))


def test_no_music_needed_means_no_call(project):
    path = project / "06_prompt" / "MPR-02.map.json"
    path.write_text(json.dumps(dict(mus_id="MUS-02@v1", none_reason="requested: no background music")), encoding="utf-8")
    approve_plan(project, "go")
    with pytest.raises(RouteError, match="not needed"):
        prepare_call(project, path)


def test_a_project_without_that_music_cue_cannot_generate_it(project):
    data = json.loads(mpr_path(project).read_text())
    data["mus_id"] = "MUS-07@v1"
    data["providers"]["gemflow"]["prompt"] = render_gemflow_prompt(data)
    other = project / "06_prompt" / "MPR-07.map.json"
    other.write_text(json.dumps(data), encoding="utf-8")
    set_duration(other, 30.0, "PL-1")
    approve_plan(project, "go")
    with pytest.raises(RouteError, match="MUS-07"):
        prepare_call(project, other)


def test_record_keeps_a_project_local_copy_with_the_measured_hash(project, tmp_path_factory):
    outdir = tmp_path_factory.mktemp("gemflow-output")
    song = outdir / "song.mp3"
    song.write_bytes(b"ID3-fake-audio-bytes")
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    saved = record_result(project, "MUS-01", result(files=[str(song)]), listened=False)
    entry = saved["files"][0]
    assert entry["sha256"] == hashlib.sha256(b"ID3-fake-audio-bytes").hexdigest()
    assert (project / entry["project_path"]).read_bytes() == b"ID3-fake-audio-bytes"
    assert saved["ok"] is True and saved["listened"] is False and saved["next"] == "listen before CueSheet"
    assert json.loads((project / "music" / "MUS-01.result.json").read_text()) == saved


def test_record_never_claims_listening_unless_told(project, tmp_path_factory):
    song = tmp_path_factory.mktemp("o") / "s.mp3"
    song.write_bytes(b"x")
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    assert record_result(project, "MUS-01", result(files=[str(song)]), listened=True)["listened"] is True


def test_record_refuses_a_success_whose_file_is_missing(project):
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    with pytest.raises(RouteError, match="file"):
        record_result(project, "MUS-01", result(files=["/nonexistent/song.mp3"]), listened=False)


def test_record_keeps_a_held_job_without_marking_it_ok(project):
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    saved = record_result(project, "MUS-01", dict(job_id="j9", status="held", exit_code=21, files=[], detail="subscription exhausted"),
                          listened=False)
    assert saved["ok"] is False and saved["decision"]["action"] == "blocked_return_mpr"


def test_record_needs_a_prepared_call(project):
    with pytest.raises(RouteError, match="call"):
        record_result(project, "MUS-01", result(), listened=False)


def test_cli_roundtrip(project, capsys):
    assert main(["plan-hash", "--project", str(project)]) == 0
    assert main(["prepare", "--project", str(project), "--map", str(mpr_path(project))]) == 2     # not approved yet
    assert main(["approve", "--project", str(project), "--statement", "ok"]) == 0
    assert main(["prepare", "--project", str(project), "--map", str(mpr_path(project))]) == 0
    payload = copy.deepcopy(dict(status="held", exit_code=21, job_id="j", files=[]))
    path = project / "r.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert main(["classify", "--result", str(path)]) == 0
    capsys.readouterr()


def test_classifies_the_real_gemflow_result_shape():
    # Captured from `gemflow show <job> --json` (an image job, 2026-12-05; no music job existed yet):
    # the router must read the real keys, not the ones a design doc imagined.
    real = {"job_id": "243d48f2b7e345a28e7c567a00252ce2", "status": "succeeded", "exit_code": 0,
            "files": ["/home/declan/gemflow-output/image/2026-12-05/20261205-071426_243d48f2_gemini_web.jpeg"],
            "text": "", "route": "gemini_web:declan", "detail": "", "approval": None,
            "attempts": [{"route": "gemini_web:declan", "outcome": "Success", "detail": "", "at": "2026-12-04T22:14:26+00:00"}]}
    assert classify(real)["action"] == "audition"


def test_cli_set_duration_fills_the_picture_lock_length(project, capsys):
    data = json.loads(mpr_path(project).read_text())
    data["target_duration_s"] = dict(value=None, source="post:picture_lock")
    mpr_path(project).write_text(json.dumps(data), encoding="utf-8")
    assert main(["set-duration", "--map", str(mpr_path(project)), "--seconds", "41.5", "--ref", "PL-2"]) == 0
    assert json.loads(mpr_path(project).read_text())["target_duration_s"] == {"value": 41.5, "source": "post:picture_lock:PL-2"}
    assert main(["set-duration", "--map", str(mpr_path(project)), "--seconds", "0", "--ref", "PL-2"]) == 2
    capsys.readouterr()


# Captured from real gemflow music jobs (`gemflow show <job> --json`, 2026-12-05 history of 5 music jobs).
REAL_MUSIC_OK = {"job_id": "95cb2f3d33f74ef59cd1c960900ace36", "status": "succeeded", "exit_code": 0,
                 "files": ["/home/declan/gemflow-output/music/2026-12-05/20261205-030017_95cb2f3d_gemini_web.mp3"],
                 "route": "gemini_web:declan", "detail": "", "approval": None}
REAL_HELD = {"job_id": "bed5300ac2d644eda23bdc8c7023341f", "status": "held", "exit_code": 21, "files": [], "route": None,
             "detail": "구독 경로 소진, API 사용 불가: GEMINI_API_KEY 없음 (환경변수 또는 ~/.config/gemflow/.env) | ", "approval": None}
REAL_DRIFT = {"job_id": "c0ad1d5b8a6549eab9df2af0524cabb8", "status": "failed", "exit_code": 23, "files": [], "route": "gemini_web:declan",
              "detail": "gemini_web:declan: 생성 결과 없이 응답이 끝남: Gemini의 응답\n\n현재 오디오 파일을 직접 생성하는 기능을 사용할 수 없어 "
                        "30초 음원을 바로 만들어 드리지 못합니다.", "approval": None}


def test_real_music_success_is_an_audition():
    assert classify(REAL_MUSIC_OK)["action"] == "audition"


def test_real_held_job_keeps_gemflows_own_reason():
    decision = classify(REAL_HELD)
    assert decision["action"] == "blocked_return_mpr" and "GEMINI_API_KEY" in decision["detail"]


def test_real_ui_drift_stops_with_the_providers_words_and_names_the_sanctioned_retry():
    decision = classify(REAL_DRIFT)
    assert decision["action"] == "stop" and "오디오 파일을 직접 생성" in decision["detail"]
    assert decision["retry_via"] == "mcp__gemflow__gemflow_retry"      # same job, no duplicate; the user decides
    assert decision["job_id"] == REAL_DRIFT["job_id"]


@pytest.mark.parametrize("code,retry", [(23, True), (40, True), (3, False), (10, False), (30, False)])
def test_only_drift_and_transient_errors_offer_the_gemflow_retry(code, retry):
    decision = classify(dict(status="failed", exit_code=code, job_id="j", files=[], detail="x"))
    assert ("retry_via" in decision) is retry and decision["action"] == "stop"


def test_long_provider_text_is_truncated_in_the_decision():
    decision = classify(dict(status="failed", exit_code=40, job_id="j", files=[], detail="x" * 5000))
    assert len(decision["detail"]) <= 300


# ---- measurements: the smoke run (2026-12-05) returned a 31.2s, -11.2 LUFS, +2.8 dBFS-peak mp3 for an 8s "gentle stinger"
import shutil  # noqa: E402
import subprocess  # noqa: E402

from music_route import measure_audio  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not installed")

REAL_STINGER_REQUEST_OK = {
    "job_id": "d3dca8753469493da6362c6f31e760d8", "status": "succeeded", "exit_code": 0,
    "files": ["/home/declan/gemflow-output/music/2026-12-05/20261205-130704_d3dca875_gemini_web.mp3"],
    "text": "요청하신 분위기의 30초 미니멀 앰비언트 트랙이 생성되었습니다. 지금 바로 재생해서 들어보실 수 있습니다.\n\n0:00 / 0:31",
    "route": "gemini_web:declan", "detail": "", "approval": None,
    "attempts": [{"route": "gemini_web:declan", "outcome": "Success", "detail": "", "at": "2026-12-05T04:07:04+00:00"}]}


def test_real_stinger_request_result_is_an_audition():
    assert classify(REAL_STINGER_REQUEST_OK)["action"] == "audition"


def tone(path, *, seconds=2.0, gain=0.5, pad=0.0):
    # ffmpeg's sine source peaks at 1/8 (-18.06 dBFS); gain scales from there: 0.5 -> -24.1, 8 -> 0, 16 -> +6.0 dBFS
    af = f"volume={gain}" + (f",apad=pad_dur={pad}" if pad else "")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                    "-af", af, "-c:a", "pcm_f32le", str(path)], check=True)
    return path


@needs_ffmpeg
def test_measure_reports_length_loudness_peak_and_trailing_silence(tmp_path):
    got = measure_audio(tone(tmp_path / "a.wav", seconds=1.0, gain=0.5, pad=1.0))
    assert got["measured"] is True
    assert got["duration_s"] == pytest.approx(2.0, abs=0.1) and got["sample_rate"] == 44100
    assert got["true_peak_dbfs"] == pytest.approx(-24.1, abs=0.7)
    assert got["trailing_silence_s"] == pytest.approx(1.0, abs=0.15) and got["leading_silence_s"] == pytest.approx(0.0, abs=0.1)
    assert isinstance(got["integrated_lufs"], float)


@needs_ffmpeg
def test_measure_never_crashes_on_a_file_it_cannot_read(tmp_path):
    bad = tmp_path / "bad.mp3"
    bad.write_bytes(b"not audio")
    got = measure_audio(bad)
    assert got["measured"] is False and got["reason"]


@needs_ffmpeg
def test_record_stores_the_measurement_and_warns_about_what_post_must_fix(project, tmp_path_factory):
    loud = tone(tmp_path_factory.mktemp("o") / "loud.wav", seconds=3.0, gain=16.0)      # +6 dBFS peak, 3s vs a 32s target
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    saved = record_result(project, "MUS-01", result(files=[str(loud)]), listened=False)
    measured = saved["files"][0]["measurement"]
    assert measured["measured"] is True and measured["true_peak_dbfs"] > 0
    assert saved["target_duration_s"] == 32.0 and saved["files"][0]["duration_delta_s"] == pytest.approx(-29.0, abs=0.3)
    joined = " | ".join(saved["warnings"])
    assert "true peak" in joined and "duration" in joined
    assert saved["ok"] is True and saved["listened"] is False                              # warnings never fake or block success


@needs_ffmpeg
def test_a_clean_take_of_the_right_length_has_no_warnings(project, tmp_path_factory):
    good = tone(tmp_path_factory.mktemp("o") / "ok.wav", seconds=32.0, gain=0.3)
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    assert record_result(project, "MUS-01", result(files=[str(good)]), listened=False)["warnings"] == []


@needs_ffmpeg
def test_record_keeps_the_models_own_description_of_what_it_made(project, tmp_path_factory):
    # The provider's reply is the only record of what it thinks it produced (the smoke run's said
    # "30초 미니멀 앰비언트 트랙" for a request that asked for a short stinger): keep it next to the file.
    song = tone(tmp_path_factory.mktemp("o") / "t.wav", seconds=32.0, gain=0.3)
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    saved = record_result(project, "MUS-01", result(files=[str(song)], text="요청하신 30초 트랙을 만들었습니다.\n\n0:00 / 0:31"),
                          listened=False)
    assert saved["provider_text"] == "요청하신 30초 트랙을 만들었습니다.\n\n0:00 / 0:31"


def test_provider_text_is_optional_and_bounded(project, tmp_path_factory):
    song = tmp_path_factory.mktemp("o") / "s.mp3"
    song.write_bytes(b"x")
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    assert record_result(project, "MUS-01", result(files=[str(song)]), listened=False)["provider_text"] is None
    long = record_result(project, "MUS-01", result(files=[str(song)], text="y" * 5000), listened=False)
    assert len(long["provider_text"]) == 500


def test_a_failed_job_keeps_the_providers_reply_too(project):
    approve_plan(project, "go")
    prepare_call(project, mpr_path(project))
    saved = record_result(project, "MUS-01", dict(job_id="j", status="failed", exit_code=23, files=[],
                                                  text="오디오를 생성할 수 없습니다", detail="x"), listened=False)
    assert saved["provider_text"] == "오디오를 생성할 수 없습니다" and saved["ok"] is False
