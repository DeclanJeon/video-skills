# 장르 인식 오케스트레이션 설계 (총괄)

- 문서 상태: `draft-r1` · 작성일: 2026-12-01 · 브랜치: `design/genre-aware-orchestration`
- 범위: **설계만**. 스킬 본문·스크립트·템플릿은 이 문서 승인 후 구현 계획(writing-plans)으로 분리한다.
- 하위 설계(정본):
  - [DES-18 장르 프로필·라우팅](../../../video-preproduction-skills/docs/design/18-genre-profile-and-routing.md) — 요청 → 장르 판정 → 경로·부서 조합
  - [DES-19 장르 분류 체계](../../../video-preproduction-skills/docs/design/19-genre-taxonomy.md) — 축·장르 전수 목록·수집 절차
  - [DES-20 장르 연출 지식베이스와 검색(RAG)](../../../video-preproduction-skills/docs/design/20-genre-direction-rag.md) — 카드 양식·색인·검색 알고리즘·평가
  - [DES-21 레퍼런스 코퍼스 분석 파이프라인](../../../video-preproduction-skills/docs/design/21-genre-reference-corpus-pipeline.md) — flucto 수집·분해 → 비전 분석 → 장르별 연출 도출
- 표기: **[O]** 저장소·도구에서 직접 확인 · **[I]** 추정/설계 제안 · **[U]** 미확인

---

## 1. 의도 (사용자 요구 정리)

사용자가 영상 제작을 지시하면, 그게 롱폼이든 쇼츠든, 드라마·영화·만화·애니메이션이든 **오케스트레이터가 먼저 "어떤 영상인지·어떤 장르인지"를 판정**하고, 그 판정에 맞는 **스킬 조합과 연출 지시**로 각 부서를 움직여야 한다.

연출 지시는 감으로 쓴 규칙이 아니라 **실제 샘플 영상을 수집·분해·비전 분석해 얻은 근거**에서 나와야 하고, 제작 시점에는 **검색 증강(RAG)** 으로 해당 장르의 지시만 골라 부서에 주입한다. 장르는 AI 숏드라마·마이크로드라마 계열을 포함해 가능한 한 전부 다룬다.

## 2. 현재 상태와 결함 [O]

| 구성 | 현재 | 결함 |
|---|---|---|
| 장르 판정 | `concept-benchmark`의 `concept_check.py` — 18축(형식·문화권·시대·장르·하위장르·제작방식·후킹·길이·화면비 등), 규칙 팩 14개 | P0 **검사기**로만 쓰임. 결과(`direction_rules`)는 `BOR`에 텍스트로만 전달 |
| 오케스트레이터 | 루트 `SKILL.md` 요청표 + `production-director` 단계표(P0~QA-F) | 장르·형식을 보고 경로·부서를 고르는 단계가 **없음**. 애니매틱(DES-15)·하이브리드(DES-16)·스틸·연재(DES-17)는 개별 예외로 하드코딩 |
| 부서 | 촬영·조명·연기·편집 등 19개 크루 스킬 | `direction_rules`를 읽는 부서 **0개** |
| 플랫폼·길이 | `aspect`, `duration`(s15~s90 + `duration_custom_s`) | `platform` 축 없음. 롱폼·장편·연재 길이 구간 없음 → 길이가 연출을 바꾸지 못함 |
| 규칙 근거 | 규칙 팩 14개는 손으로 쓴 문장 | 출처·표본·관측치 없음 |
| 레퍼런스 분석 | `docs/ai-video-reference-enhancement-design.md`(20편, flucto 신호 분석) | 비전 꺼짐 → 장면·서사 필드 `UNKNOWN`. 장르별 집계 없음 |

## 3. 목표 · 비목표 · 반목표

**목표**
- G1. 모든 제작 요청은 라우팅 전에 **장르 프로필(`GPR`)** 을 확정한다.
- G2. `GPR` → **경로(route) + 부서 편성 + 외부 장비 스킬**을 표 하나로 결정한다. 기존 예외 분기는 이 표의 행으로 흡수한다.
- G3. 장르·형식·플랫폼·길이·문화권·시대별 **장르 연출 카드(`GDC`)** 지식베이스(`GDK`)를 만든다. 지시 하나하나가 근거 ID를 가진다.
- G4. 제작 시 **장르 지시 검색(GDR)** 이 부서·단계별 **지시 묶음(`DIR`)** 을 골라 콜시트 `craft_refs`에 핀으로 꽂는다.
- G5. flucto 수집 → 샷·씬 분해 → 비전 분석(`claude-sonnet-5-5`) → 장르별 집계 → 카드 초안 → 검수 → 게시까지 **반복 가능한 파이프라인**을 둔다.
- G6. 판정 정확도와 검색 품질을 **골든셋으로 측정**하고 회귀 테스트로 고정한다.

**비목표**
- SNS 게시·패키징(제목·썸네일·업로드). 기존 SNS 스킬 경계를 유지하고 `platform` 축은 **연출** 차이만 다룬다.
- 특정 영상 재현. 구조·패턴만 차용한다(DES-04 §2.2, DES-09 §1).
- 조회수 보장.
- 장르마다 크루 스킬 신설.

**반목표** (기술적으로 돌아가도 실패로 본다)
- 카드가 **클리셰 복사기**가 되어 모든 로판이 같은 화면이 되는 것 → 카드에 `cliche_risk`와 변주 의무를 둔다.
- 근거 없는 문장이 근거 있는 규칙처럼 보이는 것 → `[O]/[I]/[U]`와 표본 수 `n` 필수.
- 단일 산출물 직행 요청이 판정 절차 때문에 느려지는 것 → 직행은 **경량 프로필**만 쓴다.
- 기존 경로(애니매틱·하이브리드·스틸·짜집기 쇼츠)가 회귀하는 것.
- 스킬 설명 토큰 예산(2500) 초과.

## 4. 제약 [O]

- `check_skills.py`: 크루 목록 = manifest 일치(SK04), 7개 고정 목차(SK02), 설명 ≤40단어·감독 언급(SK03), 설명 합계 ≤2500 토큰(SK05), 문서 링크 유효(SK06).
- `concept_check.py`가 축·값의 **정본**이다. `--taxonomy`/`--rules` YAML 덮어쓰기를 이미 지원하므로 분기(fork)하지 않고 확장한다.
- 의존성: Python 표준 + `numpy`, `yaml`, `jsonschema`, `PIL`, `onnxruntime` 설치됨. **임베딩 라이브러리 없음.** SQLite 3.46(FTS5, trigram 토크나이저) 사용 가능. 신규 설치는 사용자 승인 후에만 한다.
- 원본 영상·키프레임은 저작물이다. **저장소 밖**(`~/Documents/research/genre-corpus/`)에 두고, 저장소에는 URL·ID·파생 통계·구조 서술만 남긴다.
- 비전 분석은 외부 모델 전송이다. 승인 범위(모델·편수·예산) 안에서만 하고 `transmittedExternally`를 기록한다.
- flucto 한계: 표본화 분할(`segmentationMode=sampled`)이나 과소 분할이 생기면 컷 통계가 무효다 → `ffmpeg select=scene>0.30` 재측정 필수(기존 문서 §1.2 교훈).

## 5. 접근안 (사용자 선택 반영)

| 안 | 내용 | 장점 | 단점 | 판정 |
|---|---|---|---|---|
| **A. 기존 축 체계를 넓히고 오케스트레이터에 연결** | `concept_check` 축 확장 + 감독 접수에 판정 단계 + 콜시트 핀 주입. 크루 스킬 신설 없음 | 기존 자산 재사용, 예산 안전, 회귀 범위 작음 | 감독·콜시트·주요 부서 입력 항목 수정 필요 | **선택** (사용자 승인) |
| B. A + `genre-director` 스킬 1개 | 판정·충돌만 전담 | 감독 문서가 가벼워짐 | 예산·manifest 비용, 감독 권한과 중복 | 보류. 충돌 판정이 감독 RUL로 감당이 안 될 때 재검토 |
| C. 장르별 스킬 | 장르마다 SKILL.md | 장르 하나가 한 파일에 완결 | 장르 수백 개 × 예산 초과, 촬영·편집 지침 중복 | 기각 |

검색 방식도 비교했다(상세 DES-20 §1).

| 안 | 판정 |
|---|---|
| R1. 임베딩 벡터 검색만 | 기각. 질의가 구조화된 프로필이라 의미 유사도보다 정확한 축 일치가 맞다. 설명 불가·의존성 추가 |
| **R2. 축 필터 + 계층 후퇴 + BM25(FTS5) 하이브리드, RRF 결합, 키 단위 충돌 해소, 예산 패킹** | **선택**. 결정적·오프라인·설명 가능·신규 의존성 0 |
| R3. 카드 전부를 컨텍스트에 넣기 | 기각. 카드 수백 장에서 토큰 폭발·부서 간 오염 |

## 6. 전체 구조

```mermaid
flowchart TD
    subgraph RUN[제작 시 런타임]
      U[사용자 요청] --> S0[S0 장르 판정<br/>genre_profile.py + 감독 보완]
      S0 --> V[concept_check 검증]
      V -->|route 결정 축 모호| Q[질문 1개]
      V --> GPR[(GPR 장르 프로필)]
      GPR --> RT[경로표 DES-18 §5<br/>route + 부서 편성 + 오버레이]
      GPR --> GDR[장르 지시 검색 GDR<br/>gdk_query.py]
      GDK[(GDK 지식베이스<br/>카드 + 근거 + 색인)] --> GDR
      GDR --> DIR[(DIR-부서 지시 묶음)]
      RT --> CALL[콜시트 CALL]
      DIR -->|craft_refs 핀| CALL
      CALL --> CREW[부서 실행]
      CREW --> QA[QA1·QA2·QA5<br/>장르 계약 점검]
    end
    subgraph OFF[오프라인 지식 구축]
      T[DES-19 분류 수집] --> QP[장르별 검색 계획]
      QP --> FS[flucto search/discover]
      FS --> SEL[후보 선별·층화]
      SEL --> DL[다운로드·자막 승인 게이트]
      DL --> SEG[flucto analyze 분할 + ffmpeg 재측정]
      SEG --> KF[키프레임·접촉 시트]
      KF --> VIS[비전 주석 sonnet-5-5<br/>샷 패스 + 씬 패스]
      VIS --> AGG[장르별 집계<br/>관측 밴드 + 판별 특징]
      AGG --> DRAFT[카드 초안]
      DRAFT --> REV[독립 검수 + 사용자 승인]
      REV --> GDK
    end
```

## 7. 새 산출물·저장 위치 [I]

| ID | 이름 | 작성 | 위치 | 비고 |
|---|---|---|---|---|
| `GPR` | 장르 프로필 | 감독(P0 접수) | 프로젝트 `00_brief/GPR.yaml` | BRF에 포함되는 축의 상위 집합. BRF가 `GPR@vN`을 핀으로 참조 |
| `DIR-<부서>` | 부서별 장르 지시 묶음 | 검색기 출력, 감독 승인 | 프로젝트 `00_brief/DIR/` | 콜시트 `craft_refs`에 핀 |
| `GDC` | 장르 연출 카드 | 지식베이스 관리자 | 저장소 `genre-kb/cards/**.yaml` | 버전·상태·근거 |
| `GDK` | 지식베이스 묶음 + 색인 | `gdk_build.py` | 저장소 `genre-kb/` + 빌드 산출 `genre-kb/build/index.sqlite`(추적 제외, 재현 빌드) | `kb_version`=카드 해시 |
| `CRP` | 코퍼스 레코드 | 파이프라인 | 저장소 밖 `~/Documents/research/genre-corpus/` | 영상·키프레임·주석 원자료 |

`03-artifact-index.md`에 `GPR`, `DIR` 두 ID를 등록한다. `GDC`/`GDK`/`CRP`는 프로젝트 산출물이 아니라 패키지 자산이므로 인덱스가 아닌 `genre-kb/README.md`에 둔다.

## 8. 스킬·문서 변경 범위 요약 (구현 시) [I]

| 대상 | 변경 | 예산 영향 |
|---|---|---|
| 루트 `SKILL.md` | "접수와 라우팅" 맨 앞에 **S0 장르 판정** 3~4줄, 요청표의 예외 행들을 "DES-18 경로표 참조"로 정리 | 설명(description) 불변 |
| `production-director/SKILL.md` | "단계표"에 장르 프로필·경로표·DIR 핀 3줄. DES-15/16 개별 문단은 경로표 행으로 이동 | 설명 불변 |
| `concept-benchmark` | BRF 축 → GPR 참조, `direction_rules` 출력은 DIR로 대체(호환 유지) | 불변 |
| 주요 부서 7개 (`story-writer`, `performance-director`, `cinematographer`, `lighting-director`, `film-editor`, `sound-designer`, `video-prompt-engineer`) | `## 입력`에 "콜시트의 `DIR-<부서>` 핀" 1줄, `## 자체 점검`에 "must/never 지시 준수 또는 이탈 사유" 1줄 | 설명 불변 |
| 나머지 부서 | 해당 DIR이 있을 때만 읽는다는 1줄(공통 문구) | 불변 |
| `CALL-template.yaml` | `genre_profile:` 필드 추가, `craft_refs`에 `DIR-*` 핀 허용 | — |
| `DLV-template.yaml` | `genre_conformance: {followed:[], deviated:[{id, reason}]}` | — |
| QA | QA1 장르 약속(훅·감정 곡선) 점검, QA2 부서 레이어의 DIR 인용 점검, QA5 테이크의 장르 마커 확인 | — |
| 새 스크립트 | `video-preproduction-skills/scripts/{genre_profile,gdk_build,gdk_query,dir_lint}.py`(런타임), 저장소 루트 `genre-kb/tools/*`(코퍼스·오프라인) | — |
| 새 참조 | `references/genre-kb-pipeline.md`(운영 런북) | — |

크루 스킬·manifest 변경 없음 → SK04/SK05 영향 없음.

## 9. 단계별 진행 (구현 계획의 뼈대)

| 단계 | 내용 | 완료 기준 |
|---|---|---|
| M0 | 축 YAML 추출: `concept_check` 내장 분류를 `genre-kb/taxonomy/*.yaml`로 옮기고 기본값과 **동일 결과** 테스트 | 기존 `test_concept_check.py` 전부 통과 + 동치 테스트 |
| M1 | 축 확장(DES-19 §2): `platform`, `length_class`, `episode_structure`, `style_era`, `medium_family`, `audience_rating`, `locale`, `target_orientation`, `anim_style` | 새 호환성 규칙 테스트 |
| M2 | `genre_profile.py` + 골든셋 60건 → 판정 정확도 측정 | 경로 결정 축 정확도 ≥0.90 |
| M3 | 경로표 + 감독/루트 문서 연결, 기존 예외 경로 회귀 테스트 | 기존 경로 시나리오 전부 같은 route |
| M4 | GDC 스키마·`gdk_build.py`·`gdk_query.py`, 기존 규칙 팩 14개를 `seed` 카드로 이관 | 검색 단위 테스트 + 예산 패킹 테스트 |
| M5 | 코퍼스 파이프라인 도구, **웨이브 1** 장르(§10) 실행 | 웨이브 1 카드 `evidence_backed` 이상 |
| M6 | 부서·QA 연결, 엔드투엔드 드라이런 3건(롱폼 드라마 / 쇼츠 로판 / 3D 애니) | DIR 핀이 CNT·VPR까지 인용됨 |
| M7 | 웨이브 2·3 확장, 분기별 갱신 런북 | 커버리지 리포트 |

## 10. 웨이브 우선순위 [I]

사용자가 직접 언급한 범위를 웨이브 1로 둔다.

- **웨이브 1**: 만화(모션코믹·웹툰 영상), 애니매틱, 무성 애니메이션, 3D 애니메이션, 시네마틱 영화, 드라마(일반), 로맨스판타지, 코미디, 90년대 드라마 스타일, 00년대 드라마 스타일, 한국/일본/미국 드라마 + 플랫폼 오버레이 4종(YouTube 롱폼, YouTube Shorts, Instagram Reels, TikTok) + 길이 구간 5종
- **웨이브 2**: AI 숏드라마·마이크로드라마 트로프 계열(DES-19 §4.3), 호러·스릴러·액션·사극
- **웨이브 3**: 나머지 장르·문화권(중드·태국·튀르키예 디지·텔레노벨라 등), 다큐형·뮤직비디오

## 11. 내가 정한 것(사용자 확인 대상)

1. "REG"를 **RAG(검색 증강 생성)** 로 해석했다.
2. 크루 스킬 신설 없이 감독 + 스크립트 + 지식베이스로 구현한다(접근안 A).
3. 검색은 벡터가 아닌 **축 필터 + BM25 하이브리드**(R2). 임베딩은 평가에서 이득이 확인될 때만 선택형 플러그인으로 추가한다(설치 승인 필요).
4. 비전 모델 기본값은 `anthropic/claude-sonnet-5-5`(이미지 입력 지원 [O]). Pi 서브에이전트 또는 Claude Code `claude -p` 헤드리스로 실행 가능하게 어댑터를 둔다.
5. 코퍼스는 **AI 생성작**과 **사람이 만든 기준작**을 함께 표집한다. AI 드라마는 장르 관습을 어설프게 흉내 내는 경우가 많아, 연출 근거로는 기준작도 필요하다.
6. 성과 상위작뿐 아니라 **하위작 대조군**도 장르당 2편 이상 넣어 생존자 편향을 줄인다.
7. `style_era`(제작 시대 스타일: "90년대 드라마 느낌")와 `era`(이야기 배경 시대)를 **분리**한다. 기존 축은 둘을 섞어 쓴다.
8. 특정 감독·스튜디오·생존 작가 이름은 스타일 ID로 쓰지 않는다. 사용자가 "지브리 느낌"이라고 하면 별칭으로 받아 묘사형 ID(예: `hand_painted_pastoral`)로 매핑한다.

## 12. 열린 질문

- ~~Higgsfield 장르 수집~~ → **해소(2026-12-01)**: Profile 2 로그인 화면과 워크플로를 확인한 결과 장르 분류가 없고 룩 15종만 있다 [O]. 연출 규칙도 장르 무관 공통 규칙이다. 장르 전수 목록은 S1-b·S2가 주 수집원이다. [조사 노트](../../research/2026-12-01-higgsfield-short-drama-genre-survey.md)
- 웨이브 1 비전 분석 예산(편수 × 시트 수). 추정치는 DES-21 §9.
- 성인 등급 장르(에로틱 등)는 분류에 넣지 않는다고 가정했다. 필요하면 별도 정책을 정해야 한다.
