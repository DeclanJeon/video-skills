# 프로덕션 에셋 폐쇄 · 무추가생성 · gemflow 음악 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans(인라인) 또는 subagent-driven-development. 단계는 체크박스.

**Goal:** 프리에서 승인한 재료만 프로덕션이 생성 입력으로 쓰게 막고(Reference Plan + Generation Manifest), BGM/OST는 gemflow 단독으로 생성하도록 프롬프트(`MPR`)와 라우팅을 만든다.

**Architecture:** 프리 QA4 직전에 `refplan`(요소별 전달 방식)을 lint하고 `generation-manifest-v1.json`(GMF)으로 동결한다. 프로덕션 `prepare`가 GMF와 대조해 설계 밖 입력을 `ContractError`로 막는다. 음악은 `MPR-nn.map.json`을 결정론적으로 gemflow 프롬프트로 컴파일하고, 포스트에서 `music_route.py`가 호출 패킷·승인·결과 분류를 맡는다(생성 자체는 에이전트가 `mcp__gemflow__gemflow_music`로 수행).

**Tech Stack:** Python 3.14, pydantic 2, pytest, 기존 `cp2`(ledger/ids/model_facts), `production`(models/bindings).

**Spec:** `docs/superpowers/specs/2026-12-05-production-prompt-asset-closure-and-music-routing-review.md` (메인 트리의 미추적 파일; 이 브랜치 PR 시 함께 커밋). 결정 확정: **Suno 제외, gemflow 단독**(사용자 2026-12-05), D1 음악 생성은 포스트·프리는 `MPR`까지, D2 강등은 프리 확정, D3 `AP-MUS` 1회 사전 승인 + 유료 API는 건별 승인(gemflow `approval_id`), D4 미결(조사 보류).

## Global Constraints

- `MUS`/`MPR`은 전 경로 `post_only`. 영상·이미지·`APR`에 음악 지시 금지(L21 유지). `MPR` 문장이 VPR/IMG에 유입되면 차단.
- gemflow는 `via: null`(구독 경로 자동)만 MPR이 사전 지정한다. `via: api`는 MPR 금지(유료 경로는 승인 후에만).
- gemflow는 길이 인자가 없다. 길이는 `edit_plan`(트림·루프·페이드)으로 포스트가 맞춘다. 길이 수치를 지어내지 않는다.
- 이 환경은 `GEMINI_API_KEY`가 없다(`gemflow doctor`, 2026-12-05). 구독 소진 시 결과는 `held`이며 API 대체는 불가다.
- 공급자 호출·크레딧 지출 코드를 만들지 않는다. 생성 호출은 하지 않는다(테스트는 가짜 결과 JSON만 쓴다).
- 가드 활성: GMF 파일이 있거나 `production-source-map-v1.json`에 `gmf_required: true`. `CP2_GMF_LOCK=off`는 경고와 함께 해제. 레거시 프로젝트(둘 다 없음)는 영향 없음.
- 다른 에이전트의 DES-36 미커밋 변경과 충돌을 피한다: `scripts/stage_bridge.py`는 수정하지 않는다(후속 과제).
- 테스트는 `--basetemp=/var/tmp/...`(임시 용량 교훈).

## Review Focus

- `NAR`가 `speakers_onscreen`에 들어간 경우(음성 전용 화자인데 화면 인물로 오표기) → 차단.
- 설계에 없는 **새로 생성한 참조 파일**(바이트가 다른 에셋)이 같은 `pin.id`로 바인딩되는 경우 → `undesigned_generation`(해시로 판정).
- 참조를 누락한 채 제출(= 슬롯 부족 임기응변 강등) → `delivery_downgrade_unapproved`.
- GMF 동결 뒤 VPR 한 글자 수정 → `prompt_not_qa4_approved`, 크레딧 보고서의 `gmf_sha256` 불일치 → `gmf_credit_unbound`.
- 같은 요청 재제출·타임아웃 → gemflow는 `running`/기존 `job_id`를 돌려준다. 라우터는 재제출하지 않고 `wait`로 분류.
- 음악이 필요 없는 컷(요구: 배경음악 없음) → MPR 0건이 정상. `MUS` 없는 프로젝트에서 음악 호출 패킷을 만들면 차단.

---

### Task 1: `NAR` 예약 화자 토큰 (G-05)

**Files:**
- Modify: `video-preproduction-skills/scripts/index_lint.py` (speaker 열 루프, 신규 코드 `IX11`)
- Modify: `scripts/project_pre_to_pro.py` (`chr_refs`에서 `NAR` 제외)
- Test: `video-preproduction-skills/tests/test_index_lint.py`, `qa/test_project_pre_to_pro.py`

**Interfaces:** Produces: `speakers_offscreen`에 `NAR`(버전·앵커 없는 예약 토큰) 허용. `speakers_onscreen`의 `NAR`은 `IX11`.

- [ ] Step 1: 실패 테스트 — `test_narrator_token_is_valid_offscreen_speaker`(오프스크린 `NAR` → 코드 집합 비어 있음), `test_narrator_cannot_be_onscreen`(`IX11`), 투영 테스트(오프스크린 `NAR` + `REF-NAR-voice@v1`이 에러 없이 투영되고 `REF-NAR-voice`가 `asset_uses`에 포함).
- [ ] Step 2: 실패 확인 후 구현 → 통과 확인.
- [ ] Step 3: 회귀 — `pytest tests/test_index_lint.py tests/test_drama_rhythm_lint.py`, `qa/test_project_pre_to_pro.py`.
- [ ] Step 4: Commit `fix(index): reserve NAR speaker token for narration cuts`.

### Task 2: Reference Plan 검사 `refplan_check.py` (RP-0~RP-6)

**Files:**
- Create: `video-preproduction-skills/scripts/refplan_check.py`, `video-preproduction-skills/video-prompt-engineer/assets/refplan-template.json`
- Modify: `video-preproduction-skills/scripts/cp2/references.py` (`ROLES`에 `costume_ref`, `set_ref`, `env_ref`, `audio_ambience_ref` 추가)
- Test: `video-preproduction-skills/tests/test_refplan_check.py`

**Interfaces:**
- Produces: `check_refplan(plan: dict, side: dict, rows: list[dict], *, project: Path | None = None, prompt: str | None = None) -> list[dict]` — 항목 `{code, message, severity}`, `severity ∈ {error, warning, unverified}`. CLI `refplan_check.py --project P --refplan F --map F --prompt F [--json]`: 종료 0 통과, 1 차단, 2 입력 오류, 3 미검증.
- 코드: `RP0` 구조·어휘, `RP1` 인덱스 재료 완전성(+`MUS` 전달 금지), `RP2` text_anchor 문장 일치, `RP3` 슬롯 예산, `RP4` 강등 금지(CHR/LOC/SET, `hero` PRP), `RP5` 원장 등록, `RP6` 사이드카 일관성.
- 상수: `DELIVERY = ('reference','text_anchor','model_native','not_applicable')`, `LOCKED_PREFIXES = ('CHR','LOC','SET')`, 역할→모달리티 `ROLE_MODALITY`(image: identity_ref·location_ref·prop_state·style_ref·costume_ref·set_ref·env_ref / video: motion_ref·camera_motion·start_continuity·speech_video / audio: voice_sample·audio_ambience_ref). 사이드카 `attach`가 `prev_tail`이면 image, `prev_tail_video`·`prev_ref`이면 video 슬롯 1개.

- [ ] Step 1: 실패 테스트 — RP-0(미지의 delivery), RP-1(인덱스의 `wardrobe` 미매핑 → 차단 / `MUS`를 `reference`로 내림 → 차단), RP-2(`text_anchor` 문장이 정본과 다름 → 차단, 같음 → 통과), RP-3(이미지 5개 > 예산 4 → 차단), RP-4(CHR을 `model_native` → 차단, `rul_exception` 있으면 허용), RP-5(미등록 asset → 차단), RP-6(사이드카 `references`와 refplan `reference` 불일치 → 차단), 통과 케이스 1건.
- [ ] Step 2: 실패 확인 → 구현 → 통과.
- [ ] Step 3: 회귀 `pytest tests/test_prompt_lint_references.py tests/test_prompt_lint.py`.
- [ ] Step 4: Commit `feat(preproduction): add reference-plan check (RP-0..6)`.

### Task 3: Generation Manifest + 프로덕션 가드

**Files:**
- Create: `video-production-skills/production/gmf.py`, `scripts/generation_manifest.py`
- Modify: `video-production-skills/production/bindings.py` (`prepare_request`에 `gmf.enforce_prepare` 1줄), `scripts/project_pre_to_pro.py`(소스맵에 `gmf_required`), `video-production-skills/tests/conftest.py`(autouse로 `CP2_GMF_LOCK=off`, `@pytest.mark.gmf_lock` 예외)
- Test: `video-production-skills/tests/test_gmf_guard.py`, `qa/test_generation_manifest.py`

**Interfaces:**
- `production.gmf`: `GMF_NAME = "generation-manifest-v1.json"`; `class GmfGen(Frozen)`: `gen, vpr_path, vpr_sha256, map_sha256, refplan_sha256, duration_s, audio_path, reference_assets: tuple[tuple[str,str],...]`(id, sha256); `class Gmf(Frozen)`: `format="generation-manifest/1", batch_id, scope_revision, gens, approved_asset_sha256, lint: dict[str,int], forbidden: tuple[str,...]`; `gmf_sha256(root) -> str | None`; `armed(root) -> bool`; `load_gmf(root) -> Gmf`; `enforce_prepare(state, clip, bindings, root) -> None`.
- `enforce_prepare` 오류 코드: `gmf_missing`(latch인데 파일 없음), `gmf_scope_mismatch`, `undesigned_generation`(clip이 GMF에 없음 / 승인 해시 밖 참조 바이트), `prompt_not_qa4_approved`, `delivery_downgrade_unapproved`(참조 누락), `refplan_mismatch`(승인된 해시지만 이 GEN의 참조 아님), `gmf_credit_unbound`(`credit-estimate-v1.json`이 있는데 `gmf_sha256` 불일치).
- `scripts/generation_manifest.py`: `freeze_gmf(project: Path, *, lint=prompt_lint.lint, force=False) -> dict`(GEN별 `prompt_lint`·`refplan_check`·`prompt_batch` 오류 0이어야 동결, 컨벤션 파일 `06_prompt/VPR-nn.md|.map.json|.refplan.json`), `stamp_credit_report(project) -> str`, `compile_state(project) -> State`(`Clip.id == GEN id`), CLI `freeze|stamp-credit|compile-state|check`.
- compile 규칙: `assets`=refplan `reference`+`voice` 에셋의 원장 핀, `dependencies`=`production-coverage-v1.json`의 `asset_uses` 중 해당 샷 핀에서 `assets`를 뺀 것, `references`=사이드카 `attach: prev_*`(source_clip=GEN id, `prev_tail`→image·그 외 video), `character_voice_refs`=사이드카 `voice_references`, `JoinPlan`=다음 GEN 첫 행의 `join_relation/start_source/join_exception`(분할 이음은 `continuous_action`+`prev_tail`), `scope_revision`=GMF sha 앞 12자.

- [ ] Step 1: 실패 테스트 — 가드 7종 각각(armed 상태), 미활성(레거시)은 통과, `CP2_GMF_LOCK=off` 통과. `freeze_gmf`: 린트 오류 시 거부 / 주입 린트 통과 시 GMF 작성·해시 반환, `stamp_credit_report`가 `gmf_sha256` 기록. `compile_state`가 `validate_state`를 통과.
- [ ] Step 2: 실패 확인 → 구현 → 통과.
- [ ] Step 3: 회귀 — 프로덕션 전체, `qa/test_project_pre_to_pro.py`.
- [ ] Step 4: Commit `feat(production): freeze generation manifest and guard undesigned inputs`.

### Task 4: 음악 프롬프트 `MPR` (gemflow 단독)

**Files:**
- Create: `video-preproduction-skills/scripts/music_prompt.py`, `video-preproduction-skills/sound-designer/assets/MPR-template.json`
- Modify: `video-preproduction-skills/scripts/cp2/ids.py`(`MPR` 번호형 접두사), `video-preproduction-skills/sound-designer/SKILL.md`·`references/music-design.md`
- Test: `video-preproduction-skills/tests/test_music_prompt.py`

**Interfaces:**
- `render_gemflow_prompt(mpr: dict) -> str` — 결정론적 영어 프롬프트(기능→편성→템포·밀도→끝맺음→제외). `vocal`이 `none`일 때 `instrumental, no vocals` 문장 포함. 대사 밑(`role == under_dialogue`)이면 `no sharp high frequencies`, `minimal melody`, `gradual entrance` 포함.
- `lint_mpr(mpr: dict, *, vpr_texts: tuple[str,...] = ()) -> list[dict]` — `M1` 보컬 MPR 미지원(가사 길이 근거 없음)·`vocal != none` 차단, `M2` 스타일 모방 표현·실존 곡/작곡가 지시 차단, `M4` `edit_plan` 필수, `M5` under_dialogue는 `dialogue_overlap`+`density_curve` 필수, `M6` `clip:true`는 `stinger|title|loop`만, `M7` `via ∈ {null, gemini_web}`, `M8` VPR/IMG 유입 차단, `M9` `rights_basis` 없으면 경고, `M10` `providers.gemflow.prompt == render_gemflow_prompt(mpr)`, `M11` `target_duration_s.value`는 프리에서 null.
- CLI `music_prompt.py render|lint --map F [--vpr F ...] [--json]` (종료 0/1/2/3).

- [ ] Step 1: 실패 테스트 — 렌더 결정성(두 번 같은 문자열), 대사 밑 필수 문구, M1·M2·M4·M5·M6·M7·M8·M10 각 1건, 통과 1건, `none_reason`만 있는 MPR은 통과.
- [ ] Step 2: 실패 확인 → 구현 → 통과.
- [ ] Step 3: 회귀 `pytest tests/test_ids.py tests/test_sound_sourcing_contracts.py`.
- [ ] Step 4: Commit `feat(sound): add music prompt (MPR) compile and lint for gemflow`.

### Task 5: gemflow 라우팅 `music_route.py` + 문서 + Suno 제거

**Files:**
- Create: `scripts/music_route.py`, `references/music-gemflow.md`, `video-preproduction-skills/docs/design/37-generation-manifest-and-reference-plan.md`, `video-preproduction-skills/docs/design/38-music-prompt-and-gemflow-routing.md`
- Modify: `references/phase-contract.md`(suno-music 행→gemflow, GMF·compile 문단), `SKILL.md`(suno-music 문장→gemflow), `video-postproduction-skills/sound-editor-mixer/SKILL.md`·`references/execution-contract.md`(`suno-music`→gemflow 라우팅), `qa/boundary-check.py`(토큰 `suno-music`→`gemflow`), `video-preproduction-skills/docs/design/01-pipeline-and-gates.md`(`AP-MUS` 행)
- Test: `qa/test_music_route.py`

**Interfaces:**
- `music_route.py`: `prepare_call(project: Path, mpr_path: Path, *, picture_lock_s: float | None) -> dict`(MPR lint 오류 0, `AP-MUS` 승인 RUL이 현재 `plan_sha256`과 묶여 있어야 함, `music/MUS-nn.call.json` 작성: `tool="mcp__gemflow__gemflow_music"`, `arguments={prompt, clip, via}`), `classify(result: dict) -> dict`(`{action, reason}`: `succeeded`+files→`audition`, `running|queued`→`wait`, `needs_approval`→`ask_user`, `held`→`blocked_return_mpr`, exit 10/3/23/30/40·`failed`→`stop`, 알 수 없는 값→`stop`), `approve_plan(project, statement) -> dict`·`check_plan(project) -> dict`(RUL `gate: AP-MUS`, `plan_sha256`), `record_result(project, mus_id, result, *, listened: bool) -> dict`(`music/MUS-nn.result.json`, 파일 sha256 실측, `listened`는 사람이 들었을 때만 true, `ok`는 `succeeded` + 실파일 존재 + 비어 있지 않음).
- 이 모듈은 어떤 공급자도 호출하지 않는다. `ask_user`에서 자동 승인하지 않는다.

- [ ] Step 1: 실패 테스트 — `classify` 표 전부, `prepare_call` 승인 없음 거부 / 승인 있음 통과 / MUS 없는 프로젝트 거부 / MPR lint 실패 거부, `record_result` 파일 없음 거부·sha256 기록.
- [ ] Step 2: 실패 확인 → 구현 → 통과.
- [ ] Step 3: 문서 작성·수정, `qa/boundary-check.py` 갱신, 링크 검사(`qa/check_md_links.py`), `doc_check.py`.
- [ ] Step 4: 전체 회귀(사전·프로덕션·루트 qa 일부) 후 Commit `feat(music): gemflow routing, docs, drop suno-music from contracts`.

### 마무리
- [ ] 메인 트리 검토 문서에 해결 기록 추가(메인 트리의 미추적 파일이므로 제 파일만 수정).
- [ ] `verification-before-completion`: 위 회귀 명령의 실제 출력 확인 뒤에만 완료 보고.
