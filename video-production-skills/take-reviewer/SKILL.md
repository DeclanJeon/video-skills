---
name: take-reviewer
description: "Use when assessing a generated take against approved actions, acting, camera, identity, or audio requirements."
disable-model-invocation: true
---
# take-reviewer

## 입력
현재 요구 ID/설계·에셋, 실제 원본과 채택 후보 구간, request fingerprint. [QA 계약](../docs/design/04-qa-handoff.md)을 읽는다.

## 절차
1. 실제 파일·구간을 열어 전구간 재생한다. `audio_path` 모드별로 오디오를 검수한다: `native` 발화/SFX 컷은 `take.has_audio == True` 및 `playback.audio_listened == True`가 필수이며, `separate`·`silent` 컷에서 `take.has_audio == True`(더미 AAC)가 관측되면 `ffmpeg volumedetect`로 실질 무음(`max_volume < -60 dBFS`)과 환각 발화/BGM(`unwanted_audio`/`unwanted_bgm`)을 구분한다. 도구가 없으면 미검증이며 프레임/설명문만으로 운동·청취 PASS를 내지 않는다.
2. 사건·대사/화자·공개·연기·카메라·접촉·얼굴·의상·에셋·음향·문자/워터마크를 요구별로 관찰한다. 기술 probe와 의미 관측은 별도다.
   - **연출적 청취 `sound_performance`(DES-68, `video-preproduction-skills/docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md`):** 프로젝트에 `sonic-dramaturgy-compile/1`(`consumable: true`)이 있고 우선 컷 카드에 `take_acceptance`가 있으면, 기술 청취(실음 유무·unwanted 오디오)와 별도로 그 조건을 컷 ID·사건 순서 기준으로 판정한다. picture lock 후 프리프로덕션 초 단위와 엇갈리는 것은 결함이 아니며, `tolerance_ms` 안의 타이밍 차이는 허용한다. 평가 축: 사건 정확도(소리가 화면 사건과 맞는가), 타이밍(의도된 lead/lag인가), 공간감(장소 크기·잔향이 맞는가), 질감(물리 물성이 맞는가), 호흡(인물의 숨이 감정 상태를 지원하는가), 집중(가장 중요한 소리가 전경에 있는가), 생활감(배경이 장면을 살리는가), 재사용성(네이티브 오디오를 포스트에서 살릴 가치가 있는가). **`post_only` 큐의 부재는 테이크 결함이 아니다** — `take_acceptance`는 생성/네이티브 테이크가 실제로 지배할 수 있는 조건만 평가하고, 최종 믹스 조건(`post_acceptance`)은 sound-editor-mixer의 책임이다. 확인된 `sound_performance` 결함은 `reported_defects`에 적고, `take_acceptance` 필수 조건 실패는 conditional 허용 금지 결함과 동일하게 다룬다. compile이 없거나 `consumable: false`이면 이 루브릭을 적용하지 않는다(기존 기술 청취만).
   - AI 생성 컷은 [리얼리즘 결함 목록](references/realism-defects.md)의 `RLM` 코드로도 판정하고, 해당 코드를 `reported_defects`에 적는다. face/hand 주제 컷의 `rlm_form_break`·`rlm_expression_frozen`·`rlm_expression_mismatch`·`rlm_headroom_cropped`·`rlm_light_flip`은 후반 수정 가능성으로 완화하지 않는다. 같은 코드가 연속 2테이크에서 반복되면 참조 시트·구도·길이 예산 변경을 총괄에 보고한다.
   - **캐릭터 드리프트 7대 원인 진단 & 시각 수리 분기(DES-63 §4.4–4.5):** 얼굴·인물 불일치 결함은 `DRF-01`(프롬프트 의역)·`DRF-02`(조명 급변)·`DRF-03`(극단 각도)·`DRF-04`(의상 드리프트)·`DRF-05`(연령 회귀)·`DRF-06`(특징점 소실)·`DRF-07`(다인 혼합)으로 원인을 태깅하고, `video-postproduction-skills/references/take-repair.md` §5 결정 트리(`REPAIR` / `LOCAL_REPAIR` / `TEMPORAL_FIX` / `REGENERATE`)로 분기한다. 키프레임/앵커가 원인이면 영상 반복 재시도 대신 원인 레이어(`P5`/`P2`)로 역추적하며 동일 컷 재시도는 최대 2회(`max_retry=2`)로 제한한다.
   - 비언어·무성 서사가 핵심인 컷은 **무음 상태로 1회 재생(`silent_narrative_watched`)**해 의도한 물리적 과제·거리 변화·시선·지위 이동이 실제로 읽히는지 확인한다(`DES-14`). 억지 미소·카메라 응시 등 비언어 결함은 실패로 반환한다.
3. playback 파일 해시/구간·검수자·증거, fulfilled ID와 결함 속성/프레임을 적는다. approved 예외는 locator와 대조한다.
4. accepted/conditional/rejected를 제안한다. 결함이 **한 단어 발음·누락·해당 단어 립싱크**로 국한되면 `repair_eligible`로 표시하고 컷 폐기·재생성 권고 전에 테이크 수리 절차(`video-postproduction-skills/references/take-repair.md`)를 먼저 검토한다(구간 확정 → 재료 선택 → 스플라이스 → QA-R). 창 밖 샘플·길이·레벨이 보존되지 않으면 수리 실패이며, 그때만 폐기 사슬로 넘긴다. conditional은 필수 행동/대사/정체성 결함을 숨기지 않고 실제 후반 수정 가능 근거·정책·수령자를 요구하며, **`"voice_drift"`, `"unwanted_bgm"`, `"unwanted_speech"`, `"rlm_expression_mismatch"`, `"rlm_headroom_cropped"`는 conditional 허용 금지 결함**이다. 대사 없는 컷의 허위 발화(웅얼거림·추가 목소리)는 `scripts/check_unwanted_speech.py`(전사 비교)로 전 테이크를 확인하고, 화자별 음색/피치 일관성은 `scripts/check_voice_consistency.py`로 실측 확인한다(Whisper 단어 일치만으로 통과 금지). 자동 폴백 없이 02 §6의 대응 사슬(긍정 서술 재생성 → `separate` 제안 → 사용자 승인 시 무음)을 권고한다. `native` 컷에서 `unwanted_bgm`이 **연속 2회** 발생하면 `separate` 자동 fallback을 트리거하도록 총괄에 보고하고, T3/T4로 `separate`가 되면 기존 온스크린 발화 `native` 테이크는 폐기 후 별도 공급 오디오용 영상으로 재생성을 권고한다. Stage 2 파일럿(`pilot_result`)도 전구간 실청취로 판정한다.
5. 총괄이 현재 fingerprint/CAS와 후보 및 소비한 source의 media/승인 핀·설정 grant를 재검사해 최초 review와 재검수를 반영한다. 실제로 선택한 optional history도 검사하고, 명시적으로 생략한 미소비 optional source와 구별한다. 승인 증거가 바뀌면 원격 성공 이력은 보존하고 채택은 차단한다. 검수 중 입력이 바뀌면 새 유효성 판정이 필요하다. 새 승인으로 재검수하더라도 과거 요청 핀을 덮어쓰지 않는다.

## 제품 식별이 승인 요구인 컷

읽혀야 하는 면과 구간만 승인된 실물 사진에 대조한다. 반사·가림으로 못 읽으면 오자 판정 대신 해당 프레임을 조명·촬영에 반환한다. 선명하지만 다른 글자·용량·크기라면 기대값과 관측값을 짝지어 총괄에 반환한다. 총괄은 기준 자산 자체가 틀렸는지, 올바른 자산이 실제 요청에 결속됐으나 재현이 틀렸는지를 가려 수정자를 배정한다. 노출되지 않는 면까지 새 검사를 만들지 않는다. 기준 사진이 없거나 승인된 프롬프트의 글자 금지와 식별 요구가 충돌하면 미검증/요구 충돌로 반환한다. 금지를 임의 해제하거나 후반 수정 가능으로 간주하지 않는다.

## 납품·완료
Review와 관측 증거·정확한 문제 구간·수정 소유자를 반환한다. 코드의 증거 필드 검사는 실제 시청·청취의 진실성을 인증하지 않는다. 원장 쓰기/외부 재생성은 총괄 권한이다.

**기계 불일치 체크리스트(DES-61, 선택):** 프로젝트에 `04_board/direction/take-expectations-v1.json`이 있으면 `python3 scripts/direction_observe.py --video <테이크>`로 관측을 만들고 `python3 scripts/direction_compare.py compare --expectations … --observations … --cut <컷>`의 `dir_*` 목록을 **시청 전 점검표**로 받는다. 측정기는 얼굴 검출기가 없어 조명 방향은 장면 휘도 기울기 대리 지표이고 표정·군중은 백엔드가 없으면 `unmeasured`다. `dir_*`는 자동으로 `reported_defects`에 쓰지 않으며, 시청으로 확인한 뒤 [매핑 표](references/realism-defects.md)의 RLM 코드로만 승격한다. `dir_unmeasured`와 "불일치 없음"은 합격이 아니다.

**클립 내부 에너지 측정(선택):** 보드가 고에너지로 계획한 컷(빠른 액션·밀집 컷 역할)의 테이크는 `python3 video-production-skills/scripts/measure_clip_energy.py <테이크> --expect high`로 내부 운동 에너지를 잰다. `mismatch: true`(계획은 고에너지인데 정적으로 생성)는 시청 전 점검표에 올리고 시청으로 확인한 뒤에만 결함으로 승격한다 — 측정기가 아니라 시청이 판정한다. 측정 불가는 `unmeasured`이며 합격 근거가 아니다.
