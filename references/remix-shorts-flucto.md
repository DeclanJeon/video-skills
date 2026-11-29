# 외부 유튜브 소재 수집·짜집기 쇼츠 (Flucto CLI 빠른 경로)

재료(클립·기획서) 없이 **"유튜브에서 제일 핫한 주제로 쇼츠 만들어줘"** 또는 **"자료 모아서 짜집기 쇼츠 만들어줘"** 요청이 들어오면 AI 영상 생성(P1–P6)을 거치지 않고 이 절차를 따른다.

## 1. 길이·출처 기본값

- **기본 길이**: **30초** (약 6–8컷, 컷당 3.5–5.5초). 사용자가 원하는 길이·타임라인을 지정하면 그 값에 맞춘다.
- **영상 내 출처 표기**: 완성된 쇼츠 화면·배너·자막에는 **출처/워터마크 표기를 넣지 않는다** (작업 폴더 내 메타데이터 기록은 선택).

## 2. 실행 절차

1. **소재 탐색·수집 (`flucto` CLI)**
   - `flucto discover` 또는 `flucto search "<시점·핫이슈 키워드>" --platform youtube --limit 8 --json`으로 조회수·최신성이 높은 주제를 선정한다.
   - 같은 주제의 상호 보완 클립 2–4개를 `flucto download <url> --format mp4`로 내려받고, `flucto md <url> --language ko`로 자막/사실 근거를 확보한다.
   - (`flucto`가 미설치된 환경이면 설치 여부를 사용자에게 확인하거나 로컬 클립 경로를 입력받아 2단계부터 진행한다.)

2. **소스 검수 및 클린 짜집기 (`mashup_clean.mp4`)**
   - `ffprobe`로 해상도·FPS·길이를 확인하고 대표 프레임 콘택트시트를 추출해 시각 확인한다.
   - 기존 뉴스·원본에 구워진 하단 자막 바나 모서리 로고가 있으면 **상단 유효 영역만 크롭**해 제거한 뒤, 목표 길이(기본 30초, 또는 사용자 지정 타임라인)에 맞춰 컷을 이어 붙이고 오디오를 `-14 LUFS` 기준으로 정리한다.

3. **3축 키트 선택·합성 (`caption-direction/scripts/compose_kit.py`)**
   - 소스 비율·장르·오디오·타깃 시청자에 맞춰 프레임 템플릿(`templates/*.json`) + 실측 자막 프로필(`profiles/*.json`) + 모션 프리셋(`motions/*.json`)을 선택한다.
   - **원본이 16:9인 경우**: 프레임형 템플릿(`shorts-top-hook-bar` · `shorts-breaking-news` · `shorts-browser-window` 등)과 `--video-fit contain`으로 **영상을 자르지 않고(비크롭)** 배치하며, 자막은 자동으로 `content_windows` 바깥 전용 템플릿 여백(`template_margin`)에 놓인다(하단 여백이 부족할 때만 예외적으로 `unavoidable_video_overlap` + 자동 스크림 허용).
   - **발화 영상 언어·싱크 규칙 (`--has-speech --audience kr|global`)**:
     - 한국인 대상(`kr`)은 **한국어 + 영어 2줄(`ko+en`)**, 해외 대상(`global`)은 **영어 단독(`en_only`)**으로 대사를 요약·누락 없이 100% 원문 표시한다.
     - 타임스탬프는 수동 합산하지 말고 원본 `.srt` 타임스탬프(`--download-sections` 오프셋 보정)를 **1:1로 직접 파싱**해 오디오와 ±0.1초 이내로 맞춘다.
   - 롱폼(16:9, 3~10분) 요청 시에도 동일한 `compose_kit.py --format longform` 경로로 `longform-clean-16x9` + `longform-ko-tech-scrim` 등을 적용한다.
   - 자막(`cues.json`)은 줄당 글자수·페이지 글자수·강조 규칙(`validate_pages`)을 통과하도록 작성하고 `compose_kit.py` → `compose.sh`로 최종 MP4를 렌더한다.

4. **시각 QA**
   - 완성된 MP4에서 컷별 대표 프레임을 추출해 **상단 배너·중앙 창(기존 자막 잔여 여부)·하단 자막 밴드·세이프존**을 실제 이미지로 확인한 뒤 전달한다.
