# SYN — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다. 꺾쇠(`<…>`)는 채워야 하는 자리다.

## 로그라인

인물·목표·저항·결말 대가

## 약속과 보상

초반 약속과 결말 보상 근거 씬

## story_core

계약 2([DES-70](../../docs/design/70-story-core-and-script-to-directing-handoff.md) §3.1). 길이·경로별 필수 범위는 설계 문서의 표를 따른다. `micro`(60초 이하)는 `logline`, `protagonist.want`, `opposition.on_screen`, `stakes.STK`·`stakes.visible_as`, `ending.type`만 필수다. `visible_as`는 화면에서 보이는 사람·물건·장소로 쓴다(`명예` 같은 추상어 금지).

```json
{
  "story_contract": 2,
  "logline": "<인물이 무엇을 원하고, 무엇이 막고, 끝에 무엇을 치르는가>",
  "logline_check": {"irony": "<기대와 어긋나는 핵심>", "picture": "<떠오르는 그림>", "audience": "<대상 관객>"},
  "controlling_idea": {"value": "<가치>", "charge": "+", "cause": "<무엇 때문에 그렇게 끝나는가>"},
  "protagonist": {"id": "CHR-01", "want": "<화면에서 보이는 목표>", "need": "<본인이 모르는 내적 필요>", "flaw": "<목표를 막는 자기 결함>", "ghost": "", "decision_rule": "<압박 때 고르는 행동 원칙>", "self_deception": {"lie_believed": "<선택: 주인공의 자기기만>", "cracks_at": [], "collapse_beat": "<선택: Bnn>"}},
  "opposition": {"kind": "person", "ref": "CHR-02", "wants_same": "<같은 것을 다른 방식으로 원하는가>", "on_screen": "<화면에 보이는 형태>", "self_justification": "<선택: 본인이 옳다고 믿는 논리>", "blind_spot": "<선택: 오만·관성 때문에 못 보는 약점>", "cost_if_loses": "<선택: 적대자도 지면 잃는 것>"},
  "stakes": {"STK": "<잃을 수 있는 것>", "visible_as": "<CHR-02의 가게처럼 화면에서 보이는 형태>"},
  "ending": {"type": "up", "value_shift": "<가치: - → +>"},
  "prototype": "none",
  "tone_card": "<선택: dry-thriller|warm-everyday|sharp-webnovel|dark-irony>",
  "spatial_metaphor": {"motif": "<선택: 수직 계단·유리 칸막이 등 공간 메타포>", "axis": "<elevation|threshold|enclosure|light_boundary>", "high_pole": "", "low_pole": "", "turning_prop": "<PRP-nn>", "inversion_scene": "<Snn>"},
  "bookends": {"opening_image": "<첫 이미지>", "final_image": "<끝 이미지>", "relation": "opposite"}
}
```

## voice_profiles

선택(DES-97). 대사가 있는 2인 이상 작품에서 P1 말투 지문을 고정한다. `forbidden_words`가 해당 화자 대사에 등장하면 `story_lint` SL18 경고가 발생하며, `character-designer`의 `voice-identity`로 승계된다.

```json
{
  "CHR-01": {
    "avg_length": "짧음 (8-18자)",
    "register": "사무적 존댓말 → 위기 시 건조한 반말",
    "vocab_domain": ["도구·절차 중심 구체 명사"],
    "forbidden_words": ["착각하지 마", "알아본 건"],
    "stress_shift": "감정이 격해질수록 오히려 문장이 짧아지고 침묵이 길어진다"
  }
}
```

## target_emotion

선택(쇼츠·드라마 권장). 영상이 끝난 뒤 시청자가 느낄 감정 **하나**(구조화 JSON). 감정 ID(`EMO-nn`), 가족, 또는 관객 라벨(`분노`·`카타르시스`·`설렘` 등 `references/audience-label-aliases.yaml`) 중 하나로 적는다.

```json
{"audience_label": "카타르시스", "intensity": 4, "rationale": "참던 인물이 마지막에 우위를 회복한다"}
```
