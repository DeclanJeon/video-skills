# DES-43 — R-DUB-LOCALIZE 계약

## 목적

권리와 음성 동의가 확인된 기존 영상을 다른 언어로 번역·더빙·로컬라이즈한다. 이 route는 음성 더빙, 발화 타이밍, 번역 검수, loudness QA까지 포함한다. 자막만 요청하면 `R-CAPTION-ONLY`다.

## 진입 조건

- 실재 영상 소스가 있다.
- 더빙, 음성 번역, voice localization, 로컬라이제이션이 명시된다.
- 대상 언어가 명시된다.
- 원본 사용 권리와 화자별 voice consent가 확인된다.

## 필수 계획 필드

```text
localization_plan.source
localization_plan.target_language
localization_plan.rights_confirmed
localization_plan.voice_consent_confirmed
localization_plan.speakers[].consent = explicit
localization_plan.backend.selection = optional_adapter
localization_plan.qa.loudness/timing_alignment/translation_review
```

## backend 정책

Mimvox, VoxCPM 계열, commercial dubbing API는 canonical 필수 의존성이 아니다. 모두 `optional_adapter`로만 선택한다. `omitted` 상태는 omission reason이 필요하며, `approved`가 되기 전 한국어 품질·라이선스·voice consent·타이밍 정렬 benchmark를 통과해야 한다.

## 비범위

- 동의 없는 목소리 복제
- 권리 없는 타인 영상 번역·재배포
- 립싱크 자동 보정의 품질 보장
