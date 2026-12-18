# 60 — previs 정식 클립화 · provider-neutral 모션 전이 · 자동 previs 플래너

- 문서 ID: `DES-60` · 상태: `active` (2026-12-13 P0–P5 구현·로컬 검증 완료, 실작품 1컷 유료 검증은 사용자 승인 대기) · 작성일: 2026-12-13
- 상위/연계: [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-39](39-previs-guided-motion-bundle.md) · [DES-46](46-bonedry-plate-and-complex-motion-contract.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-37](37-generation-manifest-and-reference-plan.md) · [DES-13](13-execution-safety-contract.md) · [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md)
- 작업지시서: `docs/superpowers/plans/2026-12-13-previs-first-class-phases.md` (페이즈 P0–P5)

## 1. 문제 (조사로 확인된 사실)

BoneDry 플레이트·번들·V2V 계약(DES-35/39/46)은 만들어져 있으나 실제 작품에서 효과가 보이지 않았다. 원인은 모델 품질 이전의 구조 결함 세 가지다.

| # | 결함 | 증거(코드) |
|---|---|---|
| D1 | **발동이 수동.** `render_mode: previs_v2v`와 `previs_ref`를 감독이 직접 적어야만 켜진다. `stage_bridge._previs_candidates`는 읽기 전용이고 `candidates_for_board`는 CAM spec이 이미 있는 컷만 본다. 분류기 `bundle.classify_motion`(M0–M4)은 있으나 보드 기록·CAM 초안 생성과 연결되지 않는다 | `scripts/stage_bridge.py:915`, `previs_v2v/bundle.py classify_motion` |
| D2 | **인계가 끊겨 있다.** previs 컷은 `project_pre_to_pro`에서 `non_packet_cuts`로 빠지고(`continue`, `dialogue: []`) production `Clip`/`Handoff`에 자리가 없으며, `project_pro_to_post`는 `non_packet_cuts`를 읽지 않고 `IntakeRequest`에도 필드가 없다. 결과 클립이 최종 타임라인에 도달할 코드 경로가 없다. 대사·cue·음성 커버리지도 그 컷에서 사라진다 | `scripts/project_pre_to_pro.py:276-303`, `production/handoff.py build_handoff`(batch.clips만 순회), `postproduction/intake_models.py` |
| D3 | **gflow 하드코딩.** 유료 V2V/i2v 제출, 모델 해석(첫 non-retiring *omni*), 5장 참조 상한(`gflow --ref`), 9:16/16:9 강제, 600초 간격, 실패 분류(waf/consent/selector drift), 복구(`gflow data list videos`)가 `previs_v2v/pipeline.py`+`gflow_runner.py`+`bundle.SLOT_CAP`에 박혀 있다. 소유권도 DES-39(“유료 `v2v`는 프로”)와 어긋나 프리프로덕션 패키지가 직접 유료 호출을 한다 | `pipeline.py:40-62,210-360`, `gflow_runner.py`, `bundle.py SLOT_CAP=5` |

### 1.1 이미 있는 토대 (새로 만들지 않는다)

- **모델/호스트 분리 규칙(DES-47, 2026-12-13):** 모델 사실은 `model-facts`(`mode_reference_caps.video_edit`, `max_duration_s`, `aspects`, `prompt_chars_max`, `duration_quanta`, `pricing`), 호스트 종속 사실은 project model-facts `endpoint`, 실행 방식은 어댑터/레시피. 새 provider ID를 만들지 않는다.
- **production 계약:** `Capability(mode, roles, modalities, max_references, mode_reference_caps)`, `bindings.py`의 `video_edit` 모드 슬롯 검사(image/video/audio 수), `Reference(source_clip, role, modality)`, `NativeCall`/`audit_native`(제출하지 않고 *실행자가 남긴 호출 봉투*를 대조), attempt→take→selection→handoff 체인.
- **플레이트 엔진은 이미 추상화:** `--plate-engine auto|bonedry|threejs`, `resolve_engine`. gflow에 묶인 것은 V2V *실행 단계*뿐.
- **DES-39 §8:** 플레이트는 원장 `REF-<cut>-plate`(영상) + refplan `role: camera_motion`, `delivery: reference`로 이미 등록된다 → production 바인딩이 소비할 수 있는 형태가 이미 정의돼 있다.
- **라우팅 선례:** `model_prompt_adapter.compare_models/route_project_models`가 GEN 패킷별로 blocker/warning 점수를 낸다.

## 2. 결정

> **previs 컷은 production의 정식 clip이다. 사이드 채널(`non_packet_cuts`)을 폐기하고, 같은 attempt→take→selection→handoff→post intake 체인을 탄다.**
> **프로바이더 호출은 `MotionTransferAdapter` 뒤로 격리하고 core는 능력(capability)만 안다.**
> **발동은 구조화된 연출 정보에서 플래너가 판정·기록하고, 사람이 몰라도 되지만 결정은 감사 가능하게 남긴다.**

원칙 (사용자 결정 2026-12-13 반영):

| 자동이어야 함 | 자동이면 안 됨 (기존 승인 체계 유지) |
|---|---|
| previs 필요 판정, CAM/extras 초안, `render_mode`/`previs_ref` 보드 반영(감독 단일 기록자), plate/bundle 생성, 적합 호스트·모델 제안 | 외부 업로드 동의, 유료 생성 실행(AP-VID/크레딧 승인), M3 위험 수용 |

## 3. 목표 아키텍처

```text
P3/P4 콘티·액션·카메라 설계
  └─ previs_planner.plan(project)  → 04_board/previs/previs-plan-v1.json   (§5, 결정적, 무료)
        verdict: required | recommended | risk_review | not_needed | unsupported
  └─ production-director가 verdict를 보드에 기록(render_mode, previs_ref)          (단일 기록자)
  └─ cinematographer/action-director: CAM spec + extras 작성 (초안 생성기 제공)   (§5.4)
P6: plate → bundle → QA4(BN01–BN08)  [기존]
pre→pro projection (project_pre_to_pro):
  previs 컷 → 일반 Clip으로 projection                                         (§4)
     mode=video_edit, references: camera_motion(video)=plate + image refs(bundle slots)
production: prepare → (실행자가 MotionTransferAdapter로 제출) → observe → review → take/selection  (§6)
handoff → post intake → 타임라인 (일반 컷과 동일)                               (§7)
```

## 4. 정식 클립화 (D2 해결)

### 4.1 데이터 계약

previs 컷의 production 표현 (신규 필드는 기본값일 때 `clip_hash_payload`에서 생략해 기존 해시 안정):

```text
Clip(id=<cut 기반 ClipId>, shots=[...], duration_s=plate duration,
     prompt=Pin(v2v_prompt.txt),
     assets=[인물/장소/소품 identity pins],
     references=[Reference(source_clip=<plate source>, role="camera_motion", modality="video", ...)],
     provider_params={"generation_mode": "video_edit", "previs_bundle": <path>, "motion_class": "M2", ...})
```

결정 사항:
- **새 Clip 필드를 늘리지 않고** `provider_params.generation_mode`로 모드를 싣는다. `Capability.mode == "video_edit"`와 일치해야 한다 → `bindings.prepare_request`에서 불일치 시 `ContractError("mode")`.
- 플레이트는 *생성된 take가 아니라 프리 산출물*이므로 `Reference.source_clip` 경로(= 다른 clip의 take)가 아니라 **design asset pin(`clip.assets`) + role `camera_motion` + modality `video`** 로 바인딩한다. P0 확인 결과: `bindings.py`는 role/modality를 `Capability.roles/modalities`로만 검사하므로 **패치 불필요**(회귀 테스트 `video-production-skills/tests/test_previs_clip_binding.py`). 남은 gap: `generation_mode`↔`Capability.mode` 일치 검사는 아직 없다(P1에서 추가).
- `mode_reference_caps.video_edit`의 `images/videos/audio` 한도가 슬롯 수의 **유일한 상한**이다. `bundle.SLOT_CAP=5`는 제거하고 `model-facts` 값으로 대체한다. 값이 없거나 `unverified`면 번들 슬롯 선택은 보수적 기본(현행 5)을 쓰되 `slot_cap_source: "default_unverified"`를 번들에 기록하고 WARN을 낸다(추정 금지 원칙 유지).
- 컷의 대사·cue·음성: previs 컷도 일반 컷처럼 `dialogue`/`voice`/`cut_audio_path`를 projection한다(현재의 `dialogue: []` 폐기). previs 컷의 생성 오디오는 항상 제거(`strip_audio`)이므로 기본 `cut_audio_path = "separate"`(또는 보드 값), 대사는 post에서 합성/믹스.

### 4.2 projection·GMF 알고리즘 (P0 spike로 정정, 2026-12-13)

P0 조사로 확인된 실제 체인: `project_pre_to_pro` → **Project/coverage(요구사항)만** 만든다(Clip 없음). Clip은 `scripts/generation_manifest.py compile_state`가 **동결된 GMF의 `gens`**(`GmfGen`: vpr·map·refplan 경로+해시, `generation_mode` 필드 이미 존재)에서 컴파일하고, `production/gmf.py enforce_prepare`가 GMF에 없는 clip의 prepare를 막는다(`undesigned_generation`). 따라서 previs 컷이 최종본에 못 들어간 직접 원인은 두 곳이다: (a) projection이 previs 컷의 shot/panel/requirement를 만들지 않음 → 커버리지에 존재하지 않음, (b) GMF에 previs GEN이 없음 → Clip이 없음. DES-39 §8의 “previs VPR 사이드카(`previs_bundle`)”는 문서뿐이고 구현이 없다.

결정:
- **PBG02(“previs_v2v 컷은 다중 컷 GEN 패킷에 들어가지 않는다”)는 유지**한다(패킷=여러 컷을 한 생성으로 묶는 단위). previs 컷은 *단일 컷 독립 GEN*으로 GMF에 별도 등재한다.
- previs GEN id = `PV-<cut>`. 번들에서 **합성 sidecar(`previs/<cut>/gen-map.json`)와 refplan(`gen-refplan.json`)** 을 생성해 `GmfGen.map_path/refplan_path`로 동결한다 → `compile_state`/`enforce_prepare`는 변경 없이 동작(`generation_mode="video_edit"`, 플레이트=refplan `role: camera_motion, delivery: reference`, 프롬프트=`v2v_prompt.txt`).

```text
project_pre_to_pro:  previs 컷도 일반 컷처럼 Shot/Panel/대사/cue를 projection (continue 제거)
                     cut_records[cut].previs = {bundle_sha256, plate_sha256, camera_spec_ref, motion_class}
                     non_packet_cuts에서 previs_v2v 제거(still_motion만 유지)
freeze_gmf:          board에 previs_v2v 컷이 있으면 번들(BN01–BN08 통과) 기준으로 PV-<cut> GmfGen 추가
                     (번들 없음 → PV 항목 없이 freeze 거부가 아니라 `pending_previs_bundle` 보고; 유료 생성 불가)
compile_state:       PV GEN → Clip (기존 로직 재사용). edit_order는 board t_start 순으로 PV·GEN 병합,
                     joins는 인접 쌍 board.join_relation 사용(없으면 기존대로 GmfError)
```

주의: 병합 순서 변경은 기존 GEN-only 배치에서 결과가 동일해야 한다(회귀 테스트). `Clip.requirements`는 해당 컷의 coverage requirement id.

### 4.3 기존 산출물 마이그레이션

이미 `previs-v2v-manifest.json`(현행 파이프라인이 낸 클립)이 있는 프로젝트: `previs_import`(P1 제공) 가 매니페스트의 최종 클립을 production `Take(origin="approved_reuse")`로 가져오되 **QA PASS + 해시 일치 + 사람 시각 QA 증거 존재**일 때만. 아니면 `pending` — 침묵 가져오기 금지.

## 5. 자동 previs 플래너 (D1 해결)

### 5.1 입력 (구조화된 필드만. 자연어 키워드 매칭 금지)

P4 조사로 정정: 셔트 그래머 매트릭스의 `camera_motion`은 "A_or_B" 선택지 문자열이라 판정 신호로 쓸 수 없고, 보드에는 수치 무빙 컬럼이 없다. 그래서 cinematographer가 구조화해 남기는 **`previs-intent/1`**(`04_board/previs/intent/<cut>.json`, 템플릿 `cinematographer/assets/previs-intent-template.json`)을 신호원으로 추가했다. 우선순위: **CAM 명세(+extras) > previs-intent > 신호 없음**.

| 입력 | 출처 |
|---|---|
| 카메라 무빙 종류·크기·피사체 동선·복합 모션 클립·위험·서사 역할 | CAM 명세/extras(`bundle.classify_motion`, 정본) 또는 `previs-intent/1`(`planner.classify_intent`, 같은 M0–M4 의미) |
| 컷 길이, 화면비 | 보드 `t_start/t_end`, 헤더 `aspect` |
| tier | 헤더 `production_tier`가 `studio_full`/`hybrid_still_i2v`가 아니면 `not_needed` |
| 실행 호스트 능력 | 어댑터 `validate`(DES-60 §6)와 plate 길이 범위(3–15 s) |
| 모델 능력 | 헤더의 model-facts에서 **verified**인 `mode_reference_caps.video_edit`만(없거나 unverified면 차단하지 않음) |
| M3 위험 수용 | `bundle-input.json`의 `accepted_risk` |

신호가 없는 컷은 `not_needed + signal_missing`으로 표시하고 `stage_bridge`가 cinematographer에게 intent 작성을 배정하게 한다(침묵 판정 금지). 장르 `qa_guard`·DES-57 감정 문법은 v1 판정 입력이 아니다(후속).

### 5.2 판정 알고리즘 (결정적, 순서 고정)

```text
def plan_cut(cut) -> Verdict:
  if tier not in {studio_full, hybrid_still_i2v} or silent_animatic: return not_needed(reason=tier)
  cls = classify_motion(cut)                 # 기존 M0–M4, 재사용(변경 금지)
  if cls == M0: return not_needed
  caps = resolve_capability(cut.model)       # model-facts
  if caps.video_edit is None or caps.video_edit.videos < 1 or caps.video_edit.images unverified-and-needed:
        return unsupported(reason, suggest=route_project_models(...) 상위 후보)
  if cls == M4: return required              # BoneDry 필수, Three.js 폴백 없음(DES-46)
  if cls in (M1, M2): score = narrative_weight(cut)   # §5.3
        return recommended if score >= θ else not_needed(reason="low narrative weight")
  if cls == M3: return risk_review(risks=cut.risks, alt="i2v")   # 조용히 켜지 않음, accepted_risk 필요
```

- 판정 근거(`reasons[]`, 입력 필드 값, 임계값 θ, 모델 능력 스냅샷)를 항상 기록한다.
- `narrative_weight` = (카메라 이동 크기 정규화 + 피사체 이동량 + 서사 핵심 컷 여부(훅/클라이맥스/반전) + 반복 사용 CAM 여부)의 가중합. 가중치·θ는 파일(`references/previs-planner-weights.yaml`)로 분리해 튜닝 가능하게 하고 **초기값은 문서에 기록된 보수적 값**(M1/M2 대부분 `recommended`). 튜닝은 실제 작품 결과로만(추정 금지).

### 5.3 산출물 `previs-plan-v1.json`

```json
{ "format": "previs-plan/1", "project": "...", "generated_at": "...",
  "cuts": [ { "cut": "C03", "verdict": "recommended", "motion_class": "M2",
              "reasons": [...], "inputs": {...}, "model_capability": {...},
              "board_patch": {"render_mode": "previs_v2v", "previs_ref": "CAM-03@v2"},
              "requires": ["camera_spec", "extras"], "approvals_needed": ["AP-VID"],
              "risk": {"accepted_risk_required": false}, "fallback": "i2v" } ],
  "plan_sha256": "..." }
```

### 5.4 CAM spec 초안 생성기

`previs_v2v/spec_draft.py`: 컷의 카메라 무빙 종류+크기(렉시콘의 수치 필드)·피사체 시작/끝 위치·샷 크기 → `CAM-nn@v1` 초안(JSON)과 `extras` 초안. **초안은 `status: draft`로만 쓰고**, cinematographer가 검토·`@v2`로 확정해야 `previs_ref`가 보드에 들어간다(확정은 감독 — 기존 cinematographer/SKILL 경계 유지). 수치를 만들 수 없는 경우(공간 앵커 부재)는 초안을 만들지 않고 `requires: camera_spec`으로 cinematographer에게 작업 배정.

### 5.5 오케스트레이션 연결

- `stage_bridge`: `previs_candidates` → `previs_plan`(플래너 호출, 읽기 전용 + `board_patch` 제안)으로 확장. `strict_findings`에 `previs_required_unplanned`(required인데 보드에 없음), `previs_unsupported`(능력 부재) 추가.
- 보드 기록은 `production-director`만(단일 기록자) — 플래너는 *패치 제안 + 적용 도구* `apply_previs_plan.py`를 주고 director 스킬이 실행하도록 `production-director/SKILL.md`에 단계 추가.
- 스킬 문서: 오케스트레이터/cinematographer/action-director/production-director SKILL에 "구조화 판정이 required/recommended이면 요청 없이 진행한다" 규칙과 승인 경계를 명시.

## 6. provider-neutral 모션 전이 (D3 해결)

### 6.1 core 계약 (구현: `previs_v2v/motion_transfer.py`, `previs_v2v/hosts/`)

```text
MotionTransferRequest(mode: video_edit|i2v, prompt, duration_s, aspect, motion_source, first_frame, reference_images, resolution)
HostCapabilities(host, modes, max_reference_images, aspects, min_gap_s, prompt_single_line, source)
PreparedCall(tool, command, arguments).envelope() -> sequence-generation-call/1 (submitted=False, call_sha256)
class MotionTransferAdapter(Protocol):
    capabilities(project) · preflight_items(which) · validate(req, project) -> [problem]
    resolve_model(run, req) · credits(run) · version(run)
    prepare(req, model, max_credits, out_file) -> PreparedCall
    submit(call, runner, sleeper) -> SubmitResult(status ok|FAIL|BLOCKED, blocked: cooldown|user_action|lock|credit_cap|recover_download)
    recovery_hint(result) · record_extra(version) · default_runner(cmd)
```

- core(`pipeline.py`, `bundle.py`, `plate.py` …)는 `gflow` 문자열을 모른다(게이트 테스트 `test_only_the_host_package_mentions_gflow`). 호스트 선택은 `--host` > 보드 헤더 `previs_host` > `hosts.DEFAULT_HOST`; 미등록 호스트는 `UnsupportedHost`로 컷이 FAIL(침묵 폴백 없음).
- 호스트 한계(ref 상한·aspect·최소 간격·한 줄 프롬프트)는 어댑터 `DEFAULT_ENDPOINT` + 프로젝트 `model-facts/hosts/<host>.json` 덮어쓰기(DES-47: 새 provider ID 금지). 번들 슬롯 상한은 `HostCapabilities.max_reference_images`로 결정되고 번들에 `slot_cap`/`slot_cap_source`가 기록된다(`SLOT_CAP=5`는 기본값으로만 남음). model-facts `mode_reference_caps.video_edit`와의 교차 검증은 해당 사실이 `verified`로 채워지는 시점의 후속 작업(저장소에는 아직 검증값 없음).
- 프롬프트는 호스트 중립 안전형(한 줄)로 항상 컴파일한다. 호스트별 직렬화(`render_prompt`)는 한 줄이 아닌 형식을 요구하는 호스트가 생길 때 추가한다(YAGNI).
- 제출 순서: ① 크레딧 게이트(`credit_gate.check`)와 번들 해시 재검증은 어댑터 호출 *앞*(core) ② `validate` → `resolve_model` → 간격 대기 → `prepare` → `submit`. `v2v_result.json`에 `host`·`host_version`·`call_sha256`(+호스트 추가 기록)을 남기고, 설치된 실행자는 `PreparedCall.envelope()`를 production `audit_native`로 대조할 수 있다(`qa/test_previs_envelope_audit.py`).
- 어댑터: `hosts/gflow.py`(기존 정책 이동, 명령 byte-identical 골든 테스트), `hosts/fake.py`(오프라인 계약·E2E용). 새 호스트 = `hosts/<name>.py` + endpoint 데이터 + 계약 테스트(`tests/test_previs_adapter_contract.py` 파라미터에 추가) 통과, core 수정 금지.
- `previs_i2v` 폴백도 같은 어댑터의 `mode="i2v"` 요청이며 허용 조합 판정은 `validate`가 한다.
- **지원 불가 조합:** 호스트가 요청(모드·ref 수·aspect)을 못 받으면 `validate`가 사유와 함께 FAIL — 제출 전에 막는다.

### 6.2 안전/비용

- AP-VID/크레딧 승인 게이트는 어댑터 *앞*(core)에 둔다 — 어댑터가 우회할 수 없다. 업로드 동의(예: gflow "no longer show")는 어댑터가 `BLOCKED(user_action)`으로 되돌릴 뿐 자동 수락하지 않는다(PV08 유지).
- 모든 호출은 `NativeCall.call_sha256`을 남기고 비밀키 스크러빙(`_scrub`)을 공용 유틸로 이동.

## 7. 후반 소비 (D2 후반부)

- P1로 previs 컷이 production 정식 clip이 되면 `build_handoff` → `PostIntake`는 **코드·스키마 변경 없이** previs 컷을 일반 take로 처리한다(P2 테스트 `video-postproduction-skills/tests/test_previs_intake.py`로 확인: sources·selections·handles·edit_order 동일).
- 출처(provenance)는 `SourceCaps`에 새 필드를 추가하지 않고, intake가 이미 핀으로 묶는 `snapshot`의 `Clip.provider_params`(`generation_mode: video_edit`, `previs_bundle`, 번들 경로)로 추적한다. 해시 안정을 위해 post 스키마는 변경하지 않는다(초안의 `SourceCaps.provenance`는 폐기).
- 대사·cue·audio_path는 P1에서 previs 컷이 일반 projection을 타므로 `cut_records`·coverage·Clip(`has_speech`, `post_deferred_cues`, `cut_audio_path=separate`)에 그대로 실린다.

## 8. 알고리즘 상세 요약

| 알고리즘 | 위치 | 핵심 | 복잡도/주의 |
|---|---|---|---|
| 플래너 판정 | `previs_v2v/planner.py` | 위 §5.2 순서 고정 규칙 + 가중합 | O(cuts), 결정적, 입력 해시로 `plan_sha256` |
| narrative_weight | 동 | 정규화 가중합, 가중치 YAML | 튜닝은 실측 후만 |
| 슬롯 선택 | `bundle.py` | 기존 우선순위(패널→인물→장소→소품→스타일) 유지, 상한만 `mode_reference_caps`로 | 탈락은 `dropped.delivered_as` 필수(BN06) |
| 호스트 호환 게이트 | `motion_transfer.compat` | `validate()` 결과 + model-facts 대조 | planner·production prepare 공용 |
| projection | `project_pre_to_pro` | 공통 컷 projection + previs 확장 필드 | 분기 제거로 대사 누락 해소 |
| 마이그레이션 import | `previs_import.py` | 매니페스트 → approved_reuse Take, 3중 증거 | 증거 없으면 pending |
| 제출 재시도/복구 | `hosts/*` | 호스트별 정책은 어댑터 내부 | core는 `BLOCKED(reason)` 열거형만 |

## 9. 테스트·QA 전략

- TDD. 각 페이즈는 *먼저 실패하는 테스트*(P0에서 인계 단절 재현 포함)로 시작.
- 계약 테스트 공용 스위트 `adapter_contract_tests`(fake·gflow 둘 다 통과).
- 골든: 기존 gflow 명령 인자열(`build_edit_command`/`build_i2v_command`) 동일성 스냅샷 — 이전 후에도 byte-identical.
- 회귀: 기존 `qa/test_w16_pipeline_fixes.py`, PBG02(“previs_v2v 컷은 GEN 패킷에 없다” → **의도 변경**: 정식 clip으로 들어가야 하므로 테스트를 새 계약으로 교체하고 CHANGELOG에 사유 기록).
- E2E 수직 슬라이스(P5): “액션 장면 쇼츠” 입력 → 플래너 자동 판정 → plate/bundle → (fake 어댑터로 제출) → handoff → post intake → 타임라인 포함. 실제 유료 호출은 사용자 승인 하의 1컷 수동 검증으로 분리.
- 페이즈 QA 게이트: ① 전체 단위·회귀 통과 ② 신규 린트/계약 통과 ③ 문서-코드 일치(`skill-descriptions.json`, CHANGELOG) ④ 독립 리뷰(가능 시 서브에이전트, 불가 시 명시) ⑤ 사용자 확인 후 다음 페이즈 배치.

## 10. 위험과 완화

| 위험 | 완화 |
|---|---|
| `bindings`가 asset의 video/`camera_motion`을 거부 | P0 spike에서 확인, 최소 패치 + 테스트 |
| projection 분기 제거로 기존 프로젝트 해시 변동 | 신규 필드는 기본값 생략, 마이그레이션 WARN, 골든 테스트 |
| model-facts에 `video_edit` caps가 대부분 unverified | `unsupported`/`default_unverified` 경로를 1급으로 처리, provider-doc-sync로 검증 채우기는 별도 작업(범위 밖) |
| 플래너 오탐(불필요 유료 생성) | 플래너는 *제안*만, 유료는 AP-VID 승인 필수, `recommended`는 사람에게 비용 포함 요약 노출 |
| gflow 이전 중 동작 회귀 | 골든 명령 스냅샷 + fake/gflow 계약 테스트, 이전은 코드 이동 후 동작 변경 분리 커밋 |
| production offline 원칙 훼손 | 어댑터는 production 외부(`previs_v2v/hosts`), production은 봉투 감사만 |

## 11. 범위 밖

새 provider 실제 연동(Kling/Runway video_edit 검증), BoneDry 품질/모션 라이브러리 확장, 후처리 카메라 보정(`camera_fix`) 개선, 자동 유료 실행.

## 12. 완료 기준 (goal)

모든 페이즈(P0–P5) 완료 + 각 페이즈 QA 통과 + 다음이 모두 참:
1. previs를 지시하지 않은 요청에서 플래너가 자동 판정·기록하고 plate/bundle까지 준비된다.
2. ready 상태 previs 클립이 production handoff → post intake → 타임라인에 일반 컷처럼 포함된다(대사·cue 유지).
3. `previs_v2v/` core 경로에서 `gflow` 문자열이 어댑터 모듈 밖에 없다(`rg gflow` 게이트) 이고 fake 어댑터로 전 구간 E2E가 통과한다.
4. 문서(prerequisites의 Blender 잔재 포함)·CHANGELOG·skill 정의가 코드와 일치한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-13 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 1b8019e | DES-75 §2.4 소급 기록 |
| 2026-12-14 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-14 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 f8e1a73 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
