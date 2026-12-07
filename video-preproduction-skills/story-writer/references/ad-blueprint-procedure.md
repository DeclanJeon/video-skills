# 광고 청사진 작성 절차 (DES-40, P1)

`format=cf` 요청(`O-AD` 오버레이)에서 SYN·PLT·SCR과 함께 `01_story/ad_blueprint.json`을 만든다. 근거는 관측 48편이며 모든 수치는 참고 범위다([ad-kb](../../ad-kb/README.md)).

## 순서
1. `python3 scripts/ad_archetype.py --content-kind <kind> --device <device> --request "<요청>"` 또는 S0의 `ad_archetypes` 후보 3개를 읽는다. 선택은 감독이 한다. 해설은 [ARCHETYPES](../../ad-kb/ARCHETYPES.md).
2. 아키타입의 비트 시트(`ad_archetypes.json` `beats`, 총길이 대비 %)를 요청 길이에 환산해 PLT 비트로 옮긴다.
3. 노출 모드를 정한다. `product_first_s`와 `brand_first_s`는 **별개**다. 목적별 선택: 식욕·질감 → 제품 즉시(A2) · 무드·라이프스타일 → 제품 지연(A1) · 반전·유머 → 브랜드 말미 공개(A5). 비노출이면 `productless`/`brandless`를 선언한다.
4. 공개 구조(지연 공개·반응-선행·펀치라인·북엔드)를 쓰면 `reveal`에 시각을 적는다. 펀치라인 직후 제품 컷을 둔다.
5. `closing`을 정한다: 길이 1.5–7.0s 권장(관측 중앙 3.5s), 요소 순서 락업→슬로건→CTA/기간→면책·AI 고지→크레딧, `text_source: post`.
6. 모티프 1개와 팔레트 락을 정한다(`motif`, `palette_lock`). 모핑·원컷이면 A8로 `beats[]`를 적는다.
7. `disclosure`: AI 고지, 스펙·비공식 표기, 상표 사용 권리 확인 참조.
8. `python3 scripts/ad_blueprint_check.py --blueprint 01_story/ad_blueprint.json` — error 0이어야 P1을 닫는다. warn은 의도면 근거를 SYN에 적는다.

## 금지·주의
- 안티-광고(`O-ANTI-AD`)는 DES-32가 우선이다. 초반 로고 오버레이 금지(`AB11`).
- 로고·카피를 생성 텍스트로 계획하지 않는다(`AB05`).
- 세로(9:16) 광고는 관측 데이터가 없다. 세로 납품이면 DES-28 §세로 규칙을 따르고 이 범위를 그대로 믿지 않는다.
