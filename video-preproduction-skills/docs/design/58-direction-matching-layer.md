# 58 — 통합 연출 매칭 레이어 (Direction Matching Layer)

- 문서 ID: `DES-58` · 상태: `active` (2026-12-13 시드·검증기 구현) · 작성일: 2026-12-13
- 상위/연계: [DES-31](31-narrative-drama-rhythm-contract.md) · [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md) · [DES-48](48-continuity-seam-and-jump-cut-mitigation.md) · [DES-17](17-episodic-serial-contract.md) · [DES-20](20-genre-direction-rag.md) · [DES-21](21-genre-reference-corpus-pipeline.md)

## 1. 문제

기존 자산은 감정/비트를 카메라 문법으로 연결하는 데 강하다. `shot-grammar-matrix`는 22개 규칙으로 샷 사이즈·앵글·렌즈·표정·블로킹·배경 역할·조명 대비·다음 전환을 정의하고, DES-57은 `emotion_tag`와 `sg_rule`을 파이프라인에 통과시킨다.

그러나 실제 연출 결정은 카메라만으로 끝나지 않는다. 같은 감정 비트라도 사운드, 조명/색, 분장, 배경 인물, 컷 이음새 우회, 오프닝 훅과 회차 엔딩이 함께 결정돼야 한다. 현재 이 지식은 부서별 SKILL과 계약 문서에 흩어져 있어 컷 단위로 일관되게 매칭되지 않는다.

## 2. 결정

하나의 거대 CSV를 만들지 않는다. 대신 부서 소유의 정규화 CSV를 만들고, 보드 컷에는 ID만 참조시킨다. 컴파일러·린트가 ID 존재 여부와 교차 참조를 검증하고, 필요한 부서가 상세 문장을 읽어 프롬프트·QA·후반 인계에 사용한다.

### 2.1 정본 파일

| 파일 | 소유 부서 | 역할 |
|---|---|---|
| `performance-director/references/emotion-direction-matrix.csv` | performance-director | 감정/비트의 통합 축과 다른 매트릭스 ID 연결 |
| `sound-designer/references/sound-emotion-matrix.csv` | sound-designer | 감정×강도별 AMB/SFX/침묵/음악/덕킹 설계 |
| `lighting-director/references/light-color-matrix.csv` | lighting-director | 감정×씬 기능별 조명·색온도·팔레트·노출 설계 |
| `costume-designer/references/makeup-continuity-matrix.csv` | costume-designer | 피부·땀·눈물·상처·피로·헤어 상태와 연속성 설계 |
| `production-designer/references/environment-extras-matrix.csv` | production-designer | 배경 인물·군중 밀도·동선·시선·소음 역할 설계 |
| `film-editor/references/transition-mitigation-matrix.csv` | film-editor | 튐/불연속 문제 유형별 우회 연출 결정표 |
| `story-writer/references/hook-ending-matrix.csv` | story-writer | 오프닝 훅·회차 엔딩·다음 화 연결·루프 전술 |
| `../references/knowledge-source-registry.csv` | 루트 공용 | 지식 출처·신뢰도·접근법·라이선스 경계 |

### 2.2 보드 컬럼

`storyboard-artist/assets/index-template.csv`에는 다음 선택 컬럼을 둔다. 없는 보드는 기존처럼 동작한다.

```text
emotion_tag,emotion_id,sg_rule,sound_rule,light_color_rule,makeup_rule,extras_rule,
transition_rule,hook_rule,evidence_refs
```

`emotion_tag`는 사람이 읽는 자연어 라벨, `emotion_id`는 `emotion-direction-matrix.csv`의 기계 키다. `sg_rule`은 DES-57의 기존 핀이다. 나머지 규칙 ID는 이 문서의 부서별 CSV에 정의된 ID만 쓴다. `evidence_refs`는 여러 개일 때 `|`로 구분한 소스 레지스트리 ID다. 보드의 `hook_type`은 DES-17/`serial_lint.py`의 H1–H5 통제 어휘를 유지하고, `hook_rule`은 그보다 상세한 전술 ID를 가리킨다. 훅 매트릭스 안의 한국어 전술명은 보드 컬럼과 충돌하지 않도록 `hook_tactic`에 둔다.

### 2.3 검증 도구

`scripts/direction_matrix.py`는 다음을 제공한다.

1. `validate`: 모든 CSV의 필수 헤더, ID 중복, 빈 필수값, 교차 참조, 기존 SG 규칙의 통합 감정 행 커버리지를 검사한다.
2. `suggest-emotion --query '<비트 문장>'`: 기존 shot-grammar 자연어 매칭을 전체 SG 규칙에 대해 실행한 뒤, 통합 감정 행의 `emotion_ko`·`scene_function`·행동/근접성 텍스트와의 직접 어휘 겹침을 합산해 후보 `emotion_id`와 연결 규칙 ID를 재정렬한다. 카메라 규칙 점수가 0이어도 감정 행과의 직접 겹침이 있으면 후보에 포함한다. 이 결과는 휴리스틱 제안이며 최종 선택은 보드 작성자가 한다.
3. `match-emotion --emotion-id EMO-nn`: 통합 감정 규칙과 연결된 부서 규칙을 JSON으로 반환한다.
4. `compile-cut --row key=value,...`: 보드 컷 한 줄의 규칙 ID를 모아 컷 연출 패킷을 만든다.

이 도구는 영상 생성을 직접 실행하지 않는다. 산출물은 계획·검증 데이터이며 실제 생성 의도는 기존 CAM/프롬프트/DIR 경로가 소유한다.

### 2.4 보드 린트 연동

`index_lint.py`는 보드 컷에 위 선택 필드가 있을 때만 DES-58 참조를 검사한다. 알 수 없는 `emotion_id`·부서 규칙 ID·`evidence_refs` 또는 `hook_type`(H1–H5)과 `hook_rule`의 h_type 불일치는 `IX18`로 반려한다. 감정 기본값과 다른 부서 규칙을 고른 것은 즉시 오류가 아니라 컴파일 경고로 남긴다. 수동 오버라이드는 허용하되 이유를 부서 납품 근거에 적는다.

### 2.5 confidence 값

- `I` = craft inference/관행 기반 추론. 사람 검수와 코퍼스 승격이 필요하다.
- `P` = 코퍼스에서 반복 관측된 패턴. 성공 원인 단정은 아니다.
- `V` = 자체 프로젝트/플랫폼 데이터 또는 이중 판독 코퍼스로 검증된 값.

초기 시드는 현재 모두 `I`다. Higgsfield 수상작 코퍼스는 비수상 대조군이 없으므로 `P`로 쓰더라도 성공 원인으로 해석하지 않는다.

`knowledge-source-registry.csv`의 `trust_tier`는 소재의 종류를 뜻하며 규칙의 성과 보증이 아니다. `INT`는 내부 계약·자사 데이터·내부 코퍼스 카드, `T1`은 원전급 크래프트 문헌, `T2`는 실무자/케이스/공개 코퍼스, `T3`는 입문 설명 자료다. `INT`는 이 저장소 안에서는 높은 운영 권위를 가질 수 있지만 외부 효과 검증을 뜻하지 않는다.

## 3. 초기 데이터의 성격

초기 시드는 관행 기반(`confidence: I`)과 저장소 내 검증 문서/코퍼스 근거를 구분해 표기한다. Higgsfield 수상작 코퍼스는 비수상 대조군이 없으므로 "반복 경향" 근거로만 쓰고 성공 원인으로 쓰지 않는다. FrameAtlas는 CC0 원칙·문체 참조로 쓰되 벌크 복사를 하지 않는다. 도서·실무 기사는 원문 복사 없이 결정 규칙과 출처만 기록한다.

## 4. 범위 밖

- 장르 카드(`GDC`)의 대량 증원 또는 자동 승격
- 레퍼런스 영상 다운로드·외부 전송·비용 발생
- 생성 모델 호출 또는 실제 영상 제작
- 최종 색보정/믹싱 실행(포스트프로덕션 소유)
- FrameAtlas·도서·기사 원문의 벌크 수집

## 5. 수용 기준

1. 모든 CSV가 `direction_matrix.py validate`를 통과한다.
2. 통합 감정 규칙의 `sg_rule`은 기존 `shot-grammar-matrix`에 존재한다.
3. 기존 `SG-01`~`SG-22` 모두에 대응하는 통합 감정/씬 기능 행이 있다.
4. 통합 감정 규칙의 부서 규칙 ID는 각 부서 CSV에 존재한다.
5. `index-template.csv`에 DES-57의 `emotion_tag`·`sg_rule`과 새 규칙 참조 컬럼이 있다.
6. 부서 SKILL이 자기 매트릭스 CSV를 입력/절차에서 명시한다.
7. 회귀 테스트와 새 테스트가 통과한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-13 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 6bf800b | DES-75 §2.4 소급 기록 |
| 2026-12-13 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-13 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 6bf800b 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
