# 22 — 보이스·음악·VFX 설계 계약

- 문서 ID: DES-22 · 상태: `review` (원 표기: 계약 반영, 실제 작품 적용 검증 없음(UNVERIFIED))
- 범위: 새 역할·새 ID 접두사·새 원장을 만들지 않고 기존 `CHR`/`SND`(`VOC`/`MUS`)/`VFX`에 설계 항목을 추가한다(DES-11 방식 계승).

## 1. 정본 위치
| 영역 | 정본 | 소유 | 단계 |
|---|---|---|---|
| 캐릭터 보이스 설계 | [voice-design](../../sound-designer/references/voice-design.md) | sound-designer(CHR `#voice-identity`는 읽기 전용 입력) | P2, 청취 검수는 캐스팅 후 |
| 음악 설계 | [music-design](../../sound-designer/references/music-design.md) | sound-designer, `MUS` 전부 `post_only` | P2 설계, 선곡·소싱·믹싱은 포스트 |
| VFX 설계·소싱 | [vfx-design-and-sourcing](../../vfx-supervisor/references/vfx-design-and-sourcing.md), [소스 원장 양식](../../vfx-supervisor/assets/vfx-source-manifest-template.csv) | vfx-supervisor | P3, 합성은 포스트 |
| 라우드니스 수치 | `video-postproduction-skills/sound-editor-mixer/references/loudness-targets.md` | sound-editor-mixer | 포스트 |
| 자료처 탐색 | 루트 `media-source-registry.csv` + `.schema.md` | 공유(사이트 단위, 증명 아님) | 전 단계 |

## 2. 불변 조건
1. `MUS`는 프리에서 `use_stage="post_only"`; 생성 입력·`APR` 금지(IX09).
2. 레지스트리의 사이트 단위 값은 권리 증명이 아니다. 곡·소리·에셋 단위 권리는 각 소스 원장에서 확인한다.
3. 설계 PASS ≠ 소스 확보 ≠ 합성/믹싱 완료. 셋을 분리해 기록한다.
4. 유료 TTS·음성 클론·캐스팅은 `AP-AUD` 승인과 `REF-*-rights` 동의 핀이 선행한다.
5. 라우드니스 목표는 출처가 확인된 값만 사용하고 미확인 플랫폼에 임의 수치를 쓰지 않는다.
6. NC·`closed`·`unverified` 소스는 수익화 산출물의 후보에서 제외한다.
7. **원시 절차적 사인파 OST 금지(`no_bare_sine_ost`)**: NumPy 단일 사인파/서브베이스 드론 합성물을 최종 `MUS-*` 납품으로 허용하지 않는다. `media-source-registry.csv` 검증 음원, 실제 DAW/샘플 악기 렌더, 또는 사용자 승인된 gemflow 음악 생성(DES-38) 등을 사용한다.
8. **감정·표정 결속(`emotion_tag` + `facial_action`)**: 모든 대사 큐는 `VOC` 감정 태그와 시각적 표정 지시(`IMG`/`VPR`)를 함께 고정하며, 고긴장/공포(`intensity >= 3`) 구간에서 미소·이완 표정을 금지한다.
9. **드라마 VFX 기본 패스**: 정전/서스펜스 드라마는 정전 플리커, 붉은 비상등 펄스, LED/지시등 글로우, 빗줄기·필름 할레이션 오버레이 스펙을 `VFX` 설계에 포함한다.

## 3. QA 연결
production-qa QA2가 보이스 바이블·음악 설계·VFX 필요 판정/소싱 상태 존재를 점검하고, 캐스팅 청취 검수와 VFX 미리보기 확인은 실제 열람·청취 근거를 요구한다.
