# 39 — 프리비즈 유도 모션 번들: 정적 이미지 + 프리비즈 영상 + 프롬프트를 한 번에

- 문서 ID: `DES-39` · 상태: `active-r1` (2026-12-05, §11 범위 구현)
- 연계: [DES-35 previs_v2v](35-previs-v2v-camera-lock-contract.md)(플레이트 생성·카메라 QA) · [DES-37 참조 계획·생성 매니페스트](37-generation-manifest-and-reference-plan.md) · [DES-36 §8.3 크레딧 승인](36-preproduction-completeness-contract.md) · [DES-07 영상 프롬프트](07-video-prompt-spec.md) · [DES-10 컷 연결](10-cut-continuity-contract.md)
- 근거 표기: **[실행]** 이 세션에서 도구를 실제로 실행해 확인, **[코드]** 소스 확인, **[문서]** 기존 설계 문서, **[미검증]** 실험으로 확인되지 않음.

---

## 1. 한 줄 원칙 (사용자 결정, 2026-12-05)

> **이미지는 정적이다. 그 이미지가 어떻게 움직여야 하는지를 지시하는 것은 프리비즈의 일이고, 그것을 모델에 말로 전하는 것이 프롬프트의 일이다.**

| 소유 | 정하는 것 | 정본 산출물 |
|---|---|---|
| **이미지** (정적) | **무엇이 보이는가**: 인물 정체성, 의상, 장소, 소품, 구도·시작 상태, 화풍 | `REF-*` 기준 이미지, 컷의 스토리보드 패널 |
| **프리비즈** (영상) | **어떻게 움직이는가**: 카메라 궤적, 피사체 동선·방향, 타이밍, 컷 길이 | 카메라 명세 `CAM-nn@vN` → 플레이트 영상 |
| **프롬프트** | **둘을 묶는 말**: 각 이미지의 역할, 모션은 영상을 따를 것, 바꾸면 안 되는 것 | `V2V` 프롬프트(VPR의 변형) |

세 소유가 섞이면 결함이 난다: 이미지로 모션을 정하려 하거나(정적이라 불가), 프리비즈의 회색 외형이 결과에 남거나(§6 누수), 프롬프트가 모션을 다시 서술해 영상과 어긋난다(§5 규칙).

## 2. 현황과 구멍 (DES-35 구현 상태를 코드·실행으로 확인)

| ID | 사실 | 근거 |
|---|---|---|
| G1 | `gflow_runner.build_edit_command`는 `refs`를 받지만 `pipeline._stage_v2v`는 넘기지 않는다. 결과 기록은 `"refs": []`로 고정, CLI에 `--ref` 옵션 없음. **플레이트와 프롬프트만 올라가고 샷 이미지·시트는 같이 올라가지 않는다** | [코드] |
| G2 | V2V 프롬프트는 사람이 `--prompt`나 `v2v_prompt.txt`로 준다. VPR·콘티·카메라 명세와 연결되지 않는다 | [코드] |
| G3 | 어떤 컷이 `previs_v2v`가 될지는 감독의 수동 지정뿐이다. 모션 유형으로 후보를 판정하는 규칙이 없다 | [코드] |
| G4 | 플레이트·참조·프롬프트가 DES-37 생성 매니페스트(GMF)에 동결되지 않는다. `video-production-skills`는 `previs`를 모른다 | [코드] |
| G5 | 이 경로는 DES-36 §8.3 크레딧 승인 없이 `gflow video edit`를 실행한다. 자체 `--max-credits 100`만 있다 | [코드] |
| G6 | 폴백 사다리(DES-35 §6.1)의 `previs_i2v` 단계는 문서뿐이고 명령 빌더도 없다 | [코드] |
| G7 | 플레이트의 회색 외형이 결과에 남는지(누수)를 보는 검사가 없다 | [코드] |
| G8 | 참조 이미지를 **함께** 줬을 때 모션 고정이 유지되는지는 실험된 적 없다. DES-35 스파이크는 모두 참조 없이 한 것이다 | [문서] DES-35 §9, [미검증] |

## 3. 영상 모델이 실제로 받을 수 있는 입력 [실행: gflow 0.114.0, `--help`·`gflow models --json`, 2026-12-05]

| 모드 | 명령 | 입력 | 모션 가이드 영상 | 정적 이미지 | 비고 |
|---|---|---|---|---|---|
| t2v | `video t2v` | 프롬프트 | 불가 | 불가 | |
| i2v | `video i2v` | 시작 프레임 [+ 끝 프레임] + 프롬프트 | 불가 | 프레임으로만 | **프레임과 `--ref`는 동시 사용 불가**(`gen`이 사용 오류로 거절). 끝 프레임 사용 시 `omni-1.2-flash`는 최대 10초 |
| r2v | `video r2v` | `--ref` 이미지(요소) + 프롬프트 | **불가**: "영상 클립은 `--ref`가 아니다" | 가능(모델별 상한 3~7) | 모션을 말로만 지시 |
| **edit** | `video edit SOURCE PROMPT` | **영상** + 프롬프트 + `--ref` 이미지 ≤ **5**(CLI 상한) | **가능**(SOURCE) | **가능**(`--ref`) | 모델 `omni-1.2`·`omni-1.2-flash`·`omni-flash`만. 길이 3~15초(`omni-1.2-flash`). `--aspect`는 로컬 영상 SOURCE에만 |
| extend/chain | | 기존 클립/마지막 프레임 | 이어쓰기 | 불가 | 컷 연결용, 이 설계 범위 밖 |

결론 (이 설계의 기술적 기반):
1. **모션 가이드(프리비즈 영상)와 정적 이미지를 한 번에 올릴 수 있는 모드는 `video edit` 하나**이고, gflow 자신도 그렇게 안내한다.
2. 따라서 모션이 있는 컷은 **번들 = {플레이트 영상(SOURCE), 이미지 ≤5(`--ref`), 프롬프트}** 로 `edit`에 보낸다.
3. 상한은 **5**다. `gflow models`의 `ref_cap: 7`은 r2v/모델 측 값이고 `edit` CLI는 5까지만 받는다. 더 작은 쪽(5)을 쓴다.
4. 다른 공급자(Higgsfield·fal 등)의 동일 기능 여부는 **조회하지 않았다**[미검증]. 이 설계는 gflow 기준이며 공급자는 모델 사실 레지스트리(`model-facts`)에 `mode_reference_caps.video_edit`로 기록하고 번들 규칙은 그 값으로 일반화한다.

## 4. 컷 모션 분류와 모드 선택

카메라 명세(`camera-spatial-1.0`)와 사이드카 `extras.json`에서 결정론적으로 판정한다(`bundle.classify_motion`).

| 클래스 | 조건 | 모드 | 이유 |
|---|---|---|---|
| **M0 정지** | 카메라 키프레임 변화 없음, 움직이는 피사체 없음 | `i2v`(패널을 시작 프레임) 또는 `still_motion` | 프리비즈가 줄 모션이 없다 |
| **M1 카메라** | 카메라 위치·타깃·화각 변화, 피사체 정지 | **`previs_v2v`** | 카메라 드리프트 방지가 핵심(DES-35 §1) |
| **M2 피사체** | 마네킹 보행·동선(`gait`) 지정 | **`previs_v2v`** | 동선·방향 고정(DES-35 §9.2~9.3) |
| **M3 위험** | `bundle-input.json`의 `risk`에 `multi_occlusion`·`fast_action`·`hand_closeup` 중 하나, 또는 움직이는 피사체 ≥ 3 | **`i2v` 권고** + 경고 | DES-35 §9 미검증 영역. 감독이 명시적으로 `previs_v2v`를 유지하면 `accepted_risk` 기록 |

카메라 무빙 유형(`camera_move`): `pan`/`tilt`(위치 고정·타깃 이동), `dolly`(타깃 고정·위치가 시선 방향으로 이동), `truck`(옆 이동), `orbit`(타깃 고정·수평 반경 유지·각도 15° 초과 변화), `crane`(수직 이동), `track`(위치·타깃이 같이 이동), `zoom`(화각만), `static`. `orbit`·`crane`·`track`은 시차가 커서 카메라 일치 자동 지표가 무효(`parallax: true`, DES-35 §6)다.

**제안일 뿐이다.** 모드를 확정하는 것은 감독이다(콜시트의 `render_mode`). `stage_bridge`는 후보와 이유를 보여 줄 뿐 CSV를 바꾸지 않는다.

## 5. 모션 번들 (`motion-bundle.json`)

컷 디렉터리 `04_board/previs/<cut>/`에 둔다. 프리(P6)에서 만들고, QA4가 검수하고, 생성 매니페스트(§8)가 바이트를 동결하고, 프로덕션이 그대로 보낸다.

```json
{
  "format": "motion-bundle/1", "cut": "S01-C03", "gen": "GEN-01", "mode": "previs_v2v",
  "motion": {"class": "M2", "camera_move": "track", "parallax": true, "duration_s": 5.0,
             "plate": {"path": "plate_S01-C03.mp4", "sha256": "…", "spec": "CAM-03@v2", "engine": "BLENDER_WORKBENCH"}},
  "refs": [
    {"slot": 1, "role": "start_continuity", "asset": "REF-S01-C03-panel@v1", "path": "…", "sha256": "…"},
    {"slot": 2, "role": "identity_ref",     "asset": "REF-CHR-01-front@v1", "path": "…", "sha256": "…", "subject": "CHR-01"},
    {"slot": 3, "role": "location_ref",     "asset": "REF-LOC-01-view-front@v1", "path": "…", "sha256": "…"}
  ],
  "dropped": [{"asset": "REF-PRP-02-state-a@v1", "role": "prop_state", "reason": "slot_cap", "delivered_as": "text_anchor"}],
  "prompt": {"path": "v2v_prompt.txt", "sha256": "…", "compiled_from": ["bundle-input.json", "CAM-03@v2.json", "VPR-01.refplan.json"]},
  "model": null, "no_refs_reason": null, "findings": []
}
```

### 5.1 참조 이미지 선택 (슬롯 5개)

후보의 정본은 **그 GEN의 참조 계획**(DES-37 `VPR-nn.refplan.json`)이다. `delivery: reference`로 선언된 요소만 후보이고, 번들이 임의로 새 이미지를 끌어오지 않는다(DES-37 원칙 3: 프로덕션이 에셋을 새로 만들지 않는다). 후보의 파일·해시는 원장(`Ledger.resolve`)에서 해석하고 바이트가 원장과 다르면 차단한다.

우선순위(앞쪽이 먼저 슬롯을 얻는다):

| 순위 | 역할 | 규칙 |
|---|---|---|
| 1 | `start_continuity` — **그 컷의 스토리보드 패널** | 시작 상태·구도·화풍을 고정한다. **절대 탈락시키지 않는다**(있으면). 정적 이미지의 핵심이다 |
| 2 | `identity_ref` — 화면에 나오는 인물 | 인물당 1장(정면, 얼굴이 보이는 뷰). 화면 시간 순. **최대 3명**. 초과 인물은 `text_anchor`로 강등하고 `dropped`에 기록 |
| 3 | `location_ref`·`set_ref` | 카메라 방향과 맞는 뷰 1장 |
| 4 | `prop_state` | 서사 소품(PV06 등록 소품) |
| 5 | `costume_ref`·`style_ref`·`env_ref` | 남는 슬롯 |

- 5장을 넘으면 낮은 순위부터 `dropped(slot_cap)`로 내리고, **프롬프트로 대신 전달**(`delivered_as: text_anchor`)된 사실을 기록한다. 조용히 버리지 않는다.
- 참조가 0장이면 `no_refs_reason`(예: 사물만 있는 세트)이 필수다. 없으면 번들 검사 BN04 실패.
- 같은 에셋을 두 슬롯에 넣지 않는다(바이트 해시 기준).
- 역할 어휘는 `cp2/references.py`의 `ROLES`를 그대로 쓴다. 플레이트 영상은 이미지 슬롯이 아니므로 refplan에 `role: camera_motion`, 슬롯 예산 `videos: 1`로 선언한다(DES-37 `slot_budget`).

### 5.2 번들 입력 `bundle-input.json` (video-prompt-engineer가 작성)

모델이 정할 수 없는 **의도**만 사람이 적는다. 나머지는 명세·참조 계획에서 계산한다.

```json
{"cut": "S01-C03", "gen": "GEN-01", "refplan": "06_prompt/VPR-01.refplan.json",
 "subjects": [{"id": "CHR-01", "name": "the shopkeeper", "facing": "toward the camera", "action": "walks from left to right"}],
 "appearance": "worn cotton apron, fluorescent laundromat light, muted teal palette",
 "risk": [], "accepted_risk": null}
```

## 6. V2V 프롬프트 컴파일 (`bundle.compile_prompt`, 결정론)

프롬프트는 **네 블록**을 고정 순서로 쓴다. 모션 문장은 명세에서 **계산**하고 사람이 다시 쓰지 않는다(§1: 프롬프트가 모션을 다시 정하면 영상과 어긋난다).

| 블록 | 내용 | 출처 |
|---|---|---|
| **M 모션** | "Follow the source video exactly: camera `<move>` over `<T>` s; `<subject>` `<action>`, facing `<facing>`." | 명세 키프레임(카메라), `bundle-input.subjects`(피사체) |
| **R 참조 결속** | 슬롯마다 한 문장: "Image `N` is `<role phrase>` of `<name>`: use it for `<imports>` only; do not take its `<excludes>`." | 번들 `refs`, refplan의 `imports`/`excludes` |
| **A 외형·조명** | 장소·재질·조명·인물 외형 | `bundle-input.appearance`(승인된 VPR B블록 문장), 탈락한 참조의 `text_anchor` 문장 |
| **I 불변 조건** | 고정 문장 5개: ① 소스 영상의 카메라 움직임·프레이밍·피사체 위치·방향·타이밍을 유지 ② **소스 영상은 회색 프록시다. 회색 색감·체커 바닥·박스 형태를 재현하지 말고 참조 이미지의 외형·질감으로 바꿔라** ③ 인물·사물을 추가하지 마라 ④ 컷 분할 없이 한 샷 ⑤ 글자·로고·음악 없음 | 고정 |

**한 줄 규칙·이동 크기 (2026-12-05 실제 실행에서 발견)**: ① 프롬프트는 **줄바꿈 없는 한 줄**이다. 블록을 줄로 나눴더니 gflow가 제출 전에 `ui-selector-drift`("입력란이 편집 프롬프트와 다르다")로 거절했다. ② M 블록은 카메라 동작 동사만이 아니라 **이동 크기**를 명세에서 계산해 쓴다(예: "6.0 m에서 4.6 m, 조준점의 사물이 약 30% 더 크게", 팬·틸트·오빗은 각도, 크레인·트럭은 미터, 줌은 화각 비). 동사만 줬을 때 카메라 전진이 명세의 30%가 아니라 3~9%만 재현됐다. 재실험에서 3~9%가 약 13~15%로 올랐지만 명세의 30%에는 못 미쳤다(§9.2).

**린트 (`bundle.lint_prompt`, 코드 BN-P)**: 모든 슬롯이 R 블록에 번호로 나온다 · 모든 피사체에 방향 문장이 있다(PV05) · 모션 블록의 `camera_move`가 명세 판정과 같다 · 회색 프록시 문장(I-②)이 있다 · 이미지 경로·해시가 프롬프트에 새지 않는다 · BGM/음악 지시가 없다(DES-07) · 길이가 모델 사실 `prompt_chars_max`가 `verified`일 때 그 이하(없으면 검사 안 함, 추정 금지) · 이동 크기 문장이 프롬프트에 있다(BN-P08).

## 7. 파이프라인 변경 (프리/프로 분리)

DES-35의 한 파이프라인(`plate → v2v → qa → handoff`)을 **무료 단계(프리)** 와 **유료 단계(프로)** 로 나눈다. 유료 호출 전의 입력이 전부 프리에서 동결되게 하려는 것이다.

| 단계 | 소속 | 비용 | 내용 |
|---|---|---|---|
| `plate` | 프리 P6 | 무료(로컬 Blender) | 기존. 출처 해시(PV03) |
| **`bundle`** (신규) | 프리 P6 | 무료 | 후보 수집 → 슬롯 선택 → 프롬프트 컴파일·린트 → `motion-bundle.json`·`v2v_prompt.txt` 기록. 원장 등록 후보(`register_candidates`: 플레이트 `REF-<cut>-plate`)를 출력(등록은 감독만, 단일 기록자) |
| QA4 | 프리 | | 번들 검사 BN01–BN08(§9) |
| `v2v` | **프로** | **유료** | 번들이 있고 해시가 그대로일 때만. `--ref` 전달, 크레딧 승인 확인, 결과에 `refs`(역할·해시) 기록 |
| `qa`·`handoff` | 프로 | | 기존 + §6.1 외형 적합·누수 항목 |

`v2v` 단계의 새 규칙:
- 번들(`motion-bundle.json`)이 없으면 `FAIL`("run bundle first"). 플레이트·참조·프롬프트의 sha256이 번들과 다르면 `FAIL(bundle_changed)` — 제출 직전에 바이트를 바꿔 끼울 수 없다.
- 모델 해석에 `ref_count`를 넘긴다(`resolve_model(..., ref_count=N)`).
- **크레딧**: `credit_gate.check(AP-VID)`가 통과해야 한다(DES-36 §8.3). 승인되면 한도를 두지 않는다(사용자 결정). 즉 `--max-credits`를 명시하지 않으면 `--no-max-credits`를 쓴다. `CP2_CREDIT_GATE=off`(테스트)에서는 기존 기본 100을 유지한다.
- 결과 JSON의 `refs`는 번들의 슬롯·역할·해시를 그대로 기록한다(`[]` 고정 폐기).

## 8. 프로덕션·생성 매니페스트 연결 (DES-37)

- 프리는 플레이트를 원장에 `REF-<cut>-plate`(영상)로 등록하고 refplan에 `role: camera_motion`, `delivery: reference`로 선언한다. GMF 동결(`freeze_gmf`)은 refplan의 참조 에셋 바이트를 이미 동결하므로, 플레이트·패널·인물·장소 이미지가 모두 GMF `reference_assets`에 들어간다 [코드: `GmfGen.reference_assets`].
- `previs_v2v` 컷의 VPR 사이드카는 `render_mode: previs_v2v`와 `previs_bundle: <path>`를 가진다. 번들의 프롬프트 바이트가 QA4가 승인한 VPR 변형과 같아야 한다(DES-37 원칙 2).
- 번들 manifest(`previs-v2v-manifest.json`, DES-35 §10)의 `v2v.refs`가 번들 `refs`와 일치해야 인계가 유효하다.

## 9. QA

**QA4 번들 검사 (기계, `bundle.check_bundle`)**

| ID | 규칙 |
|---|---|
| BN01 | `motion-bundle.json`이 있고 형식·필드가 맞다 |
| BN02 | 플레이트 파일 해시가 번들·`plate_meta.json`(PV03)과 같다 |
| BN03 | 모든 참조가 원장 `current`이고 파일 해시가 원장과 같다 |
| BN04 | 이미지 슬롯 ≤ 5, 참조 0장이면 `no_refs_reason` 필수, 중복 해시 없음 |
| BN05 | 컷의 패널(`start_continuity`)이 후보에 있었다면 슬롯 1에 있다(탈락 금지) |
| BN06 | `dropped`의 모든 항목에 `delivered_as`가 있다(조용한 탈락 금지) |
| BN07 | 프롬프트 린트(§6) 통과, 프롬프트 해시가 번들과 같다 |
| BN08 | M3이면 `accepted_risk`가 기록돼 있다 |

**생성 후 QA (판단, 시각 증거 필수, DES-35 PV07 준용)** 추가 항목:
- **외형 적합**: 인물 얼굴·의상·소품이 슬롯의 참조 이미지와 같은가(참조 이미지와 결과 프레임을 나란히 놓은 비교 이미지를 열어 판정).
- **누수**: 결과에 회색 체커·박스 형태·단색 회색 색감이 남지 않았는가. 자동 보조 지표(평균 채도, 저채도 픽셀 비율)는 `REVIEW` 신호로만 쓰고 단독 PASS/FAIL을 내지 않는다 [미구현, §11].
- **모션 적합**: 기존 카메라 일치 QA(DES-35 §6) — 참조 이미지를 붙여도 모션이 유지되는지가 G8의 핵심 검증 대상이다.

### 9.1 G8 실험 결과 (2026-12-05 실행)

같은 카메라 명세·피사체 동선(마네킹이 5초 동안 왼쪽→오른쪽으로 걷고 카메라가 6.0 m → 4.6 m 전진)으로 두 컷을 `omni-1.2-flash`로 생성했다. A = 플레이트 + 손으로 쓴 짧은 프롬프트(현행), B = 플레이트 + 참조 3장(컷 패널·인물·장소) + 컴파일된 프롬프트. 입력 이미지는 직접 그린 단순 일러스트다. 근거 그림·수치·재현 스크립트: [`docs/research/2026-12-05-previs-bundle-g8/`](../../../docs/research/2026-12-05-previs-bundle-g8/README.md).

| 질문 | 결과 |
|---|---|
| 참조를 같이 올리면 외형이 바뀌는가 | **예**(청록 벽·창문·나무 바닥·주황 재킷). A는 회색 플레이트를 거의 그대로 냈다 |
| 회색 누출 | B 저채도 픽셀 1.7% / A 100% |
| 피사체 동선·방향 유지 | **예**: 카메라 모델 예상 위치와 평균 오차 16 px(1.3%), 상관 0.9999, 오른쪽을 보며 걸음 |
| **카메라 전진 유지** | **약하게만**: 창문 크기 증가 3~9% (명세 약 30%) |
| 비용 | A·B 각 35 크레딧(고지한 15의 2.3배). 같은 날 재실험(§9.2)은 15였다. 35의 원인은 확인하지 못했다(공유 프로필) |

해석(확정 아님): 정적 이미지는 외형을, 프리비즈는 피사체 동선을 정하는 분업이 작동했다. 카메라 전진은 약해졌고, 원인은 (a) 프롬프트가 이동 크기를 말하지 않았거나 (b) 참조가 평면 일러스트라 깊이 시차가 억제됐을 가능성이다. 표본은 컷 1쌍이라 일반화하지 않는다.

### 9.2 재실험: 이동 크기 문장 (2026-12-05 실행, 1컷)

같은 컷·같은 참조에서 M 블록에 명세로 계산한 이동 크기("6.0 m에서 4.6 m, 조준점의 사물이 약 30% 더 크게")만 더했다. 근거: [`docs/research/2026-12-05-previs-bundle-g8/`](../../../docs/research/2026-12-05-previs-bundle-g8/README.md).

| | 크기 문장 없음(B) | 있음(C) | 명세 기대값 |
|---|---|---|---|
| 창문 크기 증가(가로/세로) | 8.4% / 8.2% | **12.8% / 14.7%** | 약 30% |
| 피사체 x 위치 오차 | 평균 15.7 px, 상관 0.9999 | 평균 24.1 px, 상관 0.9974 | |
| 회색 누출 | 1.7% | 1.4% | |

- 이동 크기 문장은 **효과가 있었다**(약 1.6~1.8배). 그러나 기대값의 절반 이하이고, 컷당 한 번씩이라 생성 간 편차를 모른다. 남은 차이가 평면 일러스트 참조 때문인지 모델 한계인지는 이 실험으로 가를 수 없다.
- 피사체 동선은 여전히 잘 유지되지만 오차가 약간 늘었다. C의 첫 몇 프레임은 인물이 정면에 가깝다가 오른쪽을 본다.
- **결론**: 번들은 "정적 이미지가 외형, 프리비즈가 피사체 동선"의 분업에는 쓸 만하다. **카메라 움직임의 정확한 재현을 이 방식에 기대지 않는다.** 카메라 움직임이 서사에 중요한 컷은 시각 QA로 판정하고, 정도가 중요하면 폴백이나 편집 단계 줌·팬(포스트)을 같이 설계한다.
- 비용: 이번 컷 15 크레딧. 이전 실험 A·B는 각 35였고 원인은 불명이다. 다음 고지는 "컷당 15~35 관측, 견적 아님"으로 표시한다.

### 9.3 다음 실험 후보 (준비 완료, 유료 제출 승인 대기)

준비: 5컷(V1~V3 편차, M 배율 1.5, D 입체 참조)의 플레이트·번들을 만들고 검사까지 마쳤다. 입체 참조는 Blender Workbench로 렌더한 같은 방·같은 인물이다(원근·음영 단서). `bundle-input.json`의 `magnitude_gain`(dolly·zoom 전용, 기본 1)이 이 실험용으로 추가됐다. 제출은 §8.3 고지·승인 뒤에 한다.

(1) 같은 프롬프트로 같은 컷을 2~3회 더 생성해 생성 간 편차를 잰다. (2) 깊이 단서가 있는 입체 참조(실사풍 렌더)로 같은 비교를 한다. (3) 이동 크기를 더 크게 지시(예: 목표 확대율을 명세의 1.5배)해 보정 가능한지 본다. 각각 유료이며 §8.3 고지·승인이 필요하다.

## 10. 폴백 사다리 (DES-35 §6.1 구체화)

| 순서 | 모드 | 입력 | 한계 |
|---|---|---|---|
| 1 | `previs_v2v` 재제출 | 프롬프트·방향 표지·참조 조정(최대 2회) | |
| 2 | `previs_i2v` | **시작 프레임 = 컷 패널(정적 이미지)**, 선택 끝 프레임 = 끝 패널, 프롬프트에 모션 문장(M 블록) | **참조 이미지 `--ref`를 같이 줄 수 없다**(§3). 패널이 인물·장소 외형을 이미 담고 있어야 한다. 카메라 중간 궤적은 고정되지 않는다. 끝 프레임 사용 시 최대 10초 |
| 3 | 일반 `i2v` | 패널 + 프롬프트 | 카메라 드리프트 가능 |

폴백은 `render_mode`를 몰래 바꾸지 않고 매니페스트에 `fallback_from: previs_v2v`와 사유를 남긴다(PV09). `previs_i2v`의 명령은 `gflow_runner.build_i2v_command`가 만든다.

## 11. 구현 상태 (2026-12-05)

| 항목 | 상태 | 위치 |
|---|---|---|
| §4 모션 분류·모드 추천 | **구현** | `scripts/previs_v2v/bundle.py` `classify_motion`, `candidates_for_board`, CLI `bundle.py suggest` |
| §5.1 참조 선택(슬롯 ≤5, 패널 우선, 인물 ≤3, 조용한 탈락 금지) | **구현** | `select_refs`, `gather_candidates`(원장 해시 대조) |
| §6 프롬프트 컴파일·린트 BN-P01~P08(한 줄, 이동 크기) | **구현** | `compile_prompt`, `lint_prompt`, `classify_motion().magnitude` |
| §5·§9 번들 작성·QA4 검사 BN01~BN08 | **구현** | `build_bundle`, `check_bundle`, CLI `bundle.py check` |
| §7 `bundle` 단계, `v2v`의 번들 소비·`--ref` 전달·해시 가드·크레딧 승인 확인·한도 없음(승인 후) | **구현** | `pipeline.py`. 번들 없이 보내려면 `--legacy-no-refs`(기록됨) |
| §10 `previs_i2v` 명령 빌더(프레임만, `--ref` 금지, 끝 프레임 ≤10초) | **구현**(빌더만) | `gflow_runner.build_i2v_command` |
| `stage_bridge`: P6 무료 단계 / QA4 번들 검사 / GEN 유료 단계 안내, `previs_candidates` 필드 | **구현** | `scripts/stage_bridge.py` |
| 이동 피사체 컷의 자동 카메라 지표 `auto_na` 처리 | **구현** | `pipeline._stage_qa`, `_has_moving_subject` |
| 오케스트레이터·부서 SKILL·DES-35 연결 문구 | **반영** | |
| §8 GMF 동결 | **코드 변경 없음**: GMF가 refplan의 참조 에셋 바이트를 이미 동결한다. 플레이트 `REF-<cut>-plate` 등록은 감독 절차(`bundle`이 `register_candidates`로 알려 줌) | |
| `previs_i2v` 폴백 **실행 단계**(파이프라인에서 호출) | **미구현** | 빌더만 있음 |
| 누수 자동 지표(§9) | **미구현** | 시각 QA 항목으로만 존재 |
| §9.1~9.2 G8 실험·재실험 | **실행함**: 외형·동선 유지, 카메라 전진은 이동 크기 문장으로 8%→13~15%(기대 30%). 생성 간 편차·입체 참조는 **미실행**(§9.3) | `docs/research/2026-12-05-previs-bundle-g8/` |
| 다른 공급자의 영상+이미지 동시 입력 | **미조회** | |
| 실제 gflow·Blender 호출 | 단위 테스트는 가짜 러너. **실제 호출은 G8 실험으로 1쌍 검증**(`bundle`·`v2v`·크레딧 게이트·`--ref` 전달·시각 QA 기록). 폴백·`handoff`·다른 컷 유형은 실제 호출 검증 없음 | |

### 11.1 알려진 한계

- 참조를 붙인 `edit`: 외형 전환·회색 누출 제거·피사체 동선은 1쌍으로 확인했고, 카메라 전진은 약해졌다(§9.1). 표본이 작고 입력이 직접 그린 평면 일러스트라 일반화하지 않는다. 실사풍 참조·다인물·클로즈업은 미검증.
- 이 컷에서 기존 자동 카메라 지표(DES-35 §6)는 눈으로 본 결과와 어긋났다(B `REVIEW`, 플레이트를 복사한 A `auto_pass`). 그래서 `qa` 단계는 명세·extras에 움직이는 피사체(보행·포즈 키·`subject_tracks`)가 있으면 지표를 자동으로 `auto_na`로 처리하고 사유(`auto_na_reason: moving_subject`)를 `camera_qa.json`에 남긴다. 시각 QA가 판정한다.
- 크레딧 단가: 관측 35, 35, 15(공유 프로필의 잔액 차이, 원인 불명). 고지에는 범위(15~35)와 "관측값이며 견적이 아니다"를 쓴다.
- `ref_cap`: CLI 5장 한도를 쓴다. 모델 쪽 값(7)은 `edit`에서 쓸 수 있는지 확인하지 않았다.
- 모션 분류는 카메라 키프레임의 첫·끝만 본다(중간에 방향이 바뀌는 궤적은 단일 유형으로 뭉개짐). 사이드카 `extras.json`의 `gait`가 `idle/none/stand/still`이 아니면 움직이는 피사체로 센다.
- `bundle-input.json`의 피사체 방향·동작 문장은 사람이 쓴다. 코드는 명세의 `facing_deg`를 문장으로 번역하지 않는다(좌표 규약을 확정하지 못해 추정하지 않음).
- 번들 린트의 `prompt_chars_max`는 `model-facts`에 검증된 값이 없어서 기본으로는 검사하지 않는다.
