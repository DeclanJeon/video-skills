# 기존 클립 → 브랜디드 쇼츠 재편집 설계 스펙

- 작성일: 2026-12-06
- 근거 분석: `/home/declan/brain/03_Resources/01_AI영상제작-레퍼런스/01_notes/2026-12-06-디자인하는AI-클로드-브랜디드-쇼츠-94시간-분석.md`
- 대상 능력: 사용자가 이미 가진 토킹헤드/인터뷰/강의/팟캐스트 클립을 전문가급 브랜디드 쇼츠로 재편집

## 1. Intent / Why

video-skills는 신규 AI 영상 제작, 소재 없는 짜집기, 완성 영상 자막 단독 경로를 구분하지만, **사용자 소유의 말하는 영상 클립을 브랜드 편집 문법을 가진 쇼츠로 재편집**하는 진입점이 없다.

근거 실험의 교훈은 세 가지다.

1. 단일 프롬프트 편집은 컷편집·번역은 되지만 점프컷 남발과 시선 계층 붕괴로 양산형이 된다.
2. 색·조도·이미지 분류 같은 시각 정체성만 가르치면 화면은 브랜딩되지만 움직임이 없어 아마추어 편집이 된다. 보이는 것뿐 아니라 **움직임 문법**을 가르쳐야 한다.
3. 성공한 쇼츠 3~5개를 프레임 단위로 수치화해 스타일 컴포넌트 라이브러리를 만들고, AI가 부품을 자동 선택하게 하지 말고 사람/감독이 사용할 부품을 큐레이션해 requirements/`style_lock`으로 동결해야 한다. 고해상도 렌더 전에는 `540×960` 같은 저해상도 프록시로 반복 수정한다.

## 2. Goals

- `R-BRANDED-SHORTS-EDIT` route를 추가해 기존 영상 파일 경로 + 브랜딩/레퍼런스 스타일 + 쇼츠 재편집 의도를 결정적으로 판정한다.
- 포스트프로덕션에 브랜디드 쇼츠 재편집 전용 실행 참조와 진입 안내를 둔다.
- 스타일 컴포넌트 12축, 측정 항목, 컴포넌트 카드 메타데이터 형식을 정의한다.
- 사람 큐레이션 게이트와 `style_lock` 동결·회귀 규칙을 명시한다.
- 고해상도 렌더 전 저해상도/러프 프록시 반복 루프를 게이트 문서에 추가한다.
- 프로젝트별 편집 스타일 추출 레퍼런스 예산(기본 3~5개)과 편집 브랜딩 시각 정체성 유지 검사를 문서화한다.
- 사용자가 요청 문장을 쓸 수 있도록 프롬프트 카드를 추가하고 라우터 검증에 연결한다.

## 3. Non-goals

- 실제 편집 엔진, 자동 스타일 추출기, 신규 렌더 백엔드 구현.
- 장르/시장 코퍼스 대량 분석 체계 변경.
- 캐릭터/장소/세계관 고정 검사를 대체하는 것(편집 브랜딩 검사는 별도 축으로 추가).
- 외부 업로드·게시 자동화.
- 기존 `R-CAPTION-ONLY`의 PostIntake 면제 모델 변경.
- 편집자와 자산 생성 공급자를 특정 MCP·제품·벤더에 고정하는 것.

## 4. Anti-goals / P2 제외

이번 작업에서 **하지 않는다**.

- New Take MCP를 특정 공급자로 고정하지 않는다.
- Ego 브라우저/Claude 리모트 컨트롤을 추가하지 않는다.
- “컨텍스트 50% 넘으면 압축” 운영 팁을 추가하지 않는다.
- CapCut 왕복 손실 경고를 추가하지 않는다.

## 5. Constraints

- 저장소에는 다른 작업의 미커밋 변경이 많다. 기존 변경을 되돌리거나 덮어쓰지 않는다.
- 커밋하지 않고 좁은 범위의 미커밋 diff로 남긴다.
- `git reset`, `git checkout --`, `git clean`, force-push, push, 대량 리네임, 무관 파일 수정 금지.
- 기존 테스트의 `ROOT` 상대 계약 문서 존재 검사를 깨지 않는다.
- 편집자와 자산 생성 공급자는 분리하되 특정 MCP/제품을 강제하지 않는다.

## 6. 검토한 접근법

| 접근 | 장점 | 문제 | 판정 |
|---|---|---|---|
| A. 기존 `R-CAPTION-ONLY` 확장 | 진입점 추가 최소 | 자막 단독은 문맥 부재를 전제로 하며 재편집·스타일 추출과 책임이 다르다 | 기각 |
| B. `R-REMIX-SHORTS` 확장 | 기존 쇼츠 편집 경로와 가까움 | 리믹스는 소재 없는 외부 수집/짜집기 경로이고, 사용자 소유 클립 재편집은 권리·입력·큐레이션 절차가 다르다 | 기각 |
| C. 새 전용 route + 포스트 실행 참조 | 입력과 게이트 책임이 명확하고 caption-only와 우선순위를 분리 가능 | 라우터와 문서 연결을 좁게 추가해야 한다 | **채택** |

## 7. 범위

### P0

1. `R-BRANDED-SHORTS-EDIT` 추가
   - 루트 `SKILL.md` route 표와 요청 경로 표 반영.
   - `genre_profile.py` 결정적 라우팅 추가.
   - 브랜디드 재편집은 caption-only보다 먼저 판정한다. 단순 `out/final.mp4에 자막만 넣어줘`는 계속 `R-CAPTION-ONLY`.
   - `video-preproduction-skills/tests/test_branded_shorts_edit_route.py` 추가.
2. `video-postproduction-skills/references/branded-shorts-edit.md` 생성
   - 입력, 전용 수령 모델, 절차, 12축, 컴포넌트 카드 JSON 예시, 편집자/자산 생성 공급자 분리 원칙.
3. 사람 큐레이션 + `style_lock`
   - AI 후보 생성은 허용하되 사용 부품은 사람/감독이 선택하고 requirements 또는 `style_lock`으로 동결.
   - 수정 반복 중 토큰 소실은 취향 변경이 아니라 **스타일 회귀**로 기록.
4. 저해상도 프록시 반복 루프
   - `video-postproduction-skills/docs/design/04-gates-and-delivery.md`에 추가.
   - 9:16 기준 예시 `540×960`; 사람이 부품 ID와 타임코드로 수정 지시.
   - 저해상도 PASS는 PG4/PG6를 대체하지 않음.

### P1

1. 프로젝트 레퍼런스 예산
   - 장르/시장 코퍼스 대량 분석과 구분해, 한 프로젝트의 편집 스타일 추출 레퍼런스는 기본 3~5개로 시작.
   - 절대 법칙이 아니라 실험 관측 기반 권장 시작점으로 표현.
2. 시각 정체성 유지 검사
   - 캐릭터/장소 고정과 별개로 편집 브랜딩 정체성 유지 검사 추가.
   - 검사 대상: HEX/폰트/자막 계층/B-roll 질감/금지 스타일 회귀.
3. 프롬프트 카드
   - `prompt-guides/cards/branded-shorts-edit.md` 추가.
   - `prompt-guides/README.md` 카드 표에 한 줄 추가.
   - verify 블록을 추가하고 `python3 prompt-guides/verify.py` 통과.

## 8. 파일과 책임

| 파일 | 책임 |
|---|---|
| `docs/superpowers/specs/2026-12-06-branded-shorts-edit-design.md` | 본 설계·범위·검증 계획 정본 |
| `SKILL.md` | 새 route와 요청 경로 안내; 포스트 직행 경로임을 명시 |
| `video-preproduction-skills/scripts/genre_profile.py` | 결정적 route 판정, emphasis/contract 연결 |
| `video-preproduction-skills/tests/test_branded_shorts_edit_route.py` | 신규 라우팅 회귀 테스트 |
| `video-preproduction-skills/docs/design/41-branded-shorts-edit-route.md` | `ROUTE_CONTRACT`이 가리키는 라우팅 계약; 실행 정본 링크 |
| `video-postproduction-skills/references/branded-shorts-edit.md` | 실행 절차·12축·스타일 카드·`style_lock`·레퍼런스 예산 정본 |
| `video-postproduction-skills/SKILL.md` | 브랜디드 재편집 수령 경계와 실행 참조 링크; 가짜 production Handoff 금지 |
| `video-postproduction-skills/docs/design/04-gates-and-delivery.md` | 저해상도 프록시 반복 및 시각 정체성 유지 검사 게이트 규칙 |
| `prompt-guides/cards/branded-shorts-edit.md` | 사용자 요청 카드와 verify 블록 |
| `prompt-guides/README.md` | 카드 목록 한 줄 |

## 9. 라우팅 설계

- 판정 단서는 실재 영상 파일 확장자(`mp4|mov|mkv|webm`) 또는 명시적 기존 클립 지시 + 브랜딩/브랜디드/브랜드/레퍼런스 스타일 단서 + 쇼츠 단서 + 편집/재편집/변환/제작 단서의 조합으로 한다.
- 토킹헤드/인터뷰/강의/팟캐스트는 필수가 아니라 신뢰도 보강 단서로 쓴다.
- 예시 판정:
  - `out/source.mp4를 브랜딩된 쇼츠로 편집해줘` → `R-BRANDED-SHORTS-EDIT`
  - `이 인터뷰 클립 clips/interview.mov를 레퍼런스 스타일로 브랜디드 쇼츠로 만들어줘` → `R-BRANDED-SHORTS-EDIT`
- 우선순위: `branded_shorts_edit`가 `caption_only`보다 먼저다. 자막만 요청은 기존처럼 caption-only다.
- `EMPHASIS`는 편집·모션·자막·색·음향이 필요한 후반 작업이므로 `film-editor`, `sound-designer` 중심으로 시작한다.
- `ROUTE_CONTRACT`는 기존 ROOT 상대 존재 검사를 만족하는 실제 문서를 가리켜야 한다. 라우팅 계약은 `docs/design/41-branded-shorts-edit-route.md`로 두고, 그 문서가 실행 정본 `video-postproduction-skills/references/branded-shorts-edit.md`를 가리키게 한다.

## 10. 수령과 실행 계약

이 경로는 production Handoff가 없는 사용자 소유 클립을 전제로 하지만, caption-only처럼 문맥이 전혀 없는 작업은 아니다. 따라서 가짜 Handoff를 만들지 말고 전용 `BrandedEditRequest` 수령 모델을 둔다.

최소 입력: 실제 영상 파일, 사용자의 사용 권한/권리 선언, 목표 플랫폼·길이·화면비, 브랜드 지시 또는 레퍼런스 쇼츠, 유료 자산 생성 허용 여부, 수령자. 문맥이 없는 항목은 추정하지 않고 `absent_context`로 남긴다.

실행 순서:

1. 클립 분석: 실제 파일·권리·길이·말속도·발화 구간·침묵·화자 위치·조도·색·원본 품질 측정.
2. 비주얼 아이덴티티/스타일 프레임: 원본 클립과 브랜드 방향에서 가능한 톤 후보를 정리.
3. 프로젝트 레퍼런스 3~5개 정밀 분해: 프레임 단위 관측으로 12축을 수치화. 장르 코퍼스 대량 분석과 구분.
4. 스타일 컴포넌트 후보 생성: AI는 후보 부품을 제안할 수 있으나 자동 채택하지 않는다.
5. 사람 큐레이션: 사람/감독이 사용할 부품 ID와 금지 부품을 고른다.
6. requirements/`style_lock` 동결: 채택 부품과 스타일 토큰을 명시적으로 고정한다.
7. 저해상도 프록시 반복: `540×960` 러프 프리뷰에서 사람이 부품 ID와 타임코드로 수정 지시.
8. 고해상도 렌더: 프록시 승인 후 최종 해상도/품질로 렌더.
9. 기존 PG4/PG6: 전구간 시청·청취와 채택/납품 게이트는 그대로 적용.

## 11. 스타일 컴포넌트 12축

각 레퍼런스는 프레임 단위 관측으로 아래 축을 수치화한다. 수치는 컷·타임코드·빈도·지속시간·크기/위치·색·문구와 함께 기록한다.

| 축 | 측정 예시 |
|---|---|
| 1. 화면 구성 | 분할/인셋/픽처인픽처, safe area, 시선 계층, 주요 객체 배치 |
| 2. 타이포그래피 | 폰트 계열, 크기 계층, 줄 수, 대비, 배경판/그림자/테두리 |
| 3. 텍스트 움직임 | 단어/문장 팝, 커밍아웃, 강조 스윕, 등장 프레임과 지속시간 |
| 4. 전환 | 점프컷/매치컷/줌/슬라이드/모핑 빈도, 전환 길이 |
| 5. 카메라 움직임 | 정적/펀치인/팬/틸트/추적/흔들림, 속도와 방향 |
| 6. 색 | 주조/강조/배경 HEX, 채도·명도, LUT/필터 성향 |
| 7. 프레이밍 | 얼굴 크기, 눈높이, 여백, 크롭 위치, 화자와 자막 거리 |
| 8. 컷 리듬 | ASL, 컷당 초, 컷 밀도, 발화/비트와 컷 정렬 |
| 9. 말속도와 멈춤 | 초당 음절 또는 단어, 무음 길이, 제거/유지된 멈춤 |
| 10. B-roll 구조 | 삽입 위치와 비율, 인셋/전면 대체, 근거/감정/예시 역할 |
| 11. 그래픽 요소 | 화살표/도형/스티커/아이콘/라벨/진행표시, 사용 밀도 |
| 12. 사운드와 인트로/엔딩 | 첫 1~3초 훅, 음악/SFX 유무, 로고/CTA/마지막 문장 처리 |

컴포넌트 카드는 최소 `id`, `category`, `measured`, `implementation_hint`, `source_reference`를 가진다. 카드는 부품 라이브러리의 후보일 뿐이며, 채택 전에는 편집 지시가 아니다.

## 12. 사람 큐레이션 게이트와 `style_lock`

AI가 스타일 부품 후보를 만들어도 사람/감독이 사용할 부품을 선택하지 않은 상태로 렌더하지 않는다. 선택 결과는 requirements 또는 `style_lock`으로 동결한다.

`style_lock` 최소 요소:

- 주조색/강조색 HEX
- 그라디언트 사용 여부
- 폰트 계열
- 강조 단어 처리
- 자막 계층
- B-roll 질감 규칙
- 금지 스타일
- 화면 톤 예시 프레임

수정 반복 중 이 토큰이 사라지거나 무단 변경되면 취향 변경으로 처리하지 않고 **스타일 회귀**로 기록한다. 의도적 변경은 새 revision과 delta 승인이 필요하다.

## 13. 저해상도 프록시 반복

- 고해상도 최종 렌더 전 저해상도/러프 프리뷰를 만든다.
- 9:16 쇼츠 기준 예시 해상도는 `540×960`이다.
- 사람은 자연어 총평만이 아니라 적용할 부품 ID와 타임코드로 수정 지시한다(예: `CAPTION-KINETIC-02`, `00:04.2–00:06.0`).
- 반복이 끝나면 동일 타임라인/스타일 토큰으로 고해상도 마스터를 만든다.
- 저해상도 PASS는 편집 방향 승인일 뿐 PG4/PG6를 대체하지 않는다.

## 14. 검증 방법

필수 검증:

```bash
python3 -m pytest video-preproduction-skills/tests/test_branded_shorts_edit_route.py video-preproduction-skills/tests/test_caption_only_route.py -q
python3 prompt-guides/verify.py -q
python3 qa/check_md_links.py   # 존재할 때; 기존 unrelated 실패는 구분 보고
```

TDD 순서: 신규 라우팅 테스트를 먼저 작성해 실패를 확인한 뒤 `genre_profile.py`를 수정한다. 문서 변경은 링크 검사와 카드 verify로 검증한다.

## 15. 남은 위험

- 한국어 “브랜딩/브랜디드” 표기 변형은 라우터가 일부만 잡을 수 있다. 카드는 명시 문구를 권장한다.
- 실행 문서는 절차와 게이트를 정의하지만 실제 자동 스타일 추출기는 아직 없다.
- 레퍼런스 3~5개는 관측 기반 시작점이며 장르·시장 조사에는 적용하지 않는다.
- 프록시 반복은 사람 피드백을 전제하므로 완전 자동 품질 향상을 약속하지 않는다.
