# 44 — 범용 제작과정 계측 및 메이킹 콘텐츠화 계약

- 문서 ID: `DES-44` · 상태: `draft-r1` · 목표 스크립트: `scripts/production_journal.py`, `scripts/render_makingof.py` · 훅 연동: `scripts/stage_hook.py`

## 1. 문제와 목표

`dangun-01/09_makingof/` 프로토타입은 실제 로그와 산출물로 60초 메이킹 쇼츠(`makingof-final-v2.mp4`)를 만드는 데 성공했으나, 현재 코드는 아래 항목이 단일 프로젝트에 하드코딩되어 있다.

1. `production_journal.py`: `01_plan/`, `03_story/`, `04_boards/` 등 구형 폴더명 고정 → 실제 프로젝트의 `00_brief/`, `03_conti/`, `04_board/`, `02_qa/`, `06_prompt/`, `ledger.json` 누락.
2. `make_makingof.py`: `ROOT` 경로, 1단계 문서 카드, `GEN_SECS`, 3단계 QA 실패→수정 내역, 컷 수·자막 페이지·총 소요시간·사용 모델 배지가 코드에 직접 박혀 있음.

**목표:** `video-skills`로 제작하는 **모든 프로젝트**에서 별도 수작업 없이 다음 3종이 세트로 생산되도록 범용 계측·렌더 파이프라인을 구축한다.

- **본편 영상** (`08_final/*.mp4`)
- **제작과정 저널·매니페스트** (`production-journal.jsonl`, `makingof-manifest.json`)
- **60초 세로형 메이킹 쇼츠** (`09_makingof/makingof-final.mp4`) — 포트폴리오·크몽 상세페이지·SNS 홍보 자산

---

## 2. 3계층 아키텍처

```
[프로젝트 산출물 + ledger.json + genlog*.jsonl + 02_qa/ + 07_post/]
        │
        ▼ (Layer 1: 비침습 스캔 / stage_hook 자동 실행)
scripts/production_journal.py --project <ROOT>
        ├──▶ production-journal.jsonl   (시간순 전체 이벤트 원장)
        └──▶ makingof-manifest.json     (메이킹 영상·영업용 요약 계약)
        │
        ▼ (Layer 3: 데이터 기반 렌더러)
scripts/render_makingof.py --project <ROOT> [--with-narration]
        └──▶ 09_makingof/makingof-final.mp4 (1080×1920, 60s)
```

---

## 3. Layer 1 — 범용 계측·수집기 (`scripts/production_journal.py`)

### 3.1 입력 소스 (하드코딩 폴더명 제거)
1. **`ledger.json`**: `artifacts` 딕셔너리의 모든 등록 산출물(`status == "current"` 및 `superseded` 이력 포함) 경로와 mtime 수집.
2. **단계 디렉터리 동적 스캔**: `00_brief/`, `01_story/`, `02_bible/`, `02_qa/`, `03_conti/`, `04_board/`, `05_sheet/`, `06_prompt/`, `07_post/`, `08_final/` 내 주요 `.md`, `.yaml`, `.json`, `.png`, `.wav`, `.mp3`, `.mp4` 파일.
3. **생성 로그 (`05_sheet/genlog*.jsonl`)**:
   - `id`, `status`(`ok`/`fail`/`skip-exists`), `secs`, `account`, `out` 추출.
   - `stdout` 내 JSON 블록(`attempts[].route`, `attempts[].outcome`, `attempts[].detail`, `attempts[].at`) 파싱으로 실제 실패/재시도/차단 이력 보존.
4. **QA 리포트 (`02_qa/QAR-*.md` 및 `07_post/` 점검 로그)**:
   - 게이트 통과 횟수, 실패 후 수정/재측정 기록(예: F0 드리프트 수치, 자막 ASR 타이밍 거부·교정 로그 등) 파싱.

### 3.2 정직성 원칙 (No-Fabrication)
- 타임스탬프(`mtime` 또는 로그 `at`)가 없는 이벤트는 `ts`를 임의로 생성하지 않고 생략한다.
- 사용 모델(`models_used`)은 `genlog*.jsonl`의 `route`/메타데이터, `ledger.json`, `07_post/` 설정 등 **실제 실행 기록에 근거가 있는 것만** 포함한다(쿼터 초과 등으로 대체된 모델은 제외).

---

## 4. Layer 2 — 매니페스트 계약 (`makingof-manifest.json`)

렌더러와 외부 문서(크몽 상세페이지·SNS)가 공통으로 읽는 단일 요약 JSON.

```json
{
  "schema_version": 1,
  "project_id": "dangun-01",
  "title": "단군신화 60초 그림동화",
  "span_hours": 5.77,
  "first_ts": "2026-12-06T12:56:00",
  "last_ts": "2026-12-06T18:54:00",
  "docs": [
    {"id": "SCR", "label": "대본 SCR", "summary": "...", "hhmm": "14:17", "path": "01_story/SCR.md"}
  ],
  "refs": ["05_sheet/images/ref/REF-CHR-01.png"],
  "panels": [
    {"id": "S01-C01", "path": "05_sheet/images/panels/S01-C01.png", "epoch": 1796545000.0, "secs": 356.7}
  ],
  "gen_logs": [
    {"ts": "17:34:55", "id": "S03-C01", "status": "ok", "secs": 205.0}
  ],
  "qa_highlights": [
    {
      "title": "음성 일관성 검사",
      "before": "편차 40.7Hz — 기준 25Hz 초과",
      "fix": "이상치 3문장 미세 보정",
      "after": "재측정 20.4Hz",
      "status": "PASS"
    }
  ],
  "stats": {
    "cuts": 16,
    "caption_pages": 22,
    "gates_passed": 6,
    "failures_caught": 2
  },
  "models_used": ["Nano Banana 2.1", "Typecast Taebaek", "whisper", "ffmpeg"],
  "final_video": "08_final/dangun-01-final.mp4",
  "music_bed": "07_post/MUS-01.mp3",
  "narration_wav": "07_post/nar2/mix.wav"
}
```

---

## 5. Layer 3 — 데이터 기반 렌더러 (`scripts/render_makingof.py`)

`dangun-01/09_makingof/make_makingof.py`의 6씬 타임라인(60s, 1080×1920, 24fps)을 유지하되 모든 텍스트·이미지·수치를 `makingof-manifest.json`에서 읽도록 파라미터화한다.

| 씬 | 시간 | 데이터 바인딩 |
|---|---|---|
| Scene 1 (훅) | 0–4s | `manifest.final_video` 초반 4초 인셋 + "이 N초 영상, 어떻게 만들어졌을까" |
| Scene 2 (설계) | 4–14s | `manifest.docs` 최대 6개 카드 + `manifest.stats.cuts` 기반 그리드 |
| Scene 3 (생성) | 14–28s | `manifest.refs` + `manifest.panels` 시간순 팝업 + `manifest.gen_logs` 터미널 + 모델 칩 |
| Scene 4 (검수) | 28–40s | `manifest.qa_highlights` 최대 3개 카드 (FAIL→보정→PASS 애니메이션). 0건이면 게이트 통과 요약 카드로 폴백 |
| Scene 5 (조립) | 40–52s | `manifest.narration_wav` 파형 + `manifest.final_video` 자막 캡처 플립 + 렌더 게이지 |
| Scene 6 (결론) | 52–60s | `manifest.final_video` 클립 + `manifest.stats` 스탯 카드 + CTA + `manifest.models_used` |

### 5.1 오디오·나레이션 모드
- **기본 모드 (무나레이션 + BGM)**: `manifest.music_bed`만 믹스하여 추가 API 비용 0원으로 즉시 생성.
- **`--with-narration` 모드**: `manifest` 수치를 채운 6개 씬별 나레이션 대본 JSON을 생성하고, 지정 TTS(Typecast 등)로 음성을 생성해 씬 경계에 맞춰 믹스.

---

## 6. 파이프라인 훅 연동

- `scripts/stage_hook.py`에서 `stage_bridge.py` 실행 후 `production_journal.py --project <ROOT> --quiet`를 비차단(exit 0 보장)으로 호출한다.
- 따라서 별도 상시 데몬 없이도 단계가 진행될 때마다 `production-journal.jsonl`과 `makingof-manifest.json`이 최신 상태로 유지된다.

---

## 7. 구현 작업 목록 (Tasks)

- [x] **T1. `scripts/production_journal.py` 구현**: `ledger.json`, 단계 폴더, `genlog*.jsonl`, `02_qa/` 스캔 및 `makingof-manifest.json` 생성
- [x] **T2. `scripts/stage_hook.py` 연동**: 단계 훅 종료 시 저널·매니페스트 자동 갱신 추가 (실패 시 비차단)
- [x] **T3. `scripts/render_makingof.py` 구현**: `make_makingof.py`의 하드코딩 제거, `--project <ROOT>` 및 무나레이션/`--with-narration` 지원
- [x] **T4. `dangun-01` 회귀 검증**: 새 스크립트를 `--project ~/video-skills-workspace/25_그림동화/dangun-01`에 실행하여 기존 `makingof-final-v2.mp4`와 동등한 산출물·정확도 검증
- [x] **T5. 오케스트레이터 문서 연결**: `video-skills/SKILL.md` 또는 `references/`에 선택형 메이킹 산출물(`render_makingof.py`) 안내 추가 및 크몽/영업 패키지 연동
