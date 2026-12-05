# 38 — 음악 프롬프트(`MPR`)와 gemflow 라우팅

- 문서 ID: `DES-38` · 상태: `active-r2` (2026-12-05, 구현됨, §9; 라우터 경로 자체의 end-to-end 실행은 아직 없음, §8). r2: gemflow 음악 작업 이력 5건을 실측해 §2·§8 정정(r1은 '음악 작업 0건'이라고 잘못 적었다 — `gemflow jobs` 기본 목록만 봤다)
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

프롬프트는 `render_gemflow_prompt`가 **결정론적으로** 만든다(역할·기능 → 편성 → 템포·조성 → 다이내믹 → 질감 → 대사 밑 문구 → 끝맺음 → `Instrumental, no vocals.` → 제외 → 분위기). 대사 밑(`under_dialogue`)이면 `no sharp high frequencies, minimal melody, gradual entrance`가 자동으로 들어간다. 손으로 고친 프롬프트는 M10이 막는다 — 브리프와 실제 전송문이 갈라질 수 없다.

## 4. 린트 (`music_prompt.py lint`)

| 규칙 | 내용 | 차단 |
|---|---|---|
| M0 | 구조·어휘, `none_reason`과 공급자 프롬프트 동시 지정 금지 | ● |
| M1 | `vocal != "none"` (가사 길이 근거가 없다) | ● |
| M2 | 스타일 모방 표현(`in the style of`, `sounds like`, `inspired by`, `similar to` …) | ● |
| M4 | `edit_plan.strategy` 필수, `loop`는 루프 전략 + `loop_region_required` | ● |
| M5 | `under_dialogue`는 `dialogue_overlap`과 `density_curve` 필수 | ● |
| M6 | `clip: true`는 `stinger`·`title`·`loop`만 | ● |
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
- `record`: 생성 파일을 `music/`에 복사하고 sha256을 잰다. 파일이 없거나 비면 거부. `listened`는 사람이 들었다고 알릴 때만 `true`다.

## 6. 포스트와의 연결

`sound-editor-mixer`의 BGM 소싱은 "스톡 또는 `AP-MUS` 승인 후 gemflow"다. 생성물은 `record`의 프로젝트 사본(sha256 포함)을 `PostState.post_stems`·`AudioRightsGrant`·`CueSheet`로 등록하는 입력이 된다. 권리·Content ID·실청취·`no_bare_sine_ost`는 기존 포스트 규칙 그대로다.

## 7. 지원하지 않는 것

- **보컬이 있는 OST**: gemflow의 가사 입력 방식·길이 한도 근거가 없어 M1이 막는다. 필요하면 가사 입력 근거를 `gemflow` 실측으로 만든 뒤 별도 개정.
- **정확한 길이**: gemflow에 길이 인자가 없다. `edit_plan`으로 포스트가 맞춘다.
- **API 경로 사전 선택**: M7. 이 환경은 API 키도 없다.

## 8. 검증하지 않은 것

- 이 변경에서 gemflow 음악을 **새로 호출하지는 않았다**(구독 한도 사용·외부 효과). `classify`는 과거 음악 작업 3종(성공·`held`·`UiDrift`)의 실제 결과 JSON으로 회귀 고정했다(§2). 그러나 **라우터 경로(승인 → 패킷 → 호출 → 기록)를 처음부터 끝까지 실행한 적은 없다**. `running` 상태의 소요 시간과 `needs_approval` 실제 모양은 미확인이다. 첫 end-to-end 실행은 사용자 확인 뒤에 한다.
- gemflow(Gemini/Lyria) 산출물의 **상업 이용 약관**은 확인하지 못했다(`rights_basis: UNVERIFIED` 경고). 수익화 산출물의 `CueSheet`에서 settle해야 한다(DES-22 §2-6).
- X/Threads 노하우는 Flucto 검색이 차단돼 수집하지 못했다(점검 기록 §6). §3·§4의 규칙은 gemflow의 실제 인터페이스와 `suno-music` 장비 문서에서 가져온 구조 규칙이며 효과(소리가 좋아지는지)는 검증하지 않았다.

## 9. 구현 기록

| 항목 | 위치 |
|---|---|
| 렌더·린트 | `scripts/music_prompt.py`, 테스트 `tests/test_music_prompt.py` |
| 라우팅 | 루트 `scripts/music_route.py`, 테스트 `qa/test_music_route.py` |
| 절차서 | [references/music-gemflow.md](../../../references/music-gemflow.md) |
| 아이디 | `cp2/ids.py`의 `MPR` |
