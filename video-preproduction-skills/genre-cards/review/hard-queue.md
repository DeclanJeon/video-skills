# 장르 연출 카드 검수표

각 지시를 읽고 `decisions.yaml`에 approve / revise / reject를 적는다. 근거 수준: `I`=관행, `O`=출처 있는 관측.

## GDC-length_class.micro_ep  (length_class=micro_ep, status=seed)

3분 이하 회차 — 사건 1개·감정 1단계·클리프행어

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-length_class.micro_ep.D02` | story-writer | structure.cliffhanger_end | must | O | high | 매 회 마지막은 다음 회로 이어지는 미해결 질문이나 폭로로 끝낸다. |  |

## GDC-medium_family.anim_2d  (medium_family=anim_2d, status=seed)

2D 애니메이션 — 모델 시트와 작화 타이밍

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-medium_family.anim_2d.D01` | character-designer | anim.model_sheet | must | I/production_necessity | low | 주요 캐릭터마다 턴어라운드(정면·측면·후면)와 표정 시트를 P2에서 먼저 확정하고 이후 모든 컷의 기준으로 잠근다. |  |
| `GDC-medium_family.anim_2d.D02` | image-prompt-engineer | prompt.style_lock | must | I/production_necessity | low | 모든 이미지·영상 프롬프트 앞에 스타일 줄(선화 굵기·채색 방식·질감)을 고정 문구로 반복한다. |  |

## GDC-medium_family.anim_3d  (medium_family=anim_3d, status=seed)

3D 애니메이션 — 프리비즈와 룩데브

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-medium_family.anim_3d.D02` | lighting-director | light.rig | must | I/production_necessity | low | 키-필-림 기본 리그와 셰이딩 규칙을 룩데브 바이블에 기록하고 컷마다 재사용한다. |  |
| `GDC-medium_family.anim_3d.D03` | image-prompt-engineer | prompt.style_lock | must | I/production_necessity | low | 모든 프롬프트 앞에 렌더 스타일(툰 셰이딩/스타일라이즈 PBR, 재질 질감)을 고정 문구로 반복한다. |  |
| `GDC-medium_family.anim_3d.D04` | character-designer | anim.model_sheet | must | I/production_necessity | medium | 캐릭터 모델 시트(비율·표정 범위)를 먼저 확정한다. |  |

## GDC-medium_family.comic  (medium_family=comic, status=seed)

만화·모션코믹 — 칸 단위 연출

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-medium_family.comic.D01` | storyboard-artist | comic.panel_flow | must | I/production_necessity | low | 컷이 아니라 칸 단위로 설계하고 칸 사이 전환 유형(순간→순간, 동작→동작, 장면→장면)을 콘티에 기록한다. |  |
| `GDC-medium_family.comic.D04` | image-prompt-engineer | prompt.style_lock | must | I/production_necessity | medium | 칸 이미지마다 같은 선화·톤 규칙을 고정 문구로 반복한다. |  |

## GDC-platform.ig_reels  (platform=ig_reels, status=seed)

세로 숏폼 — 시각 완성도와 음악 리듬

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-platform.ig_reels.D02` | cinematographer | camera.safe_area | must | I/platform_fact | medium | 9:16 안전영역을 지켜 하단 캡션·상단 UI 영역을 피한다. |  |

## GDC-platform.tiktok  (platform=tiktok, status=seed)

세로 숏폼 — 첫 2초 훅, 짧은 컷, 안전영역

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-platform.tiktok.D03` | cinematographer | camera.safe_area | must | I/platform_fact | medium | 9:16 세로 안전영역: 상단·하단 약 15%는 앱 UI에 가려지므로 얼굴과 자막을 그 밖에 둔다. |  |

## GDC-platform.youtube_shorts  (platform=youtube_shorts, status=seed)

세로 숏폼(최대 3분) — 첫 3초 훅과 반복 재생

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-platform.youtube_shorts.D02` | cinematographer | camera.safe_area | must | I/platform_fact | medium | 9:16 안전영역: 하단 설명·버튼 영역을 피해 자막·얼굴을 배치한다. |  |
| `GDC-platform.youtube_shorts.D05` | story-writer | platform.length_cap | must | I/platform_fact | medium | 길이는 3분 이내로 설계한다(상한은 수집 시 재확인). 초과하면 회차로 나눈다. |  |

## GDC-seedpack.D_joseon  (era=joseon, status=seed)

기존 규칙 팩 D_joseon 이관

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-seedpack.D_joseon.D04` | production-designer | design.forbidden | never | I/inherited_pack | medium | 유리창을(를) 화면·소품·대사에 넣지 않는다. |  |
| `GDC-seedpack.D_joseon.D05` | production-designer | design.forbidden | never | I/inherited_pack | medium | 전기 조명을(를) 화면·소품·대사에 넣지 않는다. |  |
| `GDC-seedpack.D_joseon.D06` | production-designer | design.forbidden | never | I/inherited_pack | medium | 현대 문자 간판을(를) 화면·소품·대사에 넣지 않는다. |  |

## GDC-seedpack.D_kr_melo_1990s  (era=y1990s, status=seed)

기존 규칙 팩 D_kr_melo_1990s 이관

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-seedpack.D_kr_melo_1990s.D04` | production-designer | design.forbidden | never | I/inherited_pack | medium | 스마트폰을(를) 화면·소품·대사에 넣지 않는다. |  |
| `GDC-seedpack.D_kr_melo_1990s.D05` | production-designer | design.forbidden | never | I/inherited_pack | medium | 무선 이어폰을(를) 화면·소품·대사에 넣지 않는다. |  |
| `GDC-seedpack.D_kr_melo_1990s.D06` | production-designer | design.forbidden | never | I/inherited_pack | medium | LED 간판을(를) 화면·소품·대사에 넣지 않는다. |  |
| `GDC-seedpack.D_kr_melo_1990s.D07` | production-designer | design.forbidden | never | I/inherited_pack | medium | QR코드을(를) 화면·소품·대사에 넣지 않는다. |  |

## GDC-seedpack.D_y2k  (era=y2k, status=seed)

기존 규칙 팩 D_y2k 이관

| id | 부서 | key | 강도 | 근거 | 클리셰 | 규칙 | 검수 |
|---|---|---|---|---|---|---|---|
| `GDC-seedpack.D_y2k.D03` | production-designer | design.forbidden | never | I/inherited_pack | medium | 스마트폰을(를) 화면·소품·대사에 넣지 않는다. |  |
| `GDC-seedpack.D_y2k.D04` | production-designer | design.forbidden | never | I/inherited_pack | medium | SNS 피드 UI을(를) 화면·소품·대사에 넣지 않는다. |  |
