# 장르 카드 story-writer 지시 근거 검토 목록 (DES-72 §2.7)

생성: `python3 video-preproduction-skills/scripts/story_card_evidence_review.py --write <이 파일>` · 지시 105개 중 제안이 있는 것 35개.

이 목록은 **제안**이다. 카드는 수정하지 않았고(`rule`·`value`·`confidence`·`strength` 포함) 아무 근거도 적용하지 않았다. 사람이 `승인` 열에 `Y`를 적은 행만 별도 변경에서 해당 카드의 `evidence`에 **추가**한다(작법서 근거는 실측이 아니므로 `confidence`는 올리지 않는다). 제안이 없는 행은 억지로 붙이지 않는다.

| 지시 ID | 키 | 규칙(요약) | 현재 근거 | 제안 근거 | 판단 기준 | 승인 |
|---|---|---|---|---|---|---|
| GDC-content_kind.disaster_3d_recon.D01 | story.historical_fact_guard | 공식 사고 조사 보고서(NTSB 등) 기반의 정확한 시각·고도·기체 결함 인과(스위스 치즈 모델)를 준수하고… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-content_kind.lemmino_archive.D01 | story.historical_fact_guard | 음모론 단정을 금지하고 1차 사료·증거·대안 가설을 냉정하고 객관적으로 대비한 뒤 미지의 여운으로 마무리한다… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-content_kind.magnates_business.D01 | structure.act_structure | 파산·체포 클라이맥스 콜드오픈 후 '어떻게 여기까지 왔나' 되감기로 야망→팽창→몰락 3막 비즈니스 스릴러를 … | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | SRC-YORK-WOODS, SRC-FIELD-SCREENPLAY, SRC-SNYDER-STC | 3막 구조; 결말 이미지 선공개(오프닝 이미지) | Y |
| GDC-content_kind.magnates_business.D02 | fact.disclaimer | 실존 인물·기업을 다룰 때 공시·언론 근거를 검증하고 미확정 혐의는 추정/보도 인용 어미로 명예훼손 리스크를… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-content_kind.medical_legal_case.D01 | fact.disclaimer | 의학·법률 정보 면책 고지('전문가 조언 아님')와 민감 피해자 보호·개인정보 비식별 가드를 필수 적용한다. | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-content_kind.medical_legal_case.D02 | structure.act_structure | 구체적 증상/신고 사건 도입 → 시간순 진행 중 핵심 지점 일시정지(프리즈) 기전·심리·어원 해부 → 예후/… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-content_kind.vox_cartography.D01 | hook.first_second | 지도나 역사 사진에서 출발하는 직관적 역설 질문('왜 이 국경선은 직선일까?')으로 3초 훅을 열고 1차 사… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-culture_style.k_drama.D03 | story.trope_beat | 핵심 대사를 반복해 회수하고 엔딩 직전에 반전 훅을 둔다. | 기존 규칙 팩 D_k_drama 승계 | SRC-MCKEE-STORY | 복선 = 심기와 회수 | Y |
| GDC-device.before_after.D01 | hook.first_second | 0~2초 안에 극단적인 비포(오염·실패·초라함) 상태를 강렬히 각인시켜 완료 욕구(자이가르닉 효과)를 걸어둔… | genre-master-catalog.xlsx 03_공통_연출모듈 (비포 | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-device.cold_open.D01 | hook.first_second | 전체에서 가장 긴장감 높은 위기·결말 3~10초를 0초에 먼저 배치한 뒤 시간 되감기('어떻게 이렇게 됐을까… | genre-master-catalog.xlsx 03_공통_연출모듈 (결말 | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-device.comedic_escalate.D01 | story.trope_beat | 1단계(정상 공감) → 2단계(이상 징후) → 3단계(완전 과장·파국) 3박자 고조 후 허탈한 펀치라인으로 … | genre-master-catalog.xlsx 03_공통_연출모듈 (3단 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-device.delayed_reveal.D01 | story.reveal_timing | 전체 러닝타임 80~90% 지점까지 핵심 인물·작품·주제 명칭을 직접 부르지 않고 사건·업적·단서만으로 끝까… | genre-master-catalog.xlsx 03_공통_연출모듈 (지연 | POS-delayed-title, SRC-MCKEE-STORY | 80~90% 지연 공개; 단서·재해석 = 기대와 결과의 간극 | Y |
| GDC-device.duo_banter.D01 | story.cast_size | 시청자를 대변하는 질문자(보케)와 명쾌한 해설자(츳코미) 2인 티키타카로 대본을 구성해 일방적 강의 톤을 없… | genre-master-catalog.xlsx 03_공통_연출모듈 (2인 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-device.engagement_quiz.D01 | hook.first_second | 0~2초에 도전 욕구를 자극하는 문제('99%가 틀리는...')를 던지고 3~5초 카운트다운 후 정답 공개 … | genre-master-catalog.xlsx 03_공통_연출모듈 (시각 | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-device.problem_solution.D01 | structure.act_structure | 0~3초 시청자 페인포인트 직격 → 흔한 오해/실패 원인 1줄 반박 → 즉시 적용 가능한 핵심 해결책 3단계… | genre-master-catalog.xlsx 03_공통_연출모듈 (문제 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-device.seamless_loop.D01 | loop.seamless | 마지막 문장이 문법적·의미적으로 첫 문장과 자연스럽게 이어지도록 대본의 끝과 시작을 연결 설계한다. | genre-master-catalog.xlsx 03_공통_연출모듈 (무한 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-device.serial_cliff.D01 | structure.cliffhanger_end | 정체 공개·위기 폭발·반전 직전 1초에 사건을 절단해 다음 화 클릭/구독을 강제하는 오픈 루프로 마무리한다. | genre-master-catalog.xlsx 03_공통_연출모듈 (회차 | SRC-DES17 | 회차 끝 새 질문(DES-17) | Y |
| GDC-device.silent_visual.D01 | story.trope_beat | 대사·내레이션 0% 조건에서 표정·동작·블로킹·소품만으로 갈등과 결말이 100% 이해되도록 무음 시나리오를 … | genre-master-catalog.xlsx 03_공통_연출모듈 (대사 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-device.timeline_invest.D01 | structure.act_structure | 핵심 사건마다 정확한 연도·시각·장소 닻을 고정해 복잡한 서사를 시간·공간 축으로 즉시 구조화한다. | genre-master-catalog.xlsx 03_공통_연출모듈 (지도 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-device.twist_end.D01 | story.reveal_timing | 초반 30% 이내에 관객의 자연스러운 오해를 유도하는 시각 단서 2개를 심고, 마지막 10~15% 구간에 재… | genre-master-catalog.xlsx 03_공통_연출모듈 (마지 | POS-twist-end, SRC-MCKEE-STORY | 마지막 10~15% 재해석 반전; 단서·재해석 = 기대와 결과의 간극 | Y |
| GDC-format.cf.D01 | hook.first_second | 제품 첫 노출과 브랜드 첫 노출 시점을 각각 ad_blueprint에 선언한다(즉시·중반·지연 공개·말미 공… | 관행 기반(공개 연출 상식) | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-format.cf.D04 | story.anti_ad_truth | O-ANTI-AD 오버레이 활성 시 초반 로고·슬로건과 억지 CTA 대신 1인칭 기능/공정 시연 + 솔직한 … | BMK-POV-01 코퍼스 (usDNtljdgMI 댓글 9,287건, 연 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-format.cf.D05 | ad.blueprint | P1에서 아키타입(A1–A10)을 고르고 `01_story/ad_blueprint.json`을 확정한다. 후… | AI 광고 레퍼런스 48편 코퍼스 역설계 (video-preproduct | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-format.cf.D06 | ad.exposure | 제품 첫 노출은 즉시 13편·중반 18편·지연 공개 11편·비노출 6편, 브랜드는 시작 오버레이 13편·말미… | AI 광고 레퍼런스 48편 코퍼스 역설계 (video-preproduct | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-format.cf.D08 | ad.reveal | 공개 구조(지연 공개·반응-선행·펀치라인 지연 브랜드 공개·북엔드)를 쓸 때 공개 시각을 청사진에 적고, 브… | AI 광고 레퍼런스 48편 코퍼스 역설계 (video-preproduct | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-format.explainer.D01 | structure.beat_density | 한 구간에는 메시지를 하나만 두고 구간마다 예시나 장면 전환으로 이해를 확인한다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-format.explainer.D06 | platform.funnel_pair | 16:9 롱폼과 9:16 피더 쇼츠 페어 요청 시 단순 크롭을 피하고 쇼츠는 오픈루프로 끊어 관련 동영상으로… | DES-30 반-메트로놈 리듬 계약 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-format.short_doc.D01 | structure.act_structure | 주장·근거·질문을 번갈아 배치하고 근거가 없는 단정은 쓰지 않는다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-format.vlog.D03 | hook.first_second | 첫 장면에 오늘의 목적이나 결과물을 먼저 보여 준다. | 관행 기반(공개 연출 상식) | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-genre.crime.D01 | story.reveal_timing | 단서는 관객이 같은 시점에 볼 수 있게 화면에 먼저 보여 주고, 해석(누가 알아챘는가)은 인물별로 다르게 둔… | 관행 기반(공개 연출 상식) | SRC-MCKEE-STORY | 단서·재해석 = 기대와 결과의 간극 | Y |
| GDC-genre.family.D04 | story.trope_beat | 화해·고백 장면은 설명 대사 대신 구체적 사물·음식·습관 한 가지를 매개로 한다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-genre.fantasy.D01 | design.world_rule | 세계의 핵심 규칙 1개를 첫 비트에서 시각적으로 보여 준다(설명 대사로 대체하지 않는다). | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-genre.historical.D03 | story.trope_beat | 대사 어투는 한 가지 사극체를 정하고 현대어 표현(예: 스트레스·멘붕)을 쓰지 않는다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-genre.horror.D06 | story.reveal_timing | 괴이는 부분만 보여 주고 전체 노출은 마지막 비트로 미룬다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-genre.mystery.D01 | story.trope_beat | 단서는 대사 설명 대신 화면 구석 인서트·시선 멈춤으로 최소 2회 선행 배치한다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-genre.romance.D04 | story.trope_beat | 접근→어긋남→접촉 순으로 감정 비트를 쌓고 첫 접촉은 시각적 인서트(손·시선)로 처리한다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-genre.sf.D02 | story.reveal_timing | 세계 설정은 설명 대사로 한 번에 주지 않고 인물이 규칙에 부딪히는 사건으로 나눠 보여 준다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-genre.thriller.D01 | story.reveal_timing | 관객이 인물보다 한 가지 더 알도록 정보 비대칭을 유지하고 공개는 마지막 비트로 미룬다. | 관행 기반(공개 연출 상식) | SRC-MCKEE-STORY | 단서·재해석 = 기대와 결과의 간극 | Y |
| GDC-length_class.clip.D01 | structure.beat_density | 비트는 1개다. 설정·소개 컷을 두지 않고 감정 한 번으로 끝낸다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-length_class.feature.D01 | structure.act_structure | 3막 구조와 핵심 전환점(1막 끝·중간·2막 끝)을 비트시트에 명시한다. | 관행 기반(공개 연출 상식) | SRC-YORK-WOODS, SRC-FIELD-SCREENPLAY | 3막 구조 | Y |
| GDC-length_class.feature.D02 | structure.rehook | 10분 단위로 재훅 지점을 표로 관리한다 [I]. | 관행 기반(공개 연출 상식) | SRC-DES17 | 재훅 배치(DES-17) | Y |
| GDC-length_class.long_ep.D01 | structure.rehook | 막 사이마다 재훅(질문·반전)을 두고 중간 전환을 약 40~50% 지점에 둔다. | 관행 기반(공개 연출 상식) | SRC-DES17 | 재훅 배치(DES-17) | Y |
| GDC-length_class.long_ep.D02 | structure.subplot | B플롯 1개로 감정 완급을 만든다. | 관행 기반(공개 연출 상식) | SRC-TRUBY-ANATOMY | 서브플롯 | Y |
| GDC-length_class.micro_ep.D01 | structure.beat_density | 한 회에 사건 1개와 감정 1단계만 다룬다. 서브플롯을 넣지 않는다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-length_class.micro_ep.D02 | structure.cliffhanger_end | 매 회 마지막은 다음 회로 이어지는 미해결 질문이나 폭로로 끝낸다. | 나무위키 「숏폼 드라마」: 짧은 분량 안에 다음 회차 연속 재생을 유도하 | SRC-DES17 | 회차 끝 새 질문(DES-17) | Y |
| GDC-length_class.micro_ep.D03 | story.cast_size | 등장인물은 3~4명 이내로 제한한다(회차 길이상 인물 소개 비용을 줄인다). | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-length_class.short_ep.D01 | structure.beat_density | 발단-전개-전환-결말 4~5비트로 압축하고 중간 전환을 중반부(약 40~50%)에 둔다 [I]. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-length_class.short_ep.D02 | structure.cliffhanger_end | 연재 회차라면 마지막 30초에 다음 회 질문을 남긴다. | 관행 기반(공개 연출 상식) | SRC-DES17 | 회차 끝 새 질문(DES-17) | Y |
| GDC-platform.ig_reels.D01 | hook.first_second | 첫 2~3초 안에 시선을 붙잡는 시각 훅(인물·색·동작)을 둔다. | 관행 기반(공개 연출 상식) | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-platform.tiktok.D01 | hook.first_second | 첫 2초 안에 갈등·감정이 보이는 얼굴 또는 충격 대사로 시작한다. 장소·인물 소개로 시작하지 않는다. | 관행 기반(공개 연출 상식) | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-platform.tiktok.D06 | platform.loop | 마지막 컷이 첫 컷으로 자연스럽게 이어지게 해 반복 재생을 유도한다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-platform.youtube_longform.D01 | hook.first_second | 첫 30초 안에 영상이 다룰 질문·갈등과 시청 이유를 제시한다. | 관행 기반(공개 연출 상식) | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-platform.youtube_longform.D02 | structure.rehook | 2~3분 간격으로 새 질문·반전·감정 전환을 넣어 이탈 구간을 만들지 않는다 [I]. | 관행 기반(공개 연출 상식) | SRC-DES17 | 재훅 배치(DES-17) | Y |
| GDC-platform.youtube_shorts.D01 | hook.first_second | 첫 3초 안에 영상이 약속하는 갈등·질문·충격을 제시한다. | 관행 기반(공개 연출 상식) | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-platform.youtube_shorts.D05 | platform.length_cap | 길이는 3분 이내로 설계한다(상한은 수집 시 재확인). 초과하면 회차로 나눈다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-platform.youtube_shorts.D06 | platform.loop | 첫 컷과 마지막 컷을 이어 반복 재생을 유도한다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-romance_concept.contract_marriage.D02 | story.trope_beat | 규칙 위반의 순간을 감정 비트의 전환점으로 둔다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-romance_concept.office_romance.D03 | story.trope_beat | 비밀 유지의 긴장을 제3자 시선 컷(동료의 눈치)으로 쌓는다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-romance_concept.romance_fantasy.D04 | story.trope_beat | 여주의 목표(자각)를 첫 비트에, 남주의 정체·집착은 후반 공개로 배치한다. | GDC-genre.romance.D04; DES-66; DES-31 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-romance_concept.romance_fantasy.D13 | story.reveal_timing | 0–3초 훅에 감정 균열·신분 위협을 두고 reveal/turn/button 비트를 구분한다. 리빌 70–8… | DES-66; DES-31; GDC-romance_concept.romance_fantasy.D04; GDC-reference_pattern.ai_awarded_short_c | POS-rofan-reveal, SRC-MCKEE-STORY | 70–85% 리빌(창작 가설); 복선 = 심기와 회수 | Y |
| GDC-seedpack.D_joseon.D16 | story.trope_beat | 신분 차이 | 기존 규칙 팩 D_joseon 승계(concept-rules.yaml) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_joseon.D17 | story.trope_beat | 궁중 음모 | 기존 규칙 팩 D_joseon 승계(concept-rules.yaml) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_k_drama.D05 | story.trope_beat | 관계의 비밀 | 기존 규칙 팩 D_k_drama 승계(concept-rules.yaml) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_k_drama.D06 | story.trope_beat | 엔딩 직전 반전 훅 | 기존 규칙 팩 D_k_drama 승계(concept-rules.yaml) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_kr_makjang.D06 | story.trope_beat | 출생의 비밀 | 기존 규칙 팩 D_kr_makjang 승계(concept-rules.ya | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_kr_makjang.D07 | story.trope_beat | 재벌가 갈등 | 기존 규칙 팩 D_kr_makjang 승계(concept-rules.ya | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_kr_makjang.D08 | story.trope_beat | 복수 | 기존 규칙 팩 D_kr_makjang 승계(concept-rules.ya | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_kr_melo_1990s.D17 | story.trope_beat | 엇갈림(연락이 닿지 않음) | 기존 규칙 팩 D_kr_melo_1990s 승계(concept-rules | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_kr_melo_1990s.D18 | story.trope_beat | 말하지 못한 진심 | 기존 규칙 팩 D_kr_melo_1990s 승계(concept-rules | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_nordic_noir.D04 | story.trope_beat | 숨겨진 과거 | 기존 규칙 팩 D_nordic_noir 승계(concept-rules.y | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-seedpack.D_nordic_noir.D05 | story.trope_beat | 공동체의 침묵 | 기존 규칙 팩 D_nordic_noir 승계(concept-rules.y | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-style_era.y2000s_kdrama_look.D04 | story.trope_beat | 삼각관계·출생의 비밀 같은 당시 서사 관습을 변주해 쓴다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.analog_horror.D01 | structure.act_structure | 정상적인 1990년대 공공·안전·어린이 교육 영상으로 위장해 시작한 뒤 미묘한 텍스트 변조와 언캐니 존재 침… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.animal_rescue_reunion.D01 | structure.act_structure | 유기/고립 → 작은 접촉 → 신뢰 형성 → 재회 또는 회복 → 정서적 여운의 비트를 유지한다. | REF-SNS-ANIMAL-001: 동물 구조·재회형 마이크로드라마 관측 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.animal_soap_drama.D02 | story.trope_beat | 무시·빈곤(0~10초) → 고된 노동/성공(10~35초) → 부자 역전 복수(35~60초)의 직관적 비주얼 … | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.anti_ad_pov.D01 | story.anti_ad_truth | 실존 기업·매장·일반인을 동의 없이 AI로 사칭해 진짜 UGC인 척 위장하지 않는다(명시적 브랜드 공정 시연… | DES-04 R8 권리·신뢰 리스크 및 BMK-POV-01 반AI 진정성 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.anti_ad_pov.D02 | story.anti_ad_truth | 첫 10초에 브랜드 로고·슬로건·구매 권유를 넣지 말고, 제품이나 공정이 실제로 작동하는 1인칭 물리 동작으… | BMK-POV-01 코퍼스 (연예인 광고 대비 우월성 73건·좋아요 26 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.anti_ad_pov.D04 | structure.cliffhanger_end | 마지막 컷에 "지금 구매하세요" 대신 작업 이어가기·개선 요청·메뉴/옵션 질문을 남기는 열린 여백으로 댓글 … | BMK-POV-01 코퍼스 (14:40 열린 결말, 4단계 구매 담론 1 | SRC-DES17 | 회차 끝 새 질문(DES-17) | Y |
| GDC-subgenre.ceo_romance.D02 | story.trope_beat | 신분·자본의 비대칭이 드러나는 순간을 첫 3분(숏폼이면 첫 회) 안에 보여 준다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.competence_pov.D01 | hook.first_second | 첫 3초 인사·배경 설명을 생략하고 주문이나 작업이 이미 밀린 1인칭 양손 액션 한복판에서 바로 시작한다. | BMK-POV-01 코퍼스 (0:00-0:07 무서론 진입, 795만 뷰 | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-subgenre.competence_pov.D04 | story.easter_egg | 자막으로 자랑하지 않고 화면 동작으로만 스치는 프로 디테일(MCE) 최소 1~2개와 0.5~2초 인간적 멈칫… | BMK-POV-01 코퍼스 (4:12 위생 디테일, 9:02 3초 뇌정지 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.counterfactual_life_sim.D01 | structure.act_structure | 후회 가정 hook → 원래 선택의 비용 → 다른 선택의 시뮬레이션 → 예상 못 한 대가 → 현재 삶 재평가… | REF-SNS-COUNTERFACTUAL-001: 반사실적 인생 시뮬레이 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.counterfactual_life_sim.D02 | story.historical_fact_guard | 실제 인물·연도·재산·직업을 다룰 때 허구 시뮬레이션과 사실을 구분하고 숫자의 내부 일관성을 유지한다. | REF-SNS-COUNTERFACTUAL-001: 반사실적 인생 시뮬레이 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.eas_scenario.D01 | fact.disclaimer | 실제 국가 재난방송으로 오인되지 않도록 오프닝 또는 하단에 '픽션/가상 시나리오' 표기를 명시하고 실제 긴급… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.eas_scenario.D02 | structure.act_structure | 평범한 방송 절단 → 단계별 사태 악화 브리핑(정보 카드 4~7초) → 현장 CCTV/속보 삽입 → 대피 불… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.epistolary_film.D01 | structure.act_structure | 날짜·기록 번호('Day 1'→'Day 14'→'마지막 기록')를 서사 닻으로 삼아 화자의 내면 변화와 파편… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.fairy_tale.D01 | story.trope_beat | 신화·전래·동화 서사는 상징 오브제(날개·거울·씨앗 등)를 초반 3초에 제시하고 욕망·금기 위반·결과의 단일… | genre-master-catalog.xlsx C02 그림동화·신화·옛이 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.faith_bible_shorts.D01 | story.historical_fact_guard | 성경 본문과 장·절 근거를 확인하고 신학적 왜곡·자극적 공포 과장을 배제하며, 한국 그림책 비네트형 또는 글… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.folklore_storybook.D01 | story.reveal_timing | 전래·신화 원전의 상징 오브제를 초반에 제시하고 80~90% 지점의 교훈·정체 공개로 완결하며, 출처별 이본… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | POS-delayed-title | 80~90% 지연 공개 | Y |
| GDC-subgenre.hidden_identity.D01 | story.reveal_timing | 수모 → 공개 → 응징 3단으로 설계하고 공개 직전에 반응 컷을 누적한다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.historical_biography.D01 | story.reveal_timing | 전체 러닝타임 80~90% 지점까지 핵심 작품·업적 명칭(제목)을 보류하는 지연 공개 구조로 설계하고, 연도… | BMK-HIST-01 코퍼스 (DgcZdthiKGN 53s 지연 제목 공 | POS-delayed-title | 80~90% 지연 공개 | Y |
| GDC-subgenre.historical_biography.D02 | story.historical_fact_guard | 전승·추정 사료는 "~전해집니다 / ~했다고 하고" 어미로 단정과 분리하고, 대사(예: 한글 기록)와 화면 … | BMK-HIST-01 코퍼스 및 DES-33 역사 고증 일관성 규칙 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.mockumentary.D01 | structure.act_structure | 진지한 인터뷰 토킹헤드와 황당하거나 섬뜩한 현장 관찰 푸티지의 간극으로 코미디(오피스형) 또는 공포(레이크 … | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.radio_audio_story.D01 | structure.act_structure | 제보 출처와 충격 대사 15초 선공개 → 배경 → 갈등/공포 고조 → 사이다 반격 또는 서늘한 여운 순으로 … | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | SRC-MCKEE-STORY | 고조와 전환 | Y |
| GDC-subgenre.regression.D01 | story.trope_beat | 죽음·실패 직후 같은 장소에서 깨어나는 장면으로 회귀를 시각화한다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.retro_50s_panavision.D01 | hook.first_second | 고전 할리우드 예고편 문법('이 여름, 세상이 뒤집힌다!')으로 현대·기상천외 소재를 극도로 진지하게 과장해… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-subgenre.retro_80s_dark_fantasy.D01 | structure.act_structure | 실재하지 않는 1984년 잃어버린 극장판 판타지의 발굴 클립처럼 몽환적이고 신비로운 세계관 순례 구조로 설계… | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.revenge_betrayal.D01 | story.trope_beat | 가해 장면은 압축해 전체의 20~30% 안에 끝내고, 역전 한 방(정점)은 전체 길이의 60~70% 지점에 … | 관행 기반(공개 연출 상식). 참고 관측(일반화 불가): 쇼츠 사연극 2 | POS-revenge-peak | 60~70% 정점 | Y |
| GDC-subgenre.revenge_betrayal.D02 | story.reveal_timing | 복수는 가해자가 쓴 수단과 같은 종류의 수단(거짓말은 사실 확인, 도용은 기록·증거)으로 갚고, 그 수단의 … | 관행 기반(공개 연출 상식) | SRC-MCKEE-STORY | 복선 = 심기와 회수 | Y |
| GDC-subgenre.revenge_betrayal.D04 | story.trope_beat | 복수는 폭로·증거·합법적 압박으로 하고, 신체 폭력이나 사적 제재 묘사는 피한다. 가해자의 처벌은 암시하되 … | 관행 기반(공개 연출 상식), DES-04 R8 권리·신뢰 리스크 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.science_why_mystery.D01 | hook.first_second | 직관을 깨는 왜/정말/사실은 질문을 첫 문장에 놓고 답을 바로 주지 않는다. | REF-SNS-SCIENCE-001: 과학 why-question 익스플 | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-subgenre.science_why_mystery.D02 | structure.act_structure | 흔한 오해 → 증거 계층 → 실험/사례 → 답 공개 → 더 큰 의미 순으로 정보를 쌓는다. | REF-SNS-SCIENCE-001: 과학 why-question 익스플 | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-subgenre.storytoon_manga.D02 | hook.first_second | 0~3초에 충격 대사나 공감 썰 오프닝을 던지고 1.5~3.0초 간격의 빠른 표정 교체·개그/참교육 전개를 … | genre-master-catalog.xlsx 01_장르_마스터 신규 아 | SRC-DES17 | 첫 컷 갈등·이상 신호(DES-17) | Y |
| GDC-target_orientation.female_oriented.D02 | story.trope_beat | 관계의 진전을 인물의 성취·성장과 연결한다(웹소설 여성향 문법). | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
| GDC-target_orientation.male_oriented.D01 | story.trope_beat | 능력 성장과 성취 순간(사이다 비트)을 회차마다 한 번씩 확실히 보여 준다. | 관행 기반(공개 연출 상식) | - | 맞는 작법 원칙을 찾지 못해 제안 없음 |  |
