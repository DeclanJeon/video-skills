# 카드: 영화·애니 리뷰 및 해석 편집 (`R-REVIEW`)

**언제 쓰나**: 기존 영화·애니메이션 영상(예고편·프레스킷·허가 클립·공정이용 비평 대상 클립)과 내레이션을 조합해 결말 해석, 떡밥 분석, 비평 리뷰, 무결말 홍보 클리프행어, 고속 리뷰 쇼츠를 편집하고 저작권/Content ID 안전 게이트(`RFU01`–`RFU14`)와 패키징 키트까지 만들 때.
**기반 계약**: [DES-89](../../video-preproduction-skills/docs/design/89-video-review-mode-research-and-route-design.md) · [한국 영화리뷰 플레이북](../../references/korean-movie-review-playbook.md).

## 복붙 문장
> `영화 {작품명} 결말 해석 리뷰 영상 편집해줘`

## 반드시 들어가야 하는 말
| 말 | 없으면 |
|---|---|
| `영화 리뷰` / `애니 리뷰` / `결말 해석` / `떡밥 해석` | AI 영상 생성(`R-LIVE` / `R-ANIM-2D`) 또는 일반 요약(`R-NARRATION`)으로 갈림 |
| 소스 파일·권리 상태(`fair_use_critique` / `promo_cliffhanger` / `licensed` / `press_kit`) | `RFU09` 권리·출처 고지 게이트에서 차단 |

## 선택 문구
- 한국형 스토리 아키타입: `kr_story_walkthrough`(기본값 — 영화 줄거리·인물·사건 스토리텔링 + `clip_only_story` 100% 영화 클립 매칭), `kr_promo_cliffhanger`(무결말 홍보 유도형 클리프행어), `kr_ending_thesis`(결말·복선 역전 해석형), `kr_concept_explainer`(현실 개념·배경지식 해설형), `kr_shorts_hook_loop`(쇼츠 반전 루프형).
- 시각 씬 매칭: `catalog-scenes`로 블랙 타이틀 슬레이트·비영화 프레임을 자동 제외한 콘택트 시트를 만들고 `matched_scenes`·`scene_tags`로 대본과 영화 장면을 1:1 결속한다.
- 서브모드 명시: `비평 해석형`(`review_critique`), `결말 포함 고속 요약형`(`review_summary`), `쇼츠 60초 세로 네이티브 9:16`(`review_shorts`).
- 권리 트랙: `promo_cliffhanger`(무결말·후반 85% 차단), `fair_use_critique`, `press_kit`, `licensed`.
- 스포일러 정책: `none` / `partial_split` / `full_spoiler`.
- 종료점(`기획까지`/`최종 영상까지`)과 자막 프로필(`hud` / `dual` / `impact`) 지정.

<!-- verify: {"id": "video-review", "phrases": ["영화 기생충 결말 해석 리뷰 영상 편집해줘", "진격의 거인 애니메이션 리뷰 영상 만들어줘", "주술회전 떡밥 해석 쇼츠 60초 만들어줘"], "route": "R-REVIEW"} -->
