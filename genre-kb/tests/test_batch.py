import json, stat
from pathlib import Path
import pytest
import annotate_batch as ab


def make_windows(tmp_path, vid="v1", shots=(3, 2)):
    d = tmp_path / "w"; d.mkdir()
    meta = {"vid": vid, "video": "x.mp4", "windows": [
        {"w": i, "sheet": str(tmp_path / f"{vid}_w{i}.jpg"), "shots": [{"start": 0, "end": 1}] * n} for i, n in enumerate(shots)]}
    f = d / f"{vid}.windows.json"; f.write_text(json.dumps(meta)); return f


def test_plan_and_dry_run(tmp_path):
    f = make_windows(tmp_path)
    jobs = ab.plan([f], tmp_path / "jobs", tmp_path / "res")
    assert [j["n_shots"] for j in jobs] == [3, 2] and "총 3줄" in jobs[0]["prompt"] and "#META" in jobs[0]["prompt"] and "#META" not in jobs[1]["prompt"] and "카메라 움직임은 판독하지 않는다" in jobs[0]["prompt"]
    rep = ab.dry_run(ab.load_jobs(tmp_path / "jobs"))
    assert rep["sheets"] == 2 and rep["shots"] == 5 and "금액은 계산하지 않음" in rep["note"]


def test_run_refuses_without_approval(tmp_path):
    jobs = ab.plan([make_windows(tmp_path)], tmp_path / "jobs", tmp_path / "res")
    with pytest.raises(PermissionError):
        ab.run(jobs, ["echo"], approve=False, limit=None)
    assert not list((tmp_path / "res").glob("*"))      # 아무 것도 실행되지 않음


def fake_runner(tmp_path, body):
    p = tmp_path / "runner.sh"
    p.write_text("#!/bin/bash\n" + body); p.chmod(p.stat().st_mode | stat.S_IEXEC); return [str(p)]


def test_run_validate_and_retry(tmp_path):
    jobs = ab.plan([make_windows(tmp_path)], tmp_path / "jobs", tmp_path / "res")
    # 첫 시트는 3줄 정상, 둘째 시트는 일부러 1줄만 → 재시도 대상
    good3 = "printf '#META ai yes 테스트\\n01 C e L w 1 n 0\\n02 W e H n 2 x c\\n03 M e M n 1 s 0\\n'"
    runner = fake_runner(tmp_path, f'case "$1" in *"총 3줄"*) {good3};; *) printf "01 C e L w 1 n 0\\n";; esac')
    r = ab.run(jobs, runner, approve=True, limit=None)
    assert r["done"] == 2 and r["failed"] == 0
    rep = ab.validate(ab.load_jobs(tmp_path / "jobs"))
    assert rep["ok"] == 1 and rep["retry"] == ["v1_w1"]
    # 재실행은 이미 끝난 작업을 건너뛴다
    again = ab.run(jobs, runner, approve=True, limit=None)
    assert again["skipped"] == 2


def test_cli_run_exit_code_3_without_approval(tmp_path, capsys):
    ab.plan([make_windows(tmp_path)], tmp_path / "jobs", tmp_path / "res")
    assert ab.main(["run", "--jobs", str(tmp_path / "jobs")]) == 3


def test_meta_line_required_for_first_window_and_validated(tmp_path):
    jobs = ab.plan([make_windows(tmp_path)], tmp_path / "jobs", tmp_path / "res", genres={"v1": "호러"})
    assert jobs[0]["need_meta"] and not jobs[1]["need_meta"] and "'호러' 장르" in jobs[0]["prompt"]
    res = tmp_path / "res"; res.mkdir()
    body = "01 C e L w 1 n 0\n02 W e H n 2 x c\n03 M e M n 1 s 0\n"
    (res / "v1_w0.txt").write_text(body)                                   # META 없음 → 오류
    (res / "v1_w1.txt").write_text("01 C e L w 1 n 0\n02 W e H n 2 x c\n")  # w1은 META 불필요
    rep = ab.validate(ab.load_jobs(tmp_path / "jobs"))
    assert rep["retry"] == ["v1_w0"] and "META" in rep["invalid"][0]["error"]
    (res / "v1_w0.txt").write_text("#META human partial 사무실은 일부\n" + body)
    assert ab.validate(ab.load_jobs(tmp_path / "jobs"))["retry"] == []
    (res / "v1_w0.txt").write_text("#META robot yes\n" + body)             # 잘못된 값
    assert ab.validate(ab.load_jobs(tmp_path / "jobs"))["retry"] == ["v1_w0"]


def test_meta_key_value_form_is_accepted_but_garbage_is_not():
    from ann_schema import parse_result, SchemaError
    body = "01 C e L w 1 n 0\n"
    meta, _ = parse_result("#META ai fit=partial 메모 있음\n" + body, 1, need_meta=True)
    assert meta == {"origin": "ai", "fit": "partial", "note": "메모 있음"}
    meta, _ = parse_result("#META origin=human fit=no\n" + body, 1, need_meta=True)
    assert (meta["origin"], meta["fit"]) == ("human", "no")
    with pytest.raises(SchemaError):
        parse_result("#META ai fit=maybe\n" + body, 1, need_meta=True)


def test_only_overwrites_invalid_results_and_nothing_else(tmp_path):
    jobs = ab.plan([make_windows(tmp_path)], tmp_path / "jobs", tmp_path / "res")
    res = tmp_path / "res"; res.mkdir()
    (res / "v1_w0.txt").write_text("깨진 결과")
    (res / "v1_w1.txt").write_text("01 C e L w 1 n 0\n02 W e H n 2 x c\n")       # 정상
    runner = fake_runner(tmp_path, "printf '#META ai yes\\n01 C e L w 1 n 0\\n02 W e H n 2 x c\\n03 M e M n 1 s 0\\n'")
    r = ab.run(jobs, runner, approve=True, limit=None, only=["v1_w0"])
    assert r == {"done": 1, "failed": 0, "skipped": 0}
    assert ab.validate(ab.load_jobs(tmp_path / "jobs"))["retry"] == []
    with pytest.raises(PermissionError):
        ab.run(jobs, runner, approve=False, limit=None, only=["v1_w0"])
