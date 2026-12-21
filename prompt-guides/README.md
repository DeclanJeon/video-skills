# 프롬프트 가이드 — 영상 제작을 요청하는 문장 쓰는 법

video-skills에 **어떻게 말해야** 원하는 제작 경로가 켜지는지 모은 사용자용 가이드.
작품 하나의 기록이 아니라 **결과 유형(archetype)별 요청 카드**다. 작품명·인물명은 하드코딩하지 않고 `{빈칸}`으로 둔다.

## 쓰는 법
1. 아래 표에서 만들려는 결과와 맞는 카드를 연다.
2. 카드의 **복붙 문장**의 `{빈칸}`만 채워 요청한다.
3. 요청 직전, 문장이 의도한 경로로 가는지 확인하려면:
   `python3 video-preproduction-skills/scripts/genre_profile.py "<요청 문장>" --json` → `route`, `overlays`, `delivery` 확인.

## 카드 목록
| 만들려는 것 | 카드 | 켜지는 경로 |
|---|---|---|
| 역사·시대 인물 수묵/그림동화 쇼츠 | [historical-storybook](cards/historical-storybook.md) | `R-LIVE`+`O-HIST-STORYBOOK` (DES-33) |
| 핵심 컷만 영상 생성, 나머지 스틸 모션인 드라마 쇼츠 | [hybrid-drama-short](cards/hybrid-drama-short.md) | `R-HYBRID` (DES-16) |
| 재료 없이 트렌드 영상 짜집기 쇼츠 | [remix-shorts](cards/remix-shorts.md) | `R-REMIX-SHORTS` |
| 가진 클립을 브랜드 스타일 쇼츠로 재편집 | [branded-shorts-edit](cards/branded-shorts-edit.md) | `R-BRANDED-SHORTS-EDIT` |
| 무성·스틸 애니매틱 콘티 영상 | [animatic](cards/animatic.md) | `R-ANIMATIC` (DES-15) |
| 완성 영상에 자막만 입히기 | [caption-only](cards/caption-only.md) | `R-CAPTION-ONLY` (DES-34) |
| 코드 기반 2D 모션그래픽 해설/비교 | [code-motion](cards/code-motion.md) | `R-CODE-MOTION` (DES-30) |
| 기존 영상 외국어 번역·더빙·로컬라이즈 | [dub-localize](cards/dub-localize.md) | `R-DUB-LOCALIZE` (DES-43) |
| 영화·애니 리뷰·결말 해석·떡밥 분석 편집 | [video-review](cards/video-review.md) | `R-REVIEW` (DES-89) |
| 긴 강의·인터뷰에서 하이라이트 쇼츠 여러 개 추출 | [longform-to-shorts](cards/longform-to-shorts.md) | `R-LONG-TO-SHORTS` (DES-42) |
| 웹툰·정지 일러스트 사연 쇼츠 | [webtoon-shorts](cards/webtoon-shorts.md) | `R-WEBTOON-SHORTS` |
| 뮤직비디오 | [music-video](cards/music-video.md) | `R-MV` (음악은 프로덕션 Wave 2 `AP-MUS` 승인 후 `ace-music` 1순위) |
| 이야기부터 정하기 (피치 카드·대본 진단·각본만) | [story-first](cards/story-first.md) | 경로는 그대로(`R-LIVE` 등), S0b에서 피치 카드·종료점 `script` (DES-71) |
| 나레이션 중심 영상 | [narration](cards/narration.md) | `R-NARRATION` (초안 경로) |
| 스틸 이미지 전용 조립 | [stills](cards/stills.md) | `R-STILLS` (초안 경로) |
| 2D 애니메이션 | [anim-2d](cards/anim-2d.md) | `R-ANIM-2D` (DES-26 정식 경로) |
| 3D 애니메이션 | [anim-3d](cards/anim-3d.md) | `R-ANIM-3D` (DES-27 정식 경로) |
| 모션코믹 | [motion-comic](cards/motion-comic.md) | `R-MOTION-COMIC` (초안 경로) |

### 카탈로그 (619장, 자동 생성·검증)
시장조사(YouTube 3,897건)의 수요 상위 소재 × 연출 구조 교집합. 카드 한 장 = 파일 하나(`cards/catalog/<형식>/<카드ID>.md`). 복붙 문장·연출 포인트·수요 근거·검증 블록이 있다. 전체 목록: [INDEX](cards/catalog/INDEX.md)

| 형식 | 카드 수 | 파일 |
|---|---|---|
| 드라마 (장르·서브장르 × 연출) | 187 | [drama/](cards/catalog/drama/) |
| 광고 (제품군·형식 × 연출) | 126 | [ad/](cards/catalog/ad/) |
| 뮤직비디오 | 90 | [mv/](cards/catalog/mv/) |
| 다큐 | 93 | [doc/](cards/catalog/doc/) |
| 롱폼·크리에이터 (요약·썰·ASMR·챌린지 등) | 123 | [long/](cards/catalog/long/) |

모호한 요청에서 카드를 고르는 법: SKILL.md S0b / `video-preproduction-skills/scripts/suggest_cards.py` (규칙 오프라인 + 선택적 분류기). 생성 근거·수요 통계·재생성 스크립트: `_research/flucto-market/` (`REPORT.md`). 수요 수치는 YouTube 검색 표본의 상대 비교용이며 성과 예측이 아니다. 점수 메타: `{value, source: YouTube 검색 표본, verified_at: 2026-12, confidence: 상대 비교용, status: verified|unverified(표본 부족 추정)}` — 기준일만으로 신뢰를 만들지 않는다. 카드 선택 기록은 프로젝트 로컬에 비식별(card_id·route·rank_shown·selection_type)로만 남기고 자동 재순위는 하지 않는다.

축별 어휘와 그것이 바꾸는 것: [axis-vocabulary.md](axis-vocabulary.md)

## 공통 원칙 (모든 카드에 적용)
| 원칙 | 이유 (실측) |
|---|---|
| **소재 + 매체/화풍 + 길이 + 플랫폼 + 화면비 + 종료점**을 한 문장에 | 빠진 축은 기본값(실사·16:9·레터박스)으로 조용히 채워진다 |
| 세로 쇼츠면 **"세로 네이티브 9:16"** 명시 | 안 쓰면 `letterbox_16x9`(16:9 생성 후 세로 캔버스에 끼움)로 간다 |
| 종료점을 말한다 (`기획까지` / `최종 영상까지`) | 종료점이 없으면 종합 요청은 최종 납품까지로 해석됨 |
| 승인 범위를 말한다 (유료 생성·TTS 허용 여부) | 외부 생성·비용·업로드는 승인 없이 진행되지 않는다 |
| 제작 후 `delivery_manifest`·QA 시트 요구 | 완료는 증거(QA 시트·manifest)로만 판정된다 |

## 경로 참고
- `R-STILLS`("스틸 이미지 전용 영상으로 조립해줘")는 카탈로그 카드([cards/catalog/](cards/catalog/INDEX.md)) 및 `genre_profile.py`에서 직접 인식된다.

## 유지보수
- 카드의 예시 문장은 `verify.py`가 실제 라우터에 돌려 기대값과 비교한다. 라우터·사전이 바뀌어 카드가 어긋나면 실패한다.
  `python3 prompt-guides/verify.py`
- 새 카드 = `cards/<이름>.md` 하나 + `verify` 블록(파일당 여러 개 가능). README 표에 한 줄 추가. `axes_include`로 라우터가 해당 축 값을 읽는지도 검사한다.
- verify 블록에는 route/route_any(최대 2 + 사유)/route_bucket 중 하나가 필수다. 아키타입 카드는 복붙 문장·반드시 들어가야 하는 말·선택 문구 섹션이 필수다. 자연어 골든 셋은 `natural-variants.json`, `verify.py --variants`로 검사한다(dev 실패 차단, holdout 경고).
