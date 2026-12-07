# 작업지시서 — DES-44 범용 제작과정 계측 및 메이킹 콘텐츠화 구현

- **근거 설계서**: [44-production-journal-and-makingof-contract.md](../../video-preproduction-skills/docs/design/44-production-journal-and-makingof-contract.md) (`DES-44`)
- **작성일**: 2026-12-07
- **목표**: `video-skills`의 모든 프로젝트에서 `production-journal.jsonl`, `makingof-manifest.json`, `09_makingof/makingof-final.mp4`를 하드코딩 없이 자동 생성·검증.

## 배치 작업 목록 (100% 완수 기준)

| ID | 작업 | 대상 파일 | 완료 기준 (Verification) |
|---|---|---|---|
| **T1** | 범용 계측·수집기 구현 | `scripts/production_journal.py` | `--project <ROOT>` 실행 시 `ledger.json` + 표준 폴더(`00_brief`~`08_final`) + `genlog*.jsonl` + `02_qa/QAR-*.md` + `07_post/`를 스캔하여 `production-journal.jsonl`과 `makingof-manifest.json` 생성 (`--quiet` 지원, exit 0) |
| **T2** | 파이프라인 훅 연동 | `scripts/stage_hook.py` | `stage_bridge.py` 실행 후 `production_journal.py --project <ROOT> --quiet` 비차단(exit 0) 자동 호출 |
| **T3** | 데이터 기반 렌더러 구현 | `scripts/render_makingof.py` | `makingof-manifest.json`만 읽어 60s 1080×1920 24fps 메이킹 영상 렌더링 (`--project <ROOT>`, `--test`, `--out`, 무나레이션 BGM 기본 지원 및 선택형 `--narration-dir`/`--with-narration` 지원) |
| **T4** | `dangun-01` 회귀 검증 | `~/video-skills-workspace/25_그림동화/dangun-01` | `production_journal.py` + `stage_hook.py` + `render_makingof.py --project ...` 실제 실행, `ffprobe` 60.0s·1080×1920·오디오 스트림 검증 |
| **T5** | 문서 연결 및 작업일지 기록 | `video-skills/SKILL.md`, `~/brain/06_Agents/` | `SKILL.md`에 선택형 메이킹 산출물(`DES-44`, `render_makingof.py`) 경로 안내 추가, Second Brain 세션 로그 기록 |
