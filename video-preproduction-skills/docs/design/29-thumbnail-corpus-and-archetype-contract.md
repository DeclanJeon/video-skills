# 29 — 썸네일 코퍼스 학습 및 장르별 아키타입 계약 (`DES-29`)

- 문서 ID: `DES-29` · 상태: `draft-r1` · 작성일: 2026-12-02
- 연결: [YouTube 썸네일 제작 설계 규격](../../../references/youtube-thumbnail-spec.md) · [DES-18 장르 판정](18-genre-profile-and-routing.md) · [DES-21 코퍼스 파이프라인](21-genre-reference-corpus-pipeline.md)
- 도구: `scripts/thumb_benchmark.py` (`collect`, `sheet`, `qa`, `validate-cards`)

---

## 1. 설계 원칙

1. **해상도·안전영역(기술 규격)과 시각 문법(CTR 아키타입)을 분리한다.**
   `1280×720`·`<2MB`·안전영역 같은 물리 규격은 모든 장르에 동일하게 적용되지만, 구도·타이포 두께·색상 대비·인물 유무는 장르와 포맷(`GPR`)에 따라 달라져야 한다.
2. **단일 정답 템플릿 금지 (2~3개 변주 슬롯 의무화).**
   한 장르에 단 1개의 고정 레이아웃만 쓰면 채널 피드 전체가 복제물처럼 보이고 클릭 피로도가 급증한다. 모든 `thumbnail-cards/*.yaml`은 최소 2개(권장 3개)의 구도 슬롯(`Slot A / B / C`)을 보유한다.
3. **실측 근거 우선 (`confidence: O | I`).**
   `flucto` CLI로 실제 유튜브 고성과 영상 `50~100`편을 수집·시각 코딩한 카드만 `status: verified` · `confidence: O`로 승격한다. 미수집 장르는 `status: seed` · `confidence: I`로 두고 추후 벤치마크 후 갱신한다.

---

## 2. 3단계 썸네일 제작·학습 파이프라인

```text
[1. 수집: scripts/thumb_benchmark.py collect]
  flucto search "<장르 키워드>" --platform youtube --json ("videos" 키 파싱)
  → 롱폼은 duration >= 180s 필터링, 중복 제거, 조회수 내림차순 정렬
  → benchmark.csv + summary.json + Top-24 썸네일 다운로드
        ↓
[2. 시각 패턴 코딩: scripts/thumb_benchmark.py sheet]
  Top-12 / Top-13~24 컨택트 시트 생성 (#순위 | 조회수 | 길이 | 채널명)
  → 인물 아이컨택 비율, 타이포 줄 수/색상/외곽선, 훅 배치, 소품/증거 카드 추출
  → video-preproduction-skills/thumbnail-cards/thumb.<genre>.yaml 기록
        ↓
[3. 제작 및 5대 QA 게이트: scripts/thumb_benchmark.py qa]
  장르 카드의 Slot A/B/C 중 직전 3편과 겹치지 않는 슬롯 선택
  → 168×94 모바일 축소 시트 + 타임스탬프 오버레이 + 제목 중복률 검증
```

---

## 3. `thumbnail-cards/*.yaml` 스키마 계약

> `thumbnail-cards/`는 `genre-cards/`와 분리된 형제 디렉터리로 두어 `gdk_build.py`의 `taxonomy_v2` 검증과 충돌하지 않도록 한다. 검증은 `scripts/thumb_benchmark.py validate-cards`가 담당한다.

필수 필드:
- `card_id`: `THUMB-<genre_key>`
- `genre_key`: 대상 장르/포맷 식별자
- `aspect`: `"16:9"` 또는 `"9:16"`
- `status`: `verified` | `seed`
- `confidence`: `O` (실측 코퍼스) | `I` (추정 시드)
- `sample_size`: 정수 (시드는 `0`)
- `evidence_source`: 수집 근거·날짜·핵심 통계 요약
- `slots`: **최소 2개 이상**의 구도 변주(`id`, `name`, `layout`, `when_to_use`)
- `typography`: 줄 수 상한, 음절/글자 상한, 색상·외곽선 규칙
- `color_rules`: 배경/대비/강조색 원칙
- `cliche_risks`: 피해야 할 과장/식상 패턴 및 `cliche_risk: high|medium|low`
- `qa_checks`: 납품 전 통과 항목 목록

---

## 4. 공통 5대 불변 QA 게이트

모든 썸네일은 납품 전 아래 5개 게이트를 반드시 통과해야 한다:

1. **제목 ↔ 썸네일 역할 분리 (`overlap < 0.50`)**:
   제목 텍스트와 썸네일 내 문구의 토큰 중복률(Jaccard)이 50% 이상이면 FAIL. 썸네일은 **결과·대비·감정**을, 제목은 **맥락·질문·이유**를 맡는다.
2. **시선 앵커 최대 3개**:
   주 피사체(인물/오브제) + 증거 카드/아이콘 + 텍스트 블록을 합쳐 3개 이하로 제한한다. 4개 이상이면 모바일에서 읽히지 않는다.
3. **우하단 타임스탬프 안전영역 (16:9) / 3면 Safe Zone (9:16)**:
   16:9는 우하단 재생시간 배지(`08:37` 등) 시뮬레이션 시 글자·핵심 수치 침범 0%. 9:16은 상단 14%·하단 25%·우측 15% 침범 0%.
4. **`168×94` 모바일 피드 축소 가독성**:
   `thumb_benchmark.py qa`가 생성하는 `168×94` 축소 프리뷰에서 텍스트와 표정이 0.5초 내 즉시 판독되어야 PASS.
5. **연속 복제 금지 (Anti-Clone)**:
   같은 채널 직전 3편과 동일한 `Slot` + 동일 강조색 조합을 연속 사용하지 않는다.
6. **파일 규격**: JPG/PNG 비애니메이션 정지 이미지, `1280×720`(또는 `3840×2160` / 쇼츠 `1080×1920`), 파일 크기 **2MB 이하(`<= 2,097,152` bytes)**.
