# 02 — 참조 그래프와 연속성

## 1. 두 그래프
- **편집 그래프**: 관객이 보는 순서와 인접 관계. 시간 점프·교차편집·회상 허용.
- **생성 DAG**: 실제 선행 채택 결과가 있어야 하는 방향성 의존 관계. 편집상 인접이라는 이유만으로 모든 노드를 직렬화하지 않는다.

예: C01의 캐릭터/공간을 재등장 C04가 계승하고 C03 동작 출구도 필요하면 C01→C04와 C03→C04를 각각 둔다. 필수 참조가 없는 인서트 C02는 준비·승인 조건을 만족하면 병렬 가능하다. 실제 목소리/상태 의존이 있으면 인서트도 독립이 아니다.

필수·선택 edge를 구분한다. 선택 참조가 없더라도 생략 이유·영향·필수 요구 충족을 확인한다. 현재 실행에서 활성화된 생성 참조 그래프는 순환이 없어야 한다. 미래 결과를 요구하는 순환은 제출 전에 검출하고 원본 에셋 또는 먼저 만들 앵커 테이크로 해소하는 안을 제시한다. 필수 참조의 제거·앵커 신규 생성은 자동 승인하지 않는다.

## 2. 기준과 상태
승인된 정체성 원본은 얼굴·고유 표지의 기준, 현재 장면별 에셋 핀은 의상·소품·장소·LOOK의 기준, 채택 테이크는 해당 시간대의 실제 자세·동작·환경 상태의 증거다. 이 세 층은 속성별로 판단한다. 장면에서 승인된 의상 교체를 과거 클립 의상으로 덮어쓰지 않는다.

이전 테이크만 연쇄 참조하지 않는다. 매 테이크를 원본/현재 에셋 핀에도 대조해 누적 드리프트를 찾는다. 자산 원본·현재 설계·선행 결과가 충돌하면 소유자에게 반환한다. 오류가 들어 있는 결과는 성공 이력이라는 이유로 다음 조건에 복제하지 않는다.

## 3. 실제 참조 결속
1. 실제 채택 원본과 사용 구간을 전구간 재생하고 필요한 음향은 청취한다.
2. 미채택 꼬리를 제외한 구간을 쓴다. 파생 참조에는 원본 ID/version/hash, source in/out/FPS 또는 PTS, 변환 버전·출력 해시를 남긴다.
3. 각 참조가 가져올 상태와 제외할 행동/카메라/대사 반복을 적는다. 단순한 “이 영상처럼”은 불충분하다.
4. 현재 모델의 실제 역할·모달리티·개수·길이·오디오 한도(`voice_reference`, `speech_video_reference`, `dialogue_languages`, `mode_reference_caps`)를 확인한다. 외부 전송 권한과 정확한 바이트를 대조한다.
5. native asset/reference ID, role, ready 상태를 확인하고 최종 선택 목록·프롬프트와 결속한다. 업로드됨 ≠ 현재 요청에서 선택됨. **Flow 슬롯 배분 우선순위(`len(bindings) > mode_cap`)**: ① `CHR`/`WRD`/`LOC` 시각 정체성 이미지 앵커 슬롯 최우선 → ② 잔여 슬롯과 `videos` 캡 내에서 주화자 1인 `speech_video_reference` 배정 → ③ 다중 발화·초과분은 화자별 단일 화자 컷 분할, 부화자 오프스크린 처리, 또는 `hybrid`(`hybrid_strategy="cut_level"`, `cut_audio_path="separate"`) fallback(`ContractError("slot_cap", ...)`, `ContractError("voice_ref", ...)`).
6. 동일 `character_id`를 참조하는 모든 클립의 `character_voice_refs`(`voice_sample`/`speech_video`) 핀과 `sha256`은 전 클립 동일해야 하며(`ContractError("reference", ...)`), 미승인 음성 클론과 무단 정지화면+오디오 MP4 래핑 우회는 금지한다. 필요한 video/audio 역할이 없으면 blocked이며 이미지나 텍스트로 조용히 바꾸지 않는다. 지원되는 대안과 차이를 제시하고 필수 계약/권한 변경 승인을 받는다.
7. **필터 폴백 패널 이탈 금지(Filter-Fallback Panel-Drop Ban)**: 공급자 안전 필터(`PUBLIC_ERROR_*` 등)로 스토리보드 패널이 거절되었을 때, 원래 패널을 빼고 `REF-LOC`만으로 조용히 재생성하지 않는다. 반드시 프리 `P5` 패널 재설계·수동 수정으로 회귀하거나 차단(`blocked`)으로 남긴다.
8. **공급자 보이스 미결속 경고 무시 금지(Silent-Ignore Ban)**: `character_voice_set_without_reply` 등 보이스 결속 경고가 반환되면 즉시 `BLOCKED` 처리하고 진행하지 않는다. 재등장 화자(`>= 2`컷)가 있는 드라마에서 `custom_audio_clone=false`인 모델은 `Voice-First Hybrid`(`separate` 대사 + 무대사 `sfx_native`)를 기본으로 한다.

**체이닝 기본값.** 접합 관계가 `continuous_action`, `angle_change`, `reaction`, `spatial_move`(같은 장소·같은 서사 시간에서 이어지는 컷)이면 후행 클립은 선행 클립의 **채택 테이크를 상태 참조로 가진다**: 끝 프레임을 `first_frame`으로 쓰거나(`start_source=prev_tail`), 끝 구간을 상태 참조로 첨부한다(`prev_ref`). 보드 패널로 시작(`panel`)하려면 사유(`JoinPlan.exception`)를 기록해야 하며, 사유와 참조가 모두 없으면 `validate_batch`가 `ContractError("join")`로 차단한다. 효과: 후행 클립은 선행 클립이 채택된 뒤에만 `ready`가 되어 같은 장면은 순차, 서로 다른 장면은 병렬로 생성된다.

**2-GEN `LOC + prev_tail` 2슬롯 체이닝 레시피 (외부 인물 업로드 제한 모델용).** `model_facts.external_face_ref_allowed=false`인 공급자에서 외부 실사 인물 참조가 차단되더라도, 직전 채택 클립이 생성한 와이드/중경 끝 프레임(`prev_tail`, `@image2`)은 환경 플레이트(`LOC`, `@image1`)와 함께 업로드 검수를 통과하며 의상·조명·배치·쓰러진 인물 위치를 안정적으로 승계한다. 단, 이는 **프리 단계에서 `refplan`으로 승인된 체이닝 설계**에만 쓰며, 안전 필터 거절 후 임의로 패널을 빼고 `REF-LOC`만으로 우회하는 7번 금지 규칙과는 구분한다.

비체이닝 관계(`time_elision`, `cross_cut`, `flashback`, `intentional_discontinuity`)와 새 장소·시간 점프는 이전 끝 프레임을 강제하지 않는다. 새 앵글의 구도는 현재 보드, 선행 영상은 관련 상태를 전달한다. first/last frame 입력도 중간 운동이나 정확한 3D 궤적을 보장하지 않으므로 접합 리뷰가 필요하다.

**접합 관계 라벨.** 새 배치는 8종(`continuous_action`, `angle_change`, `reaction`, `spatial_move`, `time_elision`, `cross_cut`, `flashback`, `intentional_discontinuity`)만 쓴다. 이전 프로젝트의 `continuous_scene_cut`, `continuous_subclip`, `hard_cut_scene_transition`은 생산 이력이 있는 배치의 읽기 호환용으로만 허용한다.

## 4. 접합 관계
continuous_action / angle_change / reaction / spatial_move / time_elision / cross_cut / flashback / intentional_discontinuity 중 실제 의도를 명시한다.

각 관계에 앞/뒤 shot·panel·take·구간, 마지막 포함/첫 프레임, 컷아웃/컷인 행동 위상, 유지 속성, 허용 변화와 source locator를 기록한다. 리액션의 극중 인과·시간과 관객에게 보여주는 공개 순서는 분리한다. 승인된 보드가 반응을 먼저 보여주고 원인을 뒤에 공개하면 그대로 보존한다. 승인 없는 인과 역전이나 설계상 공개 순서 위반만 오류로 판정한다. 시간 점프는 상태 변화가 설계에 의해 설명되어야 한다. 화면 좌우와 해부학적 좌우를 구별한다.

## 5. 교체와 stale
채택 테이크나 설계 revision이 바뀌면 소비 lineage로 영향 집합을 계산한다.
- 직접 소비: 해당 입력 결속·검수는 stale. 요청 중이면 취소 지원/권한을 확인하되 임의 재제출하지 않음.
- 후손: 소비한 속성과 의존의 범위로 영향 집합을 지정하고 validity=pending_revalidation으로 둔다. 재판정 전 현재 채택·후속 참조·ready·완료 집계에 사용하지 않는다. 경합 중 도착한 성공 결과도 예외가 아니다.
- 편집상 이웃: 생성 참조가 아니더라도 접합 QA 무효화.
- 전체 연결본·인계물: 포함한 take/range가 바뀌면 다시 제작/검수 필요.
- 무관한 독립 노드는 유지한다.

재검수는 결과 유지/조건부/재생성 필요를 판정한다. 유지 가능하면 현재 입력 및 영향을 검토한 근거와 새 acceptance/range revision을 기록하고, 관련 fingerprint와 QA를 새 결속으로 갱신한다. 과거 요청에 쓰인 핀은 수정하지 않는다. `audio_path`가 T3/T4/연속 2회 `unwanted_bgm` fallback으로 `separate`/`hybrid` 전이되면 기존 온스크린 발화 `native` 테이크는 폐기하고 **별도 공급 오디오를 쓰는** 영상으로 재생성한다(오디오가 사라지는 것이 아니다. 유료 음성은 `AP-AUD` 승인. 오프스크린/입 비노출 컷만 `-an` 재사용; `coverage_source` 변경이 없는 한 `ScopeGrant` 대신 `Authority` 개정으로 추적). stale는 자동 삭제·자동 재생성이 아니다. 과거 결과·실패 기록은 불변으로 보존하고 새 revision에서 유효 판정을 기록한다.

## 6. 오디오 기본 원칙 (네이티브 우선)

사용자가 요구하지 않았고 모델이 native 오디오를 지원하면 **오디오는 영상 안에서 생성한다**(대사·환경음·효과음). 오디오 없는 클립(`cut_audio_path: silent`)은 다음 근거 중 하나가 `Clip.silent_basis`에 있을 때만 허용한다: `user_request`(사용자 요청), `scripted_silence`(각본이 의도한 침묵), `user_approved_fallback`(폴백 사슬 소진 후 사용자 승인). 근거가 없으면 `validate_batch`가 `ContractError("audio")`로 차단한다. 에이전트의 편의나 선호는 근거가 아니다.

**허위 발화(`unwanted_speech`) 대응 사슬 — 무음으로 가기 전에:**
1. **긍정 서술로 바꾼다.** "아무도 말하지 않는다"처럼 부정 지시만 쓰지 않는다(관측: 오히려 웅얼거림 증가). 소리의 원인을 구체적으로 적는다(빗소리, 식기 부딪히는 소리, 발소리).
2. **재생성한다.** 시도 횟수와 결과를 기록한다(기본 상한 3회).
3. **`separate` 경로**(외부 음성·효과음)를 사용자에게 제안한다(`AP-AUD`).
4. 그래도 안 되면 무음을 제안하고 승인을 받는다(`user_approved_fallback`).

`unwanted_speech`는 `voice_drift`·`unwanted_bgm`과 같이 conditional 허용 금지 결함이며, 자동 폴백 전이는 없다(무음화는 승인 사항). 판정 도구: `scripts/check_unwanted_speech.py`(전사 비교, Whisper 선택 의존).
