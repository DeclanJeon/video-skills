# DES-34. 자막 단독 경로 (`R-CAPTION-ONLY`) 계약

- 상태: `active`

완성된 영상 하나에 자막만 입히는 요청의 정본이다. 이 경로는 **제작이 아니다.** 프로덕션 문맥을 만들지 않고, 없는 문맥을 창작하지 않는다.

- 엔진: `postproduction/caption_only.py` (Sprint 2-1, 테스트 `tests/test_caption_only.py`)
- 입구: `postproduction/caption_only_models.py` · `postproduction/cli_caption.py` (Sprint 2-2)
- 라우팅: `video-preproduction-skills/scripts/genre_profile.py` → `route_of()` 최상단

## 1. 라우팅

```
R-CAPTION-ONLY  ⇐  caption_intent ∈ {file, strong, bare}   (2026-12-06 개정, 이전: file만)
```

자막 의도(`_caption_intent`)는 네 단계다. 공통 전제: 자막 단어(자막|캡션|subtitle|caption|번인)가 있고 부정 표현(자막 빼고|자막 없이|no subtitles)이 없어야 한다.

| 단계 | 조건 | 라우팅 |
|---|---|---|
| `file` | 영상 파일 경로(`.mp4|.mov|.mkv|.webm`) 명시 | 이 경로, 질문 없음 |
| `strong` | 파일은 없지만 완성 영상 참조("이 영상/클립/파일", "완성된/완성본", "기존 영상", "내 영상")나 "자막만" 단서가 있고, 영상 제작·편집 동사가 없음 | 이 경로, 질문 없음 |
| `bare` | 파일·참조 없이 자막 작업만 말함 | 이 경로로 **추정**하되 `caption_scope` 질문 1회(`caption_only` 추천 / `production` 차선) |
| `none` | 위 어느 것도 아니거나, 자막 외 영상 제작(만들/제작/생성/촬영)·편집(편집/재가공/믹싱/색보정) 동사가 있음 | 이 경로 아님 |

- 확장자 없는 경로(`out/final`)와 디렉터리는 영상으로 세지 않는다.
- "자막 만들어줘"처럼 자막 자체를 만드는 표현은 영상 제작 동사로 세지 않는다(완성 영상 참조가 있으면 `strong`).
- "쇼츠 만들어줘 자막도 넣어줘"는 제작 동사가 있으므로 `none`이다. 자막은 제작 경로의 납품 단계에서 입힌다.
- `caption_only` note는 `remix_shorts`보다 **우선**한다. 완성본에 자막만 얹는 요청에 새 소재를 끼워 넣지 않는다.

## 2. 최소 수령 `CaptionOnlyRequest`

`PostIntake`(7필수)를 쓰지 않는다. 없는 문맥을 요구하면 창작을 유도한다.

| 필드 | 타입 | 필수 |
|---|---|---|
| `video` | `Pin`(경로·sha256) | ● |
| `language` | `ko`·`en`·`ja`·`zh` | ● |
| `delivery_platform` | `shorts`·`tiktok`·`reels`·`instagram_reels`·`youtube_shorts`·`longform`·`youtube_longform`·`youtube` | ● |
| `style_tone` | 톤 키(`clean`·`impact`·`variety`·`insider`·`story`·`silent`·`drama` 등) | ● |
| `style_profile` | 명시 프로필 id. 있으면 톤 매핑보다 우선 | ○ |
| `transcript_source` | `asr` \| `supplied` | ● |
| `transcript` | `Pin` | `supplied`일 때 ● |
| `fps` | 양의 정수 | ● |
| `mode` | `auto` \| `vo` \| `silent` | 기본 `auto` |
| `absent_context` | 없는 문맥 선언(비어 있으면 거부) | ● |
| `rights_note` | 권리 메모(모르면 `unknown`) | ○ |

`absent_context`는 **비어 있으면 거부**한다. 이 경로에서 무엇이 없는지(프로덕션 계보·컷 번호·캐릭터·연출 의도)를 먼저 적게 만든다. `PostIntake` 필드(`request`·`snapshot`·`handoff`·`brief`·`authority`·`sources`)를 넣으면 `extra="forbid"`가 거부한다.

## 3. 4단

| 단 | 명령/함수 | 산출물 |
|---|---|---|
| 1. 수령 검증 | `load_caption_only_request()` | 검증된 요청 |
| 2. 자막 | `asr_to_cues()` (또는 `supplied` 원고) | `cues.json` pages |
| 3. 스타일 | `select_caption_profile()` → `build_ass.build_ass_text()` | `.ass` |
| 4. 번인 | `burn_captions()` (ffmpeg + libass) | `.mp4` |

- 단어 타임스탬프가 없고 한 페이지에 담기지 않는 구간은 **비례 배분하지 않고 실패**한다.
- `libass`가 없는 ffmpeg면 추측하지 않고 차단한다(`ContractError("caption_burn")`).
- 번인 결과는 덮어쓰지 않는다.

## 4. QA

`caption_only_qa(cues, profile, media_duration_s, mode)`:

| 축 | 내용 |
|---|---|
| 공유 검사기 | `validate_pages` error 0 (CPS·줄·페이지·겹침·강조·안전영역) |
| 미디어 경계 | 첫 `start ≤ 0.5s`, 마지막 `end ≤ media_duration_s + 0.05` |
| 표기 | `punctuation_policy` 위반 0 |
| 미측정 선언 | `asr_accuracy`·`visual_quality`·`safe_area_pixels` — 자동 검사로 PASS 세지 않는다 |

**하지 않는 것**: 연속성·연기·카메라·소품. 문맥이 없으므로 검사하지 않고, 검사했다고 말하지 않는다.

## 5. 62종 도달 보장

자산은 프레임 12 · 스타일 33 · 모션 17 = **62종**이다. 자동 선택만 쓰면 47종만 닿는다(측정 2026-12-03).

| 자산 | 보유 | 자동 도달 | 명시 지정 |
|---|---|---|---|
| 스타일 | 33 | 25 | 33 |
| 모션 | 17 | 11 | 17 |
| 프레임 | 12 | 11 | 12 |
| 합계 | 62 | 47 | **62** |

- `style_profile`/`motion_id`/`template_id`를 명시하면 자동 선택보다 **우선**한다.
- `catalog_reachability()`가 자동 도달 수와 못 닿는 목록을 낸다. `tests/test_caption_catalog.py`가 62종 전부의 명시 선택 가능성을 고정하므로, 자산을 추가하면 이 테스트가 알려준다.

## 6. CLI

| 명령 | 동작 | 파일 쓰기 |
|---|---|---|
| `caption plan --spec S --json` | 스타일·모션·템플릿 + pages 미리보기 | ✕ |
| `caption render --spec S --out O` | 4단 실행 | ● 덮어쓰기 거부 |
| `caption check --spec S --media M --json` | §4 QA | ✕ |
| `caption styles --json` | 62종 + 도달 판정 | ✕ |

전제 도구: `python3`, `ffmpeg`(libass 포함), `ffprobe`. `whisper`는 `transcript_source: asr`일 때만 필요하고, 없으면 설치 안내와 함께 차단한다(자동 설치 금지).

## 7. 완료 정의

- 외부 mp4 1건이 `plan → render → check`로 통과하고 `PostState`를 만들지 않는다.
- `check_package` 통과(새 스키마 drift 0, 역할 5개 유지).
- 62종 전부 명시 선택 가능.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-03 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 7776e49 | DES-75 §2.4 소급 기록 |
| 2026-12-06 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-06 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 1333f57 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
