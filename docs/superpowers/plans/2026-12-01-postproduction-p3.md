# P3 계획 — 색(C)·자막(E)

목표: 62 → ≈72 이상 (C 30→85, E 60→90).

## 근거 확인 (직접 조회)
- Netflix Korean Timed Text Style Guide: 한 줄 **16자**(라틴·공백·문장부호는 0.5자), **최대 2줄**, 읽기 속도 성인 **12 CPS**(SDH 14), 아동 9 CPS.
- Netflix Timed Text General Requirements: 최소 길이 **5/6초**(24fps에서 20프레임), 최대 **7초**.
- FilmCraft 네이티브 자막: `captions.newTrack`/`captions.add`, `file.exportMedia captionSidecar=srt|vtt`가 실제로 동작함을 확인했다(1.8초 입력은 1.792초로 프레임 양자화된다. 그래서 프레임 정렬 시간만 넣는다).

## 작업
- [x] C1 `color_stats`/`delta_e`: 샘플 프레임의 RGB 평균·표준편차, Lab 평균, 블랙/화이트 클리핑 비율(순수 Python).
- [x] C2 `shot_match`: 기준 컷 대비 채널별 평균·표준편차 전이로 17³ `.cube`를 생성하고 `apply_lut`로 적용한다. ΔE before/after를 기록하며, after가 before보다 작지 않으면 실패.
- [x] C3 `color_qa`: 인접 컷 ΔE·클리핑 임계값 게이트(프로젝트 값, 기본은 문서화한 값). 납품 인코딩에 BT.709 태그를 달고 태그를 검증한다.
- [x] E1 `subtitles.py`: 한국어 폭 계산, 어절 기준 2줄 줄바꿈, lint(줄 폭·줄 수·CPS·최소/최대 길이·겹침), 프레임 정확 SRT/VTT 렌더.
- [x] E2 `caption_master`: FilmCraft 네이티브 자막 트랙으로 사이드카(+선택 burn-in)를 내보낸다. 사이드카가 기대 SRT와 일치하는지, 프레임 수, burn-in 글자 영역이 title-safe(가장자리 5%) 안에 있는지, 자막 없는 프레임은 불변인지 검증한다.
- [x] E3 CLI/문서/전체 스위트/재채점.
