# SNS 레퍼런스 기반 video-skills 보강 Implementation Plan (작업지시서)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking. 이 문서는 진행 중 체크박스와 진행률을 갱신한다.

**Goal:** SNS 레퍼런스에서 확인한 롱폼→쇼츠, 포맷/증거카드, 더빙, 카메라 어휘, draw-on 격차를 저장소 내부 계약·알고리즘·테스트 수준에서 100% 닫는다.

**Architecture:** evidence-card를 입력 계층, genre/thumbnail 카메라 어휘를 지식 계층, `R-LONG-TO-SHORTS`/`R-DUB-LOCALIZE`를 경로 계층, postproduction proposal primitives를 실행 전 분석 계층으로 분리한다. 모든 자동 판단은 사람 승인 전 proposal에 머문다.

**Tech Stack:** Python 3.14, pydantic, pytest, ffmpeg/ffprobe, PyYAML, PIL, 기존 GDK/router/postproduction 구조.

**Spec:** [2026-12-07-sns-video-enhancements-design](../specs/2026-12-07-sns-video-enhancements-design.md)

## Global Constraints

- 외부 유료 생성·업로드·게시·신규 백엔드 설치는 하지 않는다.
- WhisperX/DeepFilterNet/RIFE/Mimvox는 optional backend 후보로만 문서화한다.
- 자동 침묵 삭제나 자동 클립 확정은 금지한다. proposal/report는 `adopted=False` 또는 `approved=False`로 시작한다.
- 기존 테스트를 삭제하거나 게이트를 약화하지 않는다.
- 기존 taxonomy 값을 우선 재사용하고 없는 값만 최소 추가한다.
- 진행률 원장 `qa/sns-enhancements-progress.json`의 총 가중치는 항상 100이다.
- 완료 주장은 실행한 명령과 출력만 근거로 한다.

## Review Focus

1. `R-LONG-TO-SHORTS`가 단순 브랜디드 재편집이나 caption-only 요청을 삼키지 않는가.
2. 침묵 감지 결과가 사람 승인 없이 실제 trim/delete로 소비되지 않는가.
3. SNS 수치가 primary evidence처럼 과장되지 않는가.
4. `content_kind.science` 같은 기존 taxonomy 값을 중복 생성하지 않는가.
5. 더빙 route가 음성 권리/동의 없이 실행 가능한 것처럼 보이지 않는가.

---

### Task 1: 거버넌스와 기존 motion-kit WIP 안정화 — 10점

**Files:**
- Create: `qa/sns-enhancements-progress.json`
- Modify: `scripts/motion_kit/__init__.py`, `scripts/motion_kit/motion_fx.py`, `scripts/motion_kit/storyboard_compiler.py`
- Create: `scripts/motion_kit/web_evidence.py`
- Test: `tests/test_sod_upgrades.py`

**Interfaces:**
- Produces: `python3 qa/completion_report.py --file qa/sns-enhancements-progress.json --format text`
- Preserves: `apply_3d_perspective_camera`, `apply_directional_motion_blur`, `apply_dof_blur`, `draw_3d_document_flyin`, `extract_keyword_anchors`, `split_cuts_by_keywords`, `harvest_web_evidence`

- [ ] 1. 진행률 원장을 `completion-progress/1` 형식으로 만들고 모든 작업을 pending으로 등록한다.
- [ ] 2. 원장 보고 명령이 0%로 시작하는지 확인한다.
- [ ] 3. 기존 미커밋 SOD/motion-kit 변경을 worktree에 보존하고 `pytest -q tests/test_sod_upgrades.py`를 실행한다.
- [ ] 4. 실패하면 원인을 고치고 같은 테스트를 다시 통과시킨다.
- [ ] 5. 선행 안정화 커밋을 만든다.

### Task 2: Evidence intake 메타데이터와 SNS 증거카드 — 12점

**Files:**
- Modify: `scripts/evidence_cards.py`
- Modify: `qa/test_evidence_cards.py`
- Create: `references/evidence-cards/REF-SNS-COUNTERFACTUAL-001.json`
- Create: `references/evidence-cards/REF-SNS-SCIENCE-001.json`
- Create: `references/evidence-cards/REF-SNS-ANIMAL-001.json`
- Create: `references/evidence-cards/REF-SNS-EDITING-001.json`

**Interfaces:**
- Consumes: existing required evidence-card fields
- Produces: optional `observation` object with `platform`, `url`, `metrics`, `format_hypothesis`, `observed_structure`, `limitations`

- [ ] 1. 실패 테스트 작성: observation.metrics가 숫자가 아니면 error, 문자열 limitations가 비어 있으면 error, 정상 observation은 validate 통과.
- [ ] 2. `scripts/evidence_cards.py` validator를 확장한다.
- [ ] 3. SNS 레퍼런스 4건을 evidence-card로 등록한다. 성과 수치는 관측 한계와 함께 secondary/anecdotal로 둔다.
- [ ] 4. `pytest -q qa/test_evidence_cards.py`와 `python3 scripts/evidence_cards.py`를 실행한다.
- [ ] 5. 커밋한다.

### Task 3: `R-LONG-TO-SHORTS` 라우팅과 계약 — 10점

**Files:**
- Modify: `video-preproduction-skills/scripts/genre_profile.py`
- Modify: `references/route-registry.json`
- Create: `video-preproduction-skills/docs/design/46-longform-to-shorts-route.md`
- Create: `video-postproduction-skills/references/longform-to-shorts.md`
- Test: `video-preproduction-skills/tests/test_longform_to_shorts_route.py`

**Interfaces:**
- Produces: `notes` 값 `longform_to_shorts`
- Produces: route id `R-LONG-TO-SHORTS`

- [ ] 1. 실패 라우팅 테스트 작성: “긴 강의 mp4를 하이라이트 쇼츠 여러 개로 나눠줘”는 `R-LONG-TO-SHORTS`, 단순 브랜디드 재편집은 `R-BRANDED-SHORTS-EDIT`, 자막만은 `R-CAPTION-ONLY`.
- [ ] 2. 파일/기존 롱폼 + 쇼츠 + 복수 클립/하이라이트/분할 단서가 있을 때만 notes를 추가한다.
- [ ] 3. `longform_to_shorts`를 branded/caption보다 먼저 판정하되 브랜드 스타일 단서만 있고 batch 단서가 없으면 branded가 이기게 한다.
- [ ] 4. route registry와 `ROUTE_CONTRACT`에 implemented 문서를 등록한다.
- [ ] 5. 라우팅 테스트와 `qa/test_route_registry.py`를 실행한다.
- [ ] 6. 커밋한다.

### Task 4: 침묵·하이라이트·clip plan proposal primitives — 14점

**Files:**
- Create: `video-postproduction-skills/postproduction/clip_analysis.py`
- Test: `video-postproduction-skills/tests/test_clip_analysis.py`
- Modify: `video-postproduction-skills/references/longform-to-shorts.md`

**Interfaces:**
- Produces: `detect_silence_proposals(src: Path, *, noise_db: float = -35.0, min_silence_s: float = 0.5, ffmpeg: str = "ffmpeg") -> SilenceProposalReport`
- Produces: `rank_highlight_candidates(transcript: tuple[TranscriptSegment, ...], *, source_sha256: str, target_count: int = 3, min_len_s: float = 18.0, max_len_s: float = 45.0) -> HighlightProposalReport`
- Produces: `build_clip_plan(report: HighlightProposalReport, *, target_platform: str, target_aspect: str) -> ClipPlan`

- [ ] 1. 실패 테스트 작성: ffmpeg silence fixture에서 proposal이 나오고 `adopted=False`인지 확인.
- [ ] 2. 실패 테스트 작성: 질문형/숫자/반전이 있는 세그먼트가 평범한 세그먼트보다 높은 점수를 받는지 확인.
- [ ] 3. 실패 테스트 작성: 후보가 문장 중간에서 시작/끝나지 않고, 선택된 clip plan은 승인 전 `approved=False`인지 확인.
- [ ] 4. `clip_analysis.py`를 구현한다.
- [ ] 5. `pytest -q video-postproduction-skills/tests/test_clip_analysis.py`를 실행한다.
- [ ] 6. 커밋한다.

### Task 5: 장르·썸네일 카드 확장 — 16점

**Files:**
- Modify: `video-preproduction-skills/concept-benchmark/references/concept-taxonomy.ext.yaml`
- Modify: `video-preproduction-skills/concept-benchmark/references/genre-aliases.yaml`
- Create: `video-preproduction-skills/genre-cards/content_kind.counterfactual_life_sim.yaml`
- Create: `video-preproduction-skills/genre-cards/content_kind.science.yaml`
- Create: `video-preproduction-skills/genre-cards/subgenre.animal_rescue_reunion.yaml`
- Create: `video-preproduction-skills/thumbnail-cards/thumb.counterfactual_life_sim.yaml`
- Create: `video-preproduction-skills/thumbnail-cards/thumb.science_why_mystery.yaml`
- Create: `video-preproduction-skills/thumbnail-cards/thumb.animal_rescue_reunion.yaml`
- Test: `video-preproduction-skills/tests/test_sns_format_cards.py`

**Interfaces:**
- Consumes: evidence cards from Task 2
- Produces: taxonomy ids `content_kind.counterfactual_life_sim`, `subgenre.animal_rescue_reunion`; existing `content_kind.science` gets a card

- [ ] 1. 실패 테스트 작성: 새 taxonomy id가 분류에 존재하고 별칭으로 GPR에 선택되는지 확인.
- [ ] 2. 실패 테스트 작성: 해당 요청에서 GDK card가 선택되고 coverage gap이 없는지 확인.
- [ ] 3. 실패 테스트 작성: thumbnail validator가 새 카드 3종을 인식하는지 확인.
- [ ] 4. taxonomy/alias/implies와 카드들을 구현한다. 각 카드는 사실 왜곡 방지, AI/허구 오인 방지, evidence 연결을 포함한다.
- [ ] 5. `python3 video-preproduction-skills/scripts/gdk_build.py --check`, `python3 scripts/thumb_benchmark.py validate-cards`, 관련 pytest를 실행한다.
- [ ] 6. 커밋한다.

### Task 6: 카메라 무빙 어휘 매트릭스 — 8점

**Files:**
- Create: `references/camera-motion-lexicon.yaml`
- Create: `scripts/camera_motion_lexicon.py`
- Test: `tests/test_camera_motion_lexicon.py`

**Interfaces:**
- Produces: `validate_lexicon(path: Path) -> dict`
- Produces: lexicon entries with `id`, `intent`, `movement`, `framing`, `emotional_effect`, `prompt_variants`, `failure_modes`, `previs_priority`

- [ ] 1. 실패 테스트 작성: 중복 id, 누락된 prompt_variants, previs 우선 규칙 누락을 error로 잡는다.
- [ ] 2. validator와 최소 8개 카메라 어휘를 구현한다.
- [ ] 3. `pytest -q tests/test_camera_motion_lexicon.py`를 실행한다.
- [ ] 4. 커밋한다.

### Task 7: `R-DUB-LOCALIZE` 계약 — 10점

**Files:**
- Modify: `video-preproduction-skills/scripts/genre_profile.py`
- Modify: `references/route-registry.json`
- Create: `video-preproduction-skills/docs/design/47-dub-localize-route.md`
- Create: `video-postproduction-skills/references/dub-localize.md`
- Test: `video-preproduction-skills/tests/test_dub_localize_route.py`

**Interfaces:**
- Produces: notes 값 `dub_localize`
- Produces: route id `R-DUB-LOCALIZE`

- [ ] 1. 실패 라우팅 테스트 작성: “이 영상 mp4를 영어로 더빙해줘”는 `R-DUB-LOCALIZE`, 자막만은 caption-only, 신규 영상 제작은 이 route가 아니다.
- [ ] 2. 실제 영상/완성본 + 더빙/번역/로컬라이즈 단서가 있을 때만 notes를 추가한다.
- [ ] 3. 권리·음성 동의·타겟 언어·backend policy가 없으면 실행하지 않는다는 계약 문서를 작성한다.
- [ ] 4. registry/ROUTE_CONTRACT에 등록하고 테스트를 실행한다.
- [ ] 5. 커밋한다.

### Task 8: Motion-kit draw-on과 backlog 정리 — 10점

**Files:**
- Modify: `scripts/motion_kit/motion_fx.py`
- Modify: `scripts/motion_kit/__init__.py`
- Modify: `references/motion-infographic-taxonomy.csv`
- Test: `tests/test_draw_on_motion.py`

**Interfaces:**
- Produces: `draw_handwriting_reveal(text: str, *, size: tuple[int,int], progress: float, font_size: int = 96) -> PIL.Image.Image`
- Produces: `draw_polyline_reveal(points: tuple[tuple[float,float], ...], *, size: tuple[int,int], progress: float, stroke_width: int = 8) -> PIL.Image.Image`

- [ ] 1. 실패 테스트 작성: progress 0은 빈 알파, 1은 전체 스트로크/텍스트 알파가 있고 중간값은 부분 알파가 있는지 확인.
- [ ] 2. polyline cumulative length 기반 reveal과 font mask 좌→우 reveal을 구현한다.
- [ ] 3. taxonomy에 handwriting/draw-on 항목을 추가하거나 기존 planned 항목 중 실제 구현된 것만 implemented로 정정한다.
- [ ] 4. 테스트와 motion-kit 관련 테스트를 실행한다.
- [ ] 5. 커밋한다.

### Task 9: 비동기/원격 실행 계약, 최종 회귀, 기록 — 10점

**Files:**
- Create: `docs/design/48-job-session-contract.md` 또는 `video-preproduction-skills/docs/design/48-job-session-contract.md`
- Create: `tests/test_job_session_contract.py`
- Modify: `qa/sns-enhancements-progress.json`
- Modify: `docs/superpowers/plans/2026-12-07-sns-video-enhancements.md`

**Interfaces:**
- Produces: job-session required fields `job_id`, `state`, `output_tail`, `input_needed`, `approval_envelope`, `resume_token`

- [ ] 1. 실패 계약 테스트 작성: 승인 대기 상태에서 approval envelope가 없으면 invalid, `input_needed=false`이면 없어도 valid.
- [ ] 2. 원격 실행은 external validation으로 남기는 계약 문서를 작성한다.
- [ ] 3. targeted tests와 quick gates를 실행한다. 실패가 있으면 원인을 고치거나 기존 실패로 분리해 기록한다.
- [ ] 4. 진행률 원장을 100%로 갱신하고 보고 명령 출력을 확보한다.
- [ ] 5. CHANGELOG/README 또는 관련 문서의 현재성을 갱신한다.
- [ ] 6. 최종 커밋을 만들고 second-brain 세션 로그를 기록한다.
