# 설계 — X 수집 재료의 포스트프로덕션 스킬 반영 (VS-DESIGN-2026-12-24-XPOST)

- **상태:** 설계 제안 (구현 전, 사용자 승인 필요)
- **작성일:** 2026-12-24
- **대상:** `video-postproduction-skills` (`color-finisher`, `picture-editor`, `motion-compositor`, `sound-editor-mixer`, `caption-direction`, `caption-editor`, `postproduction-qa`) 및 연계 `flucto` 분석
- **입력 근거:** `tmp/x-post-research/FINDINGS.md`(로컬 원자료, git 제외) (X 로그인 세션 검색 10개 키워드, 12-24), 기존 [x-postproduction-knowhow-01.md](../../../video-postproduction-skills/docs/research/x-postproduction-knowhow-01.md) (12-01), [open-source-editing-synthesis-02.md](../../../video-postproduction-skills/docs/research/open-source-editing-synthesis-02.md)
- **승격 메커니즘:** DES-95 크래프트 규칙 원장(CRL) 재사용 (새 승격 체계를 만들지 않는다)

## 1. 문제 정의

사용자 요청: X에서 색감·편집·전환·사운드·모션·자막·타이틀·썸네일 재료를 찾아 포스트 스킬을 강화.

수집 결과는 **얇고 편중**됐다. 12-24 검색(키워드당 3~5건)에서 실질 재료는 색보정·편집 자동화·모션 도구에 몰렸고, 사운드·자막·타이틀·썸네일·전환은 사실상 비었다. 또 12-01 조사가 이미 ffmpeg-skill, auto-editor, OTIO, VMAF, Remotion, Real-ESRGAN 등을 다뤘고 `edit_ops`/`color_ops`/`finish_ops`로 상당수가 구현돼 있다. 따라서 이 설계는 **"새 재료를 무작정 얹기"가 아니라 (a) 신규 가치가 있는 것만 선별해 반영하고 (b) 비어 있는 분야는 다음 수집 라운드로 넘기는** 구조를 정한다.

## 2. 불변 제약

| 제약 | 결과 |
|---|---|
| DES-76/77: 포스트는 **비생성** 편집·믹싱·납품 (외부 생성형 AI 호출 0건) | MMAudio(영상→효과음 생성), FramePack 등 생성형은 포스트에 넣지 않는다. 필요하면 **프로덕션 Wave 2 요청 후보**로만 기록 |
| 설치는 정확한 계획 제시 후 **명시 동의** 뒤에만 | 후보 도구는 문서·어댑터 인터페이스로만 먼저 반영, 설치/실행은 별도 승인 |
| 트윗 목록 글은 홍보 문구 위주, 검증 전 | 근거 등급제(§4) 적용. 등급 미달은 "참고"로만 남기고 규칙화 금지 |
| 공개 ≠ 재사용 권한 | 저장소 라이선스·CC 표기 확인 전 문구·수치 복제 금지 (vidmoat CC-BY 선례 준수) |
| 완료 주장은 측정 증거로 | 신규 op은 테스트와 QA 증거가 있어야 PASS |

## 3. 재료 선별 (기존 대비 신규 가치)

| # | 재료 (출처 요약) | 이미 있는가 | 판단 | 반영 대상 |
|---|---|---|---|---|
| M1 | LLM+DaVinci 그레이딩 워크플로: 히어로샷→레퍼런스→룩 서술→그레이드→나머지 샷 매칭 | `shot_match`, `color_balance`, `apply_lut` 있음. **룩 브리프(레퍼런스·서술) 입력 단계는 없음** | **채택(워크플로)**. 사람이 쓰는 5단계를 기존 5단계 색 경로의 앞단 "룩 브리프"로 흡수 | `color-finisher` |
| M2 | 컬러 스코프 읽기(Parade, 벡터스코프 피부선, Hue Correct) 튜토리얼 | `color_scopes` PNG 있음. **읽는 기준이 없음** | **채택(체크리스트)**. 스코프 판독 기준표를 reference로 | `color-finisher`, `postproduction-qa` |
| M3 | 시네마틱 룩 99종 (Lemo-Opuscar 주장) | `GENRE_LOOKS` 소수 | **보류**. 라이선스·품질 확인 후 룩 카탈로그 후보. 지금은 후보 카드만 | `color-finisher` |
| M4 | 레퍼런스 영상 분해→제작 계획 (OpenMontage 소개) | `flucto analyze prepare/merge`가 이미 컷·모션 타임라인 산출 | **채택(연결)**. `timeline.md/analysis.json`을 포스트의 `reference_timeline` 입력으로 연결 | `picture-editor`, `motion-compositor` |
| M5 | auto-editor, Editly(JSON 편집) | `detect_silences`/`suggest_trims`, 선언형 `finish/run-pipeline` spec 있음 | **기각(중복)** | — |
| M6 | SAM 2 객체 추적 마스크 | words-behind-speaker 문서만, 마스크 생성 op 없음 | **후보(P2)**. `track_mask` op 인터페이스 설계, 구현은 설치 동의 후 | `motion-compositor` |
| M7 | Depth Anything V2 depth→패럴랙스 | still-only 모션 클립(줌/팬)만 | **후보(P2)**. 스틸 패럴랙스 모션의 입력(비생성 분석) | `motion-compositor` (still-only) |
| M8 | Ultimate Vocal Remover 보컬 분리 | `extracted_from_native DX_FX`, `dialogue_chain` | **후보(P2)**. native 오디오에서 대사/배경 분리용 선택 경로. 분리 모델은 로컬 비생성이나 결과 품질 청취 게이트 필수 | `sound-editor-mixer` |
| M9 | MMAudio(무음→동기 효과음) | — | **포스트 금지(생성형)**. 프로덕션 Wave 2 FX 소스 후보로 이관 메모 | production 쪽 메모 |
| M10 | HyperFrames(HTML→영상), Remotion, GSAP | Remotion 핸드오프는 caption-direction에 있음 | **후보(P2)**. HyperFrames는 알파 인서트 렌더 백엔드 후보로 평가 카드 작성 | `motion-compositor` |
| M11 | DaVinci Resolve MCP 연동 (주장) | OTIO/EDL/FCPXML 내보내기 있음 | **보류**. 1차 근거가 홍보 문구. 교환 포맷 경로로 충분 | — |
| M12 | Premiere 무료 프리셋/전환 제작 | 전환 규칙은 J/L컷·crossfade 위주 | **참고만**. 전환 카탈로그 부재가 공백으로 확인됨 → §6 수집 라운드 | `picture-editor` |

## 4. 근거 등급제 (신규, 얇은 계약)

후보를 규칙으로 올릴 때 요구 증거 등급:

| 등급 | 정의 | 허용 용도 |
|---|---|---|
| E0 | 게시글 소개 문구만 | 후보 카드 작성만 |
| E1 | 저장소/문서 1차 확인 (라이선스, 최근 푸시, README) | 참고 reference 문단 |
| E2 | 로컬 재현(우리 샘플로 실행·측정) | CRL 규칙, op 구현, QA 게이트 |

현재 X 수집분은 **전부 E0**이다. 따라서 이번 단계의 산출물은 E0→E1 검증과 설계 인터페이스까지다. E2 전에는 규칙 승격·"지원" 표기를 하지 않는다.

## 5. 아키텍처 — 수집→후보카드→평가→승격

```
X/YouTube 수집(flucto, 로그인 브라우저)
  → 후보 카드(candidate card)  [E0]
  → 평가 게이트: 라이선스 / 활동성 / 비생성 / 로컬 실행 / 결정성   [E1]
  → 로컬 재현 실험(샘플 클립, 측정치 기록)                         [E2]
  → DES-95 CRL 승격(규칙) 또는 reference.md 반영 또는 op 구현
  → 테스트 + QA 증거 + docs/research 로그 갱신
```

### 후보 카드 필드 (파일: `docs/research/candidates/<id>.md`, 스키마는 CRL 필드 재사용)
`id`, `분야`, `출처 URL`, `수집일`, `근거등급`, `한 줄 주장`, `기존 기능과의 차이`, `라이선스`, `생성형 여부(Y/N)`, `설치 필요(Y/N, 계획)`, `대상 스킬/파일`, `상태(candidate/evaluating/promoted/rejected)`, `기각 사유`.

원칙: 기각도 카드로 남겨 같은 홍보글을 반복 평가하지 않는다 (M5, M9, M11이 첫 사례).

## 6. 비어 있는 분야의 후속 수집 계획

X로는 사운드·자막·타이틀·썸네일·전환 재료가 부족했다. 다음 라운드:

| 분야 | 매체 | 질의 방향 | 산출 |
|---|---|---|---|
| 전환 | YouTube(flucto search + analyze prepare) | whip pan, match cut, speed ramp, L/J cut 해설 | 전환 유형별 사용 조건 표 |
| 사운드 | YouTube, Reddit r/audioengineering, r/editors | 대사 정리, 시네마틱 SFX 레이어링, 리듬 컷 | 믹스 체크리스트, 레이어링 규칙 |
| 자막/타이틀 | YouTube, Reddit, Threads | 숏폼 자막 가독성, 키네틱 타이포, 안전영역 | caption-direction과 중복 제거 후 차분만 |
| 썸네일 | 기존 `youtube-thumbnail-outlier` 스킬 | (이미 별도 스킬 있음) | 포스트 스킬에 넣지 않고 연결 링크만 |

썸네일은 포스트 단계 범위가 아니고 별도 스킬이 있으므로 **이번 강화 범위에서 제외**하고 참조만 둔다.

## 7. 스킬별 변경 설계

| 스킬 | 변경 | 파일(제안) |
|---|---|---|
| `color-finisher` | ① 룩 브리프 입력 단계(히어로샷, 레퍼런스 샷/프레임, 서술, 금지 항목)를 절차 4 앞에 추가 ② 스코프 판독 기준표 reference ③ 룩 후보 카탈로그 슬롯(M3, E1 이후) | `color-finisher/SKILL.md`, `references/look-brief-and-scope-reading.md` |
| `picture-editor` | 레퍼런스 타임라인 입력: `flucto analyze` 산출물의 평균 컷 길이·전환 비율·모션 강도를 **페이싱 목표**로만 사용(복제 금지, 권리 경계 명시) | `references/reference-timeline-pacing.md` |
| `motion-compositor` | `track_mask`(M6), 스틸 패럴랙스(M7), 외부 렌더 백엔드 어댑터 계약(M10)을 **op 인터페이스 문서**로 정의, 미설치 시 정직한 `needs_user_action` 반환 | `references/optional-backends.md` |
| `sound-editor-mixer` | 분리(M8) 선택 경로를 `dialogue_chain` 앞 선택 단계로 기술, 청취 게이트·복구 규칙 | `references/optional-separation.md` |
| `postproduction-qa` | 스코프 판독 항목을 시각 QC 체크리스트에 추가, 후보 도구 사용 시 E2 증거 요구 | `references/technical-visual-and-listening-qc.md` |
| 루트 `docs/research` | 후보 카드 디렉터리, 이번 수집 로그(12-24), 근거 등급 표 | `docs/research/candidates/`, `x-postproduction-knowhow-02.md` |

변경하지 않는 것: 게이트 체계(PG-E~PG6), 비무음 원칙, 기존 op 시그니처. 새 op는 인터페이스 문서 단계에서 멈추고 구현은 E2 이후.

## 8. 단계

| 단계 | 내용 | 완료 기준 |
|---|---|---|
| P0 | 후보 카드 12장 작성(M1~M12), 이번 수집 로그를 `docs/research`로 이관 | 카드마다 근거등급·상태 기재, FINDINGS 원문 링크 보존 |
| P1 | M1, M2, M4 반영 (문서 reference + 입력 계약). 코드 변경 없음 | 각 SKILL.md에서 링크 해결, `scripts/check_package.py` 통과 |
| P2 | E1 검증(M3, M6, M7, M8, M10 저장소 라이선스·활동성) 후 어댑터 인터페이스 문서 | 카드 상태 갱신, 라이선스 표 |
| P3 | E2 재현: 선택된 1~2개(우선순위 M8, M6)를 샘플로 실행·측정, 통과 시 CRL 승격·op 구현 | 테스트, 청취/시각 QA 증거 |
| P4 | 후속 수집 라운드(§6) 후 전환·사운드·자막 규칙 추가 | 근거 E1 이상 |

## 9. 수용 기준 (설계 전체)

1. E0 근거로 만든 규칙이 없다 (CRL에 E0 항목 0건).
2. 생성형 도구가 포스트 경로에 없다. M9는 기각 카드로 존재.
3. 신규 reference는 모두 해당 SKILL.md에서 링크되고 `check_package.py`가 통과한다.
4. 이미 구현된 기능(M5)을 중복 반영하지 않았다.
5. 사용자 동의 전 설치·다운로드가 일어나지 않았다.

## 10. 위험

| 위험 | 대응 |
|---|---|
| 홍보 글의 과장된 주장(예: "Adobe 대체")을 규칙에 반입 | 등급제, 기각 카드 |
| 라이선스 위반(CC-BY, GPL 혼입) | P2에서 라이선스 표 선행 |
| 분리/마스크 모델의 품질 편차 | 청취·시각 게이트, 실패 시 원본 유지 |
| 표본이 X 최근 2주 편중 | §6로 매체 다변화, 12-01/12-24 두 라운드 병합 |
| 로그인 세션 수집의 Cloudflare 확인 | 사용자가 직접 통과한 세션만 사용, 우회 시도 금지 |

## 11. 결정이 필요한 항목

1. P0~P1(문서만)을 바로 진행해도 되는지. 코드 변경이 없어 위험이 낮다.
2. P3 실험 우선순위: 사운드 분리(M8)와 추적 마스크(M6) 중 무엇을 먼저 할지.
3. §6 후속 수집을 YouTube 중심으로 진행해도 되는지.

## 12. 진행 현황 (2026-12-25)
- **P0~P1 완료(문서):** 후보 원장, 룩 브리프·스코프 판독, 레퍼런스 타임라인 페이싱, 전환 문법, 사운드 디자인 패스(자기 비평).
- **§6 후속 수집 수행:** X 외에 YouTube(자막 8건)·웹 검색·장르별 레퍼런스 라이브러리(외장 아카이브, 10장르 1,117건 + 숏폼 프레임 249건)로 확장. 자막·타이틀·썸네일은 `caption-direction/references/genre-packaging-patterns.md`로 반영(E0 구조 가이드).
- **수집 구조 변경:** 후보 카드를 개별 파일이 아니라 `docs/research/candidates/ledger.md` 한 장의 원장으로 운영.
- **미완:** P2(E1 검증: 라이선스·활동성), P3(로컬 재현: 보컬 분리·추적 마스크), 나머지 시트·프레임 판독, Instagram 수집(검색이 그리드를 주지 않아 보류), 전체 pytest(실행 중, 결과 미확정).
- **P2 완료, P3 1차 실행(2026-12-25):** 라이선스 E1 확인 완료. E2에서 추적 마스크(SAM 2 tiny)는 통과, 보컬 분리(Voc_FT)는 불합격. op는 구현하지 않았다. 기록: `video-postproduction-skills/docs/research/e2-2026-12-25/results.md`.
