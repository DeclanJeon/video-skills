# 54 — R-STILLS 계약

- 문서 ID: `DES-54` · 상태: `draft` (2026-12-11). 조립·QA의 구속력 있는 상세는 [포스트 스틸 조립 계약](../../../video-postproduction-skills/references/still-only-assembly.md)이 정본이다. 이 문서는 진입과 프리 단계의 의무를 정한다.

## 목적

영상 생성 모델 없이 **승인된 스틸+오디오만으로** 로컬 MP4를 조립하는 경로의 진입 조건과 프리프로덕션 산출물을 고정한다.

## 진입 조건

- `production_method = stills_only`이며 웹툰 조건이 아니다(웹툰이면 `R-WEBTOON-SHORTS`, DES-18 §5.1).
- 영상 생성 모델을 쓰지 않는다는 사용자 요청 또는 승인이 있다.
- 스틸이 일부라도 I2V로 움직이면 `R-HYBRID`다.

## 필수 산출물

```text
stills/                    # 승인 스틸(경로·해시·순서 고정)
edit/still-plan.json       # hold 구간·전환(cut/dissolve/reframe/Ken Burns)·큐 표
audio/                     # 내레이션·BGM·SFX와 권리 근거
```

## 실행 원칙

1. **검사 없는 스틸 금지**: 직접 열어 확인하지 않은 스틸은 `proposed—not inspected`로만 표시하고 조립에 넣지 않는다. 파일명·디코드 성공이 화면 내용 확인이 아니다.
2. **모션 제한**: Ken Burns는 hold당 한 방향·한 번의 정착. 스피드 램프·모션 블러·카메라 셰이크·생성형 푸티지는 범위 밖이다(스틸 조립 계약 §3).
3. **큐 표 완결성**: 모든 distinct hold마다 narrative purpose·시간·대사/무음·사운드·전환을 적고, 시작·전개·결말을 배치한다.
4. **가짜 핸드오프 금지**: 영상 생성 단계(P1–P6)를 건너뛰되, 가짜 production `Handoff`로 포스트 intake를 속이지 않는다(스틸 조립 계약 §1).
5. 포스트 진입 후의 조립·믹스·QA·no-clobber·UNVERIFIED 표기는 포스트 스틸 조립 계약 §2–§4를 그대로 따른다.

## 비범위

- 생성형 모션·I2V(`R-HYBRID`/`R-LIVE`)
- 웹툰 패널 조립(`R-WEBTOON-SHORTS` — 전용 프로필이 있다)
- 외부 업로드·게시 — 로컬 납품까지만

## 알려진 공백 (draft인 이유)

- `edit/still-plan.json`의 스키마는 포스트 조립 계약의 큐 표를 기계가 읽는 형태로 옮긴 것인데, 첫 실제 프로젝트에서 확정한다.
- 스틸 전용 조립에서 Ken Burns 파라미터(방향·정착)를 검사하는 자동화는 없다 — 사람 검수 항목이다.
