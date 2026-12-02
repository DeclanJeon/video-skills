#!/usr/bin/env python3
"""시트 판독 배치: plan → (dry-run) → run(승인 필요) → validate

- plan     : *.windows.json → jobs/<job_id>.json (프롬프트·이미지 경로·기대 샷 수)
- dry-run  : 규모 추정(시트 수·이미지 토큰 추정). 금액은 계산하지 않는다(단가는 실행 시점 확인).
- run      : 실행기 호출. `--approve-external` 없으면 거부. 기본 실행기는 Claude Code 헤드리스.
- validate : results/*.txt를 스키마로 검증, 누락·오류 목록을 retry.json으로 저장.
모델은 이 스크립트가 직접 부르지 않는다: `run`은 외부 실행기 명령을 서브프로세스로 호출할 뿐이다.
"""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ann_schema import SchemaError, parse_result  # noqa: E402

DEFAULT_MODEL = "claude-sonnet-5-5"
SHEET_PX = (1920, 900)

PROMPT = """너는 영상 샷 판독자다. 첨부 이미지는 샷 시트다. 칸 하나가 샷 1개이고, 칸 안의 프레임 3장은 왼쪽부터 시작·중간·끝이다. 칸 위 노란 글씨의 #번호가 샷 번호다.
샷마다 한 줄씩, 아래 형식으로만 출력한다(설명·머리말·코드펜스 금지). 총 {n}줄, 번호 1~{n} 순서.

형식: 번호 크기 앵글 조도 색온도 얼굴수 표정 자막 [플래그]
크기: E극클로즈업 C클로즈업 M미디엄클로즈업 S미디엄 W와이드 X극와이드 I인서트 O어깨너머 P시점
앵글: e눈높이 h하이 l로우 o오버헤드 d더치
조도: H하이키 L저조도 M혼합   색온도: w따뜻 c차가움 n중립
얼굴수: 0~3(3은 3명 이상)   표정: n무표정 s미소 c울음 a분노 k놀람 f공포 t경멸 x얼굴없음
자막: c대사자막 t타이틀/로고 u화면UI b말풍선 0없음(방송사·채널 워터마크는 0)
플래그(없으면 생략, 여러 개면 붙여 쓴다): F직전 샷의 연속인 거짓 분할 · M시작/중간/끝 프레임이 서로 다른 장면(놓친 컷 의심) · O채널 홍보·밈 같은 비서사 군더더기
모르면 추측하지 말고 가장 중립인 값(표정 n, 크기는 보이는 대로)을 쓰되 확신 없는 샷에는 플래그를 달지 말고 그대로 둔다. 이미지에 없는 것을 지어내지 않는다.
카메라 움직임은 판독하지 않는다.

{meta_rule}시트 이미지: {sheet}
"""

META_RULE = """이 시트는 영상의 첫 구간이다. 샷 줄 앞에 메타 줄을 정확히 한 줄 추가한다(그래서 총 {n}+1줄):
#META <origin> <fit> [메모]
예: #META ai partial 앞쪽은 사무실, 뒤쪽은 해변(키=값 형태·따옴표 없이 값만 쓴다)
origin: ai(AI 생성으로 보임: 질감·물리 불가능·얼굴 일관성) / human(실제 촬영·방송 영상) / unsure
fit: 이 영상이 '{genre}' 장르(배경·소재)가 맞으면 yes, 일부만 맞으면 partial, 아니면 no
제목·채널 표기는 근거가 아니다. 이미지에 보이는 것만 근거로 판단한다.

"""


def plan(windows_files: list[Path], jobs_dir: Path, results_dir: Path, genres: dict | None = None) -> list[dict]:
    jobs_dir.mkdir(parents=True, exist_ok=True)
    jobs = []
    for wf in windows_files:
        meta = json.loads(wf.read_text(encoding="utf-8"))
        for w in meta["windows"]:
            jid = f"{meta['vid']}_w{w['w']}"
            first = w["w"] == 0
            genre = (genres or {}).get(meta["vid"], meta.get("genre", "해당"))
            rule = META_RULE.format(n=len(w["shots"]), genre=genre) if first else ""
            job = {"job_id": jid, "vid": meta["vid"], "w": w["w"], "sheet": w["sheet"], "n_shots": len(w["shots"]),
                   "need_meta": first, "genre": genre,
                   "prompt": PROMPT.format(n=len(w["shots"]), sheet=w["sheet"], meta_rule=rule),
                   "result": str(results_dir / f"{jid}.txt")}
            (jobs_dir / f"{jid}.json").write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
            jobs.append(job)
    return jobs


def load_jobs(jobs_dir: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(jobs_dir.glob("*.json"))]


def dry_run(jobs: list[dict]) -> dict:
    img_tokens = SHEET_PX[0] * SHEET_PX[1] // 750          # 이미지 토큰 대략식(실행 시점 문서로 재확인)
    prompt_tokens = 700
    out_tokens = [12 * j["n_shots"] for j in jobs]
    return {"sheets": len(jobs), "shots": sum(j["n_shots"] for j in jobs),
            "est_input_tokens": len(jobs) * (img_tokens + prompt_tokens),
            "est_output_tokens": sum(out_tokens), "note": "금액은 계산하지 않음. 단가는 실행 시점에 확인.",
            "external_transmission": f"{len(jobs)}장의 시트 이미지가 모델 제공자에게 전송됨"}


def default_runner(model: str, max_budget: float | None) -> list[str]:
    cmd = ["claude", "-p", "--model", model, "--allowedTools", "Read", "--output-format", "text"]
    if max_budget is not None:
        cmd += ["--max-budget-usd", str(max_budget)]
    return cmd


def run(jobs: list[dict], runner: list[str], approve: bool, limit: int | None, timeout: int = 300,
        skip_done: bool = True, only: list[str] | None = None) -> dict:
    if not approve:
        raise PermissionError("외부 모델 호출은 --approve-external 이 필요하다(비용·이미지 전송).")
    if only is not None:
        jobs = [j for j in jobs if j["job_id"] in set(only)]
        skip_done = False                       # 재시도: 기존(오류) 결과를 덮어쓴다
    done = failed = skipped = 0
    for j in jobs[:limit] if limit else jobs:
        out = Path(j["result"])
        if skip_done and out.exists() and out.stat().st_size > 0:
            skipped += 1
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(runner + [j["prompt"]], capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            failed += 1
            Path(str(out) + ".err").write_text(r.stderr, encoding="utf-8")
            continue
        out.write_text(r.stdout, encoding="utf-8")
        done += 1
    return {"done": done, "failed": failed, "skipped": skipped}


def validate(jobs: list[dict]) -> dict:
    ok, bad, missing = [], [], []
    for j in jobs:
        p = Path(j["result"])
        if not p.exists():
            missing.append(j["job_id"]); continue
        try:
            parse_result(p.read_text(encoding="utf-8"), expected=j["n_shots"], need_meta=j.get("need_meta", False)); ok.append(j["job_id"])
        except SchemaError as e:
            bad.append({"job_id": j["job_id"], "error": str(e)})
    return {"ok": len(ok), "invalid": bad, "missing": missing, "retry": [b["job_id"] for b in bad] + missing}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("windows", nargs="+"); p.add_argument("--jobs", required=True); p.add_argument("--results", required=True)
    for name in ("dry-run", "run", "validate"):
        q = sub.add_parser(name); q.add_argument("--jobs", required=True)
        if name == "run":
            q.add_argument("--approve-external", action="store_true"); q.add_argument("--limit", type=int)
            q.add_argument("--model", default=DEFAULT_MODEL); q.add_argument("--max-budget-usd", type=float)
            q.add_argument("--runner", nargs="+", help="실행기 명령(프롬프트가 마지막 인자로 붙는다)")
            q.add_argument("--only", help="job_id 목록 JSON 파일(validate --retry-out 결과). 이 작업만 덮어써서 재실행")
        if name == "validate":
            q.add_argument("--retry-out")
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        jobs = plan([Path(w) for w in a.windows], Path(a.jobs), Path(a.results)); print(json.dumps({"jobs": len(jobs)})); return 0
    jobs = load_jobs(Path(a.jobs))
    if a.cmd == "dry-run":
        print(json.dumps(dry_run(jobs), ensure_ascii=False, indent=1)); return 0
    if a.cmd == "run":
        runner = a.runner or default_runner(a.model, a.max_budget_usd)
        try:
            only = json.loads(Path(a.only).read_text(encoding="utf-8")) if a.only else None
            print(json.dumps(run(jobs, runner, a.approve_external, a.limit, only=only))); return 0
        except PermissionError as e:
            print(f"거부: {e}", file=sys.stderr); return 3
    rep = validate(jobs)
    if a.retry_out:
        Path(a.retry_out).write_text(json.dumps(rep["retry"]), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return 0 if not rep["retry"] else 1


if __name__ == "__main__":
    sys.exit(main())
