# `video-skills` 전체 QA 보완·개선 설계 명세 (2026-12-01)

## 1. 배경 및 기준선

2026-12-01 불필요 로직 청소 및 1차 버그 수정 후 전체 QA 재실행에서 다음 잔여 결함·미배선·드리프트가 확인되었다.

- **루트 / E2E**: `preflight.py`, `check_source_registry.py`, `routing-contract.test.mjs`, `qa/test_audio_architecture_e2e.py`, `genre-kb/tests/` 통과. 단, `qa/boundary-check.py`가 `test_*.py` 네이밍이 아니어서 기본 `pytest qa/` 수집에서 누락됨.
- **프리프로덕션**: `check_skills.py` 및 `pytest` 570건 통과. 단, `docs/qa/tools/doc_check.py` 79건 실패(보관된 `docs/work-orders/` 68건 + 신규 축/토큰 allowlist 11건), `consistency_check.py` 3건 실패(`L23`·`L24` 미반영), `index-template.csv` 컬럼 누락(`episode`, `aspect`, `panel_scale`, `crop`), `serial_lint.py` 미호출, `check_sheet_evidence.py` `.cells.json` 경고 미검사, `concept_check.py` 980줄 인라인 YAML 중복, `validate_project.py`/`validate_sequence.py` v1 잔재.
- **프로덕션**: `check_package.py`, `basedpyright production`, `check_acceptance.py`, `pytest` 198건 통과. 단, `quality.py` `auto_fallback`이 `clip.audio_path`를 실제 변경하지 않음, `revisions.py:transition_audio_path` 미노출 및 하위 클립/조인 전파 누락, `approval.py:requested_audio()`의 `model_fields_set` 의존 및 EP01 하드코딩, `ApprovedConfig.audio_path`/`Take.audio_path` 미검증, `adapters.py:resolve_legacy()` 대문자 제한, `docs/operations.md`·`01-batch-contract.md`·`04-qa-handoff.md` 드리프트, `test_adapters.py:112` 개인 홈 경로 의존.
- **포스트프로덕션 & 자막**: `check_package.py` 통과. 단, `basedpyright postproduction` 8건 오류(`film_readback.py`), `check_acceptance.py` 실패(`current-test-scope.json` 만료), `admission.py`와 `quality.py`의 더미 무음 AAC·금지 결함 불일치, `caption_design.post_bridge`/`selector.py`의 `has_speech → audio_mode` 계약 누락, `finish_ops.py` `has_faststart()` 전체 RAM 로드·미호출 및 `verify_keyframes()` 미호출, 라우드니스 정책 모순, `render-evidence.json` 만료, 미배선 모듈(`color.py`, `environment/{rollback,recovery,project_bridge}.py`), CAS 보일러플레이트 9중 복제, 활성 `.md` 깨진 링크 6건.

---

## 2. Wave 1–4 설계 명세

### Wave 1: P0 버그 및 크로스-패키지 핵심 계약 정렬
1. **프로↔포스트 오디오/결함 계약 동기화**
   - `video-production-skills/production/revisions.py`: `transition_audio_path()`가 `replace_selection()`과 동일하게 `affected` 집합을 `c.references`로 전이 닫힘(transitive closure) 확장해 하위 `selections`를 `valid=False`로 무효화하고 영향받는 `join_reviews`를 제거한다.
   - `video-production-skills/production/quality.py`: 2회 연속 `unwanted_bgm` 발생 시 `transition_audio_path(updated, clip.id, "separate", ...)`를 호출해 실제 `clip.audio_path`까지 `"separate"`로 전환한다.
   - `video-production-skills/production/cli.py`: `transition-audio` 명령을 추가한다.
   - `video-postproduction-skills/postproduction/admission.py`: `reviewed(state, selected, root=None)`에 `NON_CONDITIONAL_DEFECTS`를 직접 import해 적용하고, `take.has_audio and not playback.audio_listened`일 때 `root`가 주어지면 `measure_audio_peak_db(root, take.asset) < -60.0`인 더미 무음 AAC는 통과시킨다.
2. **포스트 타입 안전성 (`film_readback.py`)**
   - `_absolutize_media_paths`와 `read_project`에서 `json.loads` 결과를 `object`로 받고 `isinstance` 타입 내로잉으로 `basedpyright postproduction` 0 errors를 달성한다.
3. **`caption_design.post_bridge` & `selector.py` 계약 구현**
   - `post_bridge.py`: `audio_mode_for_speech(has_speech: bool) -> Literal["vo", "silent"]`를 제공하고 `cues_to_quick_pages`·`cues_to_design_request`가 선택적 `has_speech: bool | None = None`을 받도록 확장한다.
   - `selector.py`: `select_kit(..., audio_mode: Literal["vo", "silent"] | None = None, has_speech: bool | None = None)`에서 `audio_mode` 미지정 시 `has_speech is False`이면 `"silent"`로 자동 매핑한다.

### Wave 2: P1 핵심 계약·린터·피니싱 보완
1. **`production/approval.py` & `quality.py`**: `requested_audio()`를 결정론화하고 `validate_config()`/`_apply_review()`에서 `ApprovedConfig.audio_path`·`Take.audio_path` 일치를 검증한다.
2. **`production/adapters.py`**: `resolve_legacy()` ID 패턴을 `r"([A-Z][A-Za-z0-9-]*)@v([1-9][0-9]*)"`로 확장해 `REF-CHR-01-voice@v1` 등을 정식 지원하고 `scripts/project_pre_to_pro.py` 및 `qa/boundary-check.py`의 수동 우회를 제거한다.
3. **`postproduction/finish_ops.py`**: `has_faststart()`를 O(1) 메모리 ISO BMFF top-level 박스 파서로 교체하고 `encode_delivery()`에서 `has_faststart(dst)` 실측 및 `verify_keyframes()` 검증을 실제 호출한다. 라우드니스 정책 문구와 `PROFILES` 주석/설정을 정렬한다.
4. **프리프로덕션 템플릿·시트·연재물**: `index-template.csv`에 `episode,aspect,panel_scale,crop` 컬럼을 추가하고, `production-qa/SKILL.md`에 `serial_lint.py`를 배선하며, `check_sheet_evidence.py`가 `.cells.json` 경고를 검사하도록 보강한다.
5. **`render-evidence.json`**: 현재 런타임에서 `test_motion_ass.py`와 `test_motion_native.py` 통과를 확인한 뒤 실제 fingerprint/signature와 테스트 경로로 재생성한다.

### Wave 3: 미배선 모듈 연결 및 구조 최적화
1. **포스트 환경/컬러 CLI 배선**: `cli_environment.py`에 `--project`(연결 시 `InstallProjectBridge` 사용), `install-recover`, `install-rollback`을 추가하고 `cli_finish.py`에 `color-probe`를 추가하며 `color-finisher/SKILL.md`를 동기화한다.
2. **프리 `concept_check.py`·`validate_*`**: `concept_check.py`의 980줄 인라인 YAML 복사본을 외부 YAML 로드로 대체하고, `validate_project.py`/`validate_sequence.py`와 `film-editor/SKILL.md`의 v1/v2 경계를 명확화한다.
3. **포스트 CAS 헬퍼·`orchestrator.py`·`gdk_build.py`**: `ledger.py`와 4개 recorder의 9중 CAS/lock 보일러플레이트를 공통 헬퍼로 통합하고, `orchestrator.py:_parse_srt`에 `allow_approximate_words: bool = False` 가드를 추가하며, `gdk_build.py` `EXTRA_DEPTS`를 `{"caption-direction"}`으로 정리해 `video-postproduction-skills/caption-direction/SKILL.md`와 연결한다.

### Wave 4: 정적 검사·깨진 링크·문서 정합성·이식성·수락 스냅샷 복구
- 깨진 활성 `.md` 링크 6건 수정 (`qa/t11-integration-summary.md`, `03-craft-and-templates.md`).
- `doc_check.py` / `consistency_check.py` / `WO-03-prompt-lint.md` 0 오류 복구.
- `caption-editor/SKILL.md`, `subtitle-direction.md`, `video-production-skills/docs/operations.md`, `01-batch-contract.md`, `04-qa-handoff.md`, `film-editor/SKILL.md` 문서↔코드 모순 해소.
- `test_adapters.py:112` skip 가드, `video-postproduction-skills/README.md` 개인 경로 제거, 루트 `pytest.ini`에 `boundary-check.py` 수집 추가.
- 스키마 동기화 및 `video-postproduction-skills` `current-test-results.xml` / `current-test-scope.json` 갱신 (`check_acceptance.py --json` `ok: true`, `52/52`).

---

## 3. Wave 5: 데이터·자산 성숙도 운영 로드맵 (비위조 원칙)

외부 사이트 약관과 사람 연출 검수는 코드/자동화로 대신하거나 위조하지 않는다.

1. **`media-source-registry.csv` 약관 검증 로드맵** (현재 108곳: `verified` 48, `partial` 18, `unverified` 41, `closed` 1)
   - 1단계: `partial` 18곳의 `terms_url`을 재방문해 누락된 `attribution`·`monetization_contentid_risk`·`redistribution_in_project`를 채워 `verified`로 승격.
   - 2단계: `unverified` 41곳 중 사용 빈도가 높은 BGM/SFX/VFX 사이트부터 약관 원문을 읽고 근거 스니펫을 `docs/research/media-source-registry-*/terms-evidence.json`에 기록한 뒤 `terms_checked_at`·`terms_status` 갱신.
   - 3단계: `python3 scripts/check_source_registry.py --stale`로 180일 경과 행 주기 점검.
2. **`video-preproduction-skills/genre-cards/` 검수 승격 로드맵** (현재 57/57개 `status: seed`)
   - `genre-cards/review/decisions.proposed.yaml` 및 `hard-queue.md`를 사람이 직접 검토·서명한 뒤 핵심 장르(`shorts`, `k_drama`, `horror`, `story`, `webtoon` 등)부터 `status: reviewed`로 승격.
3. **신규 매체 계약 (`DES-25/26/27`: `R-MOTION-COMIC`, `R-ANIM-2D`, `R-ANIM-3D`) 구현 우선순위**
   - 현재 `draft` 상태이며 `medium_gap=true` 경고로 표준 경로를 통과한다. 실제 제작 빈도가 높은 매체부터 ① 보드/시트 확장 스키마 검증기, ② 전용 린터(패널/레이어/카메라 릭), ③ QA 체크리스트 순으로 구현한다.

---

## 4. 최종 검증 매트릭스

| 패키지 | 검증 명령 | 통과 기준 |
|---|---|---|
| 루트 | `preflight.py --mode all`, `check_source_registry.py --stale`, `node --test qa/routing-contract.test.mjs`, `pytest -q qa/ genre-kb/tests/` | 전부 exit 0 (`boundary-check.py` 포함) |
| 프리프로덕션 | `check_skills.py`, `doc_check.py`, `consistency_check.py`, `pytest -q tests/` | 0 errors / 0 inconsistencies / 0 failed |
| 프로덕션 | `check_package.py --json`, `basedpyright production`, `check_acceptance.py`, `pytest -q tests/` | 0 findings / 0 errors / `valid: true` / 0 failed |
| 포스트프로덕션 & 자막 | `check_package.py --json`, `basedpyright postproduction`, `check_acceptance.py --json`, 핵심 pytest + `test_motion_ass.py` + `test_motion_native.py` | `ok: true` / 0 errors / `52/52` / 0 failed |
| 활성 링크 | 활성 `.md` 로컬 링크 전수 검사 | 깨진 링크 0건 |
