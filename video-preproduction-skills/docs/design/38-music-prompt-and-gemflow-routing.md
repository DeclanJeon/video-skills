# 38 — 음악 프롬프트(`MPR`)와 gemflow 라우팅

- 문서 ID: `DES-38` · 상태: `active-r4` (2026-12-05, 구현됨, §9; 라우터 end-to-end를 1회 실행해 확인했고 결과 품질은 아직 사람이 듣지 않았다, §8). r3: 스모크 실행 결과로 `clip`의 의미·측정 기록·경고를 정정. r4: 공개 사례 조사(2026-12-05)의 낮은 위험 항목 반영 — 인스트루멘탈 문장 강화, 대사 밑 문구에 `do not overpower the dialogue`, `record`가 모델 응답 `text` 보존. r2: gemflow 음악 작업 이력 5건을 실측해 §2·§8 정정(r1은 '음악 작업 0건'이라고 잘못 적었다 — `gemflow jobs` 기본 목록만 봤다)
- 결정(사용자, 2026-12-05): 음악(BGM/OST)은 **gemflow 단독**으로 만든다. Suno는 쓰지 않는다. 이전 검토안의 "Suno 우선 → gemflow 폴백"은 폐기.
- 근거: [프로덕션 점검 기록](../../../docs/superpowers/specs/2026-12-05-production-prompt-asset-closure-and-music-routing-review.md) G-08~G-10 · 불변식은 그대로: `MUS`는 전 경로 `post_only`, 영상·이미지·`APR`에 음악 지시 금지(L21, [DES-11](11-sound-sourcing-integration.md) IX09)

## 1. 위치

| 단계 | 하는 일 |
|---|---|
| 프리(P6 직후) | `sound-designer`가 `MUS-nn`마다 `MPR-nn.map.json` 작성·`fill`·`lint`(M0–M10, M13). **생성하지 않는다** |
| 포스트 | picture lock 길이를 `set_duration`으로 채움 → `music_route.py approve`(`AP-MUS`) → `prepare` → 에이전트가 gemflow 1회 호출 → `classify` → `record` → 사람이 듣고 → `CueSheet` |

## 2. gemflow의 실제 동작 (이 설계가 기대는 사실)

출처: `gemflow` README·MCP 서버 소스·`gemflow doctor`·`gemflow show`(읽기 전용), 2026-12-05.

- 경로: Gemini 웹 계정 순서대로 시도 → 구독 한도가 소진되면 **승인 후** AI Studio API(Lyria). 다음 경로로 넘어가는 경우는 "한도 소진"과 "미지원 요청" 둘뿐이고, 로그인 만료·화면 변경·콘텐츠 거절·일시 오류는 **멈춘다**.
- `gemflow_music(prompt, clip=false, image_refs, via, account)`: **길이·악기·보컬 파라미터가 없다.** 길이는 프롬프트로 보장되지 않는다. `clip=true`는 짧은 변형(Lyria 3 Clip).
- 결과 JSON: `job_id, status, exit_code, files, text, route, detail, approval, attempts`. `status`: `succeeded | running | queued | needs_approval | held | failed | rejected`. 종료 코드: 3 로그인 · 10 차단 · 20 승인 필요 · 21 보류 · 23 화면 변경 · 30 거절 · 40 일시 오류.
- 같은 요청이 이미 진행 중이면 새 작업 없이 기존 `job_id`를 돌려준다. 생성 도구는 150초까지 기다리고 `running` + `job_id`를 돌려줄 수 있다(→ `gemflow_job`으로 조회).
- 이 환경(2026-12-05): Gemini 웹 프로필 2개, **`GEMINI_API_KEY` 없음** → 구독이 소진되면 API로 갈 수 없고 결과는 `held`다. gemflow 이력에는 **음악 작업 5건**이 있다(`gemflow jobs -n 200`): 성공 3, 실패 1, 보류 1.
- **실측(성공)**: `succeeded`, `files`는 `.mp3` 1개(44.1kHz 스테레오 ~193kbps)와 같은 이름의 `.mp3.json` 사이드카. 프롬프트가 **"30초 길이"**를 요구했는데 결과는 **61.1초**였다 → gemflow는 프롬프트의 길이를 지키지 않는다(`edit_plan` 필수 규칙의 근거). 한국어 프롬프트도 처리됐다. 오래된 성공 파일 2개는 디스크에 남아 있지 않다.
- **스모크 실행(2026-12-05, `AP-MUS` 승인 후, 우리 라우터 경로)**: "Short musical stinger … Mood: calm." + `clip: true` + 목표 8초 → `succeeded`, **66초**(동기 대기 한도 150초 안), `.mp3` 1개, **31.24초**, 44.1kHz 스테레오, **−11.2 LUFS**, true peak **+0.2 dBFS**, 끝 **1.41초 무음**. gemflow의 응답 문구는 "30초 미니멀 앰비언트 트랙"이었다. 스펙트로그램에는 전 구간에 걸친 다수의 광대역 온셋과 강한 저역 에너지가 보여 "부드러운 차임 한 번 + 패드"로 보이지 않는다(**음색은 사람이 들어야 판정**하며 `listened`는 `false`다).
- **`clip`의 실제 의미**(gemflow 소스): 웹 경로에서는 프롬프트 끝에 `(30초 길이의 짧은 클립)`을 덧붙일 뿐이고, API 경로에서는 Lyria 3 Clip을 고른다. 즉 **~30초 변형**이지 몇 초짜리 스팅어가 아니다. 스팅어·짧은 큐는 항상 긴 결과에서 잘라 써야 한다. (r1·r2의 "짧은 변형" 서술은 틀렸다.)
- **실측(실패)**: `failed`, `exit_code 23`(`UiDrift`) — Gemini가 "현재 오디오 파일을 직접 생성하는 기능을 사용할 수 없다"고 **텍스트로만** 답하고 파일이 없었다. 성공률이 100%가 아니다(4회 중 1회 실패).
- **실측(보류)**: `held`, `exit_code 21`, 사유 `구독 경로 소진, API 사용 불가: GEMINI_API_KEY 없음`.

## 3. `MPR` (`MPR-nn.map.json`, 양식 [MPR-template.json](../../sound-designer/assets/MPR-template.json))

| 필드 | 설명 |
|---|---|
| `mus_id` | `MUS-nn@vN` 핀 |
| `role` | `under_dialogue` · `theme` · `stinger` · `loop` · `title` |
| `target_duration_s` | `{value, source}`. 프리에서는 `null`, 포스트가 `post:picture_lock:<ref>`로 채움 |
| `spec` | `function`(감정 전환 한 문장), `genre`, `instruments`(1–3), `tempo_bpm`(정수 또는 `[낮음,높음]`, 30–240), `key_mode_hint`, `dynamics`, `ending`(`clean_tail`/`sustained`/`abrupt_ok`), `density_curve`(`{t, level 0–5}`) |
| `dialogue_overlap` | 대사와 겹치는 컷과 덕킹 의도 |
| `vocal` | `"none"`만 허용(§7) |
| `exclusions` · `mood_refs` · `extra_direction` | 제외 목록, 분위기 단어, 덧붙임(모방 표현 금지) |
| `edit_plan` | `{strategy: trim_and_fade | loop | loop_and_fade | as_is, loop_region_required}` — gemflow가 길이를 정하지 못하므로 필수 |
| `providers.gemflow` | `{prompt, clip, via}`. `prompt`는 **컴파일 결과**, `via`는 `null`/`gemini_web`만 |
| `rights_basis` | 약관 근거. 미확인이면 `UNVERIFIED`(경고) |
| `none_reason` | 음악이 필요 없는 컷의 사유. 이때 다른 필드는 두지 않는다 |

프롬프트는 `render_gemflow_prompt`가 **결정론적으로** 만든다(역할·기능 → 편성 → 템포·조성 → 다이내믹 → 질감 → 대사 밑 문구 → 끝맺음 → `Instrumental only: no vocals, no singing, no humming.` → 제외 → 분위기). 대사 밑(`under_dialogue`)이면 `no sharp high frequencies, minimal melody, gradual entrance; do not overpower the dialogue`가 자동으로 들어간다. 문구가 바뀌면 렌더가 바뀌므로 이미 만든 `MPR`은 M10이 막고(`fill`로 다시 채운다) `AP-MUS` 계획 해시도 달라져 재승인이 필요하다. 손으로 고친 프롬프트는 M10이 막는다 — 브리프와 실제 전송문이 갈라질 수 없다.

## 4. 린트 (`music_prompt.py lint`)

| 규칙 | 내용 | 차단 |
|---|---|---|
| M0 | 구조·어휘, `none_reason`과 공급자 프롬프트 동시 지정 금지 | ● |
| M1 | `vocal != "none"` (가사 길이 근거가 없다) | ● |
| M2 | 스타일 모방 표현(`in the style of`, `sounds like`, `inspired by`, `similar to` …) | ● |
| M4 | `edit_plan.strategy` 필수, `loop`는 루프 전략 + `loop_region_required` | ● |
| M5 | `under_dialogue`는 `dialogue_overlap`과 `density_curve` 필수 | ● |
| M6 | `clip: true`는 ~30초 변형이다: `stinger`·`title`·`loop`만, 포스트 모드에서 목표 길이가 30초를 넘으면 차단 | ● |
| M7 | `via`는 `null`/`gemini_web`만 — 유료·미지 경로를 미리 고르지 않는다 | ● |
| M8 | 브리프 문장이 VPR/IMG 텍스트에 나타나면 차단(L21의 역방향) | ● |
| M9 | `rights_basis` 없음/`UNVERIFIED` | 경고 |
| M10 | `providers.gemflow.prompt` ≠ 컴파일 결과 | ● |
| M11 | 프리: `target_duration_s.value`는 `null`. 포스트(`--post`): 양수 필수 | ● |
| M13 | `density_curve`는 시간 순서·정수 레벨 0–5 | ● |

Suno 전용 규칙(스타일 길이·`description`/`style` 혼합·`negative_style`)은 폐기했다.

## 5. 라우팅 (`scripts/music_route.py`)

이 모듈은 gemflow를 **호출하지도 승인하지도 재제출하지도 않는다.** 에이전트가 패킷의 호출 1건을 직접 한다.

```
plan-hash ─▶ approve(AP-MUS) ─▶ prepare ──▶ [에이전트: mcp__gemflow__gemflow_music(arguments)] ──▶ classify ──▶ record
```

| `classify` 결과 | gemflow 상태 | 에이전트가 할 일 |
|---|---|---|
| `audition` | `succeeded` + 파일 | `record`로 프로젝트에 복사·해시 → **사람이 듣고** `--listened` |
| `wait` | `running`/`queued` | `gemflow_job(job_id)`로 조회. **재제출 금지** |
| `ask_user` | `needs_approval` | 모델·예상 비용을 그대로 보이고 **사용자가 명시적으로 동의한 경우에만** `gemflow_approve` |
| `blocked_return_mpr` | `held`(21) | MPR을 돌려주고 한도 회복 뒤 재개. 다른 공급자로 옮기지 않는다 |
| `stop` | 그 외(로그인·차단·결과 없음·거절·일시 오류·미지의 값) | 원인(`detail`, gemflow가 준 문장 300자까지)을 보고하고 멈춘다. 다른 공급자·재제출 금지. 종료 코드 23(결과 없음)·40(일시 오류)만 `retry_via: mcp__gemflow__gemflow_retry`를 함께 돌려준다 — **같은 작업**을 구독 경로부터 다시 시도하며 새 작업을 만들지 않는다. 사용자에게 묻고 쓴다 |

- **`AP-MUS`**: 음악 계획(`06_prompt/MPR-*.map.json` 전체 해시)에 묶인 `RUL` 1회. 브리프가 하나라도 바뀌면 무효. 승인 문구 원문을 기록한다(DES-36 §8.3과 같은 형식, `gate: AP-MUS`). 유료 API는 gemflow의 건별 `approval_id` 승인이 따로 필요하며 이 승인이 대신하지 않는다.
- `prepare`: lint(`--post`)에 error·unverified가 없고, `MUS`가 원장에 현재 등록돼 있고, `AP-MUS`가 현재 해시와 맞아야 `music/MUS-nn.call.json`을 쓴다. 같은 브리프로 다시 부르면 같은 패킷을 돌려준다(두 번째 작업을 만들지 않는다).
- `record`: 모델의 응답 문장을 `provider_text`(500자까지)로 함께 남긴다 — 모델이 스스로 무엇을 만들었다고 말하는지가 프롬프트 준수의 유일한 증거다(스모크의 응답은 "30초 미니멀 앰비언트 트랙"이었다). 판정 로직은 두지 않는다.
- `record`: 생성 파일을 `music/`에 복사하고 sha256을 잰다. 파일이 없거나 비면 거부. **객관 측정**(`measure_audio`: 길이·샘플레이트·채널·적분 LUFS·true peak·앞뒤 무음)과 목표 대비 `duration_delta_s`, 그리고 `warnings`(true peak > 0 dBFS, 목표와 1초 넘게 다른 길이, 0.5초 넘는 끝 무음)를 결과 파일에 남긴다. 경고는 `ok`를 바꾸지 않고, 측정은 음질이 아니라 **포스트가 고칠 것의 목록**이다. `listened`는 사람이 들었다고 알릴 때만 `true`다. ffmpeg가 없으면 측정은 `measured: false`로 남고 기록은 계속된다.

## 6. 포스트와의 연결

`sound-editor-mixer`의 BGM 소싱은 "스톡 또는 `AP-MUS` 승인 후 gemflow"다. 생성물은 `record`의 프로젝트 사본(sha256 포함)을 `PostState.post_stems`·`AudioRightsGrant`·`CueSheet`로 등록하는 입력이 된다. 권리·Content ID·실청취·`no_bare_sine_ost`는 기존 포스트 규칙 그대로다. `beat_locked_edit`(뮤직비디오·비트 몽타주) 경로에서는 확정된 음악 파일의 비트 그리드 실측과 컷 편차 검증이 [DES-51](51-music-video-beat-sync-contract.md)에 따른다 — `spec.tempo_bpm` 요청값은 검증 그리드가 아니다.

## 7. 지원하지 않는 것

- **보컬이 있는 OST**: gemflow의 가사 입력 방식·길이 한도 근거가 없어 M1이 막는다. 필요하면 가사 입력 근거를 `gemflow` 실측으로 만든 뒤 별도 개정.
- **정확한 길이**: gemflow에 길이 인자가 없다. `edit_plan`으로 포스트가 맞춘다.
- **API 경로 사전 선택**: M7. 이 환경은 API 키도 없다.

## 8. 검증하지 않은 것

- 라우터 경로(승인 → 패킷 → 호출 → 분류 → 기록)는 **스모크로 1회 끝까지 실행**했다(§2). `classify`는 실제 결과 JSON 5종(과거 성공·`held`·`UiDrift`, 스모크 성공 2건)으로 고정했다. 아직 보지 못한 것: `running` 상태가 실제로 어떤 모양으로 오는지(스모크는 66초에 끝나 동기 응답이었다), `needs_approval`의 실제 모양, 성공 n=1의 일반성.
- **결과의 음악적 품질은 판정하지 못했다.** 측정과 스펙트로그램만 봤고 아무도 듣지 않았다. 요청("gentle·minimal·스팅어")과 다른 결과로 보이지만 확정이 아니다.
- 측정 도구 주의: 스테레오를 `-ac 1`로 모노 다운믹스한 뒤 피크를 재면 상관된 채널이 +3 dB 합쳐져 과대 측정된다(스모크 중 +2.8 dBFS로 잘못 읽었다가 ebur128 true peak +0.2 dBFS로 정정). 피크·라우드니스는 스테레오 그대로 잰다(`measure_audio`).
- gemflow(Gemini/Lyria) 산출물의 **상업 이용 약관**은 확인하지 못했다(`rights_basis: UNVERIFIED` 경고). 수익화 산출물의 `CueSheet`에서 settle해야 한다(DES-22 §2-6).
- X/Threads 노하우는 Flucto 검색이 차단돼 수집하지 못했다(점검 기록 §6). §3·§4의 규칙은 gemflow의 실제 인터페이스와 `suno-music` 장비 문서에서 가져온 구조 규칙이며 효과(소리가 좋아지는지)는 검증하지 않았다.

## 9. 구현 기록

| 항목 | 위치 |
|---|---|
| 렌더·린트 | `scripts/music_prompt.py`, 테스트 `tests/test_music_prompt.py` |
| 라우팅 | 루트 `scripts/music_route.py`, 테스트 `qa/test_music_route.py` |
| 절차서 | [references/music-gemflow.md](../../../references/music-gemflow.md) |
| 아이디 | `cp2/ids.py`의 `MPR` |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-05 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 c15cc01 | DES-75 §2.4 소급 기록 |
| 2026-12-11 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-11 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 472996f 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
