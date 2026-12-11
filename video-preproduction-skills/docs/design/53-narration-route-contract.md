# 53 — R-NARRATION 계약

- 문서 ID: `DES-53` · 상태: `draft` (2026-12-11). 진입 조건 요약은 [DES-18](18-genre-profile-and-routing.md) §5 표가 정본이다.

## 목적

내레이션이 서사를 이끄는 영상(설명형·짧은 다큐)에서, **내레이션을 먼저 확정하고 시각을 그 위에 매핑**한다. 영상을 먼저 만들고 나레이션을 얹는 순서는 이 경로가 아니다.

## 진입 조건

- `format ∈ {short_doc, explainer}` 또는 `direction.sound = narration_driven`이며 설명형이다.
- 음악이 서사를 이끌면 `R-MV`가 우선하고, 재료 없는 짜집기면 `R-REMIX-SHORTS`가 우선한다(DES-18 §5.1 우선순위).
- 강조 부서: `story-writer`, `sound-designer`(DES-18 표).

## 필수 산출물

```text
script/narration.md            # 정본 대본 — 타임스탬프 추정이 아니라 확정 텍스트
audio/narration.*              # 녹음/TTS 결과물과 권리 근거(화자·엔진·라이선스)
analysis/narration-timing.json # 문장/구간별 실측 시각(whisper 강제정렬 또는 엔진 타임스탬프)
edit/visual-map.json           # 나레이션 구간 → 시각 소스 매핑(컷별 근거)
```

## 실행 원칙

1. **나레이션 우선**: 대본 확정 → 녹음/TTS → 실측 타이밍 → 시각 매핑 순서를 지킨다. 시각 먼저 만들고 대사를 끼워 맞추지 않는다.
2. **정본 대본 강제정렬**: TTS·ASR의 원문을 자막으로 쓰지 않는다. 정본 대본 텍스트를 실측 타이밍에 매핑한다(`references/remix-shorts-flucto.md` §3.3과 같은 규칙 — 한국어 ASR 오타 0% 원칙).
3. **대사 보호**: `protected_speech_ranges`가 포스트 트림 가드로 작동한다(QA-M20). 대사 구간을 자르는 편집은 명시 승인이 필요하다.
4. **목소리 일관성**: 시리즈·연재면 `check_voice_consistency`로 pilot 대비 F0 편차를 측정한다.
5. **시각 소스 정합성**: 대사 비트와 무관한 스톡을 기계적 등간격으로 나열하지 않는다. 각 컷은 매핑된 나레이션 구간과 의미가 연결되어야 한다.

## 비범위

- 영상 없는 오디오 전용 산출물(팟캐스트·오디오북 단독) — 이 경로는 영상 경로다
- 실시간 더빙·립싱크(그건 `R-DUB-LOCALIZE`)
- 내레이션 없는 무음 시각 서사(`O-SILENT` 오버레이, DES-14)

## 알려진 공백 (draft인 이유)

- 외부 장비 `narration-first-viral-shorts`의 실제 파일 위치·버전이 이 저장소에 핀되지 않았다. 첫 실제 프로젝트에서 확인해 이 문서에 기록한다.
- `analysis/narration-timing.json`의 스키마는 첫 구현 때 확정한다.
