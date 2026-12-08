# 작업지시서: 브랜디드 쇼츠 실행 계층 + `whisperx-colab` 보강 (`W11`)

- 설계 정본: [2026-12-09-branded-shorts-execution-and-whisperx-colab-design.md](../specs/2026-12-09-branded-shorts-execution-and-whisperx-colab-design.md)
- 작업 원칙: `video-postproduction-skills/` 내부 파일 수정 금지, 기존 미커밋 변경 보존, 로컬 중추론 금지, 클로드 화이트보드(HTML) 미생성.

## 작업 목록 (`W11-1` ~ `W11-6`)

| ID | 작업 | 대상 파일 | 완료 기준 / 검증 |
|---|---|---|---|
| **W11-1** | `whisperx-colab` 어댑터 & 자동 폴백 | `references/backend-registry.yaml`, `scripts/backends/analysis.py`, `qa/test_backends.py` | `whisperx` probe=`colab`, `build_whisperx_colab_job` 배치 생성, `load_whisperx_words` 정규화, `transcribe_words_auto` 4단 폴백 pytest 통과 |
| **W11-2** | 루트 스키마 3종 + `motion_kit` 이징/선행자막 | `references/schemas/{branded-edit-request,style-component,style-lock}.schema.json`, `scripts/motion_kit/style_loader.py`, `scripts/motion_kit/forced_captions.py`, `tests/test_motion_kit.py` | 스키마 3종 생성, `ease_in_expo`/`ease_out_elastic`/`ease_spring`, `export_ass(lead_frames, primary_hex, accent_hex, kinetic_pop)` pytest 통과 |
| **W11-3** | 클립 정량 분석기 + 12축 레퍼런스 추출기 | `scripts/branded_shorts_kit/{__init__,schemas,forensics,ref_library}.py` | 권리 미확인/레퍼런스 >5개 `exit 2`, HEX·어둠비율·얼굴추적·4축 리서치 쿼리·12축 카드(`adopted=false`)·`Guide/Style/*.md`·`curation-sheet.md` 생성 |
| **W11-4** | 사람 큐레이션 동결 + `style_lock` 회귀 검사기 | `scripts/branded_shorts_kit/{curation,verify_style}.py` | 미선택/충돌 `exit 2`, `style_lock.json`+`requirements.md`+`edit-spec.json` 생성, `verify-style` 정상 마스터 PASS(`exit 0`) & 밝은 배경 회귀 FAIL(`exit 1`) |
| **W11-5** | `540×960`/`1080×1920` 합성기·델타 패치·스타일 팩 & CLI | `scripts/branded_shorts_kit/render.py`, `scripts/branded_shorts.py`, `qa/test_branded_shorts_e2e.py` | 프록시 미통과 마스터 `exit 2`, 실제 `ffmpeg` 540×960 & 1080×1920 렌더 `ffprobe` 검증, `patch` 리비전/SHA 유지, `export-pack`/`apply-pack --from-longform` E2E 통과 |
| **W11-6** | `stage_bridge` 배선·`SKILL.md`·트래커·전체 QA | `scripts/stage_bridge.py`, `SKILL.md`, `docs/plans/enhancement-tracker.csv`, `qa/test_stage_bridge.py` | `qa/run_gates.py --quick` 전체 PASS + `check-acceptance video-postproduction-skills` 52/52 PASS |
| **W11-7** | 실전 합성기 완성(`segments`/`broll_overlays`/`bgm` 덕킹/실시간 `patch`) + `merge-observations` | `scripts/branded_shorts_kit/{ref_library,render,curation}.py`, `scripts/branded_shorts.py`, `qa/test_branded_shorts_e2e.py` | 관측 병합·구간 트리밍·B-roll 인셋·BGM 덕킹·패치 파라미터 실반영 E2E 통과 |

## 최종 QA 실행 명령

```bash
python3 -m pytest -q qa/test_backends.py qa/test_branded_shorts_e2e.py qa/test_stage_bridge.py tests/test_motion_kit.py
python3 qa/run_gates.py --quick
python3 qa/gate_checks.py check-acceptance video-postproduction-skills
```
