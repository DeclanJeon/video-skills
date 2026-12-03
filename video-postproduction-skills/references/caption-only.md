# 자막 단독 라이브러리 (C4)

완성 영상에 자막만 입히는 경로다. 라우팅·수령·QA 정본은 `video-preproduction-skills/docs/design/34-caption-only-entry.md`(DES-34)이고, 이 문서는 그 라이브러리의 사용법이다.

## 0. 입구

```
python3 scripts/postproduction.py caption-plan   request.json --json
python3 scripts/postproduction.py caption-render request.json --out out/final.mp4
python3 scripts/postproduction.py caption-check  request.json --json
python3 scripts/postproduction.py caption-styles --json
```

- 수령은 `CaptionOnlyRequest`(video·language·delivery_platform·fps·absent_context 필수 + style_tone/style_profile/transcript). `PostIntake` 7필수를 쓰지 않는다.
- `absent_context`는 `production_provenance`·`cut_numbers`·`characters`·`director_intent` **네 항목을 모두** 선언해야 통과한다(비었거나 일부만 적으면 거부). 이 경로에 **없는 문맥**을 먼저 적게 만드는 장치다.
- 전제: 저장소 루트에서 `python3 scripts/preflight.py --mode caption`(후처리 패키지 안이 아니라 루트의 `scripts/`)으로 `ffmpeg`·`ffprobe`·`libass`를 확인한다. Craft 설치는 필요 없다.

`postproduction/caption_only.py` — `asr_to_cues` · `select_caption_profile` · `burn_captions` · `caption_burn_capability`

## 1. 이 경로가 만들지 않는 것

| 만들지 않는다 | 이유 |
|---|---|
| `PostIntake`(7필수: request·snapshot·handoff·brief·authority·profile·sources) | 완성 영상만 가진 사용자는 채울 수 없다. 빈 필드를 채우면 창작이다 |
| 컷·캐릭터·연출 문맥 | 화면에 없다. 추정하면 자막이 사건을 지어낸다 |
| 비례 배분한 단어 타이밍 | 자막-음성 어긋남이 조용히 생긴다 |

## 2. 절차

```python
from postproduction.caption_only import asr_to_cues, select_caption_profile, burn_captions, caption_burn_capability

name = select_caption_profile("shorts", "ko", "impact")   # 검증된 33 프로필 중 하나
cues = asr_to_cues(whisper_json, fps=24, profile=load_profile(name), mode="vo")
ass_text, warns = build_ass.build_ass_text(cues, profile, mode="vo")   # caption-direction 엔진 재사용
burn_captions(video, ass_path, out_path)                   # ffmpeg + libass
```

1. **프로필 선택** — 입력은 플랫폼·언어·톤 셋. 매핑표(`TONES`)에 없는 조합은 **거부**한다(자유 선택 없음). 반환값은 실제 존재하는 프로필 id다.
2. **ASR → pages** — 단어 타임스탬프가 있으면 그대로 쓰고, 없으면 세그먼트가 한 페이지에 들어갈 때만 그 타이밍을 쓴다. 넘치면 `ContractError("caption_only")`로 **실패**한다.
   - 줄바꿈·글자수·CPS 상한은 프로필 값을 그대로 쓴다(한국어는 공백 0.5단위 포함 시각 폭).
   - 마지막 페이지가 `min_dur_s`보다 짧으면 다음 페이지 시작을 넘지 않는 선에서 늘린다.
3. **번인** — `ffmpeg -vf ass=…`. 영상은 libx264 재인코딩, 오디오는 스트림 복사. 기존 파일은 덮어쓰지 않는다. `libass`가 없는 ffmpeg면 **추측하지 않고 차단**한다.
4. **검수** — `validate_pages()`를 먼저 통과시킨다. 자막 전용 QA 축(정렬·CPS·안전영역·표기)만 보고, **연속성·연기·카메라·소품은 검사하지 않는다**(문맥이 없다).

## 3. 측정된 것 / 측정하지 않은 것

| 측정 | 방법 |
|---|---|
| 글자·줄·페이지 상한, CPS, 페이지 겹침 | `caption_design.profiles.validate_pages` (기존 공유 검사기) |
| 프레임 수 보존 | `ffprobe -count_frames` 비교 (테스트) |
| 덮어쓰기 거부, libass 부재 차단 | 단위 테스트 |

**측정하지 않은 것:** 번인 결과의 시각 품질(폰트 대체·커닝·안전영역 실제 픽셀), ASR 전사 정확도, 한국어 단어 타임스탬프 품질. 첫 실제 실행에서 `look_at_image` 검수와 실패율 기록이 필요하다.

## 4. 테스트

`tests/test_caption_only.py` 17건 — 단어 보존·순서·무겹침, 줄/글자 상한, 공유 검사기 오류 0, 단어 타이밍 없는 짧은/긴 세그먼트, 최소 길이 확장, 문장부호 제거, 프로필 파일 존재·결정성·톤 차이, 잘못된 입력 거부, 덮어쓰기 거부, libass 부재 차단, 전 구간 프레임 수 보존.
