# 캐릭터·공간 레퍼런스 보드 레이아웃

캐릭터 시트 요청에서 사용자에게 보여주는 기본 시각 산출물은 **개별 참조 이미지를 프로그램으로 조립한 검토용 레퍼런스 보드**다. 이미지 모델에게 여러 인물·여러 상태·라벨이 들어간 큰 합본을 한 번에 그리게 하지 않는다. 합본 생성은 패널 간 얼굴·의상 bleed와 글자 깨짐을 만든다.

## 1. 조립 원칙

1. **개별 생성 → 개별 승인 → 프로그램 조립.** front/back/face와 공간 wide 컷은 각각 단일 이미지로 생성하고 승인한 뒤 `python3 scripts/assemble_character_board.py`로 합친다.
2. **보드는 검토·승인용이며 생성 입력이 아니다.** 하류 이미지/영상 모델에는 보드 PNG 대신 `.cells.json`에 연결된 각도별 개별 원본을 참조로 넣는다. 보드만 참조 슬롯에 넣지 않는다.
3. **라벨은 조립 단계 텍스트다.** 인물명·상태·눈 색·공간명을 이미지 모델이 그리게 하지 않고 조립기가 보드 위에 그린다. 언어는 프로젝트/사용자 언어를 따른다(한국어 작품이면 한국어).
4. **원본 추적.** 보드 옆의 `*.cells.json`에는 카드 위치, 뷰 역할, 원본 파일, SHA-256, 소스/표시 해상도와 경고를 남긴다. 이 파일이 없으면 완성된 레퍼런스 보드로 보지 않는다.

## 2. 화면 구성

기본값은 가로 2048px, 크림색 배경(`#f4f1e8`), 3열 카드다. 읽는 순서는 좌→우, 위→아래이며 **캐릭터 카드를 위쪽 행에, 공간/환경 카드를 아래쪽 행에** 둔다. 마지막 행의 카드 수가 열 수보다 적으면 그 행은 화면 중앙에 정렬한다.

```text
주인공 (눈은 초록)        친구 · 저주받은 모습 (눈은 노랑)   친구 · 진짜 모습 (눈은 빨강)
[front][back][face]       [front][back][face]                 [front][back][face]

노란 공간: 황금의 밀밭      빨간 공간: 마그마
[wide environment]          [wide environment]
```

### 캐릭터 카드

- 첫 3개 창은 항상 `front` → `back` → `face` 순서다. 3창은 **같은 폭**으로 틈 없이 이어 붙이고, 조립기가 각 그림을 중앙 크롭해 창을 꽉 채운다. 세 소스의 배경색(밝은 무채색 회색)을 통일해 한 장처럼 보이게 한다.
- 인간형 캐릭터의 `front`는 **머리·얼굴·머리카락이 없는 의상 전시 컷**(목 단면이 깨끗한 헤드리스 마네킹 형태)이다. `back`은 머리를 포함하고, 얼굴 정체성은 `face` 한 곳에서만 읽히게 한다. 이 `front`는 보드/의상 참조용 변형이며 7뷰 turnaround의 정면(머리 포함)을 대체하지 않는다.
- `face`는 옷·어깨 없이 **머리카락과 목만 있는 헤드 플레이트**를 사방 여백을 두고 배치한다. 얼굴 주변 장식이 정체성인 의상 상태는 어깨 의상까지 포함한 클로즈업을 쓸 수 있다.
- 추가 승인 뷰(¾, 측면, 표정, 손/흉터 detail)는 그 뒤에 붙일 수 있지만, 사용자에게 첫 인상을 주는 기본 카드는 위 3뷰로 시작한다.
- 저주받은 모습·진짜 모습·의상 상태처럼 정체성 상태가 다르면 한 카드에 섞지 않고 **상태별 카드**로 나눈다. 같은 `CHR` 안의 상태 카드는 매니페스트에서 같은 `id`에 서로 다른 `state`를 둘 수 있다.
- 라벨에는 인물/역할 + 상태 + 핵심 판별 표지를 쓴다. 예: `친구 · 저주받은 모습 (눈은 노랑)`, `주인공 (눈은 초록)`.
- 비인간·실루엣 캐릭터는 `front`에 머리를 남겨도 되고, `face`에는 정체성이 가장 잘 읽히는 클로즈업/디테일을 넣는다.

### 공간/환경 카드

- 색·분위기·세계 규칙이 다른 공간은 각각 별도 카드로 둔다. 예: `노란 공간: 황금의 밀밭`, `빨간 공간: 마그마`.
- 기본은 16:9 wide establishing view 1장이다. 같은 공간의 세부 뷰는 별도 LOC 참조로 유지하고 이 보드에는 과밀하게 넣지 않는다.

## 3. 매니페스트와 실행

매니페스트 경로는 보통 `<project>/05_sheet/REF/cast-board.json`처럼 프로젝트 산출물 안에 둔다. 이미지 경로는 매니페스트 기준 상대 경로다.

```json
{
  "columns": 3,
  "cards": [
    {
      "id": "CHR-01",
      "kind": "character",
      "label": "주인공 (눈은 초록)",
      "views": [
        {"role": "front", "image": "CHR-01/front.png"},
        {"role": "back", "image": "CHR-01/back.png"},
        {"role": "face", "image": "CHR-01/face.png"}
      ]
    },
    {
      "id": "CHR-02",
      "state": "cursed",
      "kind": "character",
      "label": "친구 · 저주받은 모습 (눈은 노랑)",
      "views": [
        {"role": "front", "image": "CHR-02/cursed-front.png"},
        {"role": "back", "image": "CHR-02/cursed-back.png"},
        {"role": "face", "image": "CHR-02/cursed-face.png"}
      ]
    },
    {
      "id": "ENV-01",
      "kind": "environment",
      "label": "노란 공간: 황금의 밀밭",
      "image": "ENV-01/wheat-field-wide.png"
    }
  ]
}
```

실행:

```bash
python3 scripts/assemble_character_board.py \
  --manifest <project>/05_sheet/REF/cast-board.json \
  --out <project>/05_sheet/REF/REF-CAST-BOARD-01.png \
  --width 2048 --columns 3
```

`--strict`를 붙이면 1024px 미만 소스, 비PNG 소스, 16:9에서 크게 벗어난 공간 소스가 있을 때 보드를 남기지 않고 실패한다. 엄격 모드가 아니어도 경고는 `.cells.json`에 기록되며, 경고가 있는 보드를 최종 승인 근거로 쓰지 않는다.

## 4. 개별 소스 프롬프트 최소 조건

- `front`/`back`: 한 인물만, 발끝까지 보이는 전신, 밝은 회색 스튜디오 배경, 정면/후면 직립 한 포즈, 정확한 의상/색/소품. `front`는 `headless outfit display, no head, no face, no hair, clean neck stump`를 명시한다. 중앙 크롭되므로 좌우 여백을 남긴 2:3 세로로 만든다.
- `face`: `only head, hair and neck, no clothing, no shoulders`; 머리카락 끝까지 캔버스 폭 약 65%·높이 70% 안에 두고 사방 여백을 남긴다. 승인된 identity master를 참조해 눈 색·헤어라인·점/흉터/장식을 고정한다. 2:3 세로, `front`/`back`과 같은 배경색.
- 공간 `wide`: 인물 없는 empty plate, 16:9 establishing view, 공간의 색·재질·광원·분위기가 한 장에서 읽히게 작성.
- 모든 소스: `no text, no labels, no watermark, no character sheet grid, no multiple poses`.

## 5. 프롬프트 경계

개별 소스 이미지 프롬프트에는 여전히 `no text, no labels, no watermark, no character sheet grid, no multiple poses`를 유지한다. 격자·라벨·합본 배치는 보드 조립기가 소유한다. 이 보드는 7뷰 생산용 참조 세트를 대체하지 않는다. 본격 프로덕션 입력은 기존 계약대로 각도별 개별 파일(front, 3/4 L/R, profile L/R, back, full-body, face/detail close-up)과 detail plate다.
