# 증거 카드 스키마 (`evidence-card/1`)

```yaml
card_id: EV-AFFECT-0007            # EV-<DOMAIN>-<4자리>, 전체에서 유일
source_id: SRC-RUSSELL-CIRCUMPLEX  # references/knowledge-source-registry.csv 의 행
claim: "정서는 valence×arousal 평면에 배치할 수 있다"   # 읽은 사람의 요약, 300자 이하(원문 복사 금지)
kind: model | measured_range | craft_rule | case
parameters: {valence: [-1, 1], arousal: [-1, 1]}      # 선택, 수치·범위
locator: "p.1161 Fig.1"            # 페이지/절/타임코드. 미확인이면 "unverified: ..." 로 시작
transfer_risk: "자기보고·서구 표본. 영상 연출 규칙으로 직접 환산하지 않는다"   # 필수
license_boundary: "원문 복사 금지, 요약+링크"
status: unverified | read | cross_checked
```

규칙
- `unverified`: 서지만 알고 읽지 않음 → 인용 금지. `locator`는 `unverified`로 시작해야 한다.
- `read`: 출처를 열람했고 `locator`가 실제 위치. `cross_checked`: 독립된 두 출처로 확인.
- `claim`이 300자를 넘으면 원문 복사 의심으로 거부한다.
- 도메인: `affect, expression, proxemics, regulation, sound, music, light, color, environment, platform, craft`.
