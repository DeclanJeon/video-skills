# 프로덕션 단계 점검 — 프롬프트 컴파일 · 에셋 폐쇄 · 무(無)추가생성 · 음악 라우팅

- 문서: `REV-PRO-2026-12-05` (DES 번호는 구현 승인 시 부여) · 상태: `draft-r1` · 작성일: 2026-12-05
- 성격: **설계 검토 기록**. 이 문서만 새로 만들었다. 코드·기존 DES·SKILL·포스트 패키지는 수정하지 않았다(작업 트리에 타인의 미커밋 변경이 많다: DES-36 계열). 구현은 §9의 결정을 받은 뒤 별도 작업으로 한다.
- 기준 트리: `video-skills` HEAD `7e17f39` + 미커밋 작업 트리. 모든 "확인"은 이 트리의 파일을 직접 읽거나 실행한 것이다.
- 근거 표기: **확인** = 파일/코드 직접 열람 · **재현** = 실제 실행으로 재현 · **조회** = 읽기 전용 MCP 조회 · **2차** = 공개 영상 자막(볼트 수집분) · **미확인** = 근거 없음, 추정 금지.

---

## 0. 해결 기록 (2026-12-05 구현)

**사용자 결정**: 음악은 **gemflow 단독**(Suno 제외) → §5.4·§5.5의 "Suno 우선 → gemflow 폴백" 안은 [DES-38](../../../video-preproduction-skills/docs/design/38-music-prompt-and-gemflow-routing.md)로 대체됐다(Suno 전용 규칙 M3·M6·M7(원안)·`negative_style` 등은 폐기, gemflow 규칙 M0–M13으로 재정의). D1(포스트 생성·프리는 `MPR`까지)·D2(강등은 프리 확정)·D3(`AP-MUS` 1회 + 유료 API 건별)는 권장안대로 확정, D4(X/Threads 조사 후속)는 미결.

구현은 브랜치 `feat/pro-asset-closure-gemflow-music`(계획: `docs/superpowers/plans/2026-12-05-pro-asset-closure-gemflow-music.md`)에 있다. 설계 정본은 [DES-37](../../../video-preproduction-skills/docs/design/37-generation-manifest-and-reference-plan.md)·[DES-38](../../../video-preproduction-skills/docs/design/38-music-prompt-and-gemflow-routing.md).

| 항목 | 상태 | 어떻게 |
|---|---|---|
| G-01 VPR→배치 연결 | **해결** | `generation_manifest.py freeze/compile-state`, GEN id = `Clip.id`. 후속(2026-12-05 r2): `stage_bridge`의 P6·QA4·GEN 게이트와 래치 조기 기록까지 반영 |
| G-02 영상 정본 문장 일치 | **부분(확대)** | RP2: `text_anchor` 요소 + RP7: CHR `#anchor`·WRD `#prompt`는 참조 이미지를 붙여도 B3에 그대로 있어야 함. LOC·PRP·LGT는 정본 섹션 관례가 없어 **아직 없다** |
| G-03 `prepare` 재린트 | **해결(다른 방식)** | 재린트 대신 GMF가 린트를 통과한 **바이트**를 고정 |
| G-04 전달 방식 미정 | **해결** | refplan(`reference`/`text_anchor`/`model_native`/`not_applicable`) + RP-0~6, RP-4가 `ref_unlocked`의 기계 검사 |
| G-05 `NAR` | **해결** | `index_lint` `IX11`(화면 내 `NAR` 금지) + 투영에서 `NAR` 제외. `Narrator` 레코드는 만들지 않았다(`REF-NAR-voice`가 샷 에셋으로 이미 흐른다) |
| G-06 허용 생성 목록 | **해결(범위 한정)** | GMF 가드 7종 + `credit_gate.check`가 GMF 결속 요구. `AP-IMG`·`AP-AUD` 강제 지점 부재(DES-36 D11)는 그대로 |
| G-07 크레딧 고지 범위 | **부분** | 보고서가 GMF에 묶이는 것까지(`gmf_sha256`). 이미지·음성·음악 단가는 공급자 단가 조회 도구가 없어 `unknown` 고지로 남는다(DES-36 §11) |
| G-08 `MPR` | **해결** | `music_prompt.py`(결정론적 렌더 + 린트), `MPR-template.json` |
| G-09 라우팅 | **해결(gemflow 단독)** | `music_route.py`. 결과 분류는 과거 음악 작업 3종(성공·`held`·`UiDrift`)으로 고정. 라우터 end-to-end는 2026-12-05 스모크로 1회 실행(성공, 31.24초 mp3). **결과의 음악적 품질은 미판정**, `clip`은 "짧은 변형"이 아니라 ~30초 변형임을 확인해 정정(DES-38 §2·§8) |
| G-10 `AP-MUS`·권리 | **부분** | `AP-MUS` 게이트 추가. 산출물 상업 이용 약관은 `UNVERIFIED` 경고로 남김 |
| G-11 장비 경로 | **부분** | `suno-music` 참조 제거·gemflow 행 추가. `../contents-production-skills`(현재 없음) 경로는 **정리하지 않았다** |

**구현 중 실측으로 확인·수정한 것**: ① 음성 역할(`voice_sample`/`speech_video`)은 `references[]` 어휘(`ROLES`)가 아니라 `voice_references` 어휘라 refplan에서만 합쳐 허용(`ROLES`를 넓히면 L28이 느슨해진다). ② gemflow 결과 JSON의 실제 키는 `job_id/status/exit_code/files/route/approval`이며 `gemflow show --json`으로 확인했다. ③ 이 환경은 `GEMINI_API_KEY`가 없어 구독 소진 시 `held`다. ④ **정정**: 이 기록의 초안과 r1은 "음악 작업 0건"이라고 적었으나 틀렸다(`gemflow jobs` 기본 목록만 봤다). `gemflow jobs -n 200`에는 음악 작업 5건(성공 3·실패 1·보류 1)이 있고, 성공작은 "30초" 요청에 61.1초 mp3였다(DES-38 §2).

**남은 일**(r2 이후): LOC·PRP·LGT 문장 일치(G-02 나머지), G-07 단가 조회, 실제 gemflow 음악 1건 스모크(사용자 확인 뒤), `../contents-production-skills` 경로 정리(G-11), D4.

## 1. 점검 요구 (사용자 요청 원문의 분해)

| ID | 요구 |
|---|---|
| R1 | 스토리보드·시트를 바탕으로 **컷·씬 단위 제작 프롬프트**가, 제시한 레퍼런스(30초 가정극 프롬프트)처럼 **구체적으로** 컴파일되도록 설계돼 있다. |
| R2 | 그 컷을 이루는 **재료 전부**(인물·캐릭터 에셋·패션·도구·환경·건물·장소·BGM·OST·효과음·대사·나레이션)가 참조·업로드된다. 없으면 **영상모델이 스스로 표현**하도록 구성돼 있다. |
| R3 | 프로덕션 단계에서 **프리프로덕션에 없는 것**을 크레딧을 써서 새로 생성해 반영하지 않는다. |
| R4 | BGM/OST가 필요하면 **Suno MCP 우선**, 쿼터 소진·불가 시 **gemflow 오디오 생성**으로 폴백한다. |
| R5 | 음악 생성 **프롬프트 작성 로직**을 새로 설계한다(X/Threads 노하우는 Flucto CLI로 조사). |
| R6 | 지금은 설계 단계다. 검토하고 보완점을 설계 문서에 기록한다. |

## 2. 한눈에 보는 판정

| 요구 | 판정 | 요지 |
|---|---|---|
| R1 | **부분 충족** | 8블록 템플릿과 lint L1–L28이 레퍼런스 구조를 1:1로 컴파일하도록 설계돼 있다(§3.1). 그러나 컴파일 결과가 프로덕션 배치로 넘어가는 **기계 연결이 없다**(G-01), 영상 프롬프트의 정본 문장 일치 검사가 **없다**(G-02). |
| R2 | **부분 충족** | 재료 분류·핀·필수 클로저는 있다(§3.2). **각 재료를 참조로 줄지, 텍스트로 박을지, 모델에 맡길지**는 프리에서 닫히지 않고 프로덕션 시점에 정해진다(G-04). 내레이션 화자(`NAR`)는 인덱스에 표현할 길이가 없다(G-05, 재현). |
| R3 | **부분 충족** | 문서 규칙과 해시 승인이 있으나 **구조적 차단이 없다**(G-06, G-07). |
| R4 | **미충족** | 현행 설계는 `MUS` 전 경로 `post_only` + `suno-music`(포스트 승인 전용)뿐이다. Suno→gemflow 라우팅은 문서·코드에 0건이다(G-09). |
| R5 | **미충족** | 음악은 "팔레트 스펙"까지만 있고, 공급자 입력으로 컴파일하는 산출물·양식·lint가 없다(G-08). |

핵심 결함 4개: **G-01**(VPR→배치 연결 부재), **G-04**(전달 방식 결정이 프로덕션에 있음), **G-06**(허용 생성 목록 미결속), **G-08/G-09**(음악 프롬프트·라우팅 공백).

---

## 3. 현행 설계 요약 (확인한 사실만)

### 3.1 프롬프트 컴파일 — R1

사용자가 붙인 프롬프트는 저장소의 `REF-PROMPT-01`(`video-preproduction-skills/docs/examples/ref-prompt-01/source-prompt.zh.md`)과 같은 글이다. DES-07의 8블록은 이 글에서 뽑은 구조라 구간이 1:1로 대응한다.

| 레퍼런스 구간 | 블록 | 컴파일 시 정본 |
|---|---|---|
| 개요(30초·20:9·35mm·장소·빛·색·금지 장르감) | B1 | `BRF`, `LOOK`, `WLD#palette/#forbidden`, `LOC`, `ENV`, `LGT` |
| 연기 양식 부정 + 장면 본질 선언 문단 | B2 | `DNT` |
| 【人物一致性】 남/녀 | B3 | `CHR#anchor`, `WRD`, `VOC` + 사이드카 `voice_references` |
| "两人面对面… 180도 축" | B4 | `CTY#axis/#dist`, `LOC#plan` |
| 【镜头一~四】 시간 하위구간·근육 서술·AU·대사·전환 | B5 | `CNT`, `SCR` |
| 【声音设计】 | B6 | `SND`(VOC·AMB·SFX, `MUS` 제외) |
| 【影像限制】 | B7 | `WLD#forbidden` + 공통 금지 |
| 核心要求 | B8 | `SYN` 로그라인, `PLT` |

- 시간 구간·근육 서술·강도 곡선·말속도(L3)·반응 순서(L9)·손/소품 상태(L19)·BGM 금지(L21)·음성 참조 결속(L22)·참조 role/imports/excludes(L25–L28)가 lint로 있다(DES-07 §3, §6).
- **레퍼런스 자체는 구조 모델이지 통과 예시가 아니다.** `slot-map.md` F1–F8이 이미 기록했다: 대사 113단어가 30초에 안 들어가 L3 차단(repo의 `cp2.speech`로 원문 구간 그대로 재계산하면 8구간 중 4구간이 차단. slot-map F1 표는 D009–D010을 27–29초에 두어 5건으로 센다. 결론은 같다), 반응이 자극보다 앞섬(L9), 대사 권리(F8: 기존 희곡·영화 대사와 거의 일치하는 것으로 보임, 원문 대조 미실시). 같은 시나리오를 컴파일하면 보정안 A(38초) 또는 B(대사 축약)가 나온다. **"이 내용처럼"은 구체성의 수준이지 대사·길이의 복제가 아니다**(DES-09 차용 금지). 사용자가 대사 그대로 30초를 원하면 F8 권리 확인이 선결이다.

### 3.2 재료 분류와 프로덕션 입력 — R2

| 사용자 열거 | 설계 ID / 열 | 비고 |
|---|---|---|
| 인물·캐릭터 에셋 | `CHR-nn`, `REF-CHR-nn-front…` | `identity_ref` |
| 패션 | `WRD-nnx` | 전용 role 없음(`identity_ref` + imports `costume`) |
| 도구 | `PRP-nn` | role `prop_state` |
| 환경·건물·장소 | `LOC-nn`/`SET-nn`/`ENV-nn` | index `location` 열 한 칸에 `;`로 나열, role은 `location_ref` 하나 |
| 효과음·환경음 | `SFX`/`AMB` (`generation_input`) | |
| 대사 | `SCR Dnnn` + `VOC` + `voice_ref` | |
| 나레이션 | 화자 `NAR` + `REF-NAR-voice` | → G-05 |
| BGM·OST | `MUS-nn` 전 경로 `post_only` | → §3.4 |

- `scripts/project_pre_to_pro.py`는 `index.csv` 열(`location, wardrobe, props, camera, lighting, look, vfx, sheet, voice_ref`)을 `Shot.asset_ids`로 올리고 `derive_asset_uses`가 **필수 자산 클로저**(`AssetUse`)를 만든다. `verify_scope`는 클로저의 모든 핀이 `Clip.assets` **또는 `Clip.dependencies`**에 있는지만 본다.
- `docs/operations.md`: "`Clip.dependencies`는 로컬 검수·계보용 핀이고 `Clip.assets`는 외부 전송할 명시적 참조다. … 실제 필요한 conditioning 역할과 자산은 현재 모델·전송 권한에 맞춰 **별도로 결정한다**."
- `bindings.py prepare_request`: `len(bindings) > max_references` → `ContractError("limit")`, `consumed_assets != set(clip.assets)` → "missing design asset". 슬롯 초과의 강등 경로는 없다(차단만). `05 D07`: 미지원 모달리티를 텍스트로 우회 금지, T05/T06: 조용한 절단 금지·해소안 요구.
- 슬롯 우선순위(`02 §3.5`): `CHR/WRD/LOC 시각 정체성 > 주화자 1인 speech_video_reference > 초과분 cut_level separate`. **PRP·SET·ENV·SFX/AMB 오디오 참조의 순위는 없다.**
- `DES-28 D2`(시트 REF 락)는 LOC/SET 4뷰와 PRP 초기 상태를 "첫 프레임 또는 참조 이미지로 결속, 프롬프트 서술로 공간을 재정의하지 않는다"로 요구하고, 참조 핀 없는 컷은 QA4가 `ref_unlocked`로 반환한다고 쓴다. **`ref_unlocked`는 문서에만 있고 코드·lint가 없다**(grep: DES-28·production-designer SKILL 외 0건, 이 문서 제외). 등급도 경고다(DES-28 §6).

### 3.3 승인·크레딧 — R3

- `reserve`는 `cp2/credit_gate.check`를 호출한다. 이 게이트는 `06_prompt/VPR*.md` **개수 × 단가**를 `credit-estimate-v1.json`에 쓰고, 승인(`RUL`)을 **보고서 sha256**에만 묶는다(`credit_gate.py build_report/check`).
- `AP-IMG`·`AP-AUD`는 보고서·승인 명령만 있고 **강제 지점이 없다**(DES-36 §14.5 D11에 한계로 기록).
- `authority.allowed_hashes`는 전송 바이트 승인이다. 이 값이 프리 QA4 스냅샷과 교차 검증되는 코드는 없다. `cp2/submission_gate.authorize`(QA4 재검 함수)는 프로덕션에 연결돼 있지 않다("공급자 어댑터 연결은 별도", `qa4-submit.md`).
- 필터 거절 시 패널 이탈 금지(`02 §3.7`)와 보이스 미결속 경고 무시 금지(`§3.8`)는 문서 규칙이다.

### 3.4 음악 — R4·R5

- **전 경로 `MUS`는 `post_only`**(DES-11 IX09, DES-22 §2, `phase-contract.md`, 루트 `SKILL.md`, `2026-11-29-native-audio-bgm-post-design.md`). 영상·이미지·`APR`에 음악 지시 금지(L21). 프로덕션은 `post_deferred_cues`로 메타만 넘긴다.
- 포스트 `sound-editor-mixer` §3: "스톡 소싱 **또는 사용자 명시 승인된 `suno-music`** → 실청취 → 권리·`CueSheet`". gemflow 언급은 **video-skills 전체에서 0건**.
- `music-design.md §1.5`는 "사운드 팔레트 스펙"(장르·악기·BPM·조성 힌트·길이)까지다. 공급자 필드로 컴파일하는 절차는 장비 문서 `suno-music/references/suno-inputs.md`(2026-11-21 스냅샷, 패턴 3종)가 전부다.

---

## 4. 결함·보완 항목

우선순위: **High** = 요구 R1–R5 중 하나를 구조적으로 못 지킴 · **Med** = 우회 가능한 틈 · **Low** = 정합성.

### A. 프롬프트 → 프로덕션 배치

**G-01 · High · VPR/GEN → 프로덕션 `Clip` 컴파일러와 QA4 결속이 없다** (확인)
- 근거: `video-production-skills/production/`와 `scripts/project_pre_to_pro.py`에 `VPR`·`map.json`·`GEN-` 참조 0건(grep; `stage_bridge.py`는 lint 명령 문자열로만 언급). `project_pre_to_pro.py`는 `index.csv`와 헤더만 읽는다. `Clip`(`prompt` 핀, `assets`, `references`, `character_voice_refs`, `audio_path`)은 `examples/state.json` 같은 **수작업 State JSON**으로만 만들어진다(`operations.md`: "init: State JSON으로 …"). `01 §3`은 batch 필드를 나열할 뿐 도출 규칙이 없다.
- 영향: QA4가 승인한 VPR 바이트와 `clip.prompt` 핀이 같다는 기계 근거가 없다. 해시 승인(`allowed_hashes`)은 "누가 넣었든 이 바이트"를 허용할 뿐이다.
- 제안: §5.2 `compile_batch`.

**G-02 · Med · 영상 프롬프트의 정본 문장 일치 검사가 없다** (확인)
- 근거: 이미지 프롬프트는 I1이 `CHR#anchor`·`WRD#prompt` 원문과 문자 단위로 대조한다(`prompt_lint.py identity_text`). **영상(B1·B3·B4·B5)에는 대응 규칙이 없고**, 사이드카 `sources`(B1/B3 출처 핀)는 `prompt_lint.py`·`cp2/` 어디서도 읽지 않는다(grep `'sources'`: 0건). `LOC/SET/ENV/PRP/LGT` 문장은 이미지·영상 모두 일치 검사가 없다.
- 영향: "프롬프트는 컴파일 결과"(DES-07 원칙 1)가 사람의 주의에 의존한다. 정본 수정이 프롬프트에 전파됐는지 기계가 모른다.
- 제안: §5.1의 `RP-2`(문장 일치).

**G-03 · Low · `prepare`가 프롬프트를 재린트하지 않는다** (확인)
- 근거: `prepare_request`는 `clip.prompt` 해시가 승인 목록에 있는지만 본다. L7(글자 금지)·L21(BGM 금지)·L2(대사 일치)는 프리 QA4에서만 돈다. 운영자 문서의 "BGM 생성 지시 제출 금지"는 코드 차단이 아니다.
- 제안: `prepare`에서 `prompt_lint`(오프라인) 재실행과 L21 문자열 검사를 호출. G-01과 묶는다.

### B. 에셋 폐쇄 — 참조 / 텍스트 / 모델 네이티브

**G-04 · High · 재료별 전달 방식 결정이 프리에 없고 프로덕션에서 정해진다** (확인)
- 근거: §3.2. 클로저는 닫혀 있지만 **`dependencies`에 둔 핀은 업로드되지 않으며, 그 재료가 프롬프트 텍스트에 표현됐는지도 검사하지 않는다.** 즉 의상·소품·건물이 "참조로도 텍스트로도 모델에 전달되지 않는" 상태로 `verify_scope`를 통과할 수 있다. 슬롯 초과 시에는 차단뿐이고 강등 규칙은 없다. 강등을 임기응변으로 하면 D07(텍스트 우회 금지)과 충돌한다.
- 기존 부분 규칙: DES-28 D2가 LOC/SET/PRP의 참조 결속을 요구하지만 ① CHR 외 인물 재료(WRD)·오디오 재료에는 없고 ② 슬롯 초과 시 해소 규칙이 없으며 ③ `ref_unlocked`가 코드로 구현돼 있지 않다.
- 요구 R2와의 관계: 사용자 요구("없으면 모델 자체에서 표현")는 D07과 모순이 아니다. **D07이 금지하는 것은 승인 없는 임의 우회이고, 프리에서 승인된 `model_native`/`text_anchor` 설계는 허용 대상이다.** 빠진 것은 그 승인 설계를 담는 자리다.
- 제안: §5.1 Reference Plan(`ABL`).

**G-05 · Med · 내레이션 화자(`NAR`)를 인덱스에 표현할 길이가 없다** (재현)
- 재현 ①: `tests/test_index_lint.py`의 `board` 픽스처에서 `speakers_offscreen`만 `none(테스트)` → `NAR`로 바꿔 `lint_project(…, 'board')`를 실행하면 baseline은 0건, `NAR`은 `IX02 invalid reference NAR`(`NAR@v1`도 동일). 원인: `REF_FIELDS`가 speaker 열을 `CHR`로 한정하고 `cp2.ids.parse_ref`가 `NAR`을 모른다. (픽스처 등록에 `CP2_STAGE_LOCK=off`가 필요했다.)
- 재현 ②: lint를 건너뛰면 `project_pre_to_pro._split_refs("NAR")` → `_bare_pin("NAR")`가 `RefError`를 낸다(헬퍼 단위 재현, 종단 실행은 안 함). 호출부는 `ContractError`만 처리한다.
- 불일치: DES-03("내레이션도 화자 `NAR`의 `D` 항목")·`drama_rhythm_lint`·`stage_gate`는 `NAR`을 허용하고, `index_lint`·`project_pre_to_pro`는 거부한다.
- 영향: 내레이션 컷이 있는 작품은 QA2/QA4 `index_lint`에서 막혀 프로덕션에 도달하지 못한다. 우회로 `NAR`을 `CHR`로 위장하는 것은 막아야 한다.
- 제안: 예약 화자 토큰 `NAR`을 `index_lint`·`parse_ref`·`project_pre_to_pro`가 같은 규칙으로 허용하고, `REF-NAR-voice` 핀을 `Character` 대신 `Narrator` 레코드로 투영. 회귀 테스트 추가.

### C. 프리 설계 밖 생성 차단

**G-06 · High · "허용 생성 목록"이 크레딧 승인과 결속되지 않는다** (확인)
- 근거: 승인은 보고서 해시에만 묶이고 보고서는 VPR **개수**만 담는다. 보고서를 다시 만들지 않는 한, 배치에 클립이 추가돼도 승인은 유효하다. `AP-IMG/AP-AUD` 강제 지점 없음. `generation-operator`는 "설치된 지원 실행자"를 쓸 수 있어, 프로덕션 도중 누락 이미지·보이스를 즉석 생성하는 것을 막는 코드가 없다. 현재 막는 것은 "필수 에셋 누락 → 설계 담당에게 반환"(`01 §1`)이라는 문장과 패널 이탈 금지뿐이다.
- 제안: §5.2 `GMF`(Generation Manifest)와 가드 코드 `undesigned_generation`.

**G-07 · Med · 크레딧 고지 범위가 영상 단가 1개다** (확인)
- 근거: `credit_gate.build_report`는 `credits_per_clip` 하나. 음악(Suno 크레딧·gemflow API 달러)·이미지·TTS는 보고서에 없다. 공급자 조회 도구 연결은 DES-36이 미연결로 기록했다.
- 제안: 보고서를 `gate`별 항목 배열로 확장(`AP-VID`/`AP-IMG`/`AP-AUD`/`AP-MUS`), 조회 가능한 값은 읽기 전용 MCP로 채움(§5.5 조회 표).

### D. 음악

**G-08 · High · 음악 생성 프롬프트(`MPR`) 산출물이 없다** (확인) → §5.4
**G-09 · High · Suno→gemflow 라우팅·폴백 판정이 없다** (확인) → §5.5
- 추가 근거: 장비 정본 경로 `../contents-production-skills`(`references/phase-contract.md`가 가리킴)가 **현재 존재하지 않는다**. `suno-music`은 `_archive/contents-production-skills/suno-music/`에만 있다(확인: `ls`). gemflow는 `~/Documents/Projects/Products/01_Persnal_Work/gemflow`에 있고 video-skills는 모른다.

**G-10 · Med · 승인 게이트 `AP-MUS`와 AI 음원 권리 근거가 없다** (확인)
- 근거: `AP-AUD`는 "유료 AI 음악은 포스트에서 별도 승인"이라고만 쓴다. 승인 게이트 표에 음악 행이 없다. `CueSheet`는 `rights_status`를 갖지만 Suno 무료 플랜·Lyria 산출물의 상업 이용 근거는 **미확인**이다. DES-22 §2-6은 NC·미확인 소스를 수익화 후보에서 제외하라고 한다.

**G-11 · Low · 장비 경로 부패** (확인): 위 G-09의 `../contents-production-skills`(`phase-contract.md` 8·65–66·84행). higgsfield·blender·suno 등 모든 장비 참조가 같은 영향을 받는다.

---

## 5. 보완 설계 (제안 — 승인 전까지 구현하지 않음)

### 5.1 프리: Reference Plan (`VPR-nn.refplan.json`, 약칭 ABL)

P6에서 `video-prompt-engineer`가 GEN마다 작성하고 QA4가 검수한다. **프로덕션은 이 계획을 바꾸지 못한다.**

```json
{
  "gen": "GEN-01", "vpr": "VPR-01@v2", "model": "<id>", "mode": "r2v",
  "slot_budget": {"images": 4, "videos": 1, "audio": 2, "source": "model-facts#mode_reference_caps@<verified_at>"},
  "elements": [
    {"element": "man.face+hair", "design": "CHR-01@v1#anchor", "delivery": "reference",
     "asset": "REF-CHR-01-front@v1", "role": "identity_ref", "imports": ["identity","face"], "excludes": ["costume","background"], "text_block": "B3"},
    {"element": "man.wardrobe", "design": "WRD-01a@v1#prompt", "delivery": "text_anchor",
     "reason": "slot_budget: images 4/4 used by CHR-01, CHR-02, LOC-01, WRD-02a; WRD-01a downgraded (B3 anchor sentence present)", "text_block": "B3"},
    {"element": "entry.door+wall+plants", "design": "LOC-01@v1#view-front", "delivery": "reference", "asset": "REF-LOC-01-view-front@v1", "role": "location_ref", "text_block": "B1"},
    {"element": "afternoon side-back light", "design": "LGT-01@v1", "delivery": "model_native", "reason": "no light asset; B1 sentence", "text_block": "B1"},
    {"element": "summer insects/birds/leaves", "design": "AMB-01@v1", "delivery": "model_native", "reason": "native_audio verified; described in B6", "text_block": "B6"},
    {"element": "man.voice", "design": "VOC-01@v1", "delivery": "reference", "asset": "REF-CHR-01-voice@v1", "role": "voice_sample"},
    {"element": "BGM/OST", "design": "none(요구: 배경음악 없음)", "delivery": "not_applicable"}
  ]
}
```

`delivery` 열거형:

| 값 | 뜻 | 프로덕션이 하는 일 |
|---|---|---|
| `reference` | 지정 자산을 네이티브 참조로 업로드 | 바인딩(role/imports/excludes 포함) |
| `text_anchor` | 정본 문장을 프롬프트에 **문자 그대로** 박음 | 문장 일치만 검사 |
| `model_native` | 자산 없음, 모델이 일반 서술로 표현. 이유 필수 | 프롬프트 문장 존재만 검사 |
| `not_applicable` | 이 컷에 없음 | 아무것도 안 함 |

게이트(`RP-1`~`RP-5`, 모두 프리 QA4 차단):
- **RP-1 완전성**: B1–B6의 모든 요소가 정확히 한 행에 매핑된다. 미매핑 요소는 차단.
- **RP-2 문장 일치**(G-02): `text_anchor` 행의 문장은 정본 섹션과 문자 단위 동일. 영상 B3는 `CHR#anchor`+`WRD#prompt`와 동일(I1의 영상판).
- **RP-3 슬롯 예산**: 모달리티별 `reference` 합계 ≤ 모델 사실 `mode_reference_caps`. 초과 시 `plan`이 우선순위로 강등한 결과가 이미 들어 있어야 한다.
- **RP-4 강등 금지 구역**: DES-28 D2의 잠금 대상(LOC/SET 4뷰, PRP 초기 상태)과 재등장 인물의 얼굴(CHR)은 `reference`여야 한다(`text_anchor`·`model_native` 불가). 슬롯이 모자라면 강등하지 않고 **GEN을 컷 경계에서 나누거나 모델·모드를 바꾼다**(프리에서). 그래도 안 되면 `RUL` 예외. 이것이 `ref_unlocked`의 기계 검사판이다. 내릴 수 있는 것은 WRD(B3에 정본 문장이 있음), 잠금 시트가 없는 SET/ENV, 핵심이 아닌 PRP, SFX/AMB 오디오 참조뿐이다.
- **RP-5 클로저 정합**: `reference` 행의 자산은 `derive_asset_uses` 클로저에 포함, 클로저의 모든 자산은 어떤 행에도 없으면 안 된다(`dependencies`로만 숨는 재료 금지).

슬롯 우선순위 제안(기존 `02 §3.5` 순서를 보존·확장, 실제 순위는 파일럿 후 확정): ① CHR 얼굴 → ② 잠금된 LOC/SET 뷰와 PRP 초기 상태(DES-28 D2) → ③ WRD → ④ 기존 규칙의 `speech_video`/`voice_sample` → ⑤ 잠금 없는 SET/ENV → ⑥ 핵심이 아닌 PRP → ⑦ SFX/AMB 오디오 참조(기본은 B6 텍스트). 모델이 바뀌면 `refplan`을 프리에서 다시 계산한다(=GMF 개정).

역할 어휘 보강: `costume_ref`(WRD), `set_ref`(SET), `env_ref`(ENV), `audio_ambience_ref`(AMB). `L25–L28`의 통제 어휘에 추가.

### 5.2 프리 → 프로: `GMF`와 `compile_batch`

**Generation Manifest(`generation-manifest-v1.json`)** — QA4 PASS 시점에 동결.

| 필드 | 내용 |
|---|---|
| `gens[]` | GEN id, VPR sha256, refplan sha256, 모델·엔드포인트, 오디오 경로(`native`/`separate`/`hybrid`), 예상 크레딧 |
| `audio_generation[]` | `separate`/`hybrid`로 선행 생성할 `APR` 목록(P5B_VOICE) |
| `retry_policy` | 같은 입력 핀의 재생성만 허용(현행 DES-36 §8.3: 재시도는 건당 가산, 한도 없음) |
| `forbidden` | `new_reference_assets`, `prompts_not_in_vpr`, `bgm_ost_in_pro` |
| 결속 | `credit-estimate-v1.json`에 `gmf_sha256`를 넣는다. GMF가 바뀌면 보고서 해시가 바뀌어 **기존 승인이 무효**(DES-36 §14.2-7 "보고서를 다시 만들면 이전 승인은 무효"와 같은 원리) |

**`compile_batch`(가칭 `scripts/compile_batch.py`)** — GMF + `VPR-nn.md` + `map.json` + `refplan` → `State.batch`:
- `Clip.prompt` = VPR 핀(sha = GMF의 sha), `shots` = `split_from` 원컷, `references`/`assets` = `refplan`의 `reference` 행, `character_voice_refs` = `voice_references`, `audio_path`/`hybrid_strategy`/`cut_audio_path`/`has_speech` = 사이드카.
- 수작업 State 작성 경로를 `forbidden_shortcuts`에 추가(`production-input-v1.json`의 "수작업 금지"와 같은 패턴).

**프로덕션 가드**(`prepare`/`reserve`):

| 코드 | 조건 |
|---|---|
| `prompt_not_qa4_approved` | `clip.prompt.sha ∉ GMF` |
| `refplan_mismatch` | 바인딩 집합 ≠ `reference` 행 집합(추가·누락 모두) |
| `delivery_downgrade_unapproved` | 운영자가 `reference`를 텍스트로 내리려 함 |
| `undesigned_generation` | GMF 밖 GEN, 참조 자산 신규 생성, 음성/이미지 즉석 생성 |

위반 시 상태는 `blocked`가 아니라 **`return_to_pre`**(소유 부서 지정, 예: 이미지 → storyboard-artist, 음성 → sound-designer, 프롬프트 → video-prompt-engineer)다. 해소는 `RUL` → GMF 개정 → 새 크레딧 고지·승인의 순서다. 예외는 ① 같은 GEN의 같은 입력 핀 재시도, ② `prev_tail` 프레임 로컬 추출(생성 아님), ③ 안전필터 거절 시 P5 패널 수정(이미 규칙 있음, GMF 개정으로 추적)이다.

### 5.3 프리 → 프로덕션 입력 보강
- G-05 수정(`NAR` 허용을 `index_lint`·`parse_ref`·`project_pre_to_pro`에 일관 적용).
- `project_pre_to_pro --stage prompt`가 `refplan`·GMF가 있을 때만 통과하도록 `stage_bridge` QA4 `exit_gates`에 추가(DES-36 `stage_gate`와 충돌하지 않게 DES-36 소유자와 합의 필요 — 현재 미커밋 변경 중).

### 5.4 음악 프롬프트 `MPR-nn` 설계 (G-08)

**위치**: `MUS-nn`의 서사 설계(기존 `music-design.md`)를 **공급자 입력까지 컴파일**하는 산출물. 프리에서 작성하고(`sound-designer`, P6 직후·QA4 범위), 생성은 포스트에서 한다. `post_only`/L21(영상 프롬프트에 음악 금지)은 유지한다. MPR의 텍스트가 VPR/IMG에 나타나면 차단(M8).

**사이드카 `MPR-nn.map.json`**

| 필드 | 설명 |
|---|---|
| `mus_id` | `MUS-nn@vN` 핀 |
| `role` | `under_dialogue` / `theme` / `stinger` / `loop` / `title` |
| `target_duration_s` | `{"value": null, "source": "post:picture_lock"}` — **picture lock 전에는 비어 있고 포스트가 채운다** |
| `spec` | `tempo_bpm`(범위), `key_mode_hint`, `instruments`(핵심 ≤3), `density_curve`[{t,level 0–5}], `dynamics`, `ending`(clean tail / sustained / abrupt-ok) |
| `dialogue_overlap` | 대사 구간 목록 + 덕킹 의도. 감정 고점 `intensity ≥ 3`은 "음악 진입 늦춤/제외" 근거 |
| `vocal` | `none` 또는 `{lyrics_ref: "MUS-nn#lyrics", language}` — 가사 산출물 ID는 새로 만들지 않고 `MUS-nn#lyrics` 앵커 재사용 |
| `exclusions` | 보컬·합창·트레일러 브라스 등 |
| `mood_refs` | 분위기 키워드만. **작곡가·곡·아티스트 이름 금지**(DES-22) |
| `providers.suno` | `mode`(`custom`), `style`(≤1000자), `negative_style`, `instrumental`, `duration`, `duration_strict`, `title`, `controls`, `model`(생략=플랜 기본) |
| `providers.gemflow` | `prompt`(자연어), `clip`(bool), `via`(`gemini_web` 기본) |
| `rights_basis` | 플랜·약관·확인일. 미확인이면 `UNVERIFIED`(G-10) |
| `none_reason` | 음악을 쓰지 않는 컷이면 사유(예: "요구: 배경음악 없음") — 이 경우 MPR 대신 `MUS: none(…)` |

**작성 규칙** (근거 태그: [툴]=라이브 스키마 확인, [2차]=볼트의 YouTube 자막, [기존]=`suno-music` 장비 문서, [제안]=이 문서)

1. 장면의 **감정 전환 한 줄**을 먼저 정한다(연주할 음표가 아니라 개념이 먼저). [2차: Cinematic Composing "How to Score a Scene"]
2. 순서는 `기능·감정 → 장르/편성 → 핵심 악기(≤3) → 템포·밀도·다이내믹 → 구조·끝맺음 → 제외`. [제안]
3. 대사 밑에 깔리면 **희소·저중역·날카로운 고역 없음·멜로디가 말을 경쟁하지 않음·서서히 진입**을 문장으로 박는다. [2차: Modern Media Composer "Scoring Under Dialogue" — 자막이 자동 번역이므로 요지만 취함]
4. 인스트루멘탈 스코어는 Suno **Custom**(`style` + `instrumental:true`)으로 쓴다. `description`은 `style`과 함께 못 쓰고 `negative_style`은 `style`이 있을 때만 유효하다. [툴]
5. 길이는 보장되지 않는다. Suno `duration`은 15–360초 **목표**이고 `duration_strict`는 목표에서 **잘라낸다**(끝이 갑자기 끊길 수 있음). gemflow는 길이 인자가 없다(샘플 표기 약 1분, `clip`은 짧은 변형). 따라서 프롬프트에 "clean ending/sustained tail"을 쓰고, **정확한 컷 싱크는 포스트 편집(트림·루프·페이드)에 맡긴다**. [툴][gemflow README][기존]
6. 한 번에 한 가지 가청 변수만 바꿔 재생성한다. [기존]
7. Suno는 호출당 2곡이 나온다. 호출마다 새 `idempotency_key`를 쓰고, 재시도 때만 같은 키를 재사용한다. [툴]
8. 공급자별로 **같은 의미 명세에서 두 표현을 파생**한다: Suno는 태그형 `style`, gemflow는 자연어 `prompt`. 의미가 달라지는 파생은 금지. [제안]
9. 아티스트·곡 이름을 쓰지 않는다. [DES-22]
10. 생성 후 **실청취**(대사 위 명료도·의도치 않은 보컬·끝맺음·루프 이음·길이)를 `CueSheet`에 남긴다. 제출/재생 가능/청취 완료를 구분한다. [기존]

**lint (`prompt_lint --kind music` 후보)**

| 규칙 | 검사 | 차단 |
|---|---|---|
| M1 | `vocal: none`이면 가사·`voice_id` 없음. 보컬이면 `lyrics_ref` 핀 필수 | ● |
| M2 | 아티스트·곡 이름 없음 | ● |
| M3 | Suno `style` ≤ 1000자, `description` ≤ 3000자 | ● |
| M4 | Suno `duration` ∈ [15, 360], `duration_strict`는 사유 필요. gemflow는 길이 인자 부재 → 편집 계획(트림·루프·페이드) 필수 | ● |
| M5 | `under_dialogue`는 고역·멜로디 제한 문구와 `density_curve` 존재 | ● |
| M6 | `negative_style`은 `style`이 있는 Custom에서만 | ● |
| M7 | `description`과 `style` 혼합 금지 | ● |
| M8 | MPR 문장이 VPR/IMG에 유입되면 차단(L21의 역방향) | ● |
| M9 | `rights_basis` 존재(미확인이면 `UNVERIFIED` 표시) | ○ 경고 |

**예시 — 요청한 30초 가정극** : 요구가 "배경음악·영화 음악 없음"이다. 따라서 MPR **0건**, `MUS: none(요구: 배경음악 없음)`, 라우팅 미호출, 포스트가 음악을 만들면 `bgm_ost_in_pro`/`undesigned_generation` 계열 차단. 이 컷은 "음악이 없는 것"도 설계 결정으로 남기는 시험 사례다.

**예시 — 가정 컷(미청취 초안)**: 가족극 마감 40초, 대사 밑 스코어.
- Suno(Custom): `style` "sparse upright piano with a low sustained string pad, around 64 BPM, warm and restrained, no sharp highs, very little melody, slow swell then a clean sustained tail", `negative_style` "vocals, choir, drums, trailer brass", `instrumental:true`, `duration:40`, `duration_strict:false`.
- gemflow: "A sparse, restrained piano underscore with a low sustained string pad, about 64 BPM, warm and intimate, no sharp high frequencies, minimal melody so speech stays clear, slowly swelling and ending on a clean sustained tail."

### 5.5 라우팅: Suno → gemflow → (승인 시) API (G-09, G-10)

**전제**: `MPR` 핀 · picture lock 길이 · `AP-MUS` 승인(아래 `AP-MUS` 항목). 생성 위치는 **포스트**(기존 `post_only` 불변식 유지, 현행 `suno-music`의 "포스트 승인 전용"과 충돌 없음).

**상태 흐름**

```
planned → suno_check
suno_check ──ready──▶ suno_submitted ──playable──▶ audition → cue
    │                     ├─ quota-class 실패 ──▶ gemflow_sub
    │                     ├─ unknown/timeout ───▶ reconcile(재제출 금지)
    │                     └─ 기타 실패 ─────────▶ blocked(폴백 금지)
    └─ not ready(quota-class) ─▶ gemflow_sub
gemflow_sub ──ok──▶ audition → cue
    ├─ needs_approval ─▶ 사용자 건별 승인(모델·예상 비용 표시) ─▶ API 1회 ─▶ audition
    └─ 구독 경로 모두 차단/소진·키 없음 ─▶ blocked(MPR + paste-ready 필드 반환)
```

**폴백 조건 정의** — gemflow 자체 정책을 그대로 채택한다("다음 경로로 넘어가는 경우는 한도 소진과 미지원 요청 두 가지뿐, 그 밖의 문제는 멈춘다", gemflow README):

| 조건 | 판정 | 행동 |
|---|---|---|
| `credits_remaining`가 필요 호출분 미만 | quota-class | gemflow로 전환 |
| 플랜 미보유 기능·모델(`403 feature_not_on_plan`, 허용 모델 아님) | quota-class(미지원) | gemflow로 전환 |
| `429 quota_exceeded` | quota-class | gemflow로 전환 |
| `download_credits_remaining == 0` | **파일 확보 불가 위험** | 생성 전에 다운로드 가능 여부를 확인. 불가하면 gemflow 선택 |
| 타임아웃·응답 미수신 | unknown | **폴백·재제출 금지.** `audio_retrieve`/`gemflow_job`으로 기존 작업 대조(중복 과금 방지) |
| 콘텐츠 거절·로그인 만료·일시 오류·화면 변경 | 기타 | 멈춤. 다른 공급자로 거절된 프롬프트를 옮기지 않는다 |
| gemflow `needs_approval` | 유료 API | **자동 승인 금지.** 모델·예상 비용을 사용자에게 그대로 보이고 동의 시에만 `approve` |

**`AP-MUS`(신규, 승인 분리 표에 행 추가)**: 포스트 시작 시 1회. 사전 승인 범위를 이렇게 나눈다(결정 D3).
- 구독 경로 간 전환(Suno 크레딧 → gemflow `gemini_web`)은 `AP-MUS` 한 번으로 허용한다. 지출이 없는 전환이기 때문이다.
- 유료 API(Lyria, README 표기 $0.08/곡·`clip` $0.04)는 호출 1건마다 승인한다(gemflow 승인은 1건·1회·15분).
- 한도·만료를 두지 않는 DES-36 §8.3 원칙과 같다: 예상 고지 → 승인 → 실제 지출 보고. 승인 문구 원문은 `RUL`로 기록.

**현재 계정 상태(조회, 2026-12-05, 읽기 전용·비용 0)** — 폴백 판정 필드 이름을 정하는 근거다:

| 공급자 | 조회 결과(식별 정보 제외) |
|---|---|
| Suno `account_usage` | 플랜 `Free`, `credits_remaining 50 / monthly_limit 50`, `monthly_usage 0`, `allowed_models ["v6-mini"]`, **`download_credits_remaining 0`**, features에 `generate.custom`·`controls.advanced`·`audio.download` 포함 |
| Suno 툴 설명 | `audio_create`는 호출당 2곡을 크레딧에서 차감(**호출당 크레딧 수치는 미확인**). `sounds_create`는 Pro 미만 `403 feature_not_on_plan` |
| gemflow `quota` | `exhausted_routes []`, 차단 계정 1(Flow 경로 WAF 거절, 2026-12-02). 음악은 Gemini 웹 경로(README)이므로 Flow 차단과 별개일 수 있으나 **미검증** |

설계 함의: Free 플랜에서는 ① `download_credits_remaining 0` 때문에 **생성은 되는데 파일을 못 받는** 경우가 가능하다(볼트에 "유료 사용자 다운로드 차단" 영상 노트가 있으나 현재 정책은 미확인) ② `sounds_create`(스팅·루프)는 불가 → 스팅어·루프는 처음부터 gemflow `clip`이나 스톡으로 설계한다 ③ 상업 이용 권리는 별도 확인(G-10).

**포스트 연결**: `sound-editor-mixer` §3의 "스톡 또는 `suno-music`"을 "스톡 또는 MPR 라우팅(Suno→gemflow)"으로 확장하는 변경이다. 포스트 패키지는 해시 고정 이력이 있다(세컨드브레인 교훈 `20261203-37`). 변경 시 `manifest` 재고정이 필요하며 이 문서에서는 하지 않았다.

### 5.6 보완 후 `stage_bridge` 연결(참고)
`QA4` exit_gates에 RP-1~5·M1~M9·GMF 동결, `GEN`에 가드 4종, 포스트 음악 단계에 `AP-MUS`+라우팅을 추가한다. DES-36이 미커밋 상태이므로 병합 순서를 먼저 합의한다.

---

## 6. X/Threads 조사 기록 (Flucto CLI)

### 6.1 실행 (2026-12-05)
`flucto 1.29.0`, `flucto search … --json`, 6회(스킬 기본 예산). 전부 `status: failed`, 결과 0건. 원문 JSON은 `/var/tmp/flucto-music-research/{x1..x4,t1,t2}.json`(커밋 대상 아님).

| # | 플랫폼 | 쿼리 | 결과 |
|---|---|---|---|
| x1 | twitter | `Suno prompt instrumental cinematic score` | failed |
| x2 | twitter | `Suno AI music prompt tips style tags` | failed |
| x3 | twitter | `Lyria music prompt Gemini` | failed |
| x4 | twitter | `AI film score prompt underscore` | failed |
| t1 | threads | `Suno 프롬프트 BGM 인스트루멘탈` | failed |
| t2 | threads | `Suno prompt tips` | failed |

- 오류(전부 동일): `Public video indexes could not serve … results (Google: human-verification page | DuckDuckGo: ddg-http-403 | Bing: results served but none scoped to …)`. `method: web-index`. `flucto doctor`는 정상이다(도구 문제가 아니라 공개 인덱스 차단).
- 스킬 규칙에 따라 **우회 프록시·쿠키 자동 추출·무한 재시도를 하지 않았다.** 6회 예산을 소진했다.

### 6.2 한계 — 이 경로로는 "프롬프트 노하우"를 얻기 어렵다
- Flucto는 **공개 영상 게시물**의 검색·자막 도구다. X/Threads의 텍스트 글(스타일 태그·프롬프트 공유)은 대상이 아니다(스킬 문서의 "SNS 전체 텍스트 검색은 보장하지 않는다").
- 재사용: 볼트 `03_Resources/01_AI영상제작-레퍼런스/01_notes/07_BGMOST음악`(71파일)에는 이전 Flucto 수집분 **X 영상 포스트 14건**(Threads 0건)이 있다. 이 중 7건은 본문을 열었고(`@BenriLab`, `@midori_tatsuta`, `@umesh_ai`, `@MiraMusic_AI`, `@collema`, `@tuningtheglitch`, `@aisearchio`) **프롬프트 텍스트 근거는 0건**이다: 본문이 영상 캡션(가사·대사) 아니면 메타데이터뿐이다. 5건은 Seed Audio 1.5(영상 참조 사운드트랙) 홍보 게시물(제목만 확인)이고, 2건은 음악과 무관하다(`@chetaslua`, `@0xclayo`). Seed Audio는 영상→오디오 생성이라는 다른 경로이고 홍보성이라 **채택하지 않았다**.
- 그래서 §5.4의 작성 규칙은 **X/Threads가 아니라** ① 라이브 툴 스키마(Suno `audio_create`·`sounds_create`, gemflow `gemflow_music`) ② gemflow README ③ 기존 `suno-music` 장비 문서 ④ 볼트의 YouTube 자막(2차)에서 뽑았다. X/Threads 근거로 표시한 규칙은 **하나도 없다.**

### 6.3 후속 옵션 (미수행, 사용자 결정 D4)
1. 사용자가 X 쿠키 파일 경로를 제공하면 `flucto search … --x-cookies <PATH>`로 로그인 검색을 1회 시도.
2. 노하우를 공유하는 계정 핸들을 지정하면 `flucto search "@핸들"`로 공개 타임라인을 읽음(로그인 불필요, 영상 포스트 한정).
3. 사용자가 글·스레드 URL을 직접 주면 `flucto info`/`md`로 접근 가능한 범위만 수집.

---

## 7. 이 문서의 주장을 다시 확인하는 방법

```bash
cd <video-skills 루트>
# G-01: 프로덕션 코드가 VPR/사이드카/GEN을 모른다
grep -rn "VPR\|map\.json\|GEN-" video-production-skills/production scripts/project_pre_to_pro.py   # 0건
# G-02: 정본 문장 일치(identity_text)는 image 분기에만 있고, sources를 읽는 코드는 없다
grep -n "identity_text\|'sources'" video-preproduction-skills/scripts/prompt_lint.py video-preproduction-skills/scripts/cp2/*.py
# G-04: ref_unlocked는 문서에만 있다
grep -rn "ref_unlocked" --include=*.py --include=*.md . | grep -v .ultragoal
# G-05 ②: 투영의 NAR 파싱(RefError)
python3 - <<'EOF'
import sys; sys.path[:0]=["scripts","video-preproduction-skills/scripts","video-production-skills"]
import project_pre_to_pro as p
for r in p._split_refs("NAR"): p._bare_pin(r)
EOF
# G-05 ①: tests/test_index_lint.py의 board 픽스처에서 speakers_offscreen='NAR'로 lint_project 실행 → IX02 (CP2_STAGE_LOCK=off CP2_CREDIT_GATE=off 필요)
# R1: 레퍼런스의 L3 판정은 slot-map F1 표(레퍼런스 폴더, 로컬 전용)와 `cp2.speech.rate_verdict`로 재계산한다. 대사 원문은 이 문서에 옮기지 않는다.
# G-11: 장비 경로 (video-skills 루트에서)
ls -d ../contents-production-skills; ls -d ../_archive/contents-production-skills/suno-music
```

## 8. 범위 밖(이번에 하지 않은 것)
- 코드·테스트 변경, 기존 DES/SKILL/포스트 패키지 수정, 매니페스트 재고정.
- Suno·gemflow **생성 호출**(읽기 전용 조회 2건만 수행: `account_usage`, `gemflow_quota`).
- 음악 초안의 실청취, 계정·약관의 상업 이용 확인(미확인으로 남김).
- X/Threads 노하우 수집(§6: 차단으로 0건).

## 9. 열린 결정 (사용자 확인 필요)

| ID | 질문 | 권장 | 이유 |
|---|---|---|---|
| D1 | 음악 **생성 위치**를 포스트로 유지할지, 프리 말미 선생성으로 바꿀지 | **포스트 유지, 프리는 `MPR`까지** | 길이가 picture lock에 종속된다. `post_only`/L21 불변식과 `suno-music`의 포스트 전담 규칙을 깨지 않는다 |
| D2 | 슬롯 초과 시 "참조→텍스트/모델 네이티브" 강등을 **프리에서 확정**(ABL)할지, 프로덕션 임기응변으로 둘지 | **프리 확정** | R3(프로덕션 무추가생성)과 D07을 동시에 만족하는 유일한 방식 |
| D3 | `AP-MUS`로 **구독 경로 간 전환은 1회 사전 승인**, 유료 API만 건별 승인 | **그렇게** | 지출 없는 전환까지 매번 묻지 않는다(DES-36 §12-29 "단계별 확인 질문 없음"과 정합). 유료 API는 gemflow 자체 규칙이 이미 건별 승인 |
| D4 | X/Threads 조사를 이어갈지(쿠키 제공/핸들 지정/URL 제공) | 핸들 또는 URL 지정 | 쿠키는 계정 노출 위험. Flucto는 영상 포스트 한정이라 기대치를 낮춰야 한다 |

승인되면 구현 순서: ① G-05(NAR) + 회귀 테스트(독립·소규모) → ② `refplan`+`RP-1~5`+GMF+`compile_batch`(DES 번호 부여, DES-36 병합 후) → ③ `MPR`+M1~M9+라우팅(포스트 패키지 해시 재고정 포함) → ④ 장비 경로 정리(G-11).
