# 시각 매트릭스(shot-grammar · emotion-direction) 근거 검토 목록 (DES-75 §2.3)

생성: `python3 video-preproduction-skills/scripts/visual_matrix_evidence_review.py --write <이 파일>` · 전체 56행 중 제안 48행.

이 목록은 **제안**이다. 매트릭스 CSV(`shot-grammar-matrix.csv`, `emotion-direction-matrix.csv`)의 규칙·수치·근거는 수정하지 않았다. 사본 불완전 책(`SRC-MATEU-FRAMEDINK`, `SRC-MALKIEWICZ-LIGHTING`)은 제안에서 제외했다. 사람이 `승인` 열에 `Y`를 적은 행만 별도 변경에서 `evidence_refs`/`sources`에 추가한다.

| 매트릭스 | 행 ID | 항목 | 현재 근거 | 제안 근거 | 판단 기준 | 승인 |
|---|---|---|---|---|---|---|
| shot-grammar | SG-01 | 호통·명령·분노 | StudioBinder Shot Sizes & Angles / Mercado The Fil… | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 장면 스테이징 패턴 · 장면은 협상; 편집 리듬·전환 원리; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-02 | 은밀한 위협·속삭임 | Katz Film Directing Shot by Shot / carat.im/blog/c… | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 장면 스테이징 패턴 · 장면은 협상; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-03 | 거짓말·비열한 우월감 | StudioBinder Angles / carat.im/blog/camera-shot-ty… | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 장면 스테이징 패턴 · 장면은 협상; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-04 | 억누른 분노·차가운 결의 | Mercado The Filmmaker's Eye / Vertical 9:16 Drama … | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 장면 스테이징 패턴 · 장면은 협상; 편집 리듬·전환 원리; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-05 | 패닉·긴급 위기 | StudioBinder Camera Movement / Katz Shot by Shot /… | SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 편집 리듬·전환 원리; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-06 | 차가운 명령·관찰 | Katz Shot by Shot / Vertical 9:16 Drama Framing | - | 맞는 시각 작법 원칙을 찾지 못해 제안 없음 |  |
| shot-grammar | SG-07 | 굴욕·위계 압박·패배 | StudioBinder High Angle / carat.im/blog/camera-sho… | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING | 장면 스테이징 패턴 · 장면은 협상 | Y |
| shot-grammar | SG-08 | 지위 역전·반격 전환 | DES-14 Nonverbal Visual Storytelling / Katz Shot b… | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 장면 스테이징 패턴 · 장면은 협상; 편집 리듬·전환 원리 | Y |
| shot-grammar | SG-09 | 취약함·오열·고백 | StudioBinder Close-Up / Mercado The Filmmaker's Ey… | - | 맞는 시각 작법 원칙을 찾지 못해 제안 없음 |  |
| shot-grammar | SG-10 | 로맨틱 친밀감·설렘 | StudioBinder Shot Sizes / Vertical 9:16 Framing | - | 맞는 시각 작법 원칙을 찾지 못해 제안 없음 |  |
| shot-grammar | SG-11 | 깨달음·충격·진실 발각 | Vertical 9:16 Cut on Reaction / camera-motion-lexi… | SRC-ALTON-PAINTING, SRC-LUMET-MAKING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 명암 대비·렌즈 심리; 편집 리듬·전환 원리; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-12 | 불안·심리 붕괴·불균형 | StudioBinder Dutch Angle / Pixflow Psychology / Ve… | SRC-ALTON-PAINTING, SRC-LUMET-MAKING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 명암 대비·렌즈 심리; 편집 리듬·전환 원리; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-13 | 고립·소외·압도 | StudioBinder Wide Shot / carat.im/blog/camera-shot… | SRC-ALTON-PAINTING, SRC-LUMET-MAKING | 명암 대비·렌즈 심리 | Y |
| shot-grammar | SG-14 | 침묵의 긴장·관찰자 시선 | DES-14 Nonverbal Visual Storytelling / Vertical 9:… | SRC-ALTON-PAINTING, SRC-LUMET-MAKING, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 명암 대비·렌즈 심리; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-15 | 공간·세계관 도입 | Katz Shot by Shot / carat.im/blog/camera-shot-type… | SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN, SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 타이밍·제스처·스테이징; 스테이징·명암 구성; 편집 리듬·전환 원리 | Y |
| shot-grammar | SG-16 | 위압적 등장·권위 진입 | StudioBinder Low Angle / Mercado The Filmmaker's E… | SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 스테이징·명암 구성; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-17 | 핵심 소품·행동 인서트 | DES-14 / DES-31 §3.1 / carat.im/blog/camera-shot-t… | SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN, SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 타이밍·제스처·스테이징; 스테이징·명암 구성; 편집 리듬·전환 원리 | Y |
| shot-grammar | SG-18 | 동선·추격·물리 행동 | DES-12 Action Direction Contract / Katz Shot by Sh… | SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 타이밍·제스처·스테이징; 편집 리듬·전환 원리 | Y |
| shot-grammar | SG-19 | 안도·해소·여운 | Vertical 9:16 Tension & Relief / camera-motion-lex… | SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 스테이징·명암 구성; 패널 표기·시선/블로킹 | Y |
| shot-grammar | SG-20 | 클리프행어·엔딩 훅 | DES-17 Episodic Serial Contract / RUL-04 Ending Sp… | SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 스테이징·명암 구성; 편집 리듬·전환 원리 | Y |
| shot-grammar | SG-21 | 일상 대화·정보 전달 | carat.im/blog/camera-shot-types / StudioBinder Med… | - | 맞는 시각 작법 원칙을 찾지 못해 제안 없음 |  |
| shot-grammar | SG-22 | 전신 동작·신체 퍼포먼스 | carat.im/blog/camera-shot-types / Vertical 9:16 Dr… | SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN | 타이밍·제스처·스테이징 | Y |
| emotion-direction | EMO-01 | 명령하는 분노 | SRC-DES57/SRC-KATZ-SHOTBYSHOT/SRC-WESTON-ACTORS | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING | 장면 스테이징 패턴 · 장면은 협상 | Y |
| emotion-direction | EMO-02 | 은밀한 속삭임 위협 | SRC-DES57/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING | 장면 스테이징 패턴 · 장면은 협상 | Y |
| emotion-direction | EMO-03 | 거만한 거짓 우월 | SRC-DES57/SRC-WESTON-ACTORS | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 장면 스테이징 패턴 · 장면은 협상; 편집 리듬·전환 원리 | Y |
| emotion-direction | EMO-04 | 억누른 분노·결의 | SRC-DES57/SRC-WESTON-ACTORS/SRC-HIGGSFIELD-CORPUS | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING | 장면 스테이징 패턴 · 장면은 협상 | Y |
| emotion-direction | EMO-05 | 패닉·긴급 위기 | SRC-DES57/SRC-FARNELL-DESIGNINGSOUND/SRC-VIERS-SFX… | - | 맞는 시각 작법 원칙을 찾지 못해 제안 없음 |  |
| emotion-direction | EMO-06 | 냉정한 관찰·지시 | SRC-DES57/SRC-MURCH-BLINK | - | 맞는 시각 작법 원칙을 찾지 못해 제안 없음 |  |
| emotion-direction | EMO-07 | 굴욕·복종 강요 | SRC-DES57/SRC-KATZ-SHOTBYSHOT | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING | 장면 스테이징 패턴 · 장면은 협상 | Y |
| emotion-direction | EMO-08 | 반격·지위 역전 | SRC-DES57/SRC-KATZ-SHOTBYSHOT | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 장면 스테이징 패턴 · 장면은 협상; 편집 리듬·전환 원리 | Y |
| emotion-direction | EMO-09 | 슬픔·고백 | SRC-DES57/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | - | 맞는 시각 작법 원칙을 찾지 못해 제안 없음 |  |
| emotion-direction | EMO-10 | 설렘·친밀한 그리움 | SRC-DES57/SRC-WESTON-ACTORS | - | 맞는 시각 작법 원칙을 찾지 못해 제안 없음 |  |
| emotion-direction | EMO-11 | 충격·진실 발각 | SRC-DES57/SRC-MURCH-BLINK/SRC-HIGGSFIELD-CORPUS | SRC-ALTON-PAINTING, SRC-LUMET-MAKING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 명암 대비·렌즈 심리; 편집 리듬·전환 원리 | Y |
| emotion-direction | EMO-12 | 불안·공간 혼란 | SRC-DES57/SRC-BLOCK-VISUALSTORY | SRC-ALTON-PAINTING, SRC-LUMET-MAKING | 명암 대비·렌즈 심리 | Y |
| emotion-direction | EMO-13 | 고립·압도 | SRC-DES57/SRC-BLOCK-VISUALSTORY | SRC-ALTON-PAINTING, SRC-LUMET-MAKING | 명암 대비·렌즈 심리 | Y |
| emotion-direction | EMO-14 | 침묵하는 관찰자 긴장 | SRC-DES57/SRC-MURCH-BLINK | SRC-ALTON-PAINTING, SRC-LUMET-MAKING | 명암 대비·렌즈 심리 | Y |
| emotion-direction | EMO-15 | 안도·해소 | SRC-DES57/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING | 스테이징·명암 구성 | Y |
| emotion-direction | EMO-16 | 클리프행어·다음 화 훅 | SRC-DES17/SRC-DES57/SRC-HIGGSFIELD-CORPUS/SRC-GDC-… | SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 스테이징·명암 구성; 편집 리듬·전환 원리 | Y |
| emotion-direction | EMO-17 | 공간 톤 설정 | SRC-DES57/SRC-KATZ-SHOTBYSHOT/SRC-FRAMEATLAS | SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN, SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 타이밍·제스처·스테이징; 스테이징·명암 구성; 편집 리듬·전환 원리 | Y |
| emotion-direction | EMO-18 | 동작·추격 에너지 | SRC-DES57/SRC-KATZ-SHOTBYSHOT/SRC-BLOCK-VISUALSTOR… | SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN, SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING | 타이밍·제스처·스테이징; 스테이징·명암 구성 | Y |
| emotion-direction | EMO-19 | 위압적 등장·권위 진입 | SRC-DES57/SRC-KATZ-SHOTBYSHOT/SRC-BROWN-CINEMATOGR… | SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING | 스테이징·명암 구성 | Y |
| emotion-direction | EMO-20 | 핵심 소품·행동 인서트 | SRC-DES57/SRC-KATZ-SHOTBYSHOT/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING | 스테이징·명암 구성 | Y |
| emotion-direction | EMO-21 | 일상 대화·정보 전달 | SRC-DES57/SRC-WESTON-ACTORS/SRC-KATZ-SHOTBYSHOT | SRC-KENWORTHY-MASTERSHOTS, SRC-LUMET-MAKING | 대화 스테이징 · 렌즈/시각 의도 | Y |
| emotion-direction | EMO-22 | 전신 동작·신체 퍼포먼스 | SRC-DES57/SRC-KATZ-SHOTBYSHOT/SRC-BLOCK-VISUALSTOR… | SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 타이밍·제스처·스테이징; 편집 리듬·전환 원리 | Y |
| emotion-direction | EMO-23 | 유머·타이밍 반전 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-MURCH-CONVERSATIONS | 편집 리듬·전환 원리 | Y |
| emotion-direction | EMO-24 | 경이·규모 압도 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-ALTON-PAINTING, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 스테이징·명암 구성; 패널 표기·시선/블로킹 | Y |
| emotion-direction | EMO-25 | 호러·예기 공포 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-ALTON-PAINTING, SRC-LUMET-MAKING | 명암 대비·렌즈 심리 | Y |
| emotion-direction | EMO-26 | 혐오·거부 반응 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-ALTON-PAINTING, SRC-LUMET-MAKING | 명암 대비·렌즈 심리 | Y |
| emotion-direction | EMO-27 | 향수·그리움 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-ALTON-PAINTING, SRC-LUMET-MAKING | 명암 대비·렌즈 심리 | Y |
| emotion-direction | EMO-28 | 자부심·조용한 성취 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-LUMET-MAKING | 대화 스테이징 · 렌즈/시각 의도 | Y |
| emotion-direction | EMO-29 | 질투·눌린 시기 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING | 장면 스테이징 패턴 · 장면은 협상 | Y |
| emotion-direction | EMO-30 | 죄책감·후회 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-ALTON-PAINTING, SRC-LUMET-MAKING, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 명암 대비·렌즈 심리; 패널 표기·시선/블로킹 | Y |
| emotion-direction | EMO-31 | 감사·따뜻한 인정 | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-LUMET-MAKING | 대화 스테이징 · 렌즈/시각 의도 | Y |
| emotion-direction | EMO-32 | 슬픔·미세(강도 1) | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-ALTON-PAINTING, SRC-LUMET-MAKING | 명암 대비·렌즈 심리 | Y |
| emotion-direction | EMO-33 | 억눌린 분노·미세(강도 1) | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-HOOKS-ACTING | 장면 스테이징 패턴 · 장면은 협상 | Y |
| emotion-direction | EMO-34 | 친밀·미세(강도 1) | SRC-DES61/SRC-WESTON-ACTORS/SRC-MURCH-BLINK | SRC-KENWORTHY-MASTERSHOTS, SRC-LUMET-MAKING, SRC-CRISTIANO-STORYBOARD, SRC-PAEZ-STORYBOARD | 대화 스테이징 · 렌즈/시각 의도; 패널 표기·시선/블로킹 | Y |
