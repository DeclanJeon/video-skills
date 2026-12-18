# DES-73 — 작품 시각 진행 설계·컷 전환 문법·연출 미리보기 (Visual Progression, Transition Grammar & Directing Preview)

- **문서 ID:** `DES-73` · **버전:** `draft-r1` · **작성일:** 2026-12-18
- 상태: `active`
- **상위/연계 계약:** [DES-01](01-pipeline-and-gates.md)(단계·대기 사유) · [DES-03](03-artifact-index.md)(보드 열·LOOK) · [DES-14](14-nonverbal-visual-storytelling-contract.md) · [DES-31](31-narrative-drama-rhythm-contract.md)(리듬 밴드) · [DES-36](36-preproduction-completeness-contract.md) §9 M1(룩 락 누락) · [DES-48](48-continuity-seam-and-jump-cut-mitigation.md)(`join_relation`) · [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md)·[DES-58](58-direction-matching-layer.md)(컷 단위 감정→규칙) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md) §4.7(palette_lock) · [DES-64](64-animatic-review-gate-contract.md)(ANIM/QA-A) · [DES-65](65-awarded-corpus-frame-reverse-analysis.md)(역분석 측정) · [DES-66](66-script-to-directing-compiler.md)(DPLAN) · [DES-68](68-sonic-dramaturgy-and-listening-qa-contract.md)(J/L 역할) · [DES-70](70-story-core-and-script-to-directing-handoff.md)(비트 가치·감정·`link`) · [DES-71](71-story-choices-and-orchestrator-bridge.md)(선택지 원칙) · [DES-75](75-composition-animation-references-and-design-governance.md)(근거 등록)
- **적용 부서:** `production-director`(시각 진행 지도·룩 선택 소유), `film-editor`(전환 문법 소유), `world-designer`(룩 락), `image-prompt-engineer`(스타일 프레임), `cinematographer`, `lighting-director`, `production-designer`, `costume-designer`, `storyboard-artist`, `video-prompt-engineer`, `production-qa`, 루트 오케스트레이터

## 1. 문제

사용자가 가장 신경 쓰는 것은 연출(감정 표현·샷·구도·컷 전환)이다. 현재 프리프로덕션은 **컷 단위 규칙**이 촘촘하다: 감정별 샷 문법 22행(`shot-grammar-matrix`), 감정 매트릭스(`emotion-direction-matrix`), 조명·색 매트릭스, DES-31 리듬 밴드, 연속성 접합(`join_relation`), 애니매틱 검수. 그러나 세 가지가 빠져 있다.

| 공백 | 증거 | 결과 |
|---|---|---|
| **작품 단위 시각 진행** — 이야기가 고조될수록 화면이 어떻게 변하는가(샷이 좁아짐·렌즈가 길어짐·색이 식음·공간이 닫힘) | 컬러 스크립트 0건, `colour/palette progression` 0건, Block의 대비·친화(contrast/affinity) 실질 적용 0건. DES-36 §9 M1 "키 스타일 프레임·장면별 색 곡선"이 누락으로 기록됐으나 미구현(`WLD` 양식은 rules/forbidden/palette 3칸) | 컷마다 옳지만 작품 전체로는 시각적 흐름이 없는 영상 |
| **창작적 컷 전환 어휘·컷 포인트 기준** | 보드 `transition_in/out`은 자유 텍스트(`hardcut`). `transition-mitigation-matrix.csv`(13행)는 결함 보완표다. 연출용 전환 목록(T10–T19)은 광고 전용(`ad-shot-dictionary.md`). 스매시 컷 0건, Murch "Rule of Six" 0건, Pearlman 리듬 이론 0건 | 전환이 "그냥 컷"으로 수렴하고, 왜 여기서 자르는지 기록이 없다 |
| **사용자가 시각 결과를 보는 지점** | S0b 이후 사용자가 보는 것은 크레딧 승인 화면(`credit_estimate.py report`)뿐. 애니매틱(DES-64)은 내부 4축 검수. 룩은 패널 대량 생성(P5) 뒤에야 보인다 | 룩이 마음에 안 들면 P5 전체를 다시 만든다. 사용자는 영상이 어떻게 보일지 모른 채 크레딧을 승인한다 |

## 2. 원칙

1. **부서 정본 유지.** 컷별 샷·조명·전환의 최종 판단은 기존 부서가 한다. 이 문서는 그 판단들을 **작품 전체의 의도**로 묶는 상위 지도를 추가한다.
2. **이야기에서 출발.** 시각 진행은 DES-70의 비트 가치 변화·감정 강도에 연결된다. "왜 여기서 좁아지는가"의 답은 이야기 쪽에 있다.
3. **밴드이지 할당량이 아니다.** 시각 진행 지도는 추세(올라감·내려감·꺾임)를 선언하고, DES-31 리듬·스케일 밴드는 그대로 우선한다.
4. **멈춤은 최소.** 방향 확정 후 논스톱 원칙을 유지한다. 새 사용자 정지는 프로젝트당 1회 "룩 선택"뿐이고(§3.2), 연출 미리보기는 **기존** 크레딧 승인 정지에 붙인다(§3.4).
5. **경고 모드로 시작**, 기존 프로젝트 소급 금지(`visual_contract: 1` 표시가 있을 때만 검사).
6. **근거 정직성.** 작법서 원칙은 `confidence: I`와 출처 ID(DES-75 §2.4)로 표기한다.

## 3. 결정

### 3.1 시각 진행 지도 (`DNT#visual_progression`)

감독의 유일한 자체 창작물인 DNT에 블록 하나를 추가한다(새 산출물 ID 없음). 작성 시점은 `DNT` 단계(P2 완료·룩 선택 뒤, P3 첫 콜시트 전).

```json
{
  "visual_contract": 1,
  "spine": "방이 점점 좁아지고 빛이 막내 쪽으로 옮겨 간다",
  "axes": [
    {"axis": "shot_scale", "follows": "story.intensity", "curve": "rise", "start": "MS", "end": "ECU", "reason": "압박이 커질수록 도망칠 공간이 사라진다"},
    {"axis": "color_temp", "follows": "value:신뢰", "curve": "fall", "start": "warm", "end": "cool", "break_at": "B06", "reason": "반격 순간 다시 따뜻해진다"}
  ],
  "key_beats": [
    {"beat": "B04", "intent": "가장 좁고 어두운 지점", "targets": {"shot_scale": "ECU", "contrast": "high", "space": "closed"}},
    {"beat": "B06", "intent": "해방", "targets": {"shot_scale": "WS", "color_temp": "warm", "camera_height": "low"}}
  ],
  "contrast_affinity": [
    {"axis": "space", "from": "B01", "to": "B04", "kind": "affinity", "purpose": "답답함을 누적"},
    {"axis": "space", "from": "B04", "to": "B06", "kind": "contrast", "purpose": "반전의 시각적 충격"}
  ],
  "color_script": [
    {"scenes": ["S01", "S02"], "look": "LOOK-01", "temp": "warm", "sat": "mid", "key_side": "left", "mood": "평온한 위선"},
    {"scenes": ["S03"], "look": "LOOK-02", "temp": "cool", "sat": "low", "key_side": "right", "mood": "고립"}
  ]
}
```

**축 어휘(통제 어휘, 2–4개 선택; `micro`는 1–2개):**

| `axis` | 값 사다리 | 소비 부서 |
|---|---|---|
| `shot_scale` | `EWS < WS < MS < MCU < CU < ECU` | cinematographer |
| `lens` | `wide < normal < long` (공간 왜곡→압축) | cinematographer |
| `camera_height` | `high < eye < low` (지위 상승 방향) | cinematographer |
| `camera_motion` | `locked < slow < active < handheld` | cinematographer |
| `color_temp` | `cool < neutral < warm` | lighting, production-designer, costume |
| `saturation` | `low < mid < high` | lighting, production-designer |
| `contrast` | `low < mid < high` | lighting |
| `space` | `open < partial < closed` (프레임 내 갇힘·가림) | cinematographer, production-designer |
| `rhythm` | `slow < standard < fast` (ASL 방향, DES-31 밴드 안) | film-editor |

- `follows`는 DES-70 PLT 값(`story.intensity` = 비트 감정 강도, `value:<축 이름>` = 해당 가치의 전하 변화)을 가리킨다. 이야기와 무관한 축 선언은 `reason`으로만 허용한다.
- `curve`: `rise` · `fall` · `arc`(정점 후 복귀) · `hold` · `break`(한 지점에서 뒤집힘, `break_at` 필수).
- `color_script`는 장면 묶음별 룩(`LOOK-nn`)과 색 의도를 나열한다. `LOOK-nn`의 `palette_lock`(DES-62 §4.7)과 모순되면 안 된다.
- 근거(개념): 대비·친화와 이야기 강도 그래프(SRC-BLOCK-VISUALSTORY), "lens plot"(SRC-LUMET-MAKING), 컬러 스크립트(SRC-MOVSHOVITZ-PIXAR·SRC-BLAZER-ANIM 관행). 모두 `I`.

**"알아서" 기본값:** 감독이 GDP(DES-66) `color_light_notes`·`structure`와 DES-70 감정 곡선에서 초안을 만든다. 기본 규칙(I): 이야기 강도와 `shot_scale`·`contrast`는 같은 방향, 반전 비트(`turn`·`reveal`)에서 한 축을 `break`. 사용자에게 묻지 않는다(§3.4 미리보기에서 보인다).

**하류 전달:** DPLAN(DES-66)에 최상위 `visual_progression`(위 JSON 원본)과 비트별 `beats[].visual_targets`(축별 목표 사다리 값)를 컴파일한다. 부서는 목표와 다르게 고를 때 `override_reason`.

**검사기 `video-preproduction-skills/scripts/visual_progression_check.py`(신설, 경고 모드):**

| 코드 | 내용 | 시점 |
|---|---|---|
| VP01 | `visual_contract: 1`인데 블록 없음 / 축 0개 또는 4개 초과 | DNT |
| VP02 | 축 어휘·값·`curve` 불명, `break`인데 `break_at` 없음 | DNT |
| VP03 | `follows`가 PLT에 없는 값·비트를 가리킴 | DNT |
| VP04 | 보드의 실제 추세가 선언과 반대(비트별 사다리 서열 평균의 순위 상관 부호가 선언 `curve`와 반대). 측정 가능한 축(`shot_scale`·`rhythm`)만. 샷 크기는 `drama_rhythm_lint.py`와 같은 해석 순서(보드 `shot_size` 열 → `shot_grammar.py`의 `CAM-nn`→크기 매핑)를 재사용하고, 해석 불가 컷은 제외하며 비트의 해석 컷이 0이면 그 비트를 건너뛴다. `rhythm`은 비트별 ASL | P4 |
| VP05 | `key_beats` 목표가 해당 비트 컷들에서 한 컷도 충족되지 않음 | P4 |
| VP06 | `color_script` 장면에 `LOOK-nn` 없음 / `palette_lock`과 온도 모순 | P3 |
| VP07 | (측정 있을 때만) 애니매틱·최종본 측정 추세(`mean_warmth`·`mean_sat`·`mean_luma`, DES-65 `reverse_analyze.py`)가 선언과 반대 | ANIM·QA4·QA-F, info |

VP04·VP07은 "의도와 결과가 어긋났다"는 신호일 뿐 미적 판정이 아니다(`aesthetics: not_judged`, `measure_cut_rhythm.py` 원칙 승계).

### 3.2 룩 락과 스타일 프레임 선택 (DES-36 M1 구현)

**룩 락(`WLD#look`):** `WLD` 양식에 `## look` 절을 추가한다. world-designer 절차 3의 "스타일 6요소 고정 블록(Render · Form · Colour & Lighting · Texture · Avoid · Motion)"을 이 절에 두고, `palette_lock`(선택)과 아래 스타일 프레임 선택 결과를 핀한다. LOOK-nn(컷 단위 룩)은 이 절을 상속한다.

**스타일 프레임:** P2 끝(WLD·CHR·LOC 기준 이미지가 있을 때) `image-prompt-engineer`가 **같은 핵심 장면 1개**(기본: `turn` 또는 `climax` 비트, 없으면 `hook`)를 **같은 구도**로 2–3개 룩 변주로 만든다. 변주는 S0b에서 고른 화풍(28종) **안에서** 색온도·대비·질감·채도만 다르게 한다(화풍을 다시 고르게 하지 않는다).

- 기본 실행자: 무료 `codex-imagen`(DES-06 §1.1). 유료 경로면 기존 `AP-IMG` 고지·승인을 먼저 받는다.
- 산출물: `02_bible/look/SF-<옵션>.png` + `02_bible/look/look-frames.json`

```json
{"schema": "look-frames-v1", "beat": "B04", "composition_ref": "REF-LOC-01",
 "options": [{"id": "A", "label": "따뜻한 위선", "delta": {"color_temp": "warm", "contrast": "mid"}, "path": "02_bible/look/SF-A.png", "sha256": "…"},
             {"id": "B", "label": "차가운 고립", "delta": {"color_temp": "cool", "contrast": "high"}, "path": "…", "sha256": "…"}],
 "selection": {"option": "B", "source": "choice|delegated", "raw_user_text": "B", "selected_at": "…"}}
```

**사용자 선택("룩 선택", 프로젝트당 1회):**

| 조건 | 동작 |
|---|---|
| `skill_mode` = `beginner`·`guided`, 이미지가 있는 경로 | 프레임 2–3장을 보여 주고 고르게 한다. 선택지: A/B/C/"섞기(A 색 + B 대비)"/"추천대로" |
| `delegated`("알아서")·`expert`·사용자가 "멈추지 말고" 명시 | 묻지 않고 GPR `visual_aesthetic`·GDP `color_light_notes`·§3.1 기본 규칙에 가장 가까운 옵션을 고르고 한 줄로 알린다 |
| 텍스트 전용·이미지 없는 경로(`R-CAPTION-ONLY` 등)·종료점 `script` | 생략 |

- 이 정지는 DES-01 §8 "대기 사유"에 **"룩 선택(DES-73 §3.2, 프로젝트당 1회, 위임 시 생략)"**으로 등록한다. 단계마다 묻지 않는 원칙의 유일한 시각 예외이며, 이유는 P5 이후 룩 변경 비용(전 패널 재생성)이 P2에서의 한 번 질문보다 훨씬 크기 때문이다.
- 선택 결과는 direction-brief ③(포맷·장르·화풍)의 `structured.look_ref`와 `history`에 기록한다(`direction_brief.py`의 기존 갱신 함수 사용).
- 선택 후 룩 변경은 `direction_brief.py diff` 영향 단계(P2·P3)로 처리한다.

### 3.3 컷 전환 문법 (`film-editor/references/transition-catalog.yaml`)

**카탈로그(통제 어휘, 초안 16종):**

| `id` | 정의 | 주로 쓰는 이야기 지점(DES-70) | 함께 볼 것 | AI 생성 메모 |
|---|---|---|---|---|
| `cut` | 기본 직접 컷 | 전부 | — | — |
| `cut_on_action` | 동작 중간에서 자름 | `link: therefore`, 연속 행동 | `join_relation: continuous_action` | 두 컷의 동작 단계(`end_state`)를 맞춰야 함 |
| `match_cut_graphic` | 모양·위치가 같은 두 이미지 연결 | 시간·장소 도약, 주제 연결 | 보드 `match_on` 필수 | 두 생성의 구도 일치가 필요 → 콘티에 일치 요소 명시 |
| `match_cut_action` | 같은 동작이 다른 장소·시간으로 이어짐 | 몽타주, 시간 경과 | `match_on` | 동일 |
| `eye_trace_cut` | 시선이 머문 화면 위치에 다음 컷의 주목점 | 감정 연속 | DES-14 | 주목점 위치를 패널에 표시 |
| `smash_cut` | 예고 없이 대비 큰 장면으로 급전환 | `link: but`, 코미디·공포 반전 | 소리 대비(DES-68) | 직전 컷 길이를 줄이지 말 것(기대를 쌓아야 깨짐) |
| `jump_cut` | 같은 구도에서 시간 생략 | 초조함·시간 압축 | `join_relation: time_elision` | 의도 없는 점프는 DES-48 결함 |
| `j_cut` | 다음 컷 소리가 먼저 | 기대·연결 | DES-68 `jl_role` | — |
| `l_cut` | 앞 컷 소리가 넘어감 | 여운·반응 | DES-68 | — |
| `sound_bridge` | 소리 하나가 두 장면을 잇는다 | 장소 이동 | DES-68 | — |
| `whip_pan` | 빠른 패닝으로 이음 | 에너지·장소 이동 | 광고 T-휩팬 별칭 | 모션 블러 생성 필요, 실패 시 `cut` 폴백 |
| `dissolve` | 겹쳐 사라짐 | 시간 경과·기억 | `join_relation: time_elision/flashback` | 포스트 처리 |
| `fade_black` | 검정으로 | 막·회차 끝, 죽음·단절 | `button` | 포스트 처리 |
| `hold_then_cut` | 정점 뒤 의도적 정지 후 컷 | `reveal`·`turn` 직후 | DES-66 리빌 전 호흡 | — |
| `in_camera_seam` | 카메라 이동으로 장면이 이어짐(포털·전경 와이프) | DES-33·서사 | DES-33 | 단일 생성 또는 V2V(DES-35) |
| `morph` | 형태 변형 연결 | 광고·환상 | 광고 T-모핑 | 제한적 |

- 각 항목은 `definition`·`purpose`·`story_hooks`(DES-70 `function`/`link`)·`avoid`·`rhythm_effect`·`sound_pairing`·`generation_note`·`aliases`·`flash_risk`(점멸 위험 여부, [DES-74](74-flash-safety-and-early-risk-register.md) FS04 입력)·`density_guard`·`confidence`·`evidence`를 갖는다. 근거: SRC-MURCH-BLINK, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-KATZ-SHOTBYSHOT(모두 `I`).
- **별칭:** 광고 T10–T19는 `aliases.ad`로, 레거시 자유 텍스트(`hardcut`, `하드컷`, `디졸브` 등)는 `aliases.legacy`로 매핑한다. 광고 전용 전환(공간 변형·컬러 와이프 등)은 `ad_only: true`로 남긴다.

**컷 포인트 기준(`cut_motive`):** 보드에 선택 열 `cut_motive`를 추가한다. 값: `emotion` · `story` · `rhythm` · `eye_trace` · `action` · `graphic` · `sound`. 우선순위는 Murch의 6기준(감정 > 이야기 > 리듬 > 시선 > 화면 평면 > 공간 연속)을 따르며(SRC-MURCH-BLINK, I), 낮은 기준을 지키려고 높은 기준을 희생하지 않는다. film-editor는 **DPLAN `turn`·`reveal`·`climax`·`button` 비트의 컷과 `cut`이 아닌 전환을 쓴 컷**에만 `cut_motive`를 적는다(모든 컷 아님).

**`join_relation`과의 관계:** `join_relation`(DES-48, 무엇이 이어지는가)과 `transition_*`(어떻게 잇는가)은 별개 축이다. 호환 표를 카탈로그에 둔다(예: `continuous_action` + `dissolve` = 경고, `time_elision` + `cut_on_action` = 경고).

**이야기 → 전환 후보(힌트, 강제 아님):** `link: but` → `smash_cut`/`cut`+소리 단절, `link: therefore` → `cut_on_action`/`match_cut_*`, 시간 생략 → `dissolve`/`jump_cut`, `reveal` 직후 → `hold_then_cut`, 마지막 `button` → `hold_then_cut`/`fade_black`. DES-70 컴파일러가 `beats[].story.link`에서 후보를 DPLAN `transition` 기본값으로 제안하고, film-editor가 확정한다.

**검사기 `video-preproduction-skills/scripts/transition_grammar_check.py`(신설, 경고 모드, P4·QA2):**

| 코드 | 내용 |
|---|---|
| TR01 | `transition_in/out` 값이 카탈로그 id·별칭에 없음 |
| TR02 | `join_relation`과 호환 표 위반 |
| TR03 | 드라마 경로에서 `cut` 외 전환 비율이 카탈로그 `density_guard`(초기값 I) 초과 — 효과 남용 |
| TR04 | `match_cut_*`인데 `match_on`(일치 요소) 없음 |
| TR05 | `turn`·`reveal`·`climax`·`button` 비트 컷 또는 비-`cut` 전환에 `cut_motive` 없음 |
| TR06 | `ad_only` 전환을 비광고 경로에서 사용 |

`index_lint`는 열 존재만 계속 보고, 값 판정은 이 검사기가 한다(코드 중복 방지).

**애니매틱 검수 연결(DES-64):** 4축은 바꾸지 않는다. `rhythm` 축 메모에 TR05·VP04 결과를 입력 증거로 붙이고, 리뷰어는 "전환이 `cut_motive`대로 작동하는가"를 `rhythm`/`story_flow` 판정 안에서 본다.

### 3.4 연출 미리보기 (기존 크레딧 승인 정지에 첨부)

`QA-A`(애니매틱 게이트) 통과 후 `credit_estimate.py report`로 크레딧을 고지할 때 **같은 메시지에** 연출 미리보기를 붙인다. 새 정지가 아니다.

```
연출 미리보기 — 참는 막내의 반격 (58초)
 애니매틱  : 06_animatic/v02/animatic.mp4 (소리 없는 가편집)
 감정 흐름 : 억울함 → 참음 → 긴장 → 반전 → 통쾌함
 화면 변화 : 샷 MS→ECU로 좁아지다 38초 반전에서 WS로 열림 / 색 따뜻함→차가움→따뜻함
 핵심 전환 : 20초 스매시 컷(웃던 회의실 → 빈 책상) · 38초 정지 후 컷 · 58초 페이드
 룩        : B "차가운 고립"(룩 선택에서 고른 것)
 남은 경고 : 구조 1건 · 시각 진행 0건 · 전환 1건
```

- 생성기: `scripts/directing_summary.py --project <ROOT> [--json]`(신설). 입력: DES-70 PLT(감정 흐름), 보드(실제 샷 크기·전환), DNT `visual_progression`, `look-frames.json`, ANIM 빌드 경로, story_lint·VP·TR 결과 개수. 출력: `06_animatic/vNN/directing-summary.md`(파생물).
- **승인 기준선 분리:** 미리보기는 `credit-estimate-v1.json`의 `approval_basis` 해시에 **포함하지 않는다**(DES-36 §8.3의 basis 바인딩 유지). 사용자가 미리보기를 보고 수정을 요청하면 승인을 기록하지 않고 DES-64 `issue_target` 매핑대로 해당 단계로 되돌린다(`STB/index/hold→P4`, `CNT→P3`, `panel/camera→P5`, 룩 변경→P2 §3.2).
- 무료 경로만 있어 크레딧 정지가 없는 프로젝트(전부 무료)에서는 미리보기를 **보고만** 하고 멈추지 않는다(사용자가 "보고 갈게"를 지정하면 정지).
- 숏폼에서도 애니매틱 경로는 실제 파일이어야 한다(존재하지 않으면 줄을 생략하고 "애니매틱 미빌드"를 남은 경고에 적는다).

## 4. 브릿지 배선 (`stage_bridge.py`)

| 단계 | 변경 |
|---|---|
| P2 종료 | `look_pick` 블록: `{needed, mode: ask|delegated|skip, frames: look-frames.json, stop: bool}`. `stop=true`면 `stops`에 "룩 선택" 추가 |
| DNT | `mandatory_commands`에 `visual_progression_check.py --stage dnt`, `exit_gates`에 "DNT `visual_progression` 블록(계약 1)" |
| P3 | VP06 |
| P4 | `transition_grammar_check.py`, `visual_progression_check.py --stage board` |
| ANIM·QA4 | VP07(측정 있을 때), TR·VP 결과를 리뷰 증거로 |
| 크레딧 고지 | `directing_summary.py` 출력 경로를 `credit_gates` 배지에 함께 표시 |
| `--resume` | "룩: B 선택 / 시각 진행 경고 n / 전환 경고 n" 한 줄 |

모든 신규 명령은 `gate_strict=false`에서 단계 완료를 막지 않는다. `gate_strict=true`면 VP01·TR01만 error로 승격한다.

## 5. 부서 경계

| 결정 | 정본 |
|---|---|
| 시각 진행 축·곡선·키 비트 | production-director(DNT) |
| 룩 6요소·palette_lock·룩 선택 결과 | world-designer(`WLD#look`), 선택 기록은 감독 |
| 스타일 프레임 이미지 | image-prompt-engineer |
| 컷별 샷·렌즈·높이·무빙 | cinematographer(지도 목표를 입력으로) |
| 대비·색온도 | lighting-director, production-designer, costume-designer |
| 전환 기법·`cut_motive` | film-editor |
| 일치 요소(`match_on`) 패널 표기 | storyboard-artist |

## 5b. 구현 상태 (2026-12-19)

구현됨: `video-preproduction-skills/film-editor/references/transition-catalog.yaml`(16종 + 광고 전용 T10–T19), `transition_grammar_check.py`(TR01–TR06, `--strict` 시 TR01 error 승격), `visual_progression_check.py`(VP01–VP07, `--strict` 시 VP01 error 승격), DNT `## visual_progression`·WLD `## look` 양식, `scripts/look_frames.py`(LF01–LF03, `decide`/`select`/`persist`), `scripts/directing_summary.py`, `directing_compiler.py`(`visual_progression`·`beats[].visual_targets`), `scripts/stage_bridge.py` 배선(P2 `look_pick`·DNT/P3/P4·QA-A/QA4 `directing_preview`·`--resume` 시각 요약 한 줄·`gate_strict` 시 DNT/P4 `--strict` 게이트), DES-01 §8 "룩 선택" 대기 사유, 루트/부서 `SKILL.md`·`CHANGELOG.md`.

## 6. 비목표·반목표

- **비목표:** 자동 미적 판정, 화풍 재선택, 모든 컷의 `cut_motive` 기입, 새 단계 추가.
- **반목표:** 시각 진행 축이 많아져 컷마다 숫자 맞추기가 되는 것(최대 4축, `micro` 2축). 전환 카탈로그 때문에 스매시·디졸브 남용(TR03). 사용자 정지가 늘어 논스톱이 깨지는 것(룩 선택 1회만, 위임 시 0회).

## 7. 호환

- `visual_contract: 1` 표시(DNT 블록)가 없는 프로젝트는 VP 검사를 하지 않는다. 기존 `transition_in/out` 자유 텍스트는 별칭으로 읽고, 매핑 불가 값만 TR01 경고.
- `look-frames.json`이 없는 기존 프로젝트는 룩 선택을 요구하지 않는다(방향 변경 시에만).
- `credit-estimate-v1.json` 스키마·해시는 바뀌지 않는다.

## 8. 완료 기준

1. `transition-catalog.yaml` 스키마 테스트(id 유일, 별칭 충돌 0, 광고 T10–T19 전부 매핑, 호환 표의 `join_relation` 값이 DES-48 8종과 일치).
2. `visual_progression_check.py` VP01–VP07, `transition_grammar_check.py` TR01–TR06 양성·음성 픽스처. 코드는 구현 전 `lint_code_registry.py add`(`VP`·`TR` 접두사 미사용 확인 2026-12-18).
3. `WLD` 양식 `## look`, DNT 양식 `## visual_progression`, 보드 템플릿 `cut_motive`·`match_on` 열.
4. `look-frames.json` 스키마·`stage_bridge` `look_pick` 판정(ask/delegated/skip) 테스트, direction-brief ③ 기록.
5. `directing_summary.py` 출력 테스트 + `credit_estimate` 해시 불변 회귀.
6. DES-66 컴파일러 `visual_progression`·`beats[].visual_targets` 전달 테스트(지도 없는 입력은 출력 해시 불변).
7. DES-01 §8 대기 사유에 "룩 선택" 1행, `design_doc_status_check`·링크·`qa/run_gates.py --full`.

## 9. 위험과 완화

| 위험 | 완화 |
|---|---|
| 스타일 프레임이 실제 생성 영상의 룩과 다름 | 프레임을 P5 패널·P6 생성의 참조(`LOOK` 앵커)로 강제, VP07 측정 |
| 보드 추세 측정(VP04)이 거침 | 사다리 서열·순위 상관 부호만 보고 info/warning |
| 룩 선택이 화풍 재논쟁으로 번짐 | 화풍 안 변주만 제시, 화풍 변경은 brief ③ 변경 절차 |
| 미리보기를 보고 큰 수정이 생겨 일정 지연 | 크레딧 사용 전이라 비용은 0, 되돌림 단계 명시 |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-18 | (신규) → `draft` | agent(pi) | 사용자 요청: 대본 외 프리프로덕션 보완 중 추천 1순위(작품 시각 진행·전환 어휘·연출 미리보기) 설계 | 룩 선택 정지 1회는 에이전트 판단(사용자 "추천대로") |
| 2026-12-18 | `draft` → `review` | agent(pi) | 자체 QA: `design_doc_status_check` 0 error, 상대 링크 0 broken, DES-69 QA-LOGIC 설계안과 정합(§13 통합 메모), 구현자 관점 재독(빌더 체크) 반영 | |
| 2026-12-18 | `review` → `approved` | user | 사용자 지시 "응 승인할게 진행해"(DES-70–75 일괄 승인) | 구현은 DES-70 §9 순서로 작업계획서 작성 후 진행 |
| 2026-12-19 | `approved` → `active` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19). 구현 커밋 bfd16a4·181fa1d·77c03de·3df38ec·63e6414, 검증: `video-preproduction-skills` pytest 1855 passed, `qa/tests` 1185+ passed(베이스라인 5건 외 신규 0), 임시 프로젝트 표면 점검 통과 | 독립 검증은 별도 위임 없이 자체 검증 |
