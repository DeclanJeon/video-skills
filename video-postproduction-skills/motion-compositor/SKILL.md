---
name: motion-compositor
description: Use when an approved postproduction work order needs native composition, alpha plates or literal text layers.
disable-model-invocation: true
---

# 모션·합성

## 입력
현재 timeline/보호 mask, 승인 composite 범위, source/recipe와 필요한 literal caption/font/권리 핀. [공통 실행 계약](../references/execution-contract.md)을 먼저 읽는다. 분야 변경안은 총괄의 정본 commit으로 반영한다.

## 레퍼런스 (필독)
- [모션 안무·이징·스프링·읽기 유지 시간](references/motion-choreography-and-easing.md) — `0.6 + 0.25×단어수` 유지 공식, 듀레이션·거리 스케일링, Enter/Exit 비대칭, MD3/Apple 베지어, 스프링 파라미터, stagger `<500ms`, overshoot 예산.
- [인서트 컴포넌트·알파 합성·색 매트릭스·안전영역](references/inserts-overlays-and-alpha-compositing.md) — 8종 인서트 컴포넌트, `words-behind-speaker` 절제 규칙, ProRes 4444 알파 보존, BT.709 RGB→YUV 가드, `9:16` UI 안전영역.
- 광고 타이포·그래픽(`O-AD`): [ad-typography.md](references/ad-typography.md).
- [선택 백엔드 어댑터 계약](references/optional-backends.md) — 추적 마스크·스틸 패럴랙스·알파 인서트 렌더의 E1 라이선스 검증·게이트(op 미구현, 추적 마스크만 E2 통과·나머지 미재현, 지원 표기 금지).

## 절차
1. 시스템·동일 프로그램/필수 dependency를 먼저 점검해 적합한 설치를 재사용한다. 새 설정·폰트·프로그램은 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 동의 전 download/installer를 실행하지 않는다.
2. **선(先) 1080p 업스케일 & 컷 잠금 확인:** 저해상도 클린 원본을 `1080p`로 업스케일하고 `timeline_digest`를 잠근 뒤 타이포·인서트·오버레이를 배치한다. 실제 native comp/layer/property 목록을 확인하고 현재 `post-motion/1` 또는 `post-text/1`을 준비한다. MOGRT/prgraphic/JSX는 실행·호환 권한이 아니다.
3. 정본 work context와 실제 picture provenance를 구별한다. geometry/fps/alpha/color assignment(`BT.709` 명시, 알파 유지 시 `prores_ks 4444 yuva444p10le`/RGBA PNG)와 개념 참조/실제 pixels 사용을 명시한다. 카드당 1아이디어, 최대 2폰트 패밀리, 읽기 유지 시간(`0.6 + 0.25×단어수`, 로어 서드 `>=3s`, 엔드 카드 `>=2s`)을 지킨다.
4. EffectCraft actual IDs/linear keys/sourceText·system font를 readback하고 모든 RGBA frame/bounds/straight RGB를 독립 검사한다. 작은 glyph AA coverage와 완전 opaque solid 약속을 구별한다. PiP·B-roll 컷어웨이·분할 화면은 `postproduction.py finish` `op="overlay_pip"`, 10종 이징 알파 모션 인서트(`stat_counter` 숫자 롤업·`checklist`/`chat_bubbles` 순차 스태거·`search_bar` 타이핑 커서 포함, ProRes 4444 `yuva444p10le`, `anchor="auto"|"top"|"bottom"`, DES-85/86)는 `op="render_insert"` / `op="composite_insert"`를 사용한다. 자막과 하단 인서트 충돌 시 `pipeline_runner`가 `detect_insert_caption_collisions`로 `anchor="top"`으로 자동 이동시킨다. 단어 단위 하이라이트 ASS는 `op="export_active_ass"`로 출력한다.
4-1. **피사체 뒤 글자(추적 마스크)·스틸 패럴랙스·별도 렌더러 인서트가 필요하면** [선택 백엔드 계약](references/optional-backends.md)을 읽는다. 대응 op가 없으므로 지원된 것처럼 대체하지 말고 `needs_user_action`으로 선택지(기존 `overlay_pip`·인서트로 단순화, 또는 설치·구현 승인)를 반환한다.
5. `op="contact_sheet"`(`safe_zone="shorts_9x16"` 또는 `"title_safe_16x9"`)로 결합 파일에서 required event·얼굴/행동/UI 가림과 identity를 QA로 보낸다. 새 외부 모델/정체성 변경은 별도 소유자에게 반환한다.

## 반환
실제 native 프로젝트·frame inventory/hash/alpha/timing/bounds, context/source 구분, 실제 font/text와 변경 영향·current QA 필요 상태.
