# 브랜디드 쇼츠 재편집 실행 계층 + `whisperx-colab` 보강 설계 (2026-12-09)

- 상태: 승인 → 구현 (Workstream `W11`)
- 선행 정본:
  - 라우팅·절차 계약: [2026-12-06-branded-shorts-edit-design.md](./2026-12-06-branded-shorts-edit-design.md)
  - 포스트 실행 참조: [branded-shorts-edit.md](../../../video-postproduction-skills/references/branded-shorts-edit.md)
  - 백엔드 티어 계약: [backend-registry.yaml](../../../references/backend-registry.yaml)

## 1. 배경과 목적

`GUIDE.md`(YouTube `Wbrye-4mEuE` 분석)는 기존 토킹헤드·인터뷰·팟캐스트 클립을 프로급 브랜디드 쇼츠로 재편집하기 위한 핵심 루프를 제시했다. 2026-12-06 1차 반영에서 `R-BRANDED-SHORTS-EDIT` 라우팅과 12축·`style_lock`·프록시 문서 계약은 들어왔으나, 실제 실행기·정량 계측기·추출기·회귀 검증기가 비어 있었다.

본 설계는 **신규 외부 도구를 무분별하게 설치하지 않고**, 현재 로컬 환경(12코어 CPU / 37GiB RAM / NVIDIA GPU 없음)과 이미 설치된 CLI·MCP·`motion_kit`·`colab` CLI만을 조합해 `R-BRANDED-SHORTS-EDIT`를 E2E로 동작하게 만든다.

## 2. 외부 도구 → 현재 시스템 대체 매핑

| 가이드 도구 | 역할 | 현재 시스템 대체 설계 |
|---|---|---|
| **Ego 브라우저 Lite** | 6개 Space 병렬 리서치 | `obscura` CLI + `flucto search/discover` + 병렬 `research` 서브에이전트 (신규 설치 없음) |
| **yt-dlp** | 레퍼런스 다운로드·프레임 분해 | 기설치 `flucto` v1.30.0 (내장 `yt-dlp`) + `flucto analyze prepare` |
| **WhisperX** | 단어 단위 시작·끝 정밀 정렬 | **`colab` CLI (`whisperx-colab`, `tier: remote-gpu`)** — 1개 T4 세션에 원본+레퍼런스 오디오 일괄 배치 처리, 비동기 `Popen`+파일 폴링+즉시 `colab stop`. 미사용 시 로컬 경량 `small` / `forced_captions.py` / 기존 ASS로 안전 폴백 |
| **Newtake MCP** | B-roll 이미지·영상 + 음악 생성 | 기연결 `gflow` / `fish-audio` / `elevenlabs` MCP(B-roll) + `gemflow` DES-38 / `sfx_engine.py` `build_ambient_bed`(음향) — 승인 게이트 유지 |
| **Three.js** | 3D 그래픽 B-roll | `motion_kit/motion_fx.py` 2.5D 원근·문서 플라이인 우선 + 필요 시 기설치 `blender` 헤드리스 |
| **Claude 화이트보드** | 부품 카드 선택 UI | **제외** — 순수 Markdown/JSON(`curation/curation-sheet.md` + `selection.json` → `style_lock.json`)으로 대체 |

## 3. 아키텍처 및 모듈 구성

### 3.1 불변 경계 (Hard Constraints)

1. **`video-postproduction-skills/` 무수정**: `postproduction/source_scope.py`가 `video-postproduction-skills/` 내부 `.py`/`.md`/`.json`의 SHA-256을 고정하므로, 모든 신규 스키마·실행기·테스트는 루트(`references/schemas/`, `scripts/`, `qa/`, `tests/`)에 배치한다.
2. **로컬 중추론 금지**: `whisperx`는 `tier: remote-gpu`로 유지하며 로컬에서 `whisperx`나 `large-v3`를 직접 실행하지 않는다.
3. **하드 게이트(`exit 2`)**: 권리 미확인, 레퍼런스 5개 초과, 사람 큐레이션(`style_lock.json`) 미동결, `540×960` 프록시 미통과 상태의 마스터 렌더를 코드로 차단한다.

### 3.2 `whisperx-colab` 백엔드 (`W11-1`)

- `references/backend-registry.yaml`: `whisperx`의 `probe`를 `{type: command, target: colab}`로 정렬.
- `scripts/backends/analysis.py`:
  - `build_whisperx_colab_job()`: 원본 + 레퍼런스 오디오 목록을 받아 1개 Colab T4 세션용 `colab_worker.py`, `manifest.json`, `colab-job.json` 생성 (`tts.py`의 비동기 `Popen` + `_DONE.json` 폴링 + `colab stop` 패턴 준수).
  - `load_whisperx_words()`: WhisperX 출력(`word_segments` / `segments[].words`)을 표준 `transcript.words.json`(`timing_granularity: "word"`)으로 정규화.
  - `transcribe_words_auto()`: `whisperx-colab` 결과 → 기존 `.ass` 재사용 → 로컬 경량 `small` → 명시적 `unavailable` 순으로 폴백.

### 3.3 루트 스키마 & `motion_kit` 확장 (`W11-2`)

- `references/schemas/`:
  - `branded-edit-request.schema.json`
  - `style-component.schema.json` (12축 prefix: `LY`, `TY`, `TM`, `TR`, `CM`, `CL`, `FR`, `RH`, `SP`, `BR`, `GR`, `SD`)
  - `style-lock.schema.json` (필수 토큰 + `caption_lead_frames` + `easing_in/out` + `sha256`)
- `scripts/motion_kit/style_loader.py`: `ease_in_expo`, `ease_out_elastic`, `ease_spring` 추가.
- `scripts/motion_kit/forced_captions.py`: `export_ass()`에 `lead_frames`(예: `-3` = 3프레임 선행), `fps`, `primary_hex`/`accent_hex` BGR 변환, `kinetic_pop` 옵션 추가(기존 호출자 100% 하위 호환).

### 3.4 `scripts/branded_shorts_kit/` + `scripts/branded_shorts.py` (`W11-3`..`W11-5`)

1. **`forensics.py` (`analyze-clip`)**:
   - `ffprobe` 메타데이터 + `ffmpeg silencedetect` + `ebur128` 음량 측정.
   - `PIL/numpy` 정량 색/명도 계측: 지배색 HEX Top-5, `dark_pixel_ratio`(luma < 40), 상/중/하 밴드 명도.
   - OpenCV YuNet 얼굴 프레이밍 추적(미검출/미보유 시 `center_fallback` 기록) → `9:16` 크롭 X 중심 비율 산출.
   - **스타일 비고정 4축 리서치 쿼리(`Topic / Metaphor / Color / Format`) + 9점 채점표** 생성.
2. **`ref_library.py` (`extract-refs`, `merge-observations`)**:
   - 레퍼런스 1~5개(`MAX_PROJECT_REFS = 5` 하드 가드) 입력(영상 또는 `flucto analyze prepare` 디렉터리)을 컷/침묵/색/프레이밍/리듬으로 분해.
   - 12축 표준 카드(`LY01..SD01`, `adopted: false`) + `Guide/Style/<ID>.md` + `curation/curation-sheet.md` + `curation/selection-template.json` 생성.
   - `merge-observations`: 프레임 시트/WhisperX 정밀 관측 JSON을 기존 카드에 병합해 `Guide/Style/*.md`와 `curation-sheet.md`를 재생성.
3. **`curation.py` (`lock`)**:
   - 사람 선택 JSON(`approved_by`, `selected_ids`, `forbidden_ids`, `notes`) 검증 후 `style_lock.json`, `requirements.md`, `edit-spec.json` 동결.
4. **`render.py` (`render`, `patch`, `export-pack`, `apply-pack`)**:
   - `render --mode proxy` (`540×960`) → `patch --part-id <ID> --start <S> --end <E> --note "..."` (`deltas.jsonl` 기록 + `revision` 증가 + `style_lock_sha256` 불변) → `render --mode master` (`1080×1920`, `loudnorm`+`alimiter` 음량 가드).
   - **실전 합성기**: `segments`/`target_duration_s` A-roll 트리밍·concat, `broll_overlays`(`inset`/`fullscreen`, 비네트·자막 하단 레이어 배치), 승인(`approved=true`) BGM `sidechaincompress` 덕킹 믹스, `part_overrides` 실시간 파라미터(`crop_x_ratio`, `lead_frames`, `font_size_scale`, `accent_words`, `bgm_duck_db` 등) 렌더 반영.
   - `export-pack` / `apply-pack`: 재사용 스타일 팩 내보내기/적용 및 `--from-longform <manifest.json>`으로 `R-LONG-TO-SHORTS` 출력과 직접 연결.
5. **`verify_style.py` (`verify-style`)**:
   - 렌더된 MP4의 해상도, 상하 비네트 그라디언트 유지, `forbidden_styles` 위반(예: 밝은 흰 배경 회귀), `style_lock_sha256` 일치, 오디오 트루피크를 검사하고 `qa/style-regression-report.json` 출력(회귀 시 `exit 1`).

### 3.5 `stage_bridge.py`·`SKILL.md`·`enhancement-tracker.csv` (`W11-6`)

- `scripts/stage_bridge.py`에 `R-BRANDED-SHORTS-EDIT` 프로젝트 자동 감지(`branded-edit-request.json` 또는 `00_intake` 없는 `style_lock.json` / `--route R-BRANDED-SHORTS-EDIT`) 및 필수 문서·CLI·게이트 출력 배선.
- 루트 `SKILL.md`와 `docs/plans/enhancement-tracker.csv`에 `W11-1`..`W11-6` 반영.

## 4. 검증 및 한계

- **검증**: `qa/test_backends.py`, `tests/test_motion_kit.py`, `qa/test_branded_shorts_e2e.py`, `qa/test_stage_bridge.py`, `python3 qa/run_gates.py --quick`, `python3 qa/gate_checks.py check-acceptance video-postproduction-skills`.
- **외부 실행 한계**: 실제 Google Colab T4 VM 연결·실행은 오프라인 QA 범위 밖이며, 본 배치에서는 Colab 잡 패킷/워커 스크립트 생성과 WhisperX JSON 파싱 정규화를 검증한다.
