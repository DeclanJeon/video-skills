# EP11 sonic dramaturgy 실전 파일럿 보고서 (2026-12-17)

DES-68 최초 실전 적용. 대상: `heiress-in-uniform/production/ep11`("She Owned Everyone in That Room", 90초 단일 씬 갈라 클라이맥스, 35컷, hybrid cut_level). 목적은 계약이 실제 craft 판단을 담을 수 있는지, validator가 실전에서 유용한 피드백을 주는지, compile 출력이 다운스트림에서 소비 가능한지 검증하는 것이었다.

## 적용 결과

전 사이클 완주: `draft → sound-designer craft 설계·병합 → validate → confirmed → compile`.

- `compile consumable=True, cuts=17`. validate error 0. 잔여 warning은 SD15(legacy 큐 표, 의도적 유예) 1건.
- 작성 내용: 씬 아크 1개(강약 곡선 12포인트·밀도 곡선·침묵 계획 3구간·음악 dropout 의도 `[75.0, 82.6]`), sonic motif 2개(`SOM-01` 지팡이 — EP11은 inversion: 단 한 번도 타격되지 않고 떨린다, `SOM-02` 다나의 대리석 발걸음), 컷 카드 17개, voice moments 8개.
- `CP2_SONIC_DRAMATURGY=off` byte-identical 확인.

## validator의 실전 유용성 (검증됨)

- **SD02 error**: `pause_after` 앵커가 대사 원문과 불일치 — 즉시 검출.
- **SD08**: D009/D012 VO 라인의 voice moment 누락 지적 — 실제로 중요한 라인("Same marker. Different man.")을 빠뜨린 것을 기계가 잡았다.
- **SD06**: 대사 컷 위 의도적 침묵 3건 — `silence.note`로 예외를 명문화하는 메커니즘이 그대로 작동.
- **SD09**: LOC-15/16에 `## acoustic` 추가를 강제 — 볼룸 물리 음향 정본이 생겼다.

## 파일럿이 잡아낸 결함과 조치

### 수정 완료 (이 라운드)

1. **6열 legacy 큐 표 오염** — EP11의 SND 표는 `required·근거` 열이 추가된 6열인데 `parse_cues`가 EP09 5열 고정 위치로 읽어 `description`이 구간·컷 열로 오염됐다. 프롬프트 절의 큐 묘사가 망가지는 실질 피해. 헤더 라벨 기반 해소로 수정(`9812c93`), 회귀 테스트 2건. `audio_cue_coverage`도 같은 함수를 공유하므로 함께 교정.
2. **`if native` 조건부 표현의 프롬프트 절 누출** — `must_hear` 이벤트는 테이크·포스트용으로 쓰이고 `if native` 조건절은 리뷰 지시인데 generation 절에 그대로 실렸다. 네이티브 테이크는 자기 자신을 조건으로 둘 수 없으므로 모델에는 노이즈다. `_generation_safe_event`가 조건 꼬리를 제거(이 라운드 커밋), EP11 compile 재생성 확인.
3. **attach 시점 문서화** — `direction_compile attach`는 VPR sidecar에 쓰고 GMF가 그 해시를 고정하므로 생성 시작 후 attach는 freeze를 깬다. EP11은 이미 `gen/` 진행 중이라 소급 attach 불가를 확인, video-prompt-engineer SKILL에 규칙 ⑥ 추가. compile의 `take_expectations`·`post_brief`는 테이크 리뷰와 포스트에서 그대로 소비 가능.

### 개선 후보 — 설계 판단 필요 (미반영, 근거 기록)

4. **voice-led 컷의 `sonic_focus` 표현 한계** — 대사가 focus인 컷(선포 C05, 폭탄 C32)은 큐 ID도 아니고 문자 그대로의 `silence`도 아니다. 파일럿에서는 `silence`(침묵 프레임) + `must_hear` 목소리 이벤트 + `voice_moments`로 우회했고 작동은 했다. `voice:Dnnn`을 focus 값으로 여는 스키마 확장은 계약 변경이므로 보류 — 우회 표현의 실전 누적 데이터를 보고 판단.
5. **`acoustic_change` 추론의 오탐 클래스** — LOC-15(홀)↔LOC-16(출구)은 같은 물리 공간의 두 영역인데 location 토글마다 우선 컷으로 추론됐다(C22/C23/C31/C33). 파일럿에서는 얇은 카드로 판단을 명문화해 해소했고, 오히려 C23(케일럽의 불확실한 걸음 vs SOM-02 대비)처럼 카드가 진짜 설계를 담는 경우도 있었다. 추론은 conservative하게 넓게 잡고 사람이 거르는 구조가 계약의 의도이므로 validator 추론은 유지. 향후 LOC acoustic의 `same_space_as` 같은 힌트로 억제하는 안은 후보.

### EP11 프로젝트 측 잔여 작업 (시스템 아님)

6. **SD15**: EP11 큐 표의 canonical 10열 마이그레이션 — EP11 사운드 패스에서 수행.
7. **포스트 완주 검증**: EP11 포스트에서 `post_brief` 소비 + `listening-report-v1.json` 작성 후 `report` 하위커맨드 실행 — DES-68 마지막 미검증 구간.

## craft 판단 기록 (레퍼런스 후보)

파일럿에서 세운 주요 설계 결정 — `sound-designer/references/sonic-dramaturgy.md`의 실전 사례로 가치가 있다:

- **지팡이 motif inversion**: EP09에서 권위의 타격이던 지팡이가 EP11에서는 단 한 번도 울리지 않는다. 카드에 "no cane strike or tap under any circumstance"를 take/post 양쪽 수용 조건으로 박아, 포스트가 습관적으로 타격음을 추가하는 것을 계약으로 막았다.
- **케일럽의 걸음 vs 다나의 걸음**: 같은 대리석을 걷는 두 사람 — 다나는 측정되고 균일하게(SOM-02), 케일럽은 불확실하고 고르지 않게. 대비를 post_notes에 명시.
- **1비트 진공의 룸톤**: C31의 dropout은 mute가 아니라 vacuum — 음악·박수는 절단하되 룸톤은 살려 세계가 계속됨을 증명한다(EP09 양문 레시피 계승).
- **가장 작은 소리가 가장 큰 무게**: 미아 증언 컷의 대사 헤드룸을 믹스 최우선으로 지정.
