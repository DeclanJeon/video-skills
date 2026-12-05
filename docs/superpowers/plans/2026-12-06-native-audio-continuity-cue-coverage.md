# 작업지시서 — 네이티브 오디오 연속성 · SFX 큐 커버리지 · 앵커 문장 계약

- 날짜: 2026-12-06 · 설계: [spec](../specs/2026-12-06-native-audio-continuity-cue-coverage-design.md) · 실행자: 이 세션(inline), 독립 검수는 서브에이전트 1회
- 저장소: `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`

## 0. 규칙 (모든 작업에 적용)

1. **커밋은 내 파일만, 경로를 명시해서** `git add <경로>`로 한다. `git add -A`·`git commit -a` 금지. 푸시하지 않는다.
2. 다음 파일은 다른 작업의 미커밋 변경이 있으므로 **직접 수정하지 않는다**(수정 필요 시 T6의 패치 방식): `SKILL.md`(루트), `scripts/stage_bridge.py`, `video-preproduction-skills/CHANGELOG.md`, `video-preproduction-skills/production-qa/SKILL.md`, `video-preproduction-skills/video-prompt-engineer/SKILL.md`, `video-preproduction-skills/scripts/cp2/stage_gate.py`, `genre_profile.py` 등 `git status`에 `M`/`A`로 보이는 파일 전부. 작업 시작 전과 커밋 전에 `git status --short`로 다시 확인한다.
3. 다른 세션의 파일(`docs/superpowers/specs/2026-12-04-previs-v2v-camera-lock-design.md` 포함)은 건드리지 않는다.
4. 각 작업은 **테스트 먼저(실패 확인) → 구현 → 통과 확인** 순서. 통과 증거(명령과 출력 요약)를 기록한다.
5. 임계값은 가설이다. 실데이터로 정한 값은 근거를 코드 상수 옆 주석과 spec §5에 남긴다.
6. 완료 보고는 "무엇을 검증했고 무엇을 못 했는지"를 분리한다(청취 미실시 등).

## 1. 작업 목록

### T1. `audio_seam_check.py` (R1)

- 파일: `video-production-skills/scripts/audio_seam_check.py`(신규), `video-production-skills/tests/test_audio_seam_check.py`(신규). 오디오 로딩·보드 경계 파싱은 `check_voice_consistency.py`의 `load_pcm_mono_16k`, `_boundaries_from_board`를 재사용한다(복사 금지, import).
- 테스트(합성 WAV):
  - 같은 노이즈 베드를 이어 붙인 파일 → 이음새 `PASS`.
  - 서로 다른 스펙트럼(저역 위주 vs 고역 위주)을 이어 붙인 파일 → 해당 경계 `band_distance` 초과로 `WARN`, `--strict`면 `FAIL`.
  - 110Hz 지속 사인 + 약한 노이즈 구간 → `drone_suspect`(주파수 ≈110Hz).
  - 한쪽이 무음(`<= -45 dBFS`)이면 이음새 판정에서 제외(오탐 방지).
  - 음성(고조파 F0 140Hz, 발화 구간)은 `drone_suspect`로 잡히지 않는다(오탐 방지 테스트).
- 출력: `--json`(경계별 `band_distance`·`level_step`, 구간별 `drone_suspect`, `verdict`), 종료 코드 `0`(PASS/WARN), `--strict`일 때 WARN → `1`, 입력 오류 `2`.
- 수락: 위 테스트 통과 + 실데이터 회귀(T7)에서 기대 방향.

### T2. `audio_cue_coverage.py` (R3)

- 파일: `video-production-skills/scripts/audio_cue_coverage.py`(신규), `video-production-skills/tests/test_audio_cue_coverage.py`(신규).
- SND 표 파서: 표의 첫 열이 `AMB|SFX|VOC-nn` 형태이고 같은 줄에 `필수`(또는 `required`)가 있으면 필수 큐. `use_stage`가 `post_only`인 `MUS`는 대상 아님.
- 테스트: CC1(필수 큐가 배치 기록에 없음, 차단), CC2(`absent_reason` 비어 있음, 차단), CC3(스템 증거 없이 레벨만 확인 또는 스템 없는 구간, 미검증, 종료 3), CC6(스템이 믹스에서 안 들림, 차단, `detection_waiver`로 면제 가능), CC4(배치 구간이 믹스 길이 밖, 차단), CC5(SND에 없는 큐, 경고), 전부 정상이면 종료 0.
- 실데이터 파싱 확인: 로판 `02_bible/SND-v2.md`에서 필수 큐(`VOC-01`, `AMB-01`, `SFX-01`, `SFX-02`)가 읽히는지.
- 수락: 위 테스트 통과, `--json` 출력.

### T3. 후반·QA 스킬 문서 (R2, R3, R4의 후반 부분)

수정 파일(모두 현재 깨끗함, T0에서 재확인):
1. `video-postproduction-skills/sound-editor-mixer/SKILL.md` 절차 2(`native` 클립 기본 정책)와 새 절차 5(큐 커버리지): 컷별 `native` 클립 다중 연결 기본 정책(R2), `audio_seam_check`로 검증, 노치 정리와 분리 모델 승인 구분.
2. `video-postproduction-skills/postproduction-qa/SKILL.md` 절차 3: `audio_seam_check`와 `audio_cue_coverage` 실행 및 결과 기록(기존 `check_voice_consistency` 문장 뒤).
3. `video-postproduction-skills/postproduction-supervisor/SKILL.md` 절차 5: 위 두 검사 확인을 `check_voice_consistency` 옆에 추가.
4. `video-postproduction-skills/SKILL.md` 절차: 임시 스크립트 후반은 비정식(R4) 문장 추가.
5. `references/postproduction-slot.md`: `cue-placement.json` 계약(필드, 예시)과 비정식 처리 문장.
6. `video-postproduction-skills/docs/design/04-gates-and-delivery.md` §3: 두 검사의 위치 한 줄.
- 수락: `python3 qa/run_gates.py --quick`에서 `md-links` 통과, 문장이 기존 규칙(`-6dB` 급감, `PG5`)과 모순되지 않는다.

### T4. 앵커 문장 계약 (R5)

- 파일: `video-preproduction-skills/character-designer/SKILL.md`(절차 2), `video-preproduction-skills/costume-designer/SKILL.md`, `video-preproduction-skills/scripts/index_lint.py`(bible 단계에 `IX17`), `video-preproduction-skills/tests/test_index_lint_anchor.py`(신규).
- `IX17` 규칙: inventory의 CHR 항목의 파일 `## anchor`, WRD 항목의 파일 `## prompt` 섹션 본문에 내부 ID 패턴(`[A-Z]{2,4}-\d`, `WLD\.[A-Z]\d`, `[SCBP]\d{2}\b`, `D\d{3}\b`)이 있으면 오류. 패턴은 `prompt_lint.INTERNAL_ID`와 같은 정의를 쓰되 순환 import 때문에 상수로 복제하고 주석으로 정본을 가리킨다.
- 테스트: 깨끗한 앵커 → 0건, `CHR-01과` 포함 → `IX17`, `WLD.F05` 포함 → `IX17`, 기존 `test_index_lint.py` 전부 통과.
- 수락: 위 테스트와 기존 47개 테스트 통과, 이번 로판 프로젝트의 v1 문서에서 `IX17`이 실제로 잡히고 v2에서는 0건(회귀 확인).

### T5. 관측 기록 (R6)

- 파일: `video-preproduction-skills/docs/design/28-generation-output-constraints.md` 새 절(§4 또는 §7 뒤, `warn` 등급 근거). 사건 E1 수치(7/7 클립, 105–120Hz, 프롬프트로 미방지, 경로 `gemflow gemini_web`)를 기록.
- 수락: `md-links` 통과, §2 승격 규칙과 모순 없음(등급 `warn` 명시).

### T6. 루트 라우팅 한 줄 (R4의 루트 부분)

- `SKILL.md`(루트)는 미커밋 변경이 있다. **HEAD 기준 본문에 내 한 줄만 추가한 패치**를 만들어 인덱스에만 적용(`git apply --cached`)하고 작업 트리에는 `git apply`로 함께 반영한다. 다른 세션의 hunk는 스테이징하지 않는다.
- 추가 문장 취지: 생성 이후 합성·믹스·자막은 후반 경로(`video-postproduction-skills`)로 진행하고, 임시 스크립트 산출물은 비정식이며 오디오 이음새·큐 커버리지 검사를 통과해야 한다.
- 패치가 깔끔히 적용되지 않으면 이 작업은 보류하고 사용자에게 알린다(다른 세션 커밋 후 재시도).

### T7. 검증

1. `python3 -m pytest video-production-skills/tests/test_audio_seam_check.py video-production-skills/tests/test_audio_cue_coverage.py video-production-skills/tests/test_check_voice_consistency.py`(디렉터리에서 실행; `conftest.py` 경로 때문에 `video-production-skills`에서 실행).
2. `cd video-preproduction-skills && python3 -m pytest tests/test_index_lint.py tests/test_index_lint_continuity.py tests/test_index_lint_anchor.py`.
3. `python3 qa/run_gates.py --quick` → 13/13.
4. 실데이터 회귀(수동, spec §5-2):
   - 로판: 내장 오디오 그대로 이은 판 대 `rough_cut_v5` 이음새 결과, `cue-placement.json`(SFX 6종)으로 `audio_cue_coverage` 실행.
   - 기대와 달라 임계값을 바꾸면 값과 이유를 spec §5와 코드 주석에 기록.
5. 독립 검수: 서브에이전트 reviewer(읽기 전용)가 diff를 검토(규칙 위반·모순·테스트 공백·과장). 지적은 반영하거나 사유를 적는다.
   - 1차 검수(서브에이전트): 지적 반영. 2차 재검수에서 `audio_seam_check`가 미디어 밖 컷 경계를 조용히 버리고 `PASS`를 내는 결함, `audio_cue_coverage`가 파싱되지 않는 필수 행을 조용히 빼는 결함을 찾아 고쳤다(시험 3건 추가, 실데이터 결과 불변). 기록: spec §5-4.

### T8. 마무리

- `git status --short`로 내가 만든/바꾼 파일만 스테이징했는지 확인, 커밋 메시지는 변경 요지와 검증 증거 한 줄. 푸시 금지.
- 결과 보고: 변경 파일, 테스트·게이트 수치, 실데이터 회귀 결과, 못 한 것(청취, 장기 임계값 검증), 열린 설계 질문(spec §4).

## 2. 순서와 의존

T0(상태 확인) → T1 → T2 → T4 → T3(스크립트 이름·옵션이 확정된 뒤 문서) → T5 → T6 → T7 → T8. T1·T2·T4는 서로 독립이라 순서를 바꿀 수 있으나, 문서(T3)는 반드시 스크립트 뒤에 쓴다.

## 3. 범위 밖 (건드리지 않음)

spec §4의 다섯 항목(L8/L25, RP4, GEN 기준선 형식, 컷 단위 GEN 정의, 승인 범위·화면비·재등록·손 패널). 문제로 기록만 하고 설계 결정 후에 따로 진행한다.
