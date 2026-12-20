# 07 — 영상 프롬프트 규격 (프로덕션)

- 문서 ID: `DES-07` · 상태: `draft-r3`
- 소유 스킬: `video-prompt-engineer`
- 입력: `STB` 인덱스, `SHT`/`REF` 이미지, 바이블 전체, `CNT` 레이어, 선택 모델 정보. 출력: `GEN` 묶음 계획, `VPR-nn`, `VPR-nn.map.json`.
- 구조 근거: 사용자 제공 레퍼런스 프롬프트 `REF-PROMPT-01`에서 **구조·패턴만** 가져왔다. 배운 패턴(PP)과 보완 항목(SUP)은 [DES-09](09-reference-prompt-learning.md), 내용을 지운 골격은 EX-01b(`docs/examples/ref-prompt-01/masked-skeleton.md`, 비공개·로컬 전용). 이 문서의 예시는 원작 합성 장면 [EX-02](../examples/synthetic-laundromat-34s/fixture.md)를 쓴다.

## 1. 원칙

1. **프롬프트는 컴파일 결과다.** 새 창작을 하지 않는다. 모든 문장은 인덱스 행이 가리키는 정본에서 온다. 정본에 없는 내용이 필요하면 해당 부서에 `missing_inputs`로 요청한다.
2. **표정은 근육으로, 감정은 목적으로.** 감정 형용사 단독 금지. "분노"가 아니라 "눈썹 내림·미간 골·아래 눈꺼풀 긴장"과 그 감정의 *목적*("동정이 아니라 노동을 인정받으려는 반격")을 함께 쓴다(PP-11, PP-13). FACS AU는 괄호 보조.
3. **시간은 명시적으로.** 모든 대사·표정 변화·카메라 변화는 하위 구간 시간에 묶인다. "점점", "곧" 같은 시간 부사는 구간 안에서만 쓴다.
4. **ID는 사이드카에만.** 프롬프트 본문에 `CHR-01`, `S01-C02` 같은 문자열을 넣지 않는다(화면 글자로 렌더될 수 있고 모델에 의미가 없다).
5. **고정 블록은 문자 단위 동일.** 여러 GEN으로 나눌 때 B1·B3·B4·B6·B7은 GEN마다 같은 문장을 쓴다(정체성·룩 드리프트 방지).

## 2. 영상 프롬프트 템플릿 (8블록)

예시 프롬프트의 구조를 일반화한 순서다. 블록 이름(【…】)은 모델 방언에 맞게 번역하되 순서는 유지한다.

```text
[B1 전역 헤더]
<길이>초, <사실감/장르>, <오디오 방식: 원생 동기 대사 | 무음 | 내레이션>의 <장르> 단편을 생성한다.
화면비 <비율>, <촬영 질감>, <fps 체감>, <그레인>. 이야기는 <시대·지역·장소>에서 벌어진다. <장소 핵심 요소 3–4개>, <빛: 시간대·방향·색온도>.
색은 <팔레트>, <금지 장르감: 현대 물품·광고 느낌 등>.

[B2 연출 의도]
이것은 <피해야 할 연기 양식>이 아니라 <원하는 장면의 본질>이다.
카메라는 <카메라 철학>, 감정은 주로 <연기 수단: 얼굴·호흡·시선·목소리>로 전진한다.

【인물 일관성】                                         ← B3
<인물 A>: <CHR 앵커 문장 원문>. <WRD 상태 문장 원문>. 목소리는 <VOC 서술>.
<인물 B>: …
두 인물은 시종 같은 얼굴·나이·의상·헤어·위치를 유지하며, 얼굴 변화·의상 변화·나이 변화가 없다. 인물은 어떤 실존 배우나 공인도 모방하지 않는다. (물리 음성/발화영상 참조 `REF-CHR-*-voice`/`REF-CHR-*-speech-video` 핀은 사이드카 `voice_references`에 기록한다)

<공간·축·블로킹>                                       ← B4
<위치 관계와 거리>. <180도 축: A 화면 좌, B 화면 우>, 시선은 항상 정확히 맞닿는다.

【샷 n | t0—t1초】                                      ← B5 (샷마다 반복)
<렌즈 mm> <사이즈>, <피사체와 방향>. <배경과 심도>. <카메라 움직임 + 금지 움직임>.
t0—ta초:
  <시작 상태>. <관찰 가능한 얼굴 변화 — 부위별, 순서대로>.
  <몸 변화(작게)>. <감정의 목적 한 줄>.
  표정 보조: AUx <이름>, AUy <이름> …
  <화자>가 말한다, <속도·강도·결>:
  "<대사 원문 — 정본과 문자 단위 동일>"
  <강세 단어>에서 <변화>; <쉼 위치>.
ta—tb초: …
<전환: 하드컷 | 디졸브 | 대사 L컷 — 다음 샷으로 이어지는 소리 명시>

【사운드 디자인】                                       ← B6
<오디오 경로 선언: 대사 언어 원생 생성(native) | 효과음·현장음만 원생 생성(hybrid sfx_native) | 공급 오디오 사용·새 대사 음성 생성 금지(separate)>.
<화자별 목소리와 감정 궤적(native 발화 시)>. <호흡·삼킴·울음 등 비언어음 유지>.
환경음·효과음은 <AMB·SFX 목록>만. 비배경음악(BGM/OST) 생성 금지(no background music/score; 화면 내 `diegetic` 음원 예외 시에만 사물과 `"no background score/BGM"` 병기).

【영상 제한】                                           ← B7
<자막/글자/워터마크/로고 금지>. <인물 추가·장면 전환·의상 변화·얼굴 드리프트 금지>.
<장르 금지: 현대 물품·광고 조명 등>. <연기 금지: 과장·지속 비명·슬로모션 등>.
<비언어 실패 금지(DES-14): 억지 미소·정면 카메라 응시·의도 없는 손 흔들기·과장된 고개 끄덕임 금지>.
<생성 결함 금지: 이상한 치아·입술 붙음·립싱크 어긋남·시선 이탈·부자연스러운 눈물>.

<핵심 요구: 이 장면이 무엇에 관한 것인지 한 문장, 힘이 어디서 나와야 하는지 한 문장>  ← B8
```

### 2.1 블록별 출처 매핑

| 블록 | 정본 | 구현 패턴 ([DES-09 §2](09-reference-prompt-learning.md#2-배울-것--패턴-카탈로그)) | 보완 ([§3](09-reference-prompt-learning.md#3-보완할-것)) | 필수 |
|---|---|---|---|---|
| B1 | `BRF`(길이·플랫폼·비율), `LOOK`, `WLD#palette/#forbidden`, `LOC`, `ENV`, `LGT` | PP-01, PP-02 | SUP-19 | ● |
| B2 | `DNT`(감독 연출 노트: 연기 양식·카메라 철학), 보조로 `CNT` 연기·카메라 레이어 | PP-03, PP-04 | — | ● |
| B3 | `CHR#anchor`, `WRD`, `VOC` | PP-05, PP-06 | SUP-11 | 인물 있을 때 ● |
| B4 | `CTY#axis/#dist`, `LOC#plan` | PP-07 | SUP-04 | 인물 2+ 또는 공간 이동 있을 때 ● |
| B5 | `CNT` 컷 블록(카메라·연기·편집 레이어), `SCR` 대사 원문 | PP-08–PP-20 | SUP-01–04, SUP-10, SUP-12, SUP-13 | ● |
| B6 | `SND`(VOC·AMB·SFX; `MUS`는 `post_only` 제외), 컷별 사운드 레이어 | PP-21, PP-22 | SUP-05, SUP-18 | ● |
| B7 | `WLD#forbidden`, 공통 금지 목록, QA5 재생성 지시 | PP-23, PP-24 | SUP-15 | ● |
| B8 | `SYN` 로그라인, `PLT` 장면 기능 | PP-25 | — | ● |

사이드카(§7)는 SUP-08·SUP-09·SUP-16·SUP-17을, GEN 묶음(§4)은 SUP-06·SUP-09를 맡는다.

**B7 균형 (SUP-15).** 금지 항목은 PP-23의 5묶음마다 핵심만 쓴다. 금지가 B5의 특정 순간에 관한 것이면 그 구간에 긍정 지시로 함께 쓴다(예: "울지 않는다"와 함께 "턱을 굳히고 삼킨다"). 이 균형 규칙의 효과는 아직 가설이며 [DES-09 §6](09-reference-prompt-learning.md#6-패턴-효과-검증-구현-이후)에서 검증한다.

### 2.2 단발 클립 — 상황에 맞춰 줄인다

8초 전후 단일 GEN·무대사 클립은 8블록을 다 채울 필요가 없다. 실측(A/B 2쌍, `omni-1.2-flash`, `REF-FRAMEATLAS-01`)에서 인물 동일성·대사 정확도·컷 삽입·텍스트 오염은 24~44단어판과 333~338단어판이 **무차이**였고, 차이는 두 곳에서만 났다. 그래서 **줄이되 다음 두 줄은 남긴다.**

1. **B2 감정의 목적 1문장.** 이 클립이 무엇에 관한 것인가, 힘이 어디서 나오는가(PP-13). 이 줄이 없으면 결과가 "그럴듯하지만 다른 이야기"가 된다(안 열리는 병을 두고 작은 미소로 끝나 서브텍스트가 뒤집힌 사례).
2. **소품·손 상태 1줄.** 첫 프레임부터 존재하고, 형태·색·위치가 변하지 않으며, 손에서 떠나지 않는다. 이 줄이 없으면 모델이 브리프에 없는 물건을 발명하거나 있는 물건을 사라지게 한다.

나머지는 상황에 맞춘다. 의상·헤어·공간 축(`B3`·`B4`)은 한 줄 또는 "해당 없음 + 사유"로 줄여도 되고, 목소리 상세(`B6`)는 대사가 한 줄이면 전달·억양만 남긴다. 반대로 브랜드·정본이 값을 고정한 작업이면 클립 길이와 무관하게 `B3`·`B6`을 원문 그대로 쓴다. 판단 기준은 **클립 길이가 아니라 값을 고정해야 하는가**다. `L12`는 블록 누락만 막으므로 이 축약은 규격 위반이 아니다.

- 근거: [패턴 원장](../../video-prompt-engineer/references/pattern-ledger.md) §3.5–§3.8(`observed-in-reference`, n=1/형식). 화면 판정은 사람이 한다(§6).

### 2.3 멀티샷 컴파일 프로필 (`prompt_profile: multishot_compact`, DES-43-MULTISHOT)

감사·린트용 정본(`VPR-nn.md`, 8블록)과 모델 제출문(`<VPR-nn>.compiled.txt`)을 분리할 수 있다. 사이드카에 `"prompt_profile": "multishot_compact"`를 지정하면:
1. `prompt_lint.py`는 `L1`(타임라인)·`L2`(대사 원문)·`L7`(자막/글자/워터마크 금지)·`L8`(내부 ID 금지)·`L10`(모델 한도)·`L15`·`L21`(비배경음악 금지)·`L25`/`L28`(참조 계약)을 그대로 강제하되, 장황한 `Axis:`/`Light:`/`Props:` 접두사 검사는 면제한다.
2. `cp2/prompt_compile.py`가 `[B1]`..`[B8]` 마커와 `L25` 메타 문장(`_lang()`은 `prompt_language` 기준)을 제거한 **150~250단어 멀티샷 연출 프롬프트**로 결정론적 컴파일을 수행하고, `generation_manifest.py freeze`가 `compiled_path`와 `compiled_sha256`을 함께 동결한다.

- **15초 이하 멀티샷 원테이크(`r2v`) 우선 (§4)**: 총 길이 ≤ 15초인 다중 샷(2~5샷) 스토리·코미디에서 `mode_reference_caps.r2v.images >= 캐릭터 수`인 모델(`omni-1.2-flash` 등)이 가용하면 8초 `i2v` 4분할 대신 **단일 `r2v` 1 GEN 원테이크**를 우선 선택한다.
- **단일 GEN 멀티샷 Voice-Lock 예외 (§9)**: 재등장 화자 판정은 컷 수가 아니라 **서로 다른 GEN 수 `>= 2`** 기준이다. 단일 GEN 원테이크 안의 다중 샷에서는 `native` 오디오와 `P5B_VOICE` 면제가 허용된다.
- **액션 타임라인·방언 컴파일 ([DES-45](45-action-prompt-compilation-and-slot-dialects.md))**: 액션 시퀀스(`action_timeline`)에서는 `refplan.json`의 `slot_index`(1-based)와 사이드카 `provider_dialect`(`seedance`/`flow_r2v`/`kling`/`generic`)를 통해 `@imageN` 슬롯 매핑과 `MM:SS–MM:SS | BEAT_TITLE` 구조를 컴파일하며, 단일 슬롯 3인 이상 과밀 경고(`L29`) 및 선택적 슬로우모션(`tempo`)과 `B7` 전역 금지 모순(`L20`)을 함께 검사한다.

## 3. 타임라인 블록 규칙

1. **구간 연속.** 한 VPR 안의 샷 구간은 0부터 GEN 길이까지 빈틈·겹침 없이 이어진다. 샷 내부 하위 구간도 샷을 빈틈 없이 덮는다. 시간은 소수 1자리.
2. **GEN 로컬 시간.** 프롬프트 시간은 GEN 시작을 0으로 한다. 전체 타임라인 시간은 사이드카에만.
3. **대사 위치 명시.** 모든 대사는 정확히 하나의 하위 구간에 속한다. 대사가 컷을 넘어가면 "이 문장은 끊기지 않고 다음 샷 t초까지 이어진다"를 **양쪽 샷 모두에** 쓴다.
4. **자극 → 반응 순서.** 청자의 반응은 자극 단어가 발화된 구간 **이후**에 둔다. (예시 결함 F2 참조)
5. **화면 밖 화자.** 화면 밖에서 말하면 "목소리는 화면 <방향>에서 들린다"와 화자를 명시하고, 화면 안 인물이 말하지 않는다고 쓴다.
6. **한 구간 한 전환.** 하위 구간 하나에 감정 전환은 최대 1회(시작 상태 → 끝 상태).
7. **말속도 상한.** 구간 길이 대비 대사 길이가 아래를 넘으면 `prompt_lint` 차단. 값은 패키지 기본값이며 프로젝트에서 실측으로 보정한다(`SND#speech-rate`).

| 언어 | 단위 | 보통 | 격앙(상한) | 차단 |
|---|---|---|---|---|
| 영어 | 단어/초 | ≤3.0 | ≤3.8 | >4.0 |
| 한국어 | 음절/초 | ≤7.0 | ≤8.0 | >8.5 |
| 중국어 | 글자/초 | ≤4.5 | ≤5.5 | >6.0 |
| 일본어 | 모라/초 | ≤7.5 | ≤8.5 | >9.0 |

   격앙 상한을 쓰려면 해당 구간 연기 레이어에 "빠르게/격앙"이 있어야 한다. 쉼·호흡·울음 지시가 있으면 그 시간(기본 0.3초/회)을 빼고 계산한다.
   값의 성격: 패키지 기본 운영값이며 연구 근거를 주장하지 않는다. "보통"은 빠른 대화의 상한이고 일상 회화는 이보다 느리다(영어 약 2.5단어/초). 실제 생성 테이크나 TTS로 잰 값이 있으면 `SND#speech-rate`가 이 표를 덮는다.
8. **표정 비트 밀도.** 하위 구간 ≥1.5초 권장. 1초 미만 구간은 정지 표정 유지나 단일 동작만.
9. **좌우 기준 명시.** 모든 좌·우 지시는 `화면 좌/우`(screen-left/right) 또는 `인물의 좌/우`를 밝힌다. 시선 회피·접근은 상대 위치 기준으로 쓴다("그녀에게서 먼 화면 왼쪽 아래로"). (EX-01 F4·F6)
10. **B6 시간 표현.** 사운드 블록의 시점은 샷·대사·단어 기준("샷 1의 마지막 단어에서")으로 쓰고, "마지막 1초"·"초반" 같은 전역 상대 시간을 쓰지 않는다. (EX-01 F5)
11. **샷별 빛 방향 (SUP-10).** 모든 샷의 카메라 단락에 키 라이트 방향을 화면 기준으로 한 줄 쓴다("주황 림이 화면 왼쪽 깊은 곳에서 왼뺨에"). 리버스 샷에서 같은 광원이 반대편에 오는지 `LGT`와 대조한다.
12. **화자 라벨 (SUP-11).** B3에서 정한 인물 라벨("오빠", "동생")을 B5·B6에서 글자 그대로 쓴다. 라벨 사전은 사이드카 `labels`.
13. **소품·손 상태 (SUP-12).** 하위 구간마다 손과 소품 상태를 한 줄 쓴다. 없으면 "손에 든 것 없음".
14. **강도 곡선 (SUP-13, PP-22).** 연기 레이어의 `intensity`(1–5)를 하위 구간마다 둔다. 프롬프트에는 숫자 대신 강도에 맞는 서술로 옮긴다. 같은 샷의 인접 구간 강도가 모두 같으면 경고.
15. **비언어·지위·프록세믹스 비트 및 AI 약점 우회 (DES-14).** 대사 없는 감정·관계 구간에서는 B4에 거리 변화(접근/후퇴/완충물)를, B5 하위 구간에 물리적 과제(저항 포함), 지위 이동(앉음↔섬, 시선 유지↔회피), 청자 듣는 행동(끄덕임·호흡)을 명시하고, B7에 비언어 실패 금지(`억지 미소·카메라 응시·감정 과장 금지`)를 포함한다. AI 생성의 구조적 약점은 설계로 우회한다: 손은 프레임 밖 또는 사물 접촉 상태, 미세표정은 몽타주·조명·소리 배분, 인물 수 1~2명 고정(`extra people` 금지), 시선 교차는 짧은 비트+컷 분절.
16. **양손 물리 법칙·무발화·무음 4중 선언 (OpenDirector L52/L56).**
    - **양손 물리 법칙 및 대칭 복제 방지 (`L30`)**: 한 손이 소품/폰을 들고 있으면 다른 한 손만 한 번에 한 동작을 수행하며, 한 손에 소품을 쥐고 있다고 적을 때는 **반대쪽 손의 상태(`right hand empty`·`빈손` 등)를 반드시 함께 명시**한다(미명시 시 빈손에 같은 소품이 대칭 복제되는 결함 발생, `L30`).
    - **와이드/풀백 엔딩 컷 잔존 요소 재명시**: 앞선 샷에서 쓰러진 인물이나 바닥·테이블에 놓인 핵심 소품이 있는 경우, `B4` 전역 공간 서술에만 의존하지 말고 **마지막 와이드/풀백 샷의 `Action:`/`Props:` 안에 남아 있어야 할 모든 인물·소품의 위치를 1줄 재명시**한다.
    - **무발화 구간(`Nobody speaks`)**: 대사 사이사이에 짧은 무발화 구간을 명시해 `0.5s` 멈춤(hold)·호흡·듣기 행동이 뭉개지지 않게 보호한다.
    - **화면 밖 화자 억제 (`onscreen: false` / `NAR`)**: 한국어 정본 `"화면 안 인물은 입을 다물고 말하지 않는다. 목소리는 화면 <방향/오프스크린>에서만 들린다"` / 영어 정본 `"On-screen characters keep their mouths closed and do not speak; off-screen voice only from <direction>"`.
    - **무음 4중 `SILENT` 선언**: 사이드카에 명시적으로 `cut_audio_path == "silent"`(또는 `shot.silent_cut: true`)가 지정된 무음 인서트/B-roll 컷은 B1(포맷), B3(캐스트), B5(모든 구간), B7(네거티브)에 4중 무음 선언(한국어/영어 정본 쌍: `"SILENT"` / `"Nobody speaks, no dialogue, no voice, no background music"`, SFX/AMB만 필요한 무발화 컷은 `"Nobody speaks, no dialogue, no voice, no background music; <SFX/AMB> only"`)을 명시해 입 벙긋거림과 환각 음성을 차단한다.
    - **대사 중간 절단 금지 (`split_from`)**: 한 컷을 복수 GEN으로 나눌 때 진행 중인 `Dnnn` 내부에서 자르지 않고, `Nobody speaks` 무발화 틈(`>= 0.3s`) 또는 문장 종결 경계에서만 분할한다.
    - **동일 셋업 통합 생성**: 같은 카메라 위치·프레임의 대화는 컷별로 쪼개지 않고 하나의 셋업(투샷 등)으로 묶어 생성한 뒤 편집에서 교차 배치한다.
17. **시선 3요소·비인간 외형·캐릭터시트 비노출·단샷 과밀 방지 (DES-47 보강).**
    - **시선 3요소**: 각 컷에서 ① 시선 시작점→도착점(눈동자·고개 회전 포함), ② 상대 키·자세에 따른 상/하향 시선 높이, ③ 이동 물체/상대방 추적 여부를 명시한다.
    - **비인간 외형·상대 크기 보존**: 동물·크리처·마스코트는 털 색상/무늬·귀·수염·꼬리·동공과 인물 간 상대적 크기를 고정하며, 압축(`cast_essentials`) 시에도 해당 절을 보존한다.
    - **캐릭터시트 자체 노출 금지**: `attach: character_sheet` 참조는 시트 분할 격자·다중 포즈·이미지 내부 이름표 글자를 영상에 등장시키지 않도록 제외 문구를 명시한다(`prompt_dialects.py` 자동 보강).
    - **단샷 무빙·초단샷 제한**: `<=3.0s` 단샷에는 주 카메라 무빙을 1개 이하로 두고 시작 구도→종료 구도를 명시하며(`VPC02`), 3컷 이상 멀티샷 내 `<1.0s` 초단샷 배치는 누락 위험 경고(`VPC01`) 대상이다.

## 4. GEN 묶음 (컷 → 생성 작업)

| 단계 | 규칙 |
|---|---|
| 1. 모델 한계 확인 | 최대 길이·화면비·원생 오디오·`dialogue_languages`·`voice_reference`·`speech_video_reference`·`native_sfx`·`max_dialogue_s`·`mode_reference_caps`·참조 이미지 수를 [모델 사실 레지스트리](../../model-facts/_schema.md)에서 확인. 선택 엔드포인트의 값·출처·확인일·유효 상태를 사이드카 `model_facts`에 기록. L10의 계획 경고는 QA4 제출 통과로 간주하지 않는다 |
| 2. 묶기 | 컷 경계를 유지한 채 연속 컷을 최대 길이 안에서 묶는다. 같은 장소·같은 축·대사가 이어지는 컷을 우선 같은 GEN에 |
| 3. 쪼개기 | `index.csv`는 반드시 원컷 ID(`Snn-Cnn`)를 유지한다. 한 컷이 최대 길이보다 길어 복수 GEN으로 분할할 때는 무발화 틈(`>= 0.3s`) 또는 문장 경계에서만 나누고(단일 `Dnnn` 중간 절단 금지, `PBG06`), 사이드카 `shots[]`에 **`split_from: "Snn-Cnn"`** (및 구간 인덱스 `C02a/C02b`)을 명시해 `PBG02`/`PBG03` 합산 분리합집합 검증을 받는다 |
| 4. 경계 인계 | GEN n의 끝 상태(`end_state` 5키: 위치·자세·시선·손·소품)를 GEN n+1의 시작 상태 문장으로 명시한다. 접합 관계가 체이닝(`continuous_action`·`angle_change`·`reaction`·`spatial_move`)이면 **직전 채택 테이크의 끝 프레임을 다음 GEN의 시작 참조로 쓰는 것이 기본**이다(`start_source=prev_tail`/`prev_ref`). `panel` 시작은 `join_exception` 사유가 있을 때만 |
| 5. 고정 블록 | B1·B3·B4·B6·B7 문장 해시가 모든 GEN에서 같아야 함 |

예시처럼 30초·4컷을 한 GEN으로 처리할 수 있는 모델이면 GEN 1개, 10초 한계 모델이면 컷 경계 기준 3–4개 GEN이 된다. 컷·대사·표정 비트는 어느 경우에도 바뀌지 않는다.

## 5. 모델 방언과 언어

- **내용**(무엇을)은 위 템플릿으로 모델 중립 작성, **직렬화**(어떤 언어·마커·길이)는 선택 모델에서. v1 `creative-production/references/video-prompt-dialects.json`의 직렬화 패턴(narrative / production-spec / edit-command / interactive)을 재사용한다.
- 프롬프트 언어는 선택 모델 문서나 실측으로 정한다. 사용자가 지정하면 그것을 따른다.
- **대사는 발화 언어 원문 그대로** 따옴표 안에 둔다. 프롬프트가 중국어여도 영어 대사는 영어로(예시와 동일).
- **한/영 정본 문구 쌍:** 무음 4중 선언(`"SILENT"` / `"Nobody speaks, no dialogue, no voice, no background music"`), 화면 밖 화자 억제(`"화면 안 인물은 입을 다물고 말하지 않는다..."` / `"On-screen characters keep their mouths closed and do not speak; off-screen voice only from <direction>"`), BGM 금지 부정 선언(`"배경음악 없음"` / `"no background score/BGM"`).
- 모델별 길이 제한(문자 수)이 있으면 B2·B8부터 압축하고 B3·B5·B7은 압축하지 않는다.

## 6. prompt_lint 규칙

| 규칙 | 검사 | 차단 |
|---|---|---|
| L1 | 샷/하위 구간 시간이 0–GEN 길이를 빈틈·겹침 없이 덮음 | ● |
| L2 | 따옴표 안 대사가 `SCR` 원문과 문자 단위 동일, 누락·추가 없음 | ● |
| L3 | 말속도 상한(§3.7) | ● |
| L4 | 모든 대사에 화자, 화면 안/밖 표시 (`onscreen: false` 시 한/영 억제 문구 포함) | ● |
| L5 | B1·B3·B4·B6·B7 해시가 같은 프로젝트의 모든 VPR에서 동일 (`hybrid`/명시적 `cut_audio_path: "silent"` 혼재 시 B6 및 4중 `SILENT` 선언 블록 분기/면제) | ● |
| L6 | 축 서술(좌/우)이 `CTY#axis`와 일치 | ● |
| L7 | B7에 자막/글자/워터마크 금지 포함 | ● |
| L8 | 본문에 내부 ID 패턴(`[A-Z]{2,4}-\d`) 없음 | ● |
| L9 | 반응 지시가 자극 대사 구간보다 앞서지 않음 (사이드카의 `stimulus` 링크로 검사) | ● |
| L10 | GEN 길이·화면비가 `model_facts` 범위 안 (TTL=`ttl_days` 기본 30일, `audio_path: native` 시 `native_audio`·`dialogue_languages` verified) | ● (UNVERIFIED면 경고, exit 3) |
| L11 | 감정 형용사만 있고 관찰 서술이 없는 구간 없음 | ○ |
| L12 | 블록 B1–B8 모두 존재(해당 없음은 사유 문장) | ● |
| L13 | 좌/우 단어에 기준(화면/인물) 표기 누락 (규칙 9) | ○ |
| L14 | B6에 전역 상대 시간 표현(마지막/처음 N초, 초반/후반 등) (규칙 10) | ○ |
| L15 | `separate` 또는 `hybrid` `sfx_native`에서 B6 대사 원생 생성 차단 + 사이드카 명시적 `cut_audio_path: "silent"`(`silent_cut: true`) 컷에 4중 `SILENT` 필수 (§9) | ● |
| L16 | 한 샷의 하위 구간 `intensity`가 모두 같음 (규칙 14) | ○ |
| L17 | 샷 카메라 단락에 화면 기준 빛 방향 문장 없음 (규칙 11) | ○ |
| L18 | B5·B6의 화자 라벨이 사이드카 `labels`에 없음 (규칙 12) | ● |
| L19 | 하위 구간에 손·소품 상태 문장 없음 (규칙 13) | ○ |
| L20 | 본문(B1–B6)이 B7 금지와 모순 (예: 글자 금지인데 읽히는 글자를 묘사). 금지어 범주 사전과 본문 명사구 대조 | ● |
| L21 | 전 경로(`native`·`separate`·`hybrid`) B1–B8에 비배경음악(BGM/OST) 생성 지시 차단 (`no music`/`no score`/`무음악` 부정 선언 전처리 및 사이드카 `diegetic_music` + `"no background score/BGM"` 면제) | ● |
| L22 | `audio_path in ('native','hybrid')` + 대사 존재 + `voice_references` 활성 시 화자별 음성 참조 누락·SHA-256 불일치 차단; `overlap` 다중 화자는 `speakers: list[str]` 또는 `separate` 요구 | ● |
| L23 | 대사 없는 `native` 컷의 B5가 부정형 음성 억제 문구("nobody speaks", "no voices")만 쓰고 소리 원인(빗소리·발소리·식기 등) 서술이 없음 — 부정 지시는 허위 발화를 키운다(관측). 무음 컷·대사 컷은 면제 | ○ (경고) |
| L24 | B5 `Action:` 줄이 1–2단어 조각(각본의 시간 표지 등) — 관찰 가능한 행동이 없음 | ○ (경고) |
| L25 | 참조마다 `imports`(가져올 것)·`excludes`(복사 금지)가 모두 비어 있지 않고 겹치지 않으며, 렌더된 두 문장이 B2에 문자 단위로 존재. 평문 문자열 참조(legacy)는 `unverified`로 남김(통과 아님) | ● (legacy는 UNVERIFIED) |
| L26 | 같은 참조가 `audio: strip`으로 붙었는데 `voice_references`의 음성 근거로도 쓰임(오디오를 뺀 참조로 목소리를 따라가라는 모순) | ● |
| L27 | `mode: video_extend`인데 `loop_ban: true`가 없거나 `prev_tail_video` 참조의 `window.from_tail_s < 3.0` | ● |
| L28 | 참조 `role`·`imports`·`excludes`·`attach`·`audio`가 통제 어휘 밖의 문자열(자유 텍스트 재유입) | ● |
| L29 | 단일 `identity_ref`/`character_sheet` 참조 슬롯에 3인 이상 결속(`cast_count > 2` 또는 `characters` > 2) — 인원 소실·속성 혼입 위험 ([DES-45](45-action-prompt-compilation-and-slot-dialects.md)) | ○ (경고) |
| L30 | `B5`에서 한 손(왼손/오른손)으로 소품을 들고 있다고 적으면서 반대쪽 손 상태(빈손·다른 손·양손 등)를 누락 — 양손 대칭 소품 복제 위험 ([DES-45](45-action-prompt-compilation-and-slot-dialects.md)) | ○ (경고) |

### 참조 역할 계약 (L25–L28)

붙인 참조마다 **가져올 것**과 **복사하지 않을 것**을 모두 써야 한다. `excludes`가 빈 참조는 연속성을 맞추려다 의상·배경·재질까지 끌고 오는 과적용을 부른다.

| 필드 | 값 | 필수 |
|---|---|---|
| `ref` | 참조 자산 ID (사이드카 전용, 프롬프트에 쓰지 않는다) | ● |
| `label` | 프롬프트에서 이 참조를 부르는 **사람이 읽는 이름**(예: `the front reference photo of the man`). 내부 ID처럼 보이면 안 되고(L8과 같은 패턴) 참조끼리 유일해야 하며 비어 있으면 안 된다(L25). `ref`가 `REF-CHR-01-front`처럼 ID 형식이면 **필수**다 — 없으면 B2 문장에 ID가 들어가 L8이 막는다 | ID 형식 `ref`면 ● |
| `role` | `identity_ref` · `start_continuity` · `camera_motion` · `location_ref` · `motion_ref` · `prop_state` · `style_ref` | ● |
| `imports` | `identity` · `face` · `costume` · `material` · `pose` · `gaze` · `action` · `camera_motion` · `lighting` · `background` · `color` · `prop_state` · `audio_voice` · `text` | ● (비어 있으면 차단) |
| `excludes` | 위와 같은 어휘 | ● (비어 있으면 차단, `imports`와 교집합 불가) |
| `attach` | `panel` · `prev_tail` · `prev_tail_video` · `prev_ref` · `character_sheet` · `location_sheet` · `motion_ref` | ○ |
| `window.from_tail_s` | 초. `prev_tail_video`면 3.0 이상 | `prev_tail_video`일 때 ● |
| `audio` | `keep` · `strip`. 참조의 음성을 쓰지 않을 때 `strip` | ○ |

**문장은 생성한다, 쓰지 않는다.** `cp2.references.render_reference_statements(refs, lang)`가 만든 문장을 B2(연출 의도)에 그대로 붙인다. B2는 고정 해시 블록이 아니므로 GEN마다 다른 참조 구성도 허용된다. B4는 공간·축 블록이므로 참조 문장을 넣지 않는다. 문장은 `ref`(ID)가 아니라 `label`을 쓰므로 프롬프트에 ID가 들어가지 않는다. (이전 판의 예시 문장은 ID를 그대로 써서 L25와 L8을 동시에 만족할 수 없었다 — 전체 체인 리허설에서 발견, 2026-12-05.)

```
the front reference photo of the man은 face에만 쓰고 costume, background는 복사하지 않는다.
직전 컷의 마지막 4.0초를 이어받되 같은 동작을 반복하지 않는다. 원본 오디오는 쓰지 않는다.
```

**평문 문자열 참조**(`"references": ["REF-…"]`)는 지금도 통과하지만 `L25 unverified`로 남는다. 삭제된 규칙이 아니라 **아직 선언하지 않은 상태**로 보고되므로, 제출 게이트에서 통과로 세지 않는다.

**확장 모드.** 직전 컷의 마지막 구간을 영상 참조로 넘길 때 끝 프레임 1장(`prev_tail`)으로는 카메라 속도·동작 관성이 넘어가지 않는다. `attach: prev_tail_video` + `window.from_tail_s >= 3.0` + `audio: strip` + 사이드카 `loop_ban: true`, 그리고 프롬프트에 "같은 동작을 반복하지 않는다"·"원본 오디오는 쓰지 않는다" 문장을 넣는다(L27).

## 7. 사이드카 (`VPR-nn.map.json`)

```json
{
  "id": "VPR-02", "version": 1, "gen": "GEN-02",
  "audio_path": "hybrid", "hybrid_strategy": "cut_level",
  "global_offset_s": 22.0, "duration_s": 12.0,
  "model": "<선택 모델>", "model_facts": {"max_duration_s": 30, "native_audio": "UNVERIFIED", "aspect": "9:16"},
  "prompt_language": "ko", "dialogue_language": "ko",
  "labels": {"CHR-01": "오빠", "CHR-02": "동생", "NAR": "내레이터"},
  "voice_references": {
    "CHR-02": {"kind": "voice_sample", "ref": "REF-CHR-02-voice@v1", "sha256": "<64-hex>"},
    "NAR": {"kind": "voice_sample", "ref": "REF-NAR-voice@v1", "sha256": "<64-hex>"}
  },
  "diegetic_music": [],
  "fixed_block_hash": {"B1": "…", "B3": "…", "B4": "…", "B6": "…", "B7": "…"},
  "shots": [
    {"cut": "S01-C03", "split_from": "S01-C03", "cut_audio_path": "native", "has_speech": true, "t": [0.0, 9.0], "camera": "CAM-01@v1", "lighting": "LGT-01@v1",
     "segments": [
       {"seg": "S01-C03.b2", "t": [1.0, 5.0], "dialogue": ["D009"], "speaker": "CHR-02", "onscreen": false, "intensity": 3},
       {"seg": "S01-C03.b3", "t": [5.0, 9.0], "dialogue": ["D010"], "speaker": "CHR-02", "onscreen": false, "intensity": 4,
        "reaction_to": {"dialogue": "D009", "word": "세탁소 아줌마"}, "props": "손에 든 것 없음"}]},
    {"cut": "S01-C04", "cut_audio_path": "native", "has_speech": true, "t": [9.0, 12.0], "camera": "CAM-03@v1", "end_hold_s": 1.2,
     "segments": [{"seg": "S01-C04.b1", "t": [9.0, 12.0], "dialogue": ["D011"], "speaker": "CHR-02", "onscreen": true, "intensity": 5}]}
  ],
  "sources": {"B1": ["BRF@v1", "LOOK-01@v1", "WLD@v1"], "B3": ["CHR-01@v1#anchor", "WRD-01a@v1", "VOC-01@v1", "CHR-02@v1#anchor", "WRD-02a@v1", "VOC-02@v1"]},
  "references": [
    {"ref": "REF-CHR-01-front", "role": "identity_ref", "imports": ["face"], "excludes": ["costume", "background"]},
    {"ref": "C01", "role": "start_continuity", "attach": "prev_tail_video", "audio": "strip",
     "window": {"from_tail_s": 4.0}, "imports": ["camera_motion"], "excludes": ["face", "costume"]}
  ],
  "patterns": ["PP-08", "PP-10", "PP-12", "PP-14", "PP-17", "PP-18", "PP-19", "PP-20"]
}
```

## 8. 재생성

QA5가 테이크 결함을 블록 단위로 지시한다(예: "B5 샷 2 .b4 손을 드는 동작이 과장됨 → 팔꿈치는 계산대에 붙인 채 손등만 든다"). `video-prompt-engineer`는 지목된 블록만 고치고 `VPR` 버전을 올린다. 고정 블록을 고치면 모든 GEN이 stale이 되므로 감독 판정(`RUL`)이 필요하다.

## 9. 오디오 경로 분기

`index-header.json`의 `audio_path`(`native` | `separate` | `hybrid`, `hybrid` 시 `hybrid_strategy`: `sfx_native` | `cut_level`)는 `sound-designer`가 P2에서 `native` 우선을 기본 목표로 제안하고 감독이 `model_facts` 확인 후 확정한다. **원본 레퍼런스 음성 리소스를 제공하지 않은 경우에는 영상 모델 `native` 사운드를 기본 사용하며, 음성에 대한 모든 fallback도 영상 모델 `native`로 진행한다.** 반대로 참조할 레퍼런스 음성을 클론해야 하면 **Fish Audio 1순위**로 **프리프로덕션(`P5B_VOICE`, QA4 이전)에서 완료**해 `voice_references`로 결속한다. 드라마·연기가 필요 없는 **나레이션**은 프리에서 구간·목소리·출처만 확정하고(`Typecast` 기본, 캐릭터 보이스 유지 시 `Fish Audio` 클론) 실제 생성·합성은 포스트프로덕션에서 실행한다. 오디오 없는 컷(`cut_audio_path: silent`)은 사용자 요청·각본이 의도한 침묵·폴백 소진 후 사용자 승인 중 하나의 근거가 있어야 하며 에이전트 판단만으로 정하지 않는다([production 02 §6](../../../video-production-skills/docs/design/02-reference-continuity.md)). 대사 없는 컷의 허위 발화는 부정 지시가 아니라 소리 원인을 긍정 서술하고 재생성해 푼다. 다중 클립 이음새 사운드 튐 보정과 BGM/OST(`MUS`)는 전 경로에서 포스트프로덕션 전담이며 영상·이미지·영상단계 오디오 프롬프트에 넣지 않는다(L21).

| 경로 | `hybrid_strategy` | 조건 | 순서 | B6 내용 |
|---|---|---|---|---|
| `native` | — | `native_audio` & `dialogue_languages` verified + **2단계 보이스 락 충족**(`model_facts.voice_reference.custom_audio_clone=true` 또는 재등장 다중 컷 화자 `>=2`컷 파일럿 `F0` 편차 `<= 25–30Hz` PASS) | VPR 하나에 대사·비언어음·SFX·현장 AMB 동시 설계 + `voice_references` 결속 (`L22`) | 화자별 목소리·감정 태그(`emotion_tag`)·표정 행동(`facial_action`, 긴장/공포 씬 미소 금지)·비언어음·AMB·SFX만, BGM 금지 선언 (`L21`) |
| `hybrid` | `sfx_native` / `cut_level` | `sfx_native`: `native_sfx`만 verified 또는 **재등장 화자(`>=2`컷)에서 `custom_audio_clone=false`일 때 드라마 기본값(`Voice-First Hybrid`: 대사 `separate` + 무대사 `sfx_native`)**; `cut_level`: 컷별 `cut_audio_path` (`native`/`separate`/`silent`) 혼재 | `separate` 컷·대사만 `APR` → `AP-AUD` 승인 후 선행 생성·실측 → 인덱스 보정 → 컷별 `VPR` | `cut_audio_path == "native"`는 원생 대사/SFX, `"separate"`/`sfx_native`는 공급 오디오 선언(`L15`), `"silent"` 컷은 4중 `SILENT`, 전 컷 BGM 금지(`L21`) |
| `separate` | — | `native_audio` 미지원·미확인·만료, 언어 미지원, 파일럿/연속 `unwanted_bgm` 2회 fallback, 또는 사용자 TTS 지정 | ① `sound-designer` `APR-nn`(대사/SFX, `#music` 제외) 작성 → ② `AP-AUD` 승인 후 생성 → ③ 실측 길이로 인덱스 보정 → ④ VPR 작성 | "대사 음성은 공급된 오디오를 쓴다, 새 음성을 만들지 않는다" + 환경음·BGM 금지 선언 (`L15`, `L21`) |

`separate` 및 `hybrid`의 별도 대사에서는 ③의 실측 길이가 정본이다. 추정 시간표와 다르면 조연출이 시간표를 고치고 인덱스를 갱신한 뒤 VPR을 쓴다. `unwanted_bgm`이 연속 2회 발생하면 해당 컷 또는 프로젝트는 `separate`로 자동 fallback한다. **2단계 보이스 락 원칙**: 재등장 화자(`>=2`컷)가 포함된 드라마에서 `custom_audio_clone=false`인 공급자(예: `gflow`)는 `Voice-First Hybrid`(`separate` 고정 음성 + 무대사 `sfx_native`)를 기본으로 삼고, 공급자 보이스 미결속 경고(`character_voice_set_without_reply` 등)가 발생하면 즉시 `BLOCKED`로 멈춘다. 모든 대사 컷은 `emotion_tag`와 `facial_action`(예: 공포/위협 시 미소 금지)을 `IMG`·`VPR` 양쪽에 명시한다.
