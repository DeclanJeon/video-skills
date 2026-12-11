# 55 — R-WEBTOON-SHORTS 계약

- 문서 ID: `DES-55` · 상태: `draft` (2026-12-11). 조립·검증의 구속력 있는 상세는 포스트 스틸 조립 계약의 [§5 웹툰 쇼츠 프로필](../../../video-postproduction-skills/references/still-only-assembly.md)이 정본이다.

## 목적

이미 그려진 정지 웹툰·일러스트 에피소드를 9:16 세로 패널 조립 쇼츠로 만드는 경로의 진입 조건과 프리 단계 의무를 고정한다.

## 진입 조건

- `format = webtoon_video`이며 정지 일러스트·패널 소스다. 화면비 미명시면 정의상 `aspect = r9_16` 네이티브다(DES-18 §5, 레터박스 경로가 아니다).
- `웹툰 쇼츠` 별칭은 `platform = youtube_shorts`도 함의한다.
- 패널을 I2V로 움직이거나 패럴랙스 이상의 모션을 넣으면 `R-MOTION-COMIC`(draft) 또는 `R-HYBRID`를 검토한다.
- 강조 부서: `storyboard-artist`, `story-writer`.

## 필수 산출물

```text
panels/                      # 승인 패널 스틸(경로·해시·순서)
analysis/webtoon-corpus.json # analyze_webtoon_corpus.py 실측(패널 채움·머리 여백 픽셀)
edit/panel-plan.json         # 패널 순서·hold·전환·배속 계획
audio/narration.*            # 고정 내레이션 또는 승인된 TTS와 권리 근거
```

## 실행 원칙

1. **원본 점검 게이트 선행**: 조립 전 `python3 scripts/analyze_webtoon_corpus.py`로 승인 스틸 전체를 픽셀 실측한다. 측정 없이 채움·여백을 추정하지 않는다(포스트 계약 §5 원본 점검 게이트).
2. **픽셀 우선**: 비전 모델 판독과 픽셀 기하 측정이 충돌하면 픽셀 측정이 이긴다.
3. **60초 원장 불변**: `target_duration_s = 60`(1800프레임) 원장을 후처리 배속(`setpts`/`atempo`) 때문에 재작성하지 않는다.
4. **자막 승격 금지**: 큐 단위 SRT를 실제 단어 타임스탬프로 승격하지 않으며, 렌더·sidecar만으로 청취 검증이나 발행 게이트 통과를 선언하지 않는다.
5. **자동 발행 금지**: YouTube 업로드·재생목록 편입·외부 미러링은 이 경로가 하지 않는다. 로컬 렌더·검증 결과만 반환한다(fail-closed).
6. 고정된 기존 내레이션 WAV가 있으면 TTS를 재합성하지 않고, 승인 없는 외부 TTS·이미지·메타데이터 호출을 하지 않는다.

## 비범위

- 웹툰 플랫폼(네이버·카카오) 연재용 이미지 산출물 — 출력은 영상이다
- 실사·생성형 영상 소스의 혼합
- 컷 서사의 원작 각색 판단 — 원작 권리는 사용자 확인 사항이다

## 알려진 공백 (draft인 이유)

- 컷 서사 참조로 DES-18이 가리키는 `sns-serial-comic` 문서가 이 저장소에 없다(외부 장비). 첫 실제 프로젝트에서 위치를 확인해 핀한다.
- `edit/panel-plan.json` 스키마는 첫 구현 때 확정한다.
