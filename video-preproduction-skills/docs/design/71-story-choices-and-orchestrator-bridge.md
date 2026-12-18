# DES-71 — 스토리 선택지와 오케스트레이터 브릿지 (Story Choices & Orchestrator Bridge)

- **문서 ID:** `DES-71` · **버전:** `draft-r2`(재번호, DES-69 QA-LOGIC 통합, "각본만" 종료점, S0b/S0c 순서 보정) · **작성일:** 2026-12-18
- 상태: `active`
- **상위/연계 계약:** DES-69(스토리 논리 게이트 QA-LOGIC, 설계안 `docs/superpowers/specs/2026-12-18-story-logic-gate-design.md`) · 루트 [SKILL.md](../../../SKILL.md)(S0·S0b·S0c·접수와 라우팅) · [DES-18](18-genre-profile-and-routing.md)(GPR·route) · [DES-36](36-preproduction-completeness-contract.md)(프리 완결·보충 계획) · [DES-40](40-ad-blueprint-contract.md)(광고) · [DES-53](53-narration-route-contract.md)(나레이션) · [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md) §2.1(direction-brief 7축·skill_mode) · [DES-70](70-story-core-and-script-to-directing-handoff.md)(story_core·PLT 필드·story_lint) · [DES-72](72-story-structure-profiles-and-craft-references.md)(길이 계층·논증 구조)
- **적용 범위:** 루트 오케스트레이터(`SKILL.md`, `scripts/stage_bridge.py`, `scripts/direction_brief.py`), `prompt-guides/`, `production-director`, `story-writer`

## 1. 문제

오케스트레이터는 사용자 요구를 받아 필요한 부서 스킬로 연결하고, 사용자가 길을 잃지 않게 선택지를 주고, 그 선택으로 최종 영상까지 가야 한다. 이야기(대본) 쪽에서는 이 역할이 비어 있다.

1. **이야기 결정이 사용자에게 보이지 않는다.** S0b 7축 중 ④ `subject_message`(핵심 주체·스토리·메시지)는 자유 문장 한 줄이다. 방향 확정 뒤에는 논스톱이라 P1(SYN·PLT·SCR)과 QA1은 모두 내부에서 진행된다. 사용자가 고른 적 없는 갈등·결말로 최종 영상이 나올 수 있다.
2. **사용자는 대본 전문을 읽지 않는다.** 전문을 승인 대상으로 내밀면 실제 선택이 일어나지 않는다. 선택은 "어떤 이야기인가"를 한눈에 비교하는 형태여야 한다.
3. **피치 비교가 좁다.** `story-writer/SKILL.md`의 피치 2–3개 비교는 "세로극 + 중심 갈등 미정"일 때만, 그것도 작가 내부 판단으로 돈다.
4. **"알아서"의 기본값 규칙이 없다.** ④를 위임(`delegated`)했을 때 어떤 갈등·결말·감정으로 갈지 정하는 규칙과 기록이 없다.
5. **사용자 대본 입력의 진단이 없다.** 사용자가 대본을 가져오면 구조 문제(가치 변화 없음, 수동적 주인공 등)를 알려 주고 선택지를 주는 경로가 없다.
6. **브릿지가 대본 단계를 얕게 본다.** `stage_bridge.py` P1 필수 명령은 `index_lint --stage script` 하나, QA1은 없다. `--plan` 보충 계획은 파일 유무만 본다.
7. **경로마다 "이야기"의 뜻이 다르다.** 드라마·해설·광고·뮤직비디오가 같은 SYN/PLT 요구를 받는다(광고만 DES-40 예외).

## 2. 결정

### 2.1 S0b ④축 → 스토리 피치 카드

**언제:** S0b에서 ④ `subject_message`가 아래 중 하나일 때 방향 확정(Direction Brief Lock) **전에** 피치 카드를 보여 준다.

| ④ 상태 | 동작 |
|---|---|
| `unset` / `assumed` | 카드 2–3장 제시 |
| 소재만 있음(예: "할머니 김치 이야기") | 카드 2–3장 제시 |
| `delegated`("알아서") | 카드를 만들되 묻지 않고 §2.3 규칙으로 1장 선택, 한 줄로 알림 |
| 줄거리·대본을 사용자가 줌 | 카드 대신 §2.2 대본 진단 |
| `skill_mode=expert` + 브리프 파일에 `story_core` 있음 | 생략 |

**카드 내용(일상어, 내부 ID 노출 금지):**

```
[A] 참는 막내의 반격
  한 줄 이야기 : 회식마다 공을 가로채는 팀장에게, 막내가 회의록 한 장으로 판을 뒤집는다
  첫 3초        : 팀장이 막내의 보고서를 자기 이름으로 넘기는 손 클로즈업
  감정 흐름     : 억울함 → 참음 → 긴장 → 통쾌함
  결말 느낌     : 통쾌 (대가: 팀에서 외톨이가 된다)
  핵심 장면     : 회의실, 막내가 회의록을 내미는 순간 — 팀장 얼굴로 천천히 다가가는 클로즈업, 침묵 후 컷
  하고 싶은 말  : 증거는 목소리보다 크다
```

- 카드마다 **중심 갈등이 실질적으로 달라야 한다**(기존 피치 규칙 승계). 같은 갈등의 결말만 바꾼 카드는 1장으로 센다.
- `핵심 장면` 줄은 사용자 관심사(감정 표현·샷·구도·전환)를 미리 보여 주는 **연출 미리보기**다. 확정값이 아니며 P3 이후 부서가 정본으로 다시 정한다.
- 선택지: `A` / `B` / `C` / `섞기(예: A 시작 + C 결말)` / `직접 쓰기` / `추천대로`. `beginner`는 카드 3장 이하·문항 하나, "모르겠음 = 추천으로"를 항상 둔다.
- 카드의 각 줄은 DES-70 `story_core`에 1:1로 대응한다: 한 줄 이야기→`logline`, 감정 흐름→PLT 비트 `emotion` 초안·`target_emotion`, 결말 느낌→`ending.type`·`stakes`, 하고 싶은 말→`controlling_idea`, 첫 3초→`hook`·`bookends.opening_image`.
- **연재·세계 규칙 작품의 추가 줄:** `serial`이면 `매회 반복되는 재미`(→ DES-72 §2.3 `engine.recurring_conflict`)와 `회차 수·끝맺음`(시즌 결말 방향), 세계 규칙 장르(시간 이동·능력·마법 등)면 `이 세계의 규칙 한 줄과 그 대가`(→ DES-69 `WRL` 첫 규칙)를 넣는다. 규칙과 대가를 카드 단계에서 고르게 하면, 나중에 규칙을 만들고 앞 대사로 역전파하지 못하는 문제(DES-69 RC1)를 출발점에서 줄인다.

**산출물:** `00_brief/story-pitches.json`(신설).

```json
{
  "schema": "story-pitches-v1",
  "story_mode": "drama",
  "length_tier": "micro",
  "cards": [{"id": "PITCH-A", "title": "…", "logline": "…", "first_3s": "…", "emotion_flow": ["억울함", "참음", "긴장", "통쾌함"],
             "ending": {"type": "up", "cost": "…"}, "key_scene": "…", "message": "…", "central_conflict": "…", "evidence_refs": ["BMK-01"]}],
  "selection": {"card": "PITCH-A", "mix": null, "source": "choice", "raw_user_text": "A로 해줘", "selected_at": "…"}
}
```

- direction-brief ④축은 `value=선택 카드 요약`, `source=choice|delegated|explicit`, `structured.pitch_ref="00_brief/story-pitches.json#PITCH-A"`로 기록한다.
- 고르지 않은 카드는 지우지 않는다(나중에 방향 변경 시 재사용).

**도구:** `scripts/story_pitch.py`(신설, 결정적·오프라인). 카드 본문은 에이전트가 쓰고 도구는 검증·표시·기록만 한다.

```
python3 scripts/story_pitch.py validate --project <ROOT> [--json]   # 스키마, 카드 수 2–3, central_conflict 중복, 필수 줄
python3 scripts/story_pitch.py render   --project <ROOT> [--mode beginner|guided]   # 위 텍스트 카드 출력
python3 scripts/story_pitch.py select   --project <ROOT> --card PITCH-A [--mix "A:first_3s,C:ending"] --raw "<사용자 원문>"
```

`select`는 `direction_brief.py`의 ④축 갱신까지 수행한다(같은 프로세스에서 기존 함수 호출, 브리프 `history` 기록).

**S0b–S0c 순서(파일 위치):** 현재 흐름은 S0(장르) → S0b(인터뷰) → S0c(프로젝트 폴더 생성) → 브리프 파일 기록이다. 카드는 S0b 대화에서 보여야 하므로 폴더가 아직 없다. 따라서:
1. S0b: 카드 JSON을 `--file <임시 경로>`(기본 `$TMPDIR/story-pitches-<요청 해시>.json`)로 `validate`·`render`하고 사용자 선택을 받는다(`select --file …`는 브리프 갱신 없이 `selection`만 기록).
2. S0c: `project_home.py create` 직후 `direction_brief.py init`과 함께 `story_pitch.py persist --file <임시> --project <ROOT>`가 `00_brief/story-pitches.json`으로 옮기고 ④축을 갱신한다.
3. 기존 프로젝트를 이어받은 경우는 처음부터 `--project`를 쓴다.

명령 목록은 `validate | render | select | persist | summary` 5개다(`summary`는 §2.4).

### 2.2 사용자 대본·줄거리 입력 → 대본 진단 카드

사용자가 줄거리·대본·원작을 주면 S0b에서 그것을 SYN/PLT 초안으로 옮긴 뒤 `story_lint.py`(DES-70 §3.6)를 돌려, 결과를 일상어 진단 카드로 보여 준다.

```
대본 진단 — 그대로 진행해도 되지만, 아래 2가지는 고르시면 반영합니다.
1) 3번째 장면에서 상황이 바뀌지 않습니다(같은 감정으로 시작해서 끝남).
   ① 그대로  ② 동생이 장부를 먼저 봤다는 사실을 여기서 드러내기(추천)
2) 마지막에 주인공이 직접 고르는 순간이 없습니다(우연히 해결됨).
   ① 그대로  ② 주인공이 장부를 경찰 대신 동생에게 건네게 하기(추천)
```

- 최대 3항목, 영향이 큰 순(SL07 선택 없음 > SL03 가치 변화 없음 > SL06 회수 없는 해결 > 나머지).
- "그대로"를 고르면 `story_core` 또는 PLT에 `override_reason`으로 남기고 이후 경고를 반복해서 묻지 않는다.
- 원작이 타인 저작물이면 이 단계 전에 권리 확인(DES-72 §2.5c 각색 가이드의 권리 게이트)을 먼저 묻는다.

### 2.3 "알아서" 기본값 규칙

④가 `delegated`이거나 카드 선택을 위임받으면 아래 순서로 1장을 고르고 `assumptions` 한 줄로 알린다("통쾌한 반격형으로 진행합니다 — 바꾸려면 말씀해 주세요").

1. GPR 장르·서브장르 카드의 story-writer `must`/`should` 지시(DES-20)와 맞는 카드
2. BMK·BOR 차용 구조와 일치하는 카드(DES-04)
3. 장르별 서사 원형 → `target_emotion` 기본값(DES-72 §2.5a Hogan 원형 매핑)과 맞는 카드
4. 그래도 동률이면 `central_conflict`가 화면에 가장 잘 보이는 카드(`first_3s`가 행동인 카드)

기록: `selection.source="delegated"`, `selection.rule="<적용한 순번>"`. `assumed`(아무 말 없이 채움)로 남기지 않는다.

### 2.4 확정 이후: 논스톱 + 이야기 요약 카드

- 방향 확정 뒤 P1·QA1은 기존대로 **묻지 않고** 진행한다(루트 SKILL.md S0b 원칙 유지).
- P1 완료 시 사용자에게 **이야기 요약 카드**를 한 화면으로 **보고**한다(정지 아님). 사용자가 "대본 확인하고 갈게", "QA1에서 보여줘"라고 했거나 `skill_mode=expert`면 이 지점에서 정지한다([DES-01 §3.2](01-pipeline-and-gates.md#32-회차-상한과-잔여-위험)의 "QA1에서 보여줘" 대기 규칙과 같은 플래그).

```
이야기 확정 — 참는 막내의 반격 (58초, 6장면)
 흐름 : 억울함(0–8초) → 참음(8–20) → 긴장(20–38) → 반전(38–46) → 통쾌함(46–58)
 전환점: 38초 회의록 공개 — 팀장 얼굴로 다가가는 클로즈업, 침묵 0.8초 후 컷
 결말 : 이기지만 외톨이가 됨 / 마지막 이미지 = 첫 장면과 반대(빈 회의실의 막내)
 구조 점검: 경고 1건(4번 장면 인과 약함 — QA1에서 보완 예정)
```

- 카드는 SYN·PLT 필드에서 기계적으로 만든다(`story_pitch.py summary --project <ROOT>`). 연출 미리보기 줄은 DPLAN이 있으면 DPLAN 값을, 없으면 피치 카드 `key_scene`을 쓴다.
- QA1이 2회 RETHINK면 기존 규칙대로 최고 점수 변형으로 진행하고, 요약 카드에 그 사실을 붙인다.

### 2.5 방향 변경

- 사용자가 이야기 방향을 바꾸면 `story_pitch.py select`(다른 카드·섞기) 또는 direction-brief ④ 수정 → `direction_brief.py diff`가 영향 단계(P0·P1·P2, 기존 `IMPACT_STAGES`)를 낸다.
- P1 재작업은 바뀐 `story_core` 필드와 그 필드를 참조하는 PLT 비트만 다시 쓴다(DES-70 ID 보존 규칙).

### 2.6 브릿지 배선 (`stage_bridge.py`)

| 위치 | 변경 |
|---|---|
| S0b 출력 | `story_choice` 블록: `{needed: bool, reason, mode: pitch|diagnose|delegated|skip, command}` — 위 §2.1 표 판정 결과 |
| P0 → P1 진입 | ④가 `choice`/`delegated`/`explicit`가 아니거나 `story-pitches.json` `selection`이 없으면 `stage_gap` 경고(차단 아님, 기존 direction-brief warning 모드와 동일) |
| P1 | DES-70 §3.8 배선(story_lint·target_emotion_check·series_bible) |
| P1 종료 | `story_summary` 블록(요약 카드 명령과 정지 여부) |
| QA1 | `story_lint --json` 증거, 레인 D |
| `--plan` 보충 계획 | 계약 2인데 SYN `story_core`·PLT `function`이 비면 "P1 보충: story_core/비트 필드"를 단계로 제시 |
| `--resume` 집계 | "이야기: 확정(PITCH-A) / 구조 경고 n건 / 논리 검수(QA-LOGIC) 판정 / QA1 판정" 한 줄 |
| 검수 순서 | `P1(story_lint) → QA-LOGIC(DES-69, serial·world_rules만) → QA1(A–D)`. QA-LOGIC 단계 등록·명령은 DES-69 소관이고, 이 문서는 요약 카드와 `--resume`에 그 결과를 표시만 한다 |

### 2.6b "각본·시놉·플롯만" 요청 (종료점 `script`)

DES-69 RC0(제작 파이프라인에 들어가지 않는 가벼운 요청이라 작가 계약이 하나도 적용되지 않음)을 막는다. 새 route를 만들지 않고 **종료점**으로 다룬다(매체는 그대로고 어디서 멈추는가만 다르기 때문).

| 항목 | 규칙 |
|---|---|
| 판정 | 요청이 "대본/각본/시놉시스/플롯/콘셉트·캐릭터 설정까지"이고 영상·이미지·콘티를 요구하지 않음 → direction-brief ⑦ `constraints_endpoint.value=script` |
| 실행 | S0(`genre_profile.py`, `story_mode`·길이를 얻기 위해 필수) → S0b(피치/진단 카드) → S0c(프로젝트 폴더 생성 — 원장·대본 파일이 남아야 하므로) → P0 축약(BRF만, BMK는 사용자가 원할 때) → P1 → QA-LOGIC(해당 시) → QA1 → **SCR 잠금에서 정지** |
| 필수 읽기 | `story-writer/SKILL.md`, DES-70, (serial) DES-17, (serial·world_rules) DES-69 |
| 최소 산출물 | SYN(`story_core`)·PLT·SCR, `story_lint` 결과, QAR-1(레인 D 포함), 해당 시 `THR`·`WRL`·`TLN`·`MOT`·`LGR-1`(DES-69) |
| 하지 않는 것 | P2 이후 부서 배정, 크레딧 고지, 마크다운 바이블을 자체 형식으로 만드는 것(연재면 `series-bible.json`이 정본) |
| 완료 보고 | 이야기 요약 카드 + **점검한 렌즈/점검하지 않은 렌즈**(story_lint·QA-LOGIC·레인 D) + 다음에 영상까지 갈 때 이어질 단계(P2) |
| 이어서 제작 | 나중에 "이걸로 영상 만들어줘"면 ⑦을 바꾸고(`direction_brief.py diff`) 잠긴 SCR에서 P2로 재개. 대본 단계를 다시 하지 않는다 |

루트 `SKILL.md` 라우팅 표에 행 1개를 추가한다: `각본·시놉·플롯만 | 감독 → story-writer, 종료점 SCR 잠금(DES-71 §2.6b). 제작 파이프라인 밖이어도 작가 계약·QA는 그대로 적용`. `stage_bridge`는 ⑦=`script`이면 QA1 다음 `next_stage`를 `null`로 두고 `endpoint_reached: script`를 낸다.

### 2.7 경로별 `story_mode`

`genre_dir.py build`가 `00_brief/index.json`에 `story_mode`와 근거를 핀한다(`serial` 파생과 같은 방식, override는 사유 필수).

| `story_mode` | 판정(GPR) | 피치 카드 줄 | DES-70 적용 |
|---|---|---|---|
| `drama` | `R-LIVE`·`R-HYBRID`·`R-ANIMATIC`·`R-STILLS`·`R-WEBTOON-SHORTS`·`R-MOTION-COMIC`·`R-ANIM-2D/3D`의 서사 | 위 §2.1 그대로 | 전체 |
| `argument` | `R-NARRATION`, `format∈{short_doc, explainer}`, `R-CODE-MOTION` 해설 | 한 줄 이야기→"핵심 주장", 감정 흐름→"청자의 생각 변화(통념→반전→납득)", 핵심 장면→"결정적 증거 장면" | `story_core` 축소 + DES-72 §2.5d 논증 필드 |
| `ad` | `format=cf`(`O-AD`) | 아키타입 카드(DES-40 `ad_archetypes`)를 피치 카드 형식으로 표시 | `ad_blueprint.json` 정본 |
| `mv` | `R-MV` | "이미지 모티프·감정 흐름·마지막 이미지"만 | `bookends`만 권장 |
| `none` | `R-CAPTION-ONLY`·`R-BRANDED-SHORTS-EDIT`·`R-LONG-TO-SHORTS`·`R-DUB-LOCALIZE`·`R-REMIX-SHORTS` | 없음 | 미적용 |

- 성경·신앙 스토리 숏폼은 기존 경계 유지: 외부 `faith-story-shorts-playbook`의 승인 비트시트를 받아 PLT 필드로 옮긴다(옮길 때 `function`은 레지스트리 별칭으로 매핑, 비는 필드는 `story_lint` 경고로만 드러냄). 피치 카드는 만들지 않는다.

### 2.8 루트 SKILL.md·프롬프트 가이드

- 루트 `SKILL.md` S0b 단락에 한 문장 추가: "④ 핵심 주체·스토리·메시지가 미정·소재만·위임이면 `story_pitch.py`로 피치 카드 2–3장을 제시하고(대본을 받으면 진단 카드), 선택을 `story-pitches.json`과 브리프에 기록한다(DES-71 링크, 루트 기준 경로 `video-preproduction-skills/docs/design/71-story-choices-and-orchestrator-bridge.md`)." — 길이는 이 한 문장으로 제한한다(SKILL.md 비대화 방지).
- `prompt-guides/cards/`에 `story-first.md`(신설): "이런 이야기로 쇼츠 만들고 싶어", "대본 있어, 이걸로 영상 만들어줘", "이야기는 알아서, 감동적으로" 예시 문장과 기대 경로. `prompt-guides/verify.py`로 라우터와 대조한다.

### 2.9 구현 상태 (2026-12-19)

구현됨: `story_pitch.py`(validate/render/select/persist/summary), `story_mode` 핀(`genre_dir.py build`), 브리지 `story_choice`(S0·P0·P1)·`story_summary`(QA1)·P1 경고, 종료점 `script`(`stage_gate.evaluate`·`--endpoint script`·브리프 ⑦ 자동 판정), 루트 SKILL.md 문구·라우팅 행, `prompt-guides/cards/story-first.md`.
보류: §2.6 표의 `--plan` 보충 계획의 "P1 보충: story_core/비트 필드" 단계와 `--resume` 한 줄 요약("이야기: 확정/경고/QA-LOGIC/QA1"). 새 단계 이름·진행도 계산과 얽혀 있어 별도 변경으로 다룬다(기존 `--plan`/`--resume` 출력은 그대로).

## 3. 경계

- 피치 카드·진단 카드·요약 카드는 **표시용 파생물**이다. 정본은 `story-pitches.json`(선택)·SYN·PLT다.
- 카드의 연출 미리보기는 약속이 아니다. P3 이후 부서 판단이 다르면 요약 카드(§2.4)에 바뀐 값을 보여 준다.
- 오케스트레이터는 카드를 만들 뿐 대본을 쓰지 않는다. SYN·PLT·SCR은 story-writer 소유(DES-70).

## 4. 비목표·반목표

- **비목표:** 대본 전문 승인 절차, 단계마다 묻기, 카드 자동 생성 LLM 도구 내장.
- **반목표:** 선택지가 많아져 사용자가 지치는 것 — 카드는 최대 3장, 진단은 최대 3항목, 확정 후 정지 없음. 카드끼리 갈등이 같아 선택이 무의미한 것 — `validate`의 `central_conflict` 중복 검사. "알아서"를 `assumed`로 기록해 게이트를 조용히 통과하는 것.

## 5. 호환

- 기존 프로젝트(브리프 없음·`story-pitches.json` 없음)는 경고 없이 기존 흐름이다. 방향을 바꾸는 순간에만 생성을 요구한다(direction-brief와 동일 원칙).
- `story-writer`의 기존 내부 피치 비교 규칙은 "S0b에서 카드가 선택되지 않은 단독 진입(직행 표)"용으로 남긴다.

## 6. 완료 기준

1. `story_pitch.py validate|render|select|persist|summary` + 테스트(카드 수·갈등 중복·섞기·브리프 ④ 갱신·history).
2. `stage_bridge.py` `story_choice`·`story_summary`·`--plan`·`--resume` 출력 테스트, 기존 출력 키 회귀 없음.
2b. 종료점 `script`: "12화 연재 대본만 써줘" 요청 픽스처가 S0→S0b→S0c→P0→P1→QA-LOGIC→QA1에서 `endpoint_reached: script`로 멈추고 P2 배정이 없음. `prompt-guides/verify.py`가 이 문장을 같은 경로로 판정.
2c. `story_pitch.py select/persist --file`: 폴더 없는 S0b 선택 → S0c 이전이 브리프 ④축·`history`까지 반영.
3. `genre_dir.py build`의 `story_mode` 핀 + 경로별 판정 테스트.
4. 루트 SKILL.md 한 문장, `prompt-guides/cards/story-first.md` + `verify.py` 통과.
5. `design_doc_status_check.py check`, `check_md_links`, `qa/run_gates.py --full`.

## 7. 위험과 완화

| 위험 | 완화 |
|---|---|
| S0b 질문이 늘어 진입이 느려짐 | 소재·대본이 명확하면 생략, `beginner` 1문항 |
| 카드 핵심 장면이 연출 약속처럼 읽힘 | "미리보기" 표기, 요약 카드에서 변경 고지 |
| `story_mode` 오판정(해설형 드라마 등) | override 필드 + 근거 핀 |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-18 | (신규) → `draft` | agent(pi) | 사용자 요청: 오케스트레이터가 요구사항을 받아 필요한 스킬로 브릿지하고 선택지를 제공해 최종 콘텐츠까지 진행하도록 대본 단계 설계 보강 | DES-70·71과 짝 |
| 2026-12-18 | `draft` → `review` | agent(pi) | 자체 QA: `design_doc_status_check` 0 error, 상대 링크 0 broken, DES-69 QA-LOGIC 설계안과 정합(§13 통합 메모), 구현자 관점 재독(빌더 체크) 반영 | |
| 2026-12-18 | `review` → `approved` | user | 사용자 지시 "응 승인할게 진행해"(DES-70–75 일괄 승인) | 구현은 DES-70 §9 순서로 작업계획서 작성 후 진행 |
| 2026-12-19 | `approved` → `active` | user | 사용자 지시 "좋아 남은 작업을 진행하면서 다음 계획까지 진행해"(2026-12-19)에 따라 구현 완료 전환. 구현 커밋 e0a9d2e·a59ea4c·705d28b·26a9395·4b48f15·0df9cc8(story_mode 핀·story_pitch·브리지 story_choice/story_summary·종료점 script·SKILL/프롬프트 카드), 검증: `video-preproduction-skills` pytest 1762 passed, `qa tests` 1112 passed(베이스라인 실패 5건 동일) | 독립 검증은 위임 미승인으로 미실시(자체 검증). `--plan`/`--resume`의 이야기 한 줄은 §2.9대로 보류 |
