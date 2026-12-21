# DES-84 — 포스트프로덕션 편집 크래프트 플레이북 및 오픈소스 실행 연산 보강

- 상태: `active`
- 작성일: 2026-12-21
- 관련 문서: [DES-30](30-rhythm-dual-format-and-motion-sfx-contract.md) · [DES-31](31-narrative-drama-rhythm-contract.md) · [DES-40](40-ad-blueprint-contract.md) · [DES-51](51-music-video-beat-sync-contract.md) · [DES-52](52-loudness-stem-balance-measurement.md) · [DES-68](68-sonic-dramaturgy-and-listening-qa-contract.md) · [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md) · [DES-77](77-multimodal-ai-production-consolidation-and-pure-post-boundary.md) · [DES-83](83-full-pipeline-qa-remediation-and-cross-stage-contract-hardening.md) · [리서치 통합 02](../../../video-postproduction-skills/docs/research/open-source-editing-synthesis-02.md)

## 1. 배경 및 목적

`video-postproduction-skills`는 계약·원장·검수·자막 연출(`caption-direction`) 축은 강하지만, 나머지 7개 부서 `SKILL.md`가 20~40줄 스텁 수준이었고 실무 영상편집 크래프트(페이싱·J/L컷·데드에어·스피드 램프·B-roll/PiP·이징/인서트·3-way 컬러·HDR 톤맵·타이밍 덕킹·디바이스별 함정·시각 콘택트 시트 QA)와 로컬 실행 연산이 비어 있었다. 본 문서는 퍼미시브 오픈소스·오픈 디자인 저장소에서 검증된 편집 지식과 실행 연산을 `DES-76`/`DES-77` 순수 비생성 후반 경계 안에 통합한다.

## 2. 출처 및 라이선스 원칙

- `kajisho5/ffmpeg-skill` (`MIT`), `LottieFiles/motion-design-skill` (`MIT`), `iamaanahmad/agents-video-editing-skills` (`MIT`), `social-media-skills/video-editing-skill` (`MIT`), `Vincentwei1021/video-shotcraft` (`Apache-2.0`), `AcademySoftwareFoundation/OpenTimelineIO` (`Apache-2.0`), `WyattBlue/auto-editor` (`Unlicense`), `Breakthrough/PySceneDetect` (`BSD-3-Clause`).
- `vidmoat/skills` (`Apache-2.0` 코드 / `CC-BY-4.0` 텍스트) — [open-source-editing-synthesis-02.md](../../../video-postproduction-skills/docs/research/open-source-editing-synthesis-02.md) §2에 `CC-BY-4.0` 저작자 표시 및 변경 고지.
- 편집 관행 수치(`[craft-convention]`)와 검증 규격(`[verified-spec]`: EBU R128, YouTube GOP, BT.709, `NSV01`–`NSV04`)을 구분하고, 기존 `PROFILES` 5종 키 계약은 변경하지 않는다.

## 3. 변경 범위

1. **부서별 레퍼런스 라이브러리 9종 (`video-postproduction-skills/`)**:
   - `docs/research/open-source-editing-synthesis-02.md`
   - `picture-editor/references/editorial-craft-and-pacing.md`
   - `picture-editor/references/split-edits-dead-air-and-broll.md`
   - `motion-compositor/references/motion-choreography-and-easing.md`
   - `motion-compositor/references/inserts-overlays-and-alpha-compositing.md`
   - `color-finisher/references/color-pipeline-looks-and-hdr.md`
   - `sound-editor-mixer/references/ducking-cleanup-and-mastering-ffmpeg.md`
   - `finishing-operator/references/post-chain-and-interchange.md`
   - `postproduction-qa/references/technical-visual-and-listening-qc.md`
2. **실행형 비생성 편집 연산 (`postproduction/edit_ops.py`) + CLI(`cli_finish.py`) + 판정(`finish_evidence.py`)**:
   - `detect_silences`: `youtube`/`tight`/`podcast` 호흡 유지 + `protected_ranges` 침범 차단 제안(`adopted=false`).
   - `duck_music`: `speech_ranges` 선행 어택(`0.12s`) 타이밍 엔벨로프 덕킹 및 `volumedetect` 기반 `sidechaincompress` 폴백.
   - `speed_ramp`: 구간별 속도 곡선(25%~400%), 피치 보존 `atempo`, 프레임 정확한 샘플 동기.
   - `overlay_pip`: `pip_br`/`tr`/`bl`/`tl`, `cutaway`, `split_v`, `split_h` 합성(A-roll 주 오디오 보존).
   - `color_balance`: ASC/DaVinci 스타일 3-way Lift/Gamma/Gain `17³ .cube` LUT + contrast/saturation + BT.709 태그.
   - `tonemap_hdr`: PQ/HLG → BT.709 SDR 톤맵(`zscale`/`tonemap` 미지원 시 정직하게 `ContractError` 차단).
   - `contact_sheet`: `cols×rows` PNG 타일 시트 + `shorts_9x16` / `title_safe_16x9` 안전영역 가이드.
3. **`SKILL.md` 8종 + 루트 오케스트레이터 인덱스** 보강 및 `tests/test_edit_ops.py` 검증.

## 승인 기록

| 날짜 | 전환 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-21 | `(신규)` → `draft` | user | 사용자 요청: 오픈소스/오픈디자인 편집 스킬 조사 및 포스트프로덕션 편집 보강 | `5c6d85c`(`DES-83`) 기준선 위 신규 작성 |
| 2026-12-21 | `draft` → `review` | agent | 레퍼런스 9종·`edit_ops.py` 7개 연산·`SKILL.md` 8종 반영 완료 | `basedpyright-post` 0오류 및 `test_edit_ops.py` 11/11 통과 |
| 2026-12-21 | `review` → `approved` | user | [2026-12-21-des84-postproduction-edit-upgrade-report.md](../../../docs/qa/2026-12-21-des84-postproduction-edit-upgrade-report.md) | 수용 검증 리포트 기준 전 항목 승인 |
| 2026-12-21 | `approved` → `active` | user | [2026-12-21-des84-postproduction-edit-upgrade-report.md](../../../docs/qa/2026-12-21-des84-postproduction-edit-upgrade-report.md) | 20개 게이트 검증 통과 후 정본 활성화 |
