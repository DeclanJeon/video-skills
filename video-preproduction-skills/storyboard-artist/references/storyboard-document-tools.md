# 스토리보드 문서화·PDF·분할 공식 도구

`storyboard-artist`가 텍스트 계획본(`STB.md`) 또는 조립된 시트(`SHT-nn.png`)를 검토용 PDF·HTML로 내보내거나 시트에서 개별 패널을 분할 추출할 때 사용하는 공식 도구 명세다. 모든 도구는 파생 산출물만 생성하며 `ledger.json` 원장이나 QA 판정·승인 상태를 대신 쓰지 않는다. 이미지 생성은 수행하지 않는다.

## 0. 시트 기하 규격 (조립 전에 정한다)

| 항목 | 규격 | 근거 |
|---|---|---|
| 셀 화면비 | 납품 화면비를 따른다(9:16 납품이면 `--cell-aspect 9:16`) | 가로 3:2 셀에 세로 패널을 넣으면 패널이 작게 들어가 보드가 납품 구도를 대표하지 못한다 |
| 셀 폭 | 기본 320px, 최소 표시 폭 **240px** 이상 | 인쇄·PDF 축소 후 패널 디테일 판독 |
| 셀 수 | 한 장 최대 8셀(현행 유지), 세로 패널은 4~6셀 권장 | 세로 패널 8개는 셀당 폭이 줄어 글자 판독 불가 |
| 해상도 경고 | `업스케일 = 1080/원본폭`이 **1.5배 초과**면 `upscale_warning` | 실측 예: 폭 580px 웹툰 원본 → 1.86배 |
| 출처 기록 | 크롭 패널은 `source`·`crop_box`·`text_safe`를 인덱스/STB에 남긴다 | 말풍선이 경계에서 잘리는 사고를 재현·검수하려면 크롭 상자가 필요하다 |

`SHT-nn.cells.json`에는 셀별 `source_px`·`display_px`·`scale`·`upscale_to_target_delivery`·`warnings`가 기록된다. 이 값이 없거나 비어 있으면 시트 확정으로 보지 않는다.

## 1. 검색 가능한 A4 검토 문서 (`render_storyboard_document.py`)

`storyboard_document.py`와 `storyboard_document_inputs.py`를 구동해 텍스트 기반 `STB.md` 또는 `storyboard_sheet.*` PNG 메타데이터를 가진 정렬된 `SHT-nn.png` 시트 묶음을 A4 검색 가능 PDF와 편집용 자체 포함 HTML(`_internal/*.html`)로 변환한다.

- **입력**
  - `--base-dir`: 기존 프로젝트 루트 경로(출력 경계 검증 기준).
  - `--output`: 프로젝트 내부의 신규 상대 `.pdf` 경로(예: `04_board/STB-review.pdf`).
  - `SOURCE` (인자) 또는 `--sheet SHT-nn.png` (반복 지정): 둘 중 하나만 지정한다.
  - `--title`, `--version`: 표지 메타데이터.
  - `--panels-per-page`: 이미지 시트 입력 시 페이지당 패널 수(`1` 세로 상세, `2` 가로 기본, `4` 가로 요약).
- **출력**
  - `<output>` (A4 PDF) + `<output.parent>/_internal/<stem>.html` + 표준 출력 JSON(`ok`, `path`, `html_path`, `page_count`, `format`, `sha256`, `html_sha256`, `sources`).
- **CLI**
  ```sh
  python3 scripts/render_storyboard_document.py 04_board/STB.md \
    --base-dir /path/to/project --output 04_board/STB-review.pdf \
    --title "스토리보드 검토본" --version "STB@v1"

  python3 scripts/render_storyboard_document.py \
    --base-dir /path/to/project --output 04_board/STB-sheets.pdf \
    --sheet 05_sheet/SHT-01.png --sheet 05_sheet/SHT-02.png --panels-per-page 2
  ```
- **실패 조건 (Pre-flight / Fail-closed)**
  - 로컬에 Chrome/Chromium 또는 Poppler `pdfinfo`가 없으면 `PDFExportError`로 중단한다(자동 설치 금지).
  - 출력 PDF 또는 `_internal/*.html`이 이미 존재하거나 심볼릭 링크 충돌/경로 탈출 시 렌더링 전에 거부한다.
  - `SOURCE`와 `--sheet`를 동시 지정하거나 둘 다 생략, 빈 마크다운, `storyboard_sheet.*` 메타데이터 누락·순서 불일치·패널 ID 중복·렌더 도중 원본 해시 변경 시 종료 코드 `2`와 JSON 오류를 반환한다.

## 2. 래스터 공유 PDF (`storyboard_pdf.py`)

`export_storyboard_pdf(sheet_paths, output)`와 `pdf_output_path(base_dir, output)`로 정렬된 `SHT-nn.png` 시트를 원본 종횡비 그대로 144 dpi 다중 페이지 래스터 PDF로 묶는다(텍스트 추출/분할 원본이 아닌 공유용 사본).

- **입력**: `storyboard_sheet.sheet_index`/`sheet_count`가 연속 일치하는 `SHT-nn.png` 목록과 `pdf_output_path`로 검증된 신규 `.pdf` 경로.
- **출력**: 임시 파일 동기화 후 하드링크로 원자적 게시된 래스터 PDF(기존 파일 덮어쓰기 거부).
- **실패 조건**: 빈 시트 목록, 시트 번호 누락/역순, 프로젝트 외부 경로·심볼릭 링크 탈출·기존 파일 충돌 시 `PDFExportError`를 발생시키고 원본 PNG를 건드리지 않는다.

## 3. 패널 분할 및 씬 오버뷰 추출 (`split_storyboard.py`)

프로젝트 명세(`scenes`, `cuts`/`shots`, `characters`, `audio_cues`, `asset_registry`, `storyboard.panels`)를 검증한 뒤 개별 패널 PNG와 파생 `split-manifest.json`을 추출한다.

- **입력**
  - `project`: 프로젝트 JSON 경로.
  - `--base-dir`: 기존 프로젝트 루트.
  - `--output`: 아직 존재하지 않는 프로젝트 내부 출력 디렉터리(예: `04_board/extracts`).
  - `--sheet SHT-nn.png` (선택, 반복 지정): `storyboard_sheet.*` 메타데이터가 기록된 시트 PNG에서 결정론적 바운드로 분할할 때 지정.
- **출력**
  - 기본 모드: `000N_<PANELID>.png` + `split-manifest.json` (`derived: true`).
  - `--sheet` 모드: `scenes/<Snn>/panels/000N_<PANELID>.png`, 씬별 대역 합본 `scenes/<Snn>/<Snn>.png`, `split-manifest.json` (`mode: "sheet"`).
- **CLI**
  ```sh
  python3 scripts/split_storyboard.py project.json \
    --base-dir /path/to/project --output 04_board/extracts \
    --sheet 05_sheet/SHT-01.png --sheet 05_sheet/SHT-02.png
  ```
- **실패 조건 (Pre-flight / Transactional)**
  - 출력 폴더가 이미 존재하거나 프로젝트 루트를 벗어나면 거부한다.
  - 안전하지 않은 패널/씬 ID, 중복 패널 ID, 알 수 없는 `cut_id`/`scene_id`/`beat_ids`/`character_ids`/`audio_cue_ids`, 겹치거나 범위를 벗어난 `crop_box`/패널 바운드/씬 밴드, 누락·위변조된 `storyboard_sheet.*` 메타데이터, 원본 에셋 버전/SHA-256 드리프트 시 사전 검증 단계에서 실패(종료 코드 `2`)하며 부분 산출물을 남기지 않는다.
