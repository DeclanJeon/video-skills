# 후보 원장 (X 수집 2026-12-24)

설계: [2026-12-24-x-postproduction-enhancement-design.md](../../../../docs/superpowers/specs/2026-12-24-x-postproduction-enhancement-design.md). 원본 수집: `video-skills/tmp/x-post-research/FINDINGS.md`.

원칙: 이 원장은 **구조·패턴·설계·원리**를 가져오는 용도다. 도구 설치·복제가 목적이 아니다. 근거등급은 모두 E0(게시글 소개 문구)이며, E1(저장소/문서 1차 확인) 이전에는 규칙으로 승격하지 않는다. 기각도 남겨 같은 홍보글을 다시 평가하지 않는다.

| ID | 분야 | 가져올 원리(구조/패턴) | 출처 | 등급 | 상태 | 반영/사유 |
|---|---|---|---|---|---|---|
| M1 | 색 | 히어로샷 먼저 → 레퍼런스·서술 → 룩 → 나머지 전파 | https://x.com/krpisoweb3/status/2126336256535560285 | E0 | promoted(구조) | [look-brief-and-scope-reading.md](../../../color-finisher/references/look-brief-and-scope-reading.md) §1 |
| M2 | 색 | 스코프 판독 순서(Waveform→Parade→Vectorscope) | https://x.com/slavoartist/status/2046274704466464909 | E0 | promoted(원리) | 같은 문서 §2, QA 체크리스트 연결 |
| M3 | 색 | 시네마틱 룩 카탈로그(99종 주장) | https://x.com/RealMarvelX/status/2129165422322675820 | E0 | candidate | 라이선스·품질 E1 확인 전 보류 |
| M4 | 편집 | 레퍼런스 분해 → 제작 계획 | https://x.com/anstapnever/status/2135702387230920911 | E0 | promoted(구조) | [reference-timeline-pacing.md](../../../picture-editor/references/reference-timeline-pacing.md), 기존 `flucto analyze` 소비 |
| M5 | 편집 | 무음 자동 컷, JSON 선언형 편집 | https://x.com/choopyplug1/status/2122098298295054387 | E0 | rejected | 중복: `detect_silences`/`suggest_trims`, 선언형 `finish/run-pipeline` 이미 있음 |
| M6 | 모션 | 객체 추적 마스크로 글자-피사체 레이어링 | 위 M5와 같은 글 | E0 | candidate(P2) | `words-behind-speaker` 보강 원리. 도구 설치는 동의 후 |
| M7 | 모션 | 스틸 depth 기반 패럴랙스 | 같은 글 | E0 | candidate(P2) | still-only 모션 클립 확장 |
| M8 | 사운드 | 대사/배경 분리 후 정리 | 같은 글 | E0 | candidate(P2) | 선택 경로, 청취 게이트 필수 |
| M9 | 사운드 | 무음 영상→동기 효과음 생성 | 같은 글 | E0 | rejected(포스트) | 생성형, DES-76/77 위반. 프로덕션 Wave 2 FX 소스 후보로 메모 |
| M10 | 모션 | HTML/React 기반 알파 인서트 렌더 | https://x.com/anstapnever/status/2135702387230920911 | E0 | candidate(P2) | 렌더 백엔드 어댑터 평가 |
| M11 | 편집 | NLE MCP 연동 자동 편집 | https://x.com/EHuanglu/status/2097399073951322516 | E0 | rejected | 1차 근거가 홍보 문구. OTIO/EDL/FCPXML로 충분 |
| M12 | 전환/편집 | 전환 프리셋 제작 | https://x.com/xSaandi/status/2041526502534037826 | E0 | candidate(수집) | 전환 카탈로그 공백 → YouTube 후속 수집 |

## 아직 재료가 없는 분야
사운드 믹스·전환·자막·타이틀은 X 수집에서 규칙화할 근거가 나오지 않았다. 후속 수집(설계 §6) 대상.

## 2차 수집 (2026-12-24 YouTube·웹, 로그인 불필요)
수집: `flucto search --platform youtube`(6개 질의 성공), Reddit 검색 4건은 결과 없음, 웹 검색 3건. 자막 추출 8건(`flucto md`). 원본: `video-skills/tmp/x-post-research/round2/`.

| ID | 분야 | 가져온 원리 | 출처 | 등급 | 상태 | 반영 |
|---|---|---|---|---|---|---|
| Y1 | 전환 | 기능 기준 전환 선택, 매치컷 6유형, 휘핑 3목적 | https://www.youtube.com/watch?v=TKXBAaQB03U , https://www.youtube.com/watch?v=ZhYvs7rrGnw , https://www.youtube.com/watch?v=CGzyD_54ajU | E0~E1 | promoted(구조) | [transition-grammar.md](../../../picture-editor/references/transition-grammar.md) |
| Y2 | 사운드 | 스코어→앰비언스→강조 3단계, 비평 체크리스트, 스타일 일관성, 음악 진입·퇴장 | https://www.youtube.com/watch?v=Wcxw3BPSt3A , https://www.youtube.com/watch?v=tzfzkTAQsnE , https://www.youtube.com/watch?v=sbCd91VG22w | E0~E1 | promoted(구조) | [sound-design-pass-and-self-critique.md](../../../sound-editor-mixer/references/sound-design-pass-and-self-critique.md) |
| Y3 | 자막/타이포 | 안전영역·가독성·키네틱 타이포(웹 요약, YouTube 안전영역 영상) | 웹 검색 요약, https://www.youtube.com/watch?v=EpHQywJD1Kk | E0 | rejected(중복) | `caption-direction/상수표.md`, `motion-compositor` 안전영역 규칙이 이미 더 구체적. 새 수치 채택 안 함 |
| Y4 | 색 | 스킨톤+벡터스코프 튜토리얼 다수(주로 사진 편집기) | r5.json 목록 | E0 | candidate | 영상 편집기용 자료 추가 확인 후 look-brief에 반영 검토 |
| Y5 | 사운드 | 음량 수치(LUFS) 웹 요약 | 웹 검색 | E0 | rejected | 확인 출처 값만 쓰는 기존 규칙(loudness-targets) 유지 |

## 3차: 레퍼런스 라이브러리 (2026-12-25)
외장 아카이브 `20_영상-소재/포스트-레퍼런스-라이브러리` (10장르 1,117건: 메타+썸네일, 숏폼 프레임 진행 중).

| ID | 분야 | 가져온 원리 | 근거 | 등급 | 상태 | 반영 |
|---|---|---|---|---|---|---|
| L1 | 썸네일·제목·숏폼 자막 | 장르별 구도·위계·색 역할, 숏폼 3단(상단 고정 제목/중앙 그림 창/하단 자막) | 시트 직접 판독 약 20~40건/장르 + 프레임 6건 | E0 | promoted(구조 가이드) | [genre-packaging-patterns.md](../../../caption-direction/references/genre-packaging-patterns.md) |
| L2 | 전체 | 나머지 시트·프레임 판독, 자동 통계 해석 | — | — | done(2026-12-25) | 10장르 서브에이전트 판독, 아카이브 `_패턴-분석-2차.md`. 1차 결론 다수 정정, 제목·색 통계와 short 분류 오염 확인 |

**갱신(2026-12-25):** L1 판독 범위를 시트 장르당 2~3장, 숏폼 프레임 약 25건으로 확대하고 장르별 `_패턴-분석.md` 10개를 작성했다. 기존 `youtube-thumbnail-outlier` 8개 아키타입과 대조해 6개 일치, 숏폼 3단 레이아웃·상하 2단 문구 위계는 공백으로 확인(기존 스킬 미수정). Instagram은 질의당 4건·이미지 없음으로 수집 불가 판단.

## E1 검증 결과 (2026-12-25, GitHub API·LICENSE 파일 1차 확인)
| ID | 판정 | 근거 |
|---|---|---|
| M3 Lemo-Opuscar | **rejected(색 룩 후보로는)** | "코드로 영화 스타일을 만드는 스타일 프롬프트 99종"이지 색 LUT 카탈로그가 아님. 파일별 혼합 라이선스 |
| M6 SAM 2 | candidate → **E1 통과** | Apache-2.0, 활동성 양호. 설치·E2 대기 |
| M7 Depth Anything V2 | candidate → **조건부 E1 통과** | 코드 Apache-2.0, **모델은 Small만 Apache-2.0**(Base/Large/Giant는 CC-BY-NC) |
| M8 UVR | candidate → **조건부** | 저장소 LICENSE는 코드만 포괄, **모델별 라이선스 개별 확인 필수** |
| M10a HyperFrames | candidate → **E1 통과** | Apache-2.0, 활동성 매우 높음. 실제 알파 출력은 E2 필요 |
| M10b Remotion | **조건부** | 자체 라이선스(일정 규모 이상 영리 조직은 회사 라이선스) |
| M9 MMAudio | rejected 유지 | MIT이나 생성형이라 포스트 금지 |
| M5 auto-editor/Editly | rejected(중복) 유지 | Unlicense/MIT, 기존 연산과 중복 |
어댑터 계약: [motion](../../../motion-compositor/references/optional-backends.md), [sound](../../../sound-editor-mixer/references/optional-stem-separation.md). **E2(2026-12-25, [결과](../e2-2026-12-25/results.md)):** M6 SAM 2 tiny 통과(T1~T3, CPU 7~10초/프레임) · M8 분리 모델 `UVR-MDX-NET-Voc_FT` 불합격(배경 SI-SDR 개선 8.7 dB < 10, 모델 라이선스 미확인, 청취 미실시). M7·M10a는 미재현.

## CRL 승격 제안 (미등록)
`crl-proposals/CR-101, CR-103` — post층 observed 규칙 2건(서사·정보형 숏폼 상단 제목 고정, 전환 기능 1줄 기록). CR-102(강조색 2색·역할 고정)는 2차 판독에서 반례가 여러 장르에 나와 **철회**. `craft_rules.py validate`를 **스크래치 사본**에서 통과(9 rules, 0 findings)했다. 실제 원장(`references/craft-rules-ledger.yaml`)은 여러 워크트리(des92/94/96, feat/oss-craft-gaps)가 동시에 쓰는 공유 파일이라 ID 충돌을 피하려고 건드리지 않았다. 등록: 워크트리 병합 후 `craft_rules.py add`로 ID를 재부여해 추가.
