# 35 — 3D 프리비즈 → V2V 카메라 락 (`previs_v2v`) 컷 계약

- 문서 ID: `DES-35` · 상태: `active` (2026-12-04 구현·스모크 완료). 카메라 일치 임계값은 잠정.
- 상위/연계: [DES-01 파이프라인·게이트](01-pipeline-and-gates.md) · [DES-03 아티팩트·인덱스](03-artifact-index.md) · [DES-07 영상 프롬프트 규격](07-video-prompt-spec.md) · [DES-10 컷 간 연결](10-cut-continuity-contract.md) · [DES-13 실행 안전](13-execution-safety-contract.md) · [DES-16 하이브리드](16-hybrid-still-i2v-contract.md) · [공간 프리비즈](../../storyboard-artist/references/spatial-previs.md)
- 설계 기록·근거: [2026-12-04 설계 기록](../../../docs/superpowers/specs/2026-12-04-previs-v2v-camera-lock-design.md) §8, 스파이크 자료 `docs/research/2026-12-04-previs-v2v-spike/`
- 출처 아이디어: X @leaf_sanren 2128348753279238189 (3D 모델로 카메라를 고정하고 Flow V2V로 실사화). **구조·원리만** 가져온다. 참조 영상 복제가 아니라 **우리 오리지널 컷의 카메라 일관성과 카메라 셋업 자산화**가 목적이다.

---

## 1. 목적과 활성화

카메라 무빙·공간 관계가 이야기 이해에 중요한 컷은 I2V가 카메라를 임의로 바꾸는 드리프트 위험이 있다. 이 계약은 해당 컷만 **수치 카메라 → 회색 모델 플레이트 영상(BoneDry, 폴백 Three.js) → V2V 표면 생성**으로 만들어 카메라와 구도를 결정론으로 고정한다.

- 활성화 단위는 **컷**이다. `04_board/index.csv`의 `render_mode` 값에 `"previs_v2v"`를 추가한다(기존 `i2v` | `still_motion`에 이어 세 번째 값). **기록은 감독이 하지만 판정은 수동이 아니다**: DES-60의 플래너가 구조화된 연출 정보(CAM 명세·`previs-intent/1`)로 컷별 판정을 내고 `apply_previs_plan.py`가 감독 기록을 돕는다. 사용자가 previs를 지시할 필요는 없으며, 외부 업로드·유료 생성·위험 수용만 기존 승인 체계를 따른다.
- 허용 `production_tier`: `studio_full`, `hybrid_still_i2v`. `silent_animatic`은 AI 영상 생성이 없으므로 금지(`IX12`). 기존 경로·원장·스키마·해시 호환은 손실 없이 보존한다.
- 라우팅: 새 `route`를 만들지 않는다(장르가 아니라 컷 기법). 감독이 콜시트에서 컷에 모드를 지정하고, `R-LIVE`·`R-HYBRID`·`R-MV`·`R-NARRATION` 등 AI 영상 생성이 있는 경로에서 쓴다.
- **쓰는 컷**: 의미 있는 카메라 무빙(돌리·팬·오비트·추적), 반복 공간의 방향·가림·거리 일관성, 시리즈에서 재사용하는 카메라 셋업(`CAM-nn`).
- **쓰지 않는 컷**: 고정 카메라 단순 컷, 클로즈업 손·표정 연기가 핵심인 컷(§9 한계), 빠른 액션·다인물 가림이 핵심인 컷(미검증).

## 2. 가드레일

번호는 구현 시 `index_lint.py`의 기존 `IX` 체계에 맞춰 재배정한다(`PVxx`는 이 문서 내 임시 식별자).

| ID | 규칙 |
|---|---|
| PV01 | `previs_v2v` 컷은 `previs_ref`(카메라 명세 ID, §3)를 가져야 한다. 없으면 차단. |
| PV02 | `silent_animatic`에서 `previs_v2v` 금지. `studio_full`·`hybrid_still_i2v`만 허용. |
| PV03 | 플레이트는 **우리 카메라 명세에서 렌더**한 것이어야 한다. 외부·참조 영상의 프레임·궤적 추출물을 플레이트로 쓰지 않는다(§8 권리). 코드 강제: 파이프라인이 렌더한 플레이트의 sha256을 `plate_meta.json`에 기록하고, 재개 시 해시가 없거나 다르면 `FAIL(PV03)`. |
| PV04 | V2V 입력 영상의 길이·fps·화면비는 컷의 목표 사양과 일치하거나 매니페스트에 변환 근거가 있어야 한다. |
| PV05 | 인물이 있으면 플레이트에 **얼굴 방향 표지**가 있고 프롬프트에 방향이 명시돼야 한다(§4 R4). |
| PV06 | 서사에 중요한 소품은 대비 재질·충분한 크기로 플레이트에 있고, QA 필수 항목으로 등록된다(§4 R5, §6). |
| PV07 | 카메라 일치 QA에는 **시각 검수 증거 파일 경로**가 필수다. 자동 지표만으로 PASS 불가(§6). 증거는 컷 디렉터리 안의 비어 있지 않은 이미지(`.png/.jpg/.jpeg/.webp`)여야 하며 절대경로·`../`·비이미지 파일은 증거로 인정하지 않는다(`manifest.evidence_ok`). |
| PV08 | 외부 전송(영상 업로드)·크레딧 소비·원격 렌더는 승인 범위 안에서만(§7). 에이전트가 제3자 동의 창을 대신 수락하지 않는다. |
| PV09 | 폴백으로 내려간 컷은 `render_mode`를 몰래 바꾸지 않고 매니페스트에 `fallback_from: previs_v2v`와 사유를 기록한다. `previs_i2v`는 `camera_lock: not_fixed`와 카메라 궤적 비고정 한계를 함께 기록한다. |

## 3. 카메라 명세 = 우리의 카메라 라이브러리

- 정본 입력: `camera-spatial-1.0` 수치 명세(`~/.local/share/contents-production-skills/camera-spatial-design`, 검증기 `spatial_spec.py`). 플레이트 렌더러는 [DES-46](46-bonedry-plate-and-complex-motion-contract.md)(BoneDry 기본)과 [DES-50](50-threejs-plate-fallback-and-viewer.md)(Three.js 폴백·뷰어)이 정한다. Blender는 더 이상 쓰지 않는다. 샷 ID와 잠긴 배치는 유지한다.
- 촬영감독(`cinematographer`)의 반복 셋업 `CAM-nn`을 **명세 파일로 저장**하고 컷의 `previs_ref`(예: `CAM-03@v2`)로 참조한다. 같은 `CAM-nn`은 회차·작품을 넘어 재사용한다. 이것이 이 기법을 "우리 것"으로 만드는 자산이다.
- 명세 수정 시 버전을 올리고, 이미 승인된 컷이 참조한 버전은 건드리지 않는다.
- 새 필수 CSV 열을 만들지 않는다(DES-10 원칙). `previs_ref`는 선택 열이며 `render_mode == previs_v2v`일 때만 필수. 그 외 정보는 컷 사이드카 `previs-v2v-manifest.json`(§10)에 둔다.

## 4. 플레이트 요구 사항 (스파이크 실측 반영)

| ID | 요구 | 근거 |
|---|---|---|
| R1 | 카메라는 명세 키프레임·보간으로 재현. 렌더 엔진은 **BoneDry 기본**(`plateforge`, 프레임당 약 37ms), 미설치 시 **Three.js 폴백**(DES-50). 둘 다 같은 명세에서 체커 바닥+박스·마네킹 대역을 렌더한다. 초기 Blender Workbench/Cycles 경로는 2026-12-11 삭제. | 스파이크 컷당 약 13초(5초 컷 전체). 구현 중 어댑터 실측 5분에 26프레임(48프레임 2초 컷 기준 약 10분) |
| R2 | 해상도 최소 1280×720, 목표 화면비·fps 일치, 길이는 모델 허용 범위 안(`gflow models`의 `durations`, omni 계열 3–15초). 초과 컷은 분할하고 경계 상태를 DES-10으로 인계, 미달 컷은 제출하지 않는다(`resolve_model`이 거절). | gflow `omni_1_2_flash` 최대 15초 |
| R3 | 바닥 타일·모서리 등 **추적 가능한 질감 단서**를 플레이트에 둔다(단색 평면만 두지 않는다). 지평선이 보이게 한다. | 돌리·팬 일치도 0.9995, 단서가 있는 세트 |
| R4 | 인물 마네킹은 **얼굴 방향 표지**(코 돌기·얼굴 판 등)를 가진다. 프롬프트에도 "facing camera/away from camera"를 쓴다. | gesture 컷: 정면 마네킹이 후면으로 시작 |
| R5 | 서사 소품은 인물 색조와 구분되는 재질 표시, 손 대비 충분한 크기. | gesture 컷: 컵 소실 |
| R6 | 화면에 글자·로고·브랜드 요소를 넣지 않는다. 음성·오디오는 플레이트에 없다. | V2V가 오디오 스트림을 붙여 나옴 |
| R7 | 오비트·크레인 등 시차가 큰 무빙은 허용하되 자동 지표가 무효임을 매니페스트에 표시하고 시각 QA를 강제한다. | orbit: 유사변환 지표 허위 불일치 |
| R8 | 플레이트·`.blend`·명세·렌더 로그를 해시와 함께 보관한다. | DES-03 |

## 5. 컷 파이프라인

| 단계 | 내용 | 산출·판정 |
|---|---|---|
| PV0 사전 점검 | 플레이트 엔진(`plateforge` 또는 Three.js: node·`npm ci`·Chrome), `gflow auth status`·`gflow credits list`(프로필·잔액), `gflow models`(모델 해석·은퇴일), Flow 업로드 동의 수락 여부, 프로필 락 보유자 확인, 원격 렌더 사용 시 `colab sessions`·`colab usage`. | 미충족은 `BLOCKED(user_action\|cooldown\|lock)`로 정확히 보고 |
| PV1 명세 검증 | `spatial_spec.py`로 `previs_ref` 검증, 경고를 컷 의도와 대조. 카메라 담당 수치가 없으면 채우지 않고 scoped gap을 돌려보낸다. | 검증 로그 |
| PV2 플레이트 렌더 | 로컬 BoneDry 기본(`render_plate(engine="bonedry")`), 미설치 시 `--plate-engine auto`가 Three.js로 내려가며 사유를 `plate_meta.json`에 기록. 고해상도·긴 시퀀스는 Colab T4(`remote_colab`, [2026-12-01 후반 설계 §원격 실행 계약](../../../docs/superpowers/specs/2026-12-01-postproduction-90-design.md) 준용: 세션 `pv-<cut>`, `new→upload→exec→download→finally stop`). T4 세션 실패 시 로컬 CPU 폴백. `ffprobe`로 길이·프레임 수 확인, 대표 프레임 3장을 실제로 열어 확인. | `plate_<cut>.mp4`, 대표 프레임 |
| PV3 V2V 제출 | `gflow video edit <plate> "<프롬프트>" --model <해석된 omni 모델> --resolution 720p --aspect <목표> [--ref ≤5] --max-credits <승인값> --out-file …`. **모델명은 하드코딩하지 않고** `gflow models` 결과에서 은퇴일이 없는 omni 모델을 선택. 컷은 **순차 제출**, 컷 사이 약 10분 간격. | `v2v_<cut>.mp4`, 응답 JSON |
| PV4 카메라 일치 QA | §6. | 판정·증거 경로 |
| PV5 인계 | 합격 영상의 오디오 스트림 제거(포스트가 오디오 소유), `previs-v2v-manifest.json` 확정, 기존 `i2v` 테이크와 동일한 인계 규약으로 프로덕션/포스트에 전달. | 매니페스트 |

> **갱신 (2026-12-05, [DES-39](39-previs-guided-motion-bundle.md))**: 파이프라인은 `plate → bundle → v2v → qa → handoff`이다. `bundle`이 컷 패널·인물·장소 이미지(≤5장)를 고르고 프롬프트를 컴파일하며, `v2v`는 번들의 이미지를 `--ref`로 플레이트와 **함께** 올린다(이전 구현은 `refs: []`로 플레이트만 올렸다). 아래 5.1의 규칙은 컴파일러가 만드는 문장의 근거다. 참조를 함께 붙였을 때 모션 고정이 유지되는지는 아직 실험하지 않았다(DES-39 §9.1).

### 5.1 V2V 프롬프트 규칙 (DES-07 8블록의 입력 규약 준용)
- 내용은 모델 중립 서술: 장소·재질·조명·인물 외형은 승인된 `CHR`/`LOC`/`PRP` 시트에서 가져온다(바이블 우선). 참조 이미지는 `--ref`(최대 5)로 붙이고 DES-07 참조 역할(`identity_ref`·`location_ref`·`prop_state`·`style_ref`)을 따른다.
- 필수 문장: 카메라 무빙·프레이밍·체형·자세·동작·**방향**을 원본과 같게 유지, 다른 인물·사물 추가 금지, 컷 분할 금지.
- 5초 안팎 단일 샷만 기본으로 한다. 길이가 늘면 분할(R2).

## 6. 카메라 일치 QA (이중 구조)

**자동 (보조, 단독 PASS 불가)** — 평행이동·줌 계열(돌리·팬·틸트)에만 적용한다.
- 특징점(ORB+RANSAC) 유사변환 누적 궤적의 상관과 총 이동량 편차(`scripts`로 승격할 `camcmp`).
- 임시 기준(스파이크 3표본 기반, 확정 전 재측정): 주축 누적 상관 ≥ 0.98 **그리고** 총 이동량 편차 ≤ 25% → `auto_pass`. 미달 → `REVIEW`.
- 오비트·크레인·시차 큰 무빙, **움직이는 인물을 따라가는 추적 컷**은 `--parallax`로 선언해 `auto_na`로 표시하고 시각 QA만 판정한다. 대응점 비율 < 0.6이면 자동 지표를 무효로 한다.
- **교정 기록(2026-12-04, 사례 23건, `tests/fixtures/previs_v2v_calibration.json`로 고정):** 일치 사례(dolly·pan·smoke·정면 후면 컷 `facing_back`)는 주축 편차 2–11%·상관 ≥ 0.999, 불일치 사례(gesture, 카메라 무빙이 다른 짝 4건)는 편차 ≥ 37%·상관 ≤ 0.973이라 임계값(상관 0.98, 편차 25%)은 두 집단 사이 틈에 있다. 임계값을 바꾸려면 실제 쌍을 재측정해 픽스처를 갱신해야 하며 회귀 테스트가 이를 강제한다. 한계: 추적 컷을 선언하지 않으면 플레이트(회색 체커)와 결과(실사 배경)의 특징점이 달라 이동량이 엇갈리는 **오탐 `REVIEW`**가 난다(walk 1178%·mq_walk 1159% 편차). **얼굴이 화면을 크게 채우는 푸시인**(`facing_front`, 편차 234%·상관 0.85)도 같은 오탐이 난다. 둘 다 `REVIEW`로 떨어지는 안전 방향 오류이며 시각 QA가 최종 판정이다.
- 프레임별 에지 상관(`layout.py`)은 변별력이 약해 판정에 쓰지 않는다(참고용).

**시각 (필수)** — 시작·중간·끝 프레임을 플레이트와 나란히 놓은 비교 이미지를 **실제로 열어** 다음을 확인한다. 비교 이미지 경로를 판정서에 기록한다.

| 항목 | 기준 |
|---|---|
| 배치 | 주요 사물·인물의 위치·크기·좌우 관계 유지 |
| 카메라 | 지평선 높이, 진행 방향, 접근/회전 정도 유지 |
| 방향 | 인물 정면/후면·보행 방향이 플레이트와 일치 |
| 소품 | PV06 등록 소품이 존재하고 손 접촉 상태가 유지 |
| 추가물 | 새 인물·핵심 사물이 생기지 않음. 배경 확장은 허용하되 `adds_background`로 기록 |
| 해부학·AI 결함 | 손가락·얼굴·신체 변형이 없음(기존 QA3/`RLM` 규칙으로 판정) |
| 오디오 | 오디오 스트림이 제거됨(PV5) |

판정: `PASS` · `REVIEW`(사용자/감독 판단) · `FAIL`. `FAIL`이면 폴백 사다리로 내려간다.

### 6.1 폴백 사다리
1. 프롬프트·방향 표지·소품 대비를 고쳐 재제출(최대 2회, 매번 `--max-credits` 안).
2. `previs_i2v`: 컷 패널을 시작 프레임으로 쓰는 I2V(카메라 중간 궤적은 비고정, 이득 제한됨을 기록). 실행은 `python3 video-preproduction-skills/scripts/previs_v2v/pipeline.py --project <ROOT> --cut <CUT> --stage i2v --fallback-reason "<사유>" --json`이며 `--fallback-reason`이 없으면 실패한다(PV09).
3. 일반 `i2v`. 모든 폴백은 PV09에 따라 기록한다.

## 7. 운영 안전

- **프로필 락:** gflow는 프로필당 1프로세스. `GFLOW_CLI_LEASE_WAIT_SECONDS`로 순서를 기다린다. 같은 프로필을 쓰는 다른 세션의 작업을 종료·방해하지 않는다.
- **간격·재시도:** 컷 사이 약 10분. `Flow UI selector drift`(미제출)는 약 2분 후 **1회** 재시도. `waf-rejection`(`PUBLIC_ERROR_UNUSUAL_ACTIVITY`)은 **즉시 재시도 금지**, 30–60분 쿨다운 후 단건 재개, 보고는 `BLOCKED(cooldown)`.
- **업로드 동의:** Flow의 "이 동영상을 사용할 권리" 동의는 사용자가 gflow 프로필 Chrome에서 직접 **"동의, 다시 표시하지 않음"**으로 수락해야 저장된다(단순 "동의"는 1회용). 에이전트는 대신 수락하지 않는다. 작업 후 해당 Chrome을 정상 종료(SIGTERM)해 프로필 락을 푼다.
- **비용:** 제출 전 `--max-credits`로 상한을 건다(승인값). Flow가 견적을 줄 수 없으면 gflow가 `credit-cap-exceeded`로 거절한다(실측: "credit quote was unavailable"). 이때 파이프라인은 `BLOCKED(credit_cap)`을 반환하고, 사용자가 상한 없는 실행을 명시 승인한 경우에만 `--no-credit-cap`(`gflow --no-max-credits`)으로 재개하며 매니페스트에는 `max_credits: null`로 남긴다. 크레딧 잔액을 컷 전후로 기록한다. 공유 프로필이면 다른 세션 사용분이 섞일 수 있음을 기록에 남긴다.
- **원격 렌더(Colab):** 무료 계정은 T4만 가능(`eligibleGpus`)하며 가용성은 보장되지 않는다. 사용 전후 `colab usage`, 반드시 `stop`. 개인 미디어 업로드는 `remote_processing_allowed`가 있는 프로젝트에서만.
- **비밀:** 쿠키·토큰·OAuth 파일을 출력하거나 기록하지 않는다.

## 8. 권리·원칙

- 이 계약은 **오리지널 카메라 명세**에서 플레이트를 만든다. 타인 영상의 궤적·프레임을 추출해 복제하는 용도로 쓰지 않는다(PV03). 레퍼런스 분석은 DES-09처럼 **구조·패턴만** 차용하며 우리 명세로 재작성한다.
- V2V 출력의 인물은 실존 인물을 모방하지 않는다(DES-07 인물 규칙).
- 생성물 외부 공개·게시는 이 계약 범위 밖이다.

## 9. 증거와 한계 (스파이크 2026-12-04)

| 컷 | 카메라 | 결과 |
|---|---|---|
| dolly(사물) | 줌 ×2.35 → ×2.66, 상관 0.9995 | 배치 유지 |
| pan(사물) | tx 633 → 613, 상관 0.9995 | 일치 |
| orbit(사물) | 3시점 육안 일치, 자동 지표 무효 | 일치(육안) |
| gesture(인물, 타이트) | 접근·구도·팔 동작 유지 | 방향 불일치·소품 소실 |
| walk(인물, 풀샷) | 위치·보행·카메라·그림자 일치 | 일치(육안) |

- 표본: 세트 1종, 마네킹 1종, 프롬프트 몇 개, 컷 5초 × 5개. **일반화 금지.** 임계값(§6)은 잠정이다.
- 미검증: 클로즈업 손 연기, 10초 초과, 화풍 중 수묵 변환, 실제 작품 세트. ~~다인물·가림~~(G3~G5 검증), ~~빠른 액션~~(DES-46 §9.3 점프·격투 전이 확인), ~~9:16 세로~~(R9), ~~화풍 중 애니메~~(2026-12-08 파일럿 PASS — `docs/research/2026-12-08-anime-action-pilot/`, 단 수묵·수채 등 비애니메는 여전히 미검증).
- 모델 은퇴·UI 변경이 잦다(`omni_flash`·`veo_3_1_fast` 2026-12-05 은퇴, selector drift 발생). 계약은 모델명을 고정하지 않는다.

### 9.1 구현 후 파이프라인 스모크 (2026-12-04)
- 입력: 카메라 명세 예제(`CAM-01@v1`, 기둥 2개 정지 장면 + 돌리인 5초, Workbench 1280×720). `pipeline.py` 로 plate → v2v → qa → handoff 전 단계를 실제 도구로 실행. 결과 `smoke_pipeline_compare.png`.
- 결과: 4단계 모두 `ok`, 매니페스트 `validate_manifest` 오류 0, 최종 클립 오디오 제거(video 스트림만), 모델 `omni-1.2-flash`, 크레딧 약 15(공유 프로필이라 정확하지 않음). 육안 PASS(좌 파란 재킷·우 주황 재킷 인물 위치·방향·돌리인·지평선 일치), 자동 지표 `auto_pass`(주축 상관 0.999).
- 실패 이력과 교훈: (1) **2초(48프레임) 플레이트는 두 번 모두 제출 단계에서 `selector drift`(submit 버튼 비활성)로 실패**, 5초 플레이트는 통과. 모델 허용 길이가 3–15초이므로 최소 길이 미달이 유력한 원인(동시 사용 경합도 배제 못 함) → `resolve_model`이 길이 미달을 사전 거절. (2) Flow가 견적을 줄 수 없으면 `--max-credits`가 `credit-cap-exceeded`로 거절 → `BLOCKED(credit_cap)`과 명시적 `--no-credit-cap` 도입. (3) 같은 프로필을 다른 세션이 계속 사용 중이라 제출 전 프로세스 확인과 대기가 필요했다.
- 한계(스모크 1): 박스 대역 2개 정지 장면 1개.

### 9.2 마네킹 연결 스모크 (2026-12-04)
- 연결 방식: 외부 `camera-spatial-1.0` 스키마는 건드리지 않고, 명세 옆 사이드카 `<previs_ref>.extras.json`(`{"mannequins": {subject_id: {facing_deg | "auto", gait, period_frames}}}`)을 `workbench_plate.py`가 읽는다. 지정된 인물은 박스 대신 마네킹(`mannequin_rig`, 이름 접두사 `<id>_`)으로 렌더되고, `facing_deg: "auto"`는 `subject_tracks` 속도 방향을 따른다. `pipeline.py`는 사이드카가 있으면 자동으로 `--extras`를 넘긴다.
- 스모크: 마네킹이 왼쪽→오른쪽 5초 보행 + 카메라 추적(`--parallax`, 자동 지표 `auto_na`) → plate/v2v/qa/handoff 모두 `ok`, 매니페스트 검증 오류 0, 육안 PASS(`mannequin_pipeline_compare.png`). V2V 인물은 옆모습으로 오른쪽으로 걷고 걸음 위상·카메라 추적·지평선이 일치. **앞서 gesture 컷에서 뒤집혔던 정면/후면 문제가 방향 표지(코 돌기)+프롬프트 방향 명시로 해소된 것으로 보임**(표본 1건).
- 비용: 약 15 크레딧(공유 프로필 오차 포함).

### 9.3 정면·후면 방향 검증 (2026-12-04)
- 같은 구도(마네킹 1명 정지, 5초 푸시인)에서 `facing_deg: 0`(정면)과 `180`(후면)을 각각 플레이트화(`facing_front_compare.png`, `facing_back_compare.png`). 플레이트에서 정면은 얼굴에 빨간 코 표지가 보이고 후면은 보이지 않는다. 프롬프트에 방향(FACING THE CAMERA / FROM BEHIND)을 명시.
- 결과: **둘 다 V2V가 방향을 그대로 따랐다.** 정면은 얼굴을 카메라에 향하고, 후면은 등을 보이며, 위치·푸시인·프레이밍·지평선이 일치(육안 PASS, 매니페스트 오류 0). 앞서 gesture 컷의 정면/후면 뒤집힘이 방향 표지+프롬프트로 해소된다는 근거가 3건(걷기 옆모습, 정면, 후면)으로 늘었다.
- 자동 지표: 후면 `auto_pass`(편차 2.0%, 상관 0.9995), 정면은 오탐 `REVIEW`(§6 한계). 크레딧 약 30(두 컷).

### 9.4 QA 점검 기록 (2026-12-04, 원격 `main` e8df912 클론 기준)
- 전체 빠른 게이트 12/13(`routing-contract`는 클론 경로가 설치된 스킬 등록과 달라 생기는 환경 요인).
- 적대적 입력 QA에서 결함 6건을 찾아 수정: D1 `index.csv`·헤더 누락/손상 시 크래시 → `FAIL`, D2 알 수 없는 단계 `KeyError` → `FAIL`, D3 도구 미설치 `FileNotFoundError` → `BLOCKED(missing_tool)`, D4 ffprobe 실패 크래시 → `FAIL`, D5 **시각 검수 증거 위조 가능**(절대경로·`../`·비이미지 허용) → PV07 강화, D6 읽을 수 없는 영상의 QA 크래시 → `FAIL`. 추가로 PV03(외부 영상을 플레이트로 끼워 넣을 수 있음)을 해시 출처 기록으로 강제. 회귀 테스트 `tests/test_previs_v2v_robustness.py`.
- 알려진 한계(미수정): 컷 ID·샷 ID는 파일 경로에 쓰이므로 신뢰할 수 없는 입력(`../` 포함)을 넣으면 경로 이탈 가능 — 사용자 로컬 CLI 전제이며 외부 입력을 받는 서비스로 노출하지 않는다. 동시에 같은 컷을 두 프로세스로 실행하는 경우의 잠금은 없다.

### 9.5 확장 (2026-12-04): 세로·긴 컷·손 동작·다인물
- **사이드카 `extras.json` 형식** (`<previs_ref>.extras.json`): `{"mannequins": {subject_id: {"facing_deg": 숫자|"auto", "gait": bool, "period_frames": 24, "pose": {관절: [{"frame","deg"}…]}, "props": [{"hand": "L|R", "kind": "cup|box|ball|phone", "color_rgba": […]}]}}}`. 관절은 `shoulder_L/R·elbow_L/R·hip_L/R·knee_L/R`, `deg`는 X축 회전(음수 = 앞으로 들어 올림), 키 사이는 선형 보간, `pose`는 같은 관절의 `gait`보다 우선한다. 알 수 없는 관절·소품 종류는 렌더 전에 오류로 중단한다(`--python-exit-code 1`). 소품은 팔뚝 끝(손)에 부모로 붙어 팔과 함께 움직이며 대비색·충분한 크기를 쓴다(R5).
- **화면비:** `index-header.json`의 `aspect`는 프로젝트 단위이고 `gflow video edit`는 `9:16`·`16:9`만 지원한다. 그 밖의 화면비는 제출 전에 `FAIL`. 세로(9:16)는 플레이트 720×1280으로 같은 파이프라인을 쓴다. 화면비가 다른 컷은 프로젝트를 나눈다.
- **길이:** omni 모델 허용 3–15초. 15초 초과 컷은 `plate` 단계가 `PLT02`와 함께 `split_plan`(`plan_segments`: 같은 길이로 균등 분할, 나머지는 앞 클립에 분배)을 돌려주며, 컷을 나누는 것은 보드(DES-10 경계 인계)에서 한다. 3초 미만은 거절.
- **안전:** 컷·샷·`previs_ref` ID는 파일 이름이 되므로 `[A-Za-z0-9][A-Za-z0-9._-]*`(경로 구분자 금지)만 허용, 같은 컷은 `.lock`으로 동시 실행을 막는다(`BLOCKED(lock)`).

### 9.6 확장 검증 결과 (2026-12-04, 실제 Flow V2V 5컷)
| 컷 | 검증 대상 | 결과 | 크레딧 |
|---|---|---|---|
| 팔 들기 + 빨간 컵 (`prop_cup_compare.png`) | 손 동작·소품 | **PASS.** 컵이 처음(허리 쪽)부터 끝(머리 높이)까지 손에 남고 팔 동작·푸시인·프레이밍 일치. 이전 gesture 스파이크에서 사라졌던 컵 문제가 대비색 소품+포즈 키로 해소 | 15 |
| 2인 교차·가림 (`two_person_occlusion_compare.png`) | 다인물 가림 | **PASS.** 앞 인물이 뒤 인물을 부분 가리며 지나가고 방향·재킷(정체성) 유지 | 15 |
| 12초 추적 보행 (`long_12s_walk_compare.png`) | 10초 초과 | **PASS.** 출력 정확히 12.000초·288프레임, 시작·중간·끝 방향·걸음 위상·추적 유지 | 42 |
| 9:16 세로, 인물 작게 (`vertical_9x16_compare.png`) | 세로 | **프레이밍 FAIL.** 인물이 화면 높이의 약 25%일 때 V2V가 약 2.5배 크게 재구성(방향·푸시인은 유지) | 15 |
| 9:16 세로, 인물 크게 (`vertical_9x16_large_subject_compare.png`) | 세로 완화책 | **PASS.** 인물 약 38% → V2V 약 42%, 지평선 50%→52%, 푸시인·정면 유지 | 15 |
- **세로 규칙(R9):** 9:16 플레이트에서 주제 인물은 화면 높이의 약 35% 이상으로 배치한다. 작은 주제가 큰 빈 화면 안에 있으면 V2V가 세로 구도로 재구성해 카메라 락의 크기가 깨진다(표본 2건).
- **자동 지표 한계 추가:** 인물이 화면의 주된 내용인 컷(컵, 세로 인물)은 육안 PASS여도 자동 지표가 `REVIEW`(오탐)다. 교정 픽스처에 사례 23건으로 반영(`tests/fixtures/previs_v2v_calibration.json`).
- **운영 관찰:** gflow가 0.112 → 0.114로 바뀌는 사이(다른 세션 업데이트) 3건이 `Unexpected error`로 실패했고(`credits_before` 0 기록), 프로필이 한가할 때 재시도하면 모두 성공했다. 일시적 오류는 한 번 재시도하되 `Unexpected error`가 반복되면 프로필 상태·gflow 버전을 먼저 확인한다.

### 9.7 실제 제작 컷 적용 (2026-12-05, 미공개 시험작 한 컷)
- 대상: 사용자의 실제 제작 시험작(9:16, 15초 7컷)의 첫 컷 — 주인공 1인칭 눈높이(약 110cm), 24mm, 3.0초 느린 푸시인, 늑대 중앙·랜턴 왼쪽 아래·아치 뒤·오른손/왼손/무릎. 원본 프로젝트는 건드리지 않고 임시 디렉터리에서 작업했다(프로젝트 이미지는 저장소에 두지 않는다).
- 플레이트: 컷의 카메라 의도를 `camera-spatial-1.0` 명세로 옮기고 늑대·두 손·무릎·랜턴·아치 기둥을 **색을 구분한 박스 대역**으로 두었다. 직육면체 늑대에서 V2V가 늑대를 만들어 냈다.
- 비교: A 참조 이미지 없음 / B 프로젝트가 승인한 패널 1장 + 늑대 레퍼런스 1장을 V2V에 함께 전달(당시 수동 `--ref`, 현재는 [DES-39 모션 번들](39-previs-guided-motion-bundle.md)이 같은 역할을 체계적으로 수행).
  - 둘 다 구도·푸시인·소품 위치 유지, 3.000초 72프레임 정확. **B는 바이블 룩(은실 가시덩굴, 장미 아치, 레이스 소매·반지, 크림색 바지)까지 맞고 `PASS`.** A는 프레임 0 오른쪽 가장자리에 사람 얼굴 일부가 생겨 `REVIEW`(프롬프트의 "다른 사람 없음" 위반).
  - 결론: **실제 제작 컷에서는 승인된 패널·캐릭터 레퍼런스를 V2V에 함께 보내는 것이 필수다**(번들 경로 `--stage bundle`을 쓰고, `--legacy-no-refs`는 시험용). 참조 없이는 룩이 달라지고 의도하지 않은 인물이 섞일 수 있다.
- 비용: 컷당 9 크레딧(3초, 참조 유무 무관). 자동 지표는 B `auto_pass`, A `REVIEW`.
- 한계: 한 작품의 한 컷, 빛 효과(푸른 빛)는 프롬프트에만 의존, 같은 작품의 나머지 컷(얼굴 클로즈업·대사 컷 C05 등)은 계약 범위 밖이라 시험하지 않았다.

## 10. 데이터 계약 (`previs-v2v-manifest.json`, 컷 사이드카)

```json
{
  "schema": "previs-v2v-1",
  "cut": "C03",
  "previs_ref": "CAM-03@v2",
  "spec_sha256": "…",
  "plate": {"path": "…", "sha256": "…", "engine": "BONEDRY|THREEJS", "renderer": "plateforge sha256:… | three@0.183.0 src:…",
             "engine_fallback_from": null,
             "w": 1280, "h": 720, "fps": 24, "frames": 120, "render_host": "local|colab-T4"},
  "v2v": {"tool": "gflow video edit", "gflow_version": "…", "model": "<resolved>", "resolution": "720p",
           "aspect": "16:9", "prompt_sha256": "…", "refs": ["REF-CHR-01"], "max_credits": 0,
           "credits_before": 0, "credits_after": 0, "attempts": 1, "output": {"path": "…", "sha256": "…"}},
  "camera_qa": {"auto": "auto_pass|REVIEW|auto_na", "auto_metrics": {}, "visual_evidence": "…compare.png",
                 "verdict": "PASS|REVIEW|FAIL", "adds_background": true},
  "audio_stripped": true,
  "fallback_from": null,
  "limits": ["scope: 5s single shot"]
}
```

## 11. 변경 대상 (구현 계획 입력)

| 대상 | 변경 |
|---|---|
| `scripts/index_lint.py` | `RENDER_MODES`에 `previs_v2v`, tier 게이팅(PV02), `previs_ref` 필수(PV01) |
| `scripts/cp2/prompt_batch.py` | `previs_v2v` 컷의 GEN 패킷 요구사항(입력 영상 대신 플레이트 참조) |
| 신규 `scripts/previs_v2v/` | 플레이트 렌더 래퍼, `camcmp` 승격, 매니페스트 생성·검증, 프리플라이트 |
| `scripts/preflight.py` | `--mode previs_v2v`: 플레이트 엔진(BoneDry 또는 Three.js 중 하나)·gflow·colab·동의·락 점검 |
| `scripts/stage_bridge.py` | P6 구간에 `previs_v2v` 컷 필수 명령·종료 게이트 추가 |
| 감독·촬영·스토리보드·프롬프트 엔지니어 `SKILL.md` | 컷 모드 지정, `CAM-nn` 명세 저장, 플레이트 요구 R1–R8, V2V 프롬프트 규칙 |
| `references/phase-contract.md` | `previs_v2v` 경계 한 단락 |
| `SKILL.md` (오케스트레이터) | 표에 컷 단위 기법 안내 한 줄(새 route 아님) |
| 테스트 | `index_lint` 단위, 매니페스트 스키마, `camcmp` 합성 영상 단위, 프리플라이트 모의 |
| 유지 | 기존 `studio_full`·DES-16 동작, 해시·스키마 호환 |

## 12. 롤백

`render_mode` 값 추가와 사이드카·스크립트는 가산적이다. 되돌리려면 `previs_v2v` 컷을 `i2v`로 재지정하고 신규 스크립트 디렉터리와 린트 분기를 제거한다. 기존 산출물은 변하지 않는다.

## 13. 결정과 미결

### 결정 (2026-12-04, 사용자가 제안안을 승인)
1. **`CAM-nn` 명세 저장:** 프로젝트별 저장으로 시작하고, 재사용 가치가 확인된 셋업만 공용 라이브러리로 승격한다(승격 규칙은 구현 계획에서 정함).
2. **마네킹 표준 리그:** 방향 표지가 있는 공용 마네킹을 자산으로 제공한다(스파이크 `person.py`를 출발점으로 `scripts/previs_v2v/`에 정식화).
3. **Colab T4:** 선택 사항으로 유지(의무 아님). 로컬 렌더가 기본, T4는 Cycles·고해상도·긴 시퀀스에만.
4. **화풍 변환:** 애니메(셀 셰이딩)는 2026-12-08 파일럿에서 검증됨(단인·2인 격투 모두 전이, `docs/research/2026-12-08-anime-action-pilot/`). 수묵·수채화 등 나머지는 여전히 미검증.

### 미결 (구현 중 데이터로 확정)
1. 카메라 일치 임계값(§6)은 잠정. 컷 표본을 늘려 재측정 후 확정.
2. 공용 라이브러리 승격 규칙.

## 2026-12-11 추가 — shot `intent` 블록 (DES-57)

CAM 명세의 shot은 선택적으로 `intent`(`emotion_tag`·`sg_rule`·`target_size`·`target_angle`·`rationale`)를 가질 수 있다(하위호환, 해시 포함). 있으면 ①번들 컴파일 프롬프트가 매트릭스 `ai_prompt_prefix`를 최전방에 자동 배치하고 ②플레이트 단계가 기하 측정으로 감정 문법 일치를 평가해 `plate_meta.json`의 `emotion_grammar`에 기록하며 ③`camera_qa.json`과 매니페스트를 타고 프로덕션 QA까지 의도가 전달된다. 자세한 것은 [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-04 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 cbd01e6 | DES-75 §2.4 소급 기록 |
| 2026-12-14 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-14 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 8e61f35 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
