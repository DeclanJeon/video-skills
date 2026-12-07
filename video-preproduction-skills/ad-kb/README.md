# ad-kb — 광고 지식 베이스 (DES-40)

AI 광고 레퍼런스 48편(합계 33.9분, 스펙·공모전 광고 중심, 전부 가로 계열)의 역설계 결과다.

| 파일 | 내용 |
|---|---|
| `ad_blueprint.schema.json` | `ad_blueprint.json` 스키마 |
| `ad_archetypes.json` | 아키타입 A1–A10: 비트 시트(%), 수치 범위, 추천 매핑 |
| `ad_thresholds.json` | 전체/아키타입별 분포(p10–p90) |
| `ad_corpus_ledger.csv` / `ad_corpus_rhythm.csv` | 영상별 계측값 / 리듬 |
| `ad_card_archetypes.json` | 광고 카드 79장 → 아키타입·기법 매핑(생성물) |
| `ARCHETYPES.md`·`TECHNIQUE_CATALOG.md`·`PATTERNS.md` | 청사진·기법 T01–T84·정량 패턴(분석 폴더에서 이관) |

## 근거 수준
- 컷·길이·음량은 관측(OBSERVED), 샷 라벨·구조·기법은 에이전트 추정(INFERRED), 제품/브랜드 첫 노출 시각은 직접 시청 기록(±1s).
- **한계**: 오디오 내용·생성 도구 미분석, 세로 광고 없음, 표본 편향(스펙/공모전), 컷 검출은 하드컷 위주(모핑은 beats로 보완). 이 값은 성과와 연결되지 않았다. 모든 규칙은 `warn`이며 `blocking` 승격은 DES-28 §2 절차를 따른다.
- 원자료·방법: 분석 폴더 `~/Documents/AI_광고_분석/`(`00_대장/METHOD_AND_LIMITS.md`). 이 폴더의 파일명 ID(AD01…)는 그곳의 대장과 대응한다.
- 광고 문서의 이름 있는 브랜드/작품 서술은 관측 사례의 출처 표기이며 연출 차용 대상이 아니다.
