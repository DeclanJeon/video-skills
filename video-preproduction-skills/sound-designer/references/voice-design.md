# 캐릭터 보이스 디자인

대상: `VOC-nn`(대사·내레이션 목소리 설계), `CHR-nn#voice-identity`와의 연결. 실제 음성 생성·캐스팅은 이 문서의 범위가 아니다. 유료 TTS·클론·캐스팅(Typecast/Fish 등)은 오케스트레이터가 `AP-AUD` 승인과 `REF-*-rights` 동의 핀을 확인한 별도 실행으로 수행한다.

## 1. 입력과 소유
- `CHR#voice-identity`(character-designer 소유: 음역·질감)를 읽기 전용으로 받는다. 값이 부족하면 CHR 수정 요청을 감독에게 올리고 직접 고치지 않는다.
- sound-designer는 SND에 `VOC-nn`별 **보이스 바이블**을 적는다.

## 2. 보이스 바이블 항목 (VOC-nn마다)

**프로바이더 공용 정규 명세(DES-104):** 대사 화자별 `02_bible/voices/VOC-nn.voice-design.json`(양식: [VOC-voice-design-template.json](../assets/VOC-voice-design-template.json))을 정본으로 두고 `python3 video-preproduction-skills/scripts/voice_design_compiler.py check|compile --project <ROOT> --provider all --write`(`VD01`–`VD04`)로 **ElevenLabs(`creative_design_voice`) · Fish Audio · Typecast · 영상 모델 Native(Seedance/Veo/Kling)** 4종 프로바이더용 입력을 동일 명세에서 컴파일한다. `acting_planner.py`는 이 JSON의 음색·감정 폭을 최우선으로 상속한다.
| 항목 | 내용 |
|---|---|
| 화자 연결 | `CHR-nn`(또는 `NAR`), 언어·방언·연령감·성별 표현 |
| 음역·질감 | 음높이 범위, 숨결/거침/맑음 등 관찰 가능한 질감 (CHR과 모순 금지) |
| 속도·리듬 | 평소 발화 속도(`speech-rate` 측정/추정 근거와 연결), 휴지 습관, 문장 끝 처리 |
| 말버릇·발음 | 반복 어구, 말끝, 고유명 발음, 한국어 호칭·존비어 |
| 감정 폭 | 감정별(평정·긴장·분노·슬픔·기쁨) 음높이·속도·음량 변화의 허용 범위와 **넘으면 안 되는 선** |
| 비언어 발성 | 숨, 웃음, 한숨, 침묵의 사용 규칙(DES-14와 정합) |
| 관계별 변조 | 상대(CHR)별·장소별 톤 변화 |
| 금지 | 실존 인물·특정 성우/배우 모방, 외부 음성 클론 무단 사용, 연령·성별 고정관념 과장 |

## 3. 후보·캐스팅 인계
- 후보 확보는 두 경로뿐: ① 승인된 별도 실행의 TTS/캐스팅(`AP-AUD`) ② 권리가 확인된 음성 참조(`REF-CHR-*-voice`, 등록 순서 `rights → media → review`). 스톡 `VOC`는 [레지스트리](../../../media-source-registry.csv)의 `VOC` 카테고리에서 찾되 개별 권리 확인이 필요하다.
- **레퍼런스 음성 클로닝·나레이션·폴백 기본 규칙:**
  - **레퍼런스 음성 클론 1순위 = Fish Audio**: 영상 모델 참조용 레퍼런스 음성을 클론해야 하면 **Fish Audio(`fish-audio`)**를 1순위로 사용하며, **프리프로덕션(`P5B_VOICE`, QA4 이전)에서 완료**해 영상 모델 `voice_references`로 넘긴다.
  - **나레이션(`NAR`) 기본 = Typecast / 캐릭터 보이스 유지 = Fish Audio**: 드라마·연기가 필요 없는 숏폼/롱폼 나레이션은 **Typecast**가 기본이다(단, 기존 캐릭터 보이스를 그대로 살려야 하면 **Fish Audio** 클론). 프리프로덕션에서 **나레이션 구간·목소리·출처**를 전부 결정하고 실제 나레이션 합성·믹싱은 **포스트프로덕션**에서 실행한다.
  - **참조 미제공 시 `native` 및 모든 음성 fallback**: 별도 레퍼런스 음성 리소스를 제공하지 않은 경우 영상 모델 **`native` 사운드**를 기본 사용하며, 모든 음성 fallback 역시 **영상 모델 `native`**에서 처리한다.
- 음성 데이터셋(Common Voice, LibriVox 등)은 저작권과 별개로 화자 동의·클론 문제가 있으므로 참조 음성으로 쓰기 전에 `*-rights` 동의 핀이 있어야 한다.
- 인계 시 보이스 바이블 + 대표 대사 3개(평정/감정 고점/속삭임 또는 외침)의 시험 대본을 같이 준다.
- **2단계 보이스 락(Voice-Lock)**: 재등장 화자(`>= 2`컷)가 있는 드라마에서 영상 생성 모델의 `custom_audio_clone=false`이면 `native` 단일 의존을 피하고 `Voice-First Hybrid`(`separate` 고정 화자 음성 + 무대사 `sfx_native`)를 기본으로 설계한다. 화자별 목표 `F0` 대역(예: 남성 바리톤 `100–160Hz`, 여성 `180–240Hz`, 아동 `240–320Hz`)을 명시해 후속 `check_voice_consistency.py` 검수 기준으로 삼는다.

## 4. 청취 검수 (캐스팅 후, 사람/에이전트 청취)
1. 일관성: 같은 `VOC`의 다른 컷이 같은 사람으로 들리는가.
2. 감정 폭: 바이블의 허용 범위 안에서 감정이 전달되는가, 과장/평탄화가 없는가.
3. 구별성: 같은 장면의 두 화자가 구별되는가.
4. 가독성: 배경음·BGM 아래에서 대사가 들리는가.
5. 금지 항목 위반 없음. 청취하지 않은 파일은 통과로 적지 않는다.

## 5. TTS 쉼 제어 (나레이션 VOC, 근거: SNS narration-rhythm P1~P3)
- 한국어 TTS 기본 문장 사이 쉼(0.7~1.0s)은 사람 연설 범위(중앙 0.1~0.2s)를 넘어 늘어지게 들린다. 구두점·줄바꿈·말줄임표로는 줄이거나 늘릴 수 없다.
- 나레이션 VOC는 문장별 합성(`--remove-silence-ms 0`, `--prev-text/--next-text`, `--emotion smart`) 후 무음 삽입으로 쉼을 정한다. 도구: story-writer `scripts/narration_pipeline.py`.
- 오프닝·마무리 등 일부 문장만 따로 합성하면 톤이 달라진다(프리셋 normal·문맥 없음). 같은 보이스·같은 `smart`+문맥 옵션으로 합성한다.
- 속도·음높이 조정은 인용 여부와 무관(P1 null)이라 기본값을 쓴다. 음높이 -3은 소리가 깨져 쓰지 않는다.
- 쉼 길이만 측정으로 검증됐다. 감정이 실리는지는 청취로 검수한다.
