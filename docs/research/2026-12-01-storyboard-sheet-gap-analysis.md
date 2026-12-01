# 콘티·스토리보드 시트 실측 점검 (2026-12-01)

## 1. 무엇을 봤나

프리프로덕션의 콘티(P4)·시트 조립(P5) 규격이 **실제 소스 패널**에서 성립하는지 확인했다.
재료는 `site-archiver`로 모은 웹툰 27회차 5,883장(580×838, 글자 baked, 회차당 188~387장)이고,
대조 대상은 `storyboard-artist`의 SKILL·STB 양식·인덱스 열·`assemble_sheet.py`다.

## 2. 실측이 드러낸 공백

| # | 기존 상태 | 실측 근거 | 영향 |
|---|---|---|---|
| S1 | 시트 셀이 **320×210(가로 3:2)** 고정, 화면비 옵션 없음 | 납품 9:16인데 소스는 0.692 세로 | 세로 패널이 셀 안에서 작게 들어가 보드가 납품 구도를 대표하지 못함 |
| S2 | 캡션이 `id/time/dialogue/camera` 중 **하나만** 가능 | 웹툰·스틸은 출처·노출시간이 결정 정보 | 시트만 보고 컷 길이·출처를 알 수 없음 |
| S3 | 패널 해상도·업스케일 검증 없음 | 580px 원본 → 1080 납품 = **1.86×** | 보드 단계에서 가독성 위험을 못 잡음 |
| S4 | 크롭 상자(`crop_box`)·글자 보호 영역 필드 없음 | 말풍선이 페이지 가장자리에 붙은 장이 다수, 페이지 번호도 이미지에 포함 | 패널 크롭이 대사를 자르는 사고를 재현·검수할 수 없음 |
| S5 | 표시 최소 크기 기준 없음 | 8셀 3:2 시트에서 세로 패널은 폭 40~60px 수준 | 인쇄·PDF에서 판독 불가 |
| S6 | 패널 노출 시간(`hold_ms`) 필드 없음 | 스틸·애니매틱은 hold가 연출 단위 | 시트와 타이밍표가 따로 놀고 QA에서 대조 불가 |

## 3. 적용한 보완

1. **`scripts/assemble_sheet.py`**
   - `--cell-aspect {3:2,9:16,1:1,16:9,auto}`, `--cell-width`: 납품 화면비로 셀 구성(기본값은 기존과 동일).
   - `--captions id,hold,aspect,scale,dialogue,camera`: 여러 줄 캡션(기존 `--caption` 유지).
   - 셀 기하 기록: `SHT-nn.cells.json`에 `source_px`·`display_px`·`scale`·`upscale_to_target_delivery`·`warnings`.
   - 경고 규칙: 표시 폭 < 240px, `1080/원본폭` > 1.5배.
   - `--strict`: 경고가 있으면 **시트 파일을 남기지 않고** 실패(부분 산출물 방지).
2. **`storyboard-artist/assets/STB-template.md`**: `패널 기하·타이밍` 블록(`source`·`crop_box`·`panel_aspect`·`source_px`·`upscale_to_delivery`·`hold_ms`·`text_safe`·`lettering`·`crop_risk`) 추가.
3. **`storyboard-artist/references/storyboard-document-tools.md`**: *시트 기하 규격* 표(셀 화면비·최소 폭·셀 수·업스케일 경고·출처 기록) 추가.
4. **`storyboard-artist/SKILL.md`**, **`docs/work-orders/WO-09-storyboard-artist.md`**: 새 옵션·경고 확인 절차 반영.

## 4. 검증

- 단위 테스트: `tests/test_assemble_sheet.py` **9개**(기존 6 + 화면비·다중 캡션·기하 사이드카·strict) 통과,
  시트·스토리보드 관련 테스트 **59개** 통과.
- 실측 검증: 웹툰 원본에서 9:16으로 크롭한 패널 4개로 실제 시트 생성 →
  `cells.json`에 `source_px [580,838]`, `upscale_to_target_delivery 1.862`, `warnings [upscale_gt_1.5x]` 기록,
  `--strict` 실행 시 시트 미생성 확인.
- 시트 육안(비전 1회): 패널이 9:16으로 늘어나지 않고 배치, 캡션 `S01-C0x-Px / hold 3.0s` 판독 가능, 셀 겹침 없음.
  같은 육안 검사에서 원본 페이지 번호("57")와 가장자리 대사가 그대로 보여 S4(크롭·글자 보호) 필요성도 확인됨.

## 5. 미검증 / 다음 확인

- A4 PDF 인쇄 크기에서의 판독성(표시 폭 240px 규칙의 실제 인쇄 결과)은 확인하지 않았다.
- 세로 패널 8셀 배치, `auto` 화면비에서 패널별 높이가 크게 다를 때의 시트 심미성은 확인하지 않았다.
- 웹툰 외 소스(사진·스크린샷)에서 같은 규칙이 충분한지, 다른 작가 코퍼스에서 `crop_box` 운용이 실효적인지는 미확인.
- `crop_box`·`text_safe`는 필드 정의와 검증 경고까지 넣었고, 자동 크롭 검출(말풍선 검출)은 구현하지 않았다.
