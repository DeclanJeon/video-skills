# 시장조사 + 카드 라이브러리 확장 보고 (2차)

## 데이터
- 총 3,897건 고유 영상 (YouTube 3,832 · TikTok 65). 쿼리 126개. 원본 `raw/`, `raw2/`, 병합 `videos_all.csv` (제목 기반 태그 포함).
- 길이 분포: 10분+ 2,037 · 90초–10분 1,198 · ≤90초 577 · 미상 85.
- **막힌 범위**: Instagram 전량 실패(익명 검색이 로그인으로 리다이렉트, 웹 인덱스 봇 확인). TikTok 20쿼리 중 8개만 결과. 우회하지 않음.
- **쇼츠 공백**: YouTube 네이티브 검색은 Shorts를 거의 반환하지 않음(#shorts 쿼리도 1–50건). 쇼츠 수요는 측정이 아니라 추정.
- 한계: 검색 노출 순위 표본, 게시일 없음, 제목 키워드 태깅(영상 시청 아님), 조회수는 누적치라 오래된 영상 유리.

## 수요 신호 (태그별 중앙 조회수, n≥8)
- **MV**: performance 7,960,124(n59), live_session 2,754,226(n35), kpop 2,529,149(n115), story_mv 347,429(n86), ai_mv 49,744(n43), lyric 1,336(n56)
- **광고**: superbowl 1,727,813(n55), auto 227,928(n77), food_bev 143,742(n35), tech 74,667(n51), fashion 50,550(n106), ai_ad 17,577(n35), perfume_beauty 17,063(n75), ugc 1,241(n12)
- **다큐**: science 742,260(n85), true_crime 684,795(n131), history 638,590(n153), nature 504,794(n38), human 399,080(n50), mystery 358,212(n115), economy 217,159(n48), investigative 7,186(n30)
- **연출 장치**: asmr 1,748,264(n92), mukbang 1,604,608(n25), challenge 1,427,394(n25), pov 962,951(n10), reaction 676,426(n57), compilation 518,017(n282), sketch 463,212(n30), recap 453,146(n181), animation 414,032(n122), interview 336,347(n44), storytime 231,993(n78), countdown 157,466(n34), cinematic 114,213(n195), twist 108,597(n50), ai 94,428(n726), how_to 70,536(n220), vertical 65,457(n164)
- **드라마 서브장르**: urban_legend_horror 1,078,567(n23), romcom 778,981(n9), revenge_betrayal 450,094(n50), true_crime_style 369,682(n22), crush 338,243(n11), first_love 323,544(n10), healing 180,072(n9), ceo_romance 118,225(n39), suspense 94,271(n9), detective 87,105(n11), fairy_tale 34,251(n20), rebirth_revenge 28,571(n9), noir_neo_noir 2,992(n72)
- **드라마 장르**: action 680,610(n71), crime 572,849(n69), horror 374,899(n217), comedy 330,719(n53), psychological 208,893(n16), romance 203,738(n48), sf 179,816(n239), mystery 173,914(n104), fantasy 163,470(n33), thriller 98,665(n63), historical 75,471(n19), family 46,034(n21)

## 카드 후보 생성 방식
1. 축 정의 `library-axes.yaml`: 소재 76종(5계열) × 연출 구조 34종 + 형식 교차 8쌍(허용 소재 화이트리스트) + 길이 규칙.
2. 조합 2,862개 → Jev 개연성 판정(전수, 실패 0, 비용 $0.013) → 0.6 미만 292개 제거.
3. 점수 순 + 계열 쿼터(드라마160/광고120/MV80/다큐90/롱폼110) + 소재당·구조당 상한 + 교차 35% 상한, 이후 **커버리지 보장**(소재당 고유 카드 ≥3, 연출 구조당 ≥4) → **620개 후보, ID 중복 0**. 기존 카드 3개와 겹치는 조합 제외. 카드화 후 2D/3D 애니 매체 충돌 1장 제외 → **카드 619장**.

결과(후보 기준): 드라마 187 · 광고 126 · MV 90 · 다큐 93 · 롱폼 124 · 길이 쇼츠 389 / 미드폼 130 / 롱폼 101 · 교차 158 · 소재 수요 실측 511

## 해결된 선행 작업 (2026-12-04)
- **라우터 공백 해소**: 새 축 `content_kind`(광고·MV·다큐·크리에이터 소재 36종)·`device`(연출 구조 27종, 최대 2) 추가(`install_router.py`). 모든 카드 문장이 `verify.py` 통과.
- **커버리지 구멍**: 1차 선정에서 탐정·가족·누아르·학폭 등 8개 소재가 0장이었음 → 최소 장수 보장으로 해결.
- **모호한 요청 연결**: `video-preproduction-skills/scripts/suggest_cards.py` + SKILL.md S0b. 설계는 DES-18 §5.2.

## 분류기(Jev) 측정 — 표본 소규모, 참고치
| 세트 | 규칙 상위 5 후보 적중 | Jev 1순위 적중 |
|---|---|---|
| 의미 요청 27건(라벨 힌트 튜닝에 사용) | 13/27 | 26/27 (튜닝 후, 과대평가) |
| 홀드아웃 28건(튜닝 미사용) | 12/28 | 22/28 |
| 홀드아웃 실패 6건 → 형식 먼저 고르는 2단계 | — | 형식 6/6, 소재 6/6 (실패 보고 바꾼 구조라 검증 아님) |

비용 전체 약 $0.005. 실사용 요청 로그로 재측정 필요.
- 점수는 상대 순위용. 조회수 예측이 아니다.

## 파일
`candidates.csv` 후보(목록은 `cards/catalog/INDEX.md`·`card-ledger.xlsx`) · `axis_stats.json`/`pair_stats.json` 수요 통계 · `plausibility.json` Jev 판정 · `demand-by-query.md` 1차 쿼리 수요 · 스크립트 `collect*.py`, `analyze.py`, `generate.py`
