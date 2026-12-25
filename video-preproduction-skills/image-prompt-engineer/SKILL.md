---
name: image-prompt-engineer
description: "Crew skill; production-director assigns at P5, or user asks for storyboard or asset image prompts: reference images first, then panel prompts with source sidecars."
disable-model-invocation: true
---
# image-prompt-engineer

## 역할

에셋 기준 이미지와 패널 프롬프트.

## 입력

STB·CHR/WRD/LOOK 핀·패널 인물 목록.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

[컷 간 연결 계약](../docs/design/05-conti-collaboration.md#4-연속성-원장-cty)의 상태 기준과 현재 패널 순간을 먼저 읽고 손·소품·자세·시선 등 관찰 가능한 상태를 추출한다. CTY 컷 계약 핀을 기존 사이드카 `sources`에 기록하고, 선행 이미지의 확인·선택적 참조 입력은 이미지 명세 §2.1을 따른다. 이미지 미생성은 텍스트 설계를 막지 않는다.

[이미지 명세](../docs/design/06-image-prompt-spec.md)대로 기준 이미지와 패널별 프롬프트를 분리한다. 장소·인물 참조를 각 패널에 핀하고 단일 정지 순간, 인물 수, 축, 손/소품 상태, **감정 표정(`emotion_tag` + `facial_action`, 공포/긴장 씬 미소 금지)과 인물 머리 상단 안전 여백(headroom 확보, 목 위 잘림 금지)** 을 쓴다. identity는 정본 원문을 보존하고 공통 style 블록을 사용한다. 무성 애니매틱(`DES-15`) 패널은 말풍선·의성어·화면 텍스트(`no speech bubbles, no text, no onomatopoeia`)를 명시적으로 제외하고, 캐릭터·위협 간 실루엣 분리와 톤 대비를 유지한다. 《곤》 스타일 흑백 펜화 모드에서는 회색 워시·스크린톤 도트(`no grey washes, no halftone screentone dots`)를 배제하고 순수 G펜 크로스해칭과 먹선 대비, 극단적 로우 앵글/광각 원근, 컷 간 등장 인원 수·소품 좌우 연속성을 함께 고정하며, 로우 앵글·수직 구도에서도 목표 화면비가 뒤집히지 않도록 `WIDE HORIZONTAL 16:9 LANDSCAPE (NOT vertical/portrait)`(또는 `VERTICAL 9:16`) 방향 잠금을 명시한다. 프롬프트와 map에 `prompt_lint.py --kind image` 적용 후 미확인 항목을 표시한다.

**반복 소품 기준 이미지(필수).** 보드(`04_board/index.csv`)의 `props` 열에 같은 `PRP`가 **2개 이상 컷**에 나오면 그 소품의 기준 이미지(`REF-PRP-nn-…`)를 P5에서 CHR·LOC과 함께 만든다. 장면 속 위치·소유자 변화는 `PRP#상태`에 두고, 이미지는 모양·재질·색·무늬 없음 같은 불변 요소만 고정한다(글자·로고·실제 화폐 느낌 금지). 이 이미지가 없으면 P6 `refplan_check` RP4가 차단한다. 소품을 `model_native`로 넘기는 것은 1회성 소품에만 허용한다.

**캐릭터·공간 레퍼런스 보드(캐릭터 시트 요청 시 필수).** CHR/LOC/ENV 기준 이미지를 만들 때 사용자 검토용 보드는 이미지 모델이 한 번에 그린 합본이 아니라 승인된 개별 이미지를 `python3 scripts/assemble_character_board.py`로 조립한 `REF-CAST-BOARD-nn.png` + `.cells.json`이다. 캐릭터 카드는 머리 없는 `front` 의상 전신 → `back` 전신 → 옷 없는 `face` 헤드 플레이트 순서(같은 폭·틈 없음), 변신/저주 같은 상태는 카드 분리, 공간 카드는 wide 1장과 색·역할 라벨을 쓴다. 세부 규격은 [캐릭터·공간 레퍼런스 보드 레이아웃](references/reference-board-layout.md)을 따른다.

## 산출물

양식: [IMG](assets/IMG-template.md) · [사이드카](assets/IMG-map-template.json).

IMG 프롬프트와 패널별 사이드카. [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

이미지 생성/과금은 감독 권한이다. 이미지가 있는 프리프로덕션이 배정되면 프롬프트 반환으로 전체 작업을 완료 처리하지 않고, 감독에게 기본 `codex-imagen` 실행 및 패널별 결과 인계를 요청한다. [기본 실행자·완료 경계](../docs/design/06-image-prompt-spec.md#11-기본-이미지-실행자와-완료-경계)를 따른다. 프롬프트만 배정된 콜시트의 실행 권한을 확대하지 않는다.

## 자체 점검

시트 기준, 정본 문장, 화면 글자 제외, 시점과 인물 배정을 확인한다.

### 실행 안전

해당 부서의 스타일·단계별 참조·원본 대응·오디오 증거를 반환한다. [실행 안전 계약](../docs/design/13-execution-safety-contract.md)의 해당 게이트를 적용한다.

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다.

- `O-HIST-STORYBOOK` 활성 시 [DES-33](../docs/design/33-historical-storybook-i2v-contract.md) §2·§5·§7(90% 저채도 수묵담채+서사 포인트 1색, 연속 씬은 동일 장소 마스터 컷을 1순위 참조 `Location-First Reference`로 고정해 타 공간 배경 전이 차단, 서양 기계/건축·마법 반짝이 금지, 읽히는 문서 컷은 빈 한지/목판 생성)를 따른다.
- 공용 루트 도구: 얼굴 일관성 게이트 `scripts/face_gate.py`, 연출 바이블 `scripts/director_bible.py`.

이미지 프롬프트의 조명·분장·환경 절은 같은 연출 패킷(`direction_compile.py`)의 `light`/`makeup`/`environment` 절을 참고해 쓴다(`lang`이 `en`인 절은 그대로 쓸 수 있음). DES-92 패킷이 있으면 `facs_expression`/`facs_expression_en`과 `physical_lock`/`physical_lock_en`도 같은 컷의 필수 연기·물리 상태로 참고한다. 공포·위기·추격 `intensity >= 3` 패널에서 미소, 직접 카메라 응시, 룩북 포즈는 hard negative며, 보호 대상이 있으면 손·주머니·품·시선 중 하나로 보호 행동이 읽히게 쓴다. 패널은 단일 정지 순간이므로 `시작→정점→정착` 전체를 한 장에 넣지 말고 현재 패널 순간의 정점 상태만 쓴다. 패킷이 없으면 기존 방식 그대로다.
