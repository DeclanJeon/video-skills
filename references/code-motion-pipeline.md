# 코드 기반 2D 모션그래픽 & 롱폼 인물 브리지 파이프라인 (`R-CODE-MOTION`)

영상 생성 AI 과금이나 GUI 편집기 노가다 없이 **코드 기반 2D 모션그래픽(`Remotion` 또는 로컬 30fps `PyCairo/PIL + FFmpeg`)**으로 정보·데이터 분석·스토리텔링 롱폼(`16:9`, 3~10분)과 연동 유입 쇼츠(`9:16`, 55~75초)를 제작할 때 적용하는 실행 계약이다.

세부 화면 가림 방지·헤더·자막·QA 규격은 [모션그래픽·B-roll 무가림·QA 규칙](motion-graphics-and-broll-qa.md)을, **장르별 리듬 곡선·모션↔SFX 결합·듀얼 포맷(`O-FUNNEL-PAIR`) 계약**은 [DES-30](../video-preproduction-skills/docs/design/30-rhythm-dual-format-and-motion-sfx-contract.md)를 함께 적용한다.

---

## 0. 로봇 템포 탈피 & 재사용 엔진 (`scripts/motion_kit/`)

장르가 다른데도 같은 팔레트·같은 5초 균등 컷·같은 후쉬 효과음을 반복하지 않기 위해 **불변 가드(B-roll 무가림·자막 정본 정렬·`-14 LUFS`)** 와 **장르 가변 문법(`STYLE_BIBLE.yaml` · `RHYTHM_SHEET.json`)** 을 분리한다.

- **테마·이징·팔레트**: `scripts/motion_kit/presets/*.yaml` (`ai_tech_explainer`, `investigative_docu`, `cultural_essay`) 중 장르에 맞는 프리셋을 복사해 프로젝트 `STYLE_BIBLE.yaml`로 커스터마이즈한다.
- **콘텐츠 성향별 모션·인포그래픽 자동 조합 (`technique_selector.py`)**: [모션·인포그래픽 60종 분류표](motion-infographic-taxonomy.csv)(모션그래픽 36종 + 인포그래픽 24종)를 기반으로 `scripts/motion_kit/technique_selector.py`가 콘텐츠 장르(`investigative_docu`, `ai_tech_explainer`, `cultural_essay`, `finance_biz`, `science_history`, `shorts_viral`, `news_explainer`)와 비트 의도(`hook`, `number_stat`, `timeline`, `causal_spread`, `film_ref` 등)에 맞춰 **(인포그래픽 + 모션 + 전환 + SFX + 기본 Stamp)** 조합을 자동 설계한다. 동일 기법 연속 중복(`max_consecutive=1`)과 카테고리 피로도를 자동 억제한다.
- **나레이션 절대 동기 컴파일 (`storyboard_compiler.py`)**: `timeline.json`의 발화 유닛을 `Scene → Cut → Take` 3계층으로 매핑할 때 `storyboard_compiler.py`로 30fps 정수 프레임(`f0=round(t0*30)`, `sum(nframes)==total_frames`)을 잠가 **누적 싱크 드리프트 0초**와 빈틈·중복 없는 유닛 커버리지를 강제한다. 병렬 렌더 중단 후 재개 시 `verify_segments()`로 깨진 세그먼트를 자동 정리한다.
- **사전 소스 검수 게이트 (`source_audit.py`)**: 렌더링 전 `python3 scripts/motion_kit/source_audit.py <06_sources>`를 실행해 **클립 초반(`0.5s`) + 중반 2프레임 시트(`clips_entry_preview.jpg`)**와 이미지 시트(`images_preview.jpg`)를 생성·육안 검증하여 워터마크, 크로마키 녹색, 초반 흰색/검은색 페이드인을 원천 차단한다.
- **참고자료·영화/인물 레퍼런스 카드 (`draw_reference_card`)**: 영화·소설·다큐·연구자·사건을 인용할 때는 **공식 포스터 · 인물 초상 · 책 표지 · 1차 연구 도표/신문 아카이브**와 상단/우측 출처 1줄을 `draw_reference_card()` 또는 무가림 모니터 인셋(`1376×774`)으로 배치한다(장시간 저작권 본편 클립 무단 복제만 금지).
- **반-메트로놈 리듬 검증**: 렌더링 전 `RHYTHM_SHEET.json`(Hit/Proof/Expand/Breath 4종 비트 교차 + 반전 직전 `0.25~0.45s` 의도적 무음)을 작성하고 `scripts/motion_kit/rhythm_linter.py`로 컷 길이 편차와 SFX 밀도를 사전 검증한다.
- **모션↔SFX + 앰비언트 베드**: `scripts/motion_kit/sfx_engine.py`가 `motion_sfx_grammar.yaml` 기반으로 장르별 마이크로 SFX(오도미터 틱·서브 라이저·우드 탭 등)를 `-16~-22 dB` 헤드룸과 5초당 2개 이하 밀도 예산에 맞춰 합성하며, 유료 BGM(`AP-MUS`) 없이도 `build_ambient_bed()`로 무음 구간 자동 덕킹이 적용된 다크 룸톤/드론을 깔 수 있다. 최종 믹스 시 트루피크 `<= -1.5 dBFS` 보장을 위해 `2-pass loudnorm` 또는 `alimiter=limit=-1.5dB`를 적용한다.
- **듀얼 포맷 페어 (`O-FUNNEL-PAIR`)**: `16:9` 본편 롱폼과 `9:16` 피더 쇼츠는 단순 크롭이 아니라 **롱폼(파형 리듬 + 선택 카메오 2~3컷) / 쇼츠(0–3s 훅 + 오픈루프, 기본 카메오 미사용)** 로 독립 연출한다. 발행은 항상 **롱폼 먼저 → 피더 쇼츠 나중(관련 동영상 연결)** 순서를 지킨다.

---

## 1. 사전 수요·소재 리서치 (`flucto` CLI 우선)

- 유튜브 시장조사, 아웃라이어 영상 탐색, 벤치마크 채널 조사, 팩트 확인용 자막 추출은 **반드시 `flucto` CLI를 1차 도구로 사용**한다(`flucto search "<키워드>" --platform youtube --json`, `flucto discover`, `flucto md <url>`, `flucto download <url>`).
- 롱폼 길이·포맷 결정 시에는 `SNS/yt-blueocean-transplant` 및 `Million Index`로 경쟁 채널 중앙값(예: 8~10분 vs 20~30분 짜집기 실패 리스크)을 사전 검증한다.

---

## 2. 6단계 코드 모션 제작 워크플로우

| 단계 | 작업 | 필수 통과 게이트 |
|---|---|---|
| **1. 워크스페이스 & 규칙 초기화** | 프로젝트 폴더(`Media_Studio/<project>/`) 생성 및 `STYLE_BIBLE.md`(`Claude.md`) 초안 작성 | 색상·폰트(이모지 금지)·안전영역·음량(`-14 LUFS`)·B-roll 인셋 규격 고정 |
| **2. 렌더 엔진 세팅** | `Remotion Studio` 또는 로컬 30fps 프로시저럴 엔진(`PyCairo/PIL + FFmpeg`) 중 환경에 맞는 설치본 재사용 | 신규 패키지 설치가 필요하면 사용자 명시 동의 후 진행 |
| **3. 벤치마크 구조 분해** | 잘 되는 채널의 구도·리듬·타이포 규칙을 `STYLE_BIBLE.md`에 영구 기록 (단, 화풍 복붙 금지) | 원본 의존이 아닌 자체 그래픽 구조 확보 |
| **4. 10초 스모크 프로토타입** | 본편 렌더 전 **10초 테스트 씬 + 마이크로 SFX**를 먼저 출력해 구동·싱크·이징 확인 | 10초 테스트 통과 전 수십 분 본편 렌더 금지 |
| **5. 5가지 화풍 블루오션 차별화** | 동일 10초 프로토타입을 **5가지 서로 다른 화풍**(예: 다크 에디토리얼, 픽셀 아트, 페이퍼 컷아웃, 수묵화, 1930s 빈티지, 3D 클레이)으로 비교 생성 | 5종 비교 시트에서 **경쟁자 없는 1개 시그니처 화풍**을 확정해 `STYLE_BIBLE.md` 덮어쓰기 |
| **6. 수요 치환 본편 렌더 & QA** | 검증된 실사·텍스트 주제를 확정한 나만의 2D 화풍 롱폼(2~10분)으로 렌더링 + 정본 자막 강제정렬 | 4컷 사전 프리뷰 → 전수 B-roll 고해상도 QA 시트 + `-14 LUFS` 음량 QA 통과 |

---

## 3. 롱폼 전용 인물 연출 브리지 (2~3컷 · `Ludyte MCP` + 요청 캐릭터 SSOT)

모션그래픽·차트 중심의 롱폼(5~10분)에서 시각적 피로를 깨고 몰입도를 높이기 위해, **롱폼 본편에 한해 2~3컷(각 3~5초)의 짧은 인물 연출 컷어웨이**를 삽입할 수 있다. *(유입 쇼츠에는 넣지 않는다. 특정 캐릭터나 음성을 전역 기본값으로 하드코딩하지 않는다.)*

- **캐릭터 정본(SSOT) 동적 결속**:
  - 사용자가 출연 캐릭터 또는 SSOT 폴더(`<캐릭터_SSOT_루트>`, 예: `/home/declan/Pictures/캐릭터/메인/20대/여성/한서윤/SSOT`)를 지정한 경우에만 해당 SSOT의 최신 아이덴티티 시트(`final/identity/*_identity_sheet*.png`)와 앵글별 기준 이미지(`final/identity/views_*/`)를 읽어 결속한다.
- **나레이션 보이스 동적 결속 (하드코딩 금지)**:
  - **요청된 캐릭터 보이스가 있는 경우**: 해당 캐릭터 SSOT의 최신 정본 참조 음성(예: `<캐릭터_SSOT_루트>/audio/reference/CH*_01_neutral.mp3` 등 메타데이터·최신 팩 기준)을 우선 사용해 출연 인물과 나레이션 화자를 통일한다.
  - **과거 구버전 ID 임의 대체 금지**: 해당 정본 음성의 생성 엔진(예: Fish Audio MCP)이 현재 세션에 미연결된 경우 과거 Typecast/ElevenLabs 구샘플로 몰래 대체하지 않고 미연결 상태를 보고한 뒤 대안을 확인받는다.
  - **캐릭터 지정이 없는 일반 영상**: 요청된 톤·장르에 맞는 일반 TTS 보이스(예: Typecast `재호`/`한준`/`창수` 또는 사용자 제공 샘플)를 제안·승인받아 사용한다.
  - 유료 TTS 생성 전 반드시 프로바이더·예상 크레딧·배속(예: 롱폼 `1.2x` / 쇼츠 `1.5x` — 쇼츠는 기본 롱폼의 1.25배 속도)을 사용자에게 확인받는다.
- **권장 배치 (총 2~3컷, 영상 컨셉에 맞춘 짧은 무언/리액션 연출)**:
  1. **Cut 1 (오프닝 훅 전환, 0:25~0:45 부근)**: 주제를 던지고 호기심을 증폭시키는 장면 (예: 다크 스튜디오/데스크에서 데이터 모니터를 보며 고개를 끄덕이거나 카메라를 응시하는 짧은 컷)
  2. **Cut 2 (중반 반전/핵심 전환, 전체 45~55% 지점)**: "여기서 승부가 갈립니다" 같은 핵심 피벗 직전 리듬 환기 컷
  3. **Cut 3 (선택 · 결론/CTA, 마지막 30초)**: 시청자 행동을 유도하며 깔끔하게 마무리하는 아웃트로 컷
- **생성 도구 & 승인 경계**:
  - **1차 지정 도구**: **러다이트 MCP (`ludyte`)** — SSOT 레퍼런스(`reference_ids`) 결속 + 업스케일 전 최대 네이티브 해상도 **`resolution_profile="native_high"`** 사용.
  - **유료 과금 사전 승인 필수**: 이미지/영상 생성 호출 전 컷 수·예상 비용을 명시해 사용자 승인을 받는다.
  - **MCP 미연결 시 정직 보고**: 현재 세션에 `ludyte` MCP가 마운트되어 있지 않으면 임의로 다른 모델/도구로 몰래 대체하지 않고 미연결 상태를 보고한 뒤 대안(`gflow` 등) 사용 여부를 확인받는다.
- **후반 통합 규칙**:
  - 컷어웨이 구간도 메인 나레이션 흐름이 끊기지 않도록 **원음 무음(`-an`) + 메인 나레이션 유지**를 기본으로 한다(직접 발화 대본이 명시된 경우 제외).
  - 롱폼 전체 색감(다크 에디토리얼 톤)과 하단 자막 안전영역(`y=910..1030`)에 맞춰 색보정·프레이밍하고, 얼굴/눈이 자막에 가려지지 않도록 최종 QA 시트로 검증한다.
  - 웹 증거 카드/모션 증거 합성은 `scripts/motion_kit/web_evidence.py`를 사용한다.
