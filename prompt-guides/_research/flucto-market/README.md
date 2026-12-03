# Flucto 시장조사 (YouTube, 공개 검색)
- 수집: `flucto search --platform youtube --limit 50 --json` × 76 쿼리 (`collect.py`), 병합 `merge.py`
- 결과: 3,367건 → 중복 제거 3,240건 (`videos.csv`), 쿼리별 수요 `demand-by-query.md`, 원본 `raw/`
- 한계: 검색 노출 순위 기반 표본(전수·실시간 트렌드 아님). 게시일 없음. 쇼츠 <=60s는 323건뿐 → 쇼츠는 표본 부족. Instagram/TikTok 미수집.

## 재생성 순서
1. 수집 `collect.py` → `collect2.py` → `collect3.py` (flucto, YouTube/TikTok 공개 검색)
2. 태깅·통계 `analyze.py` → `videos_all.csv`, `axis_stats.json`, `pair_stats.json`
3. 후보 `generate.py` (개연성 `plausibility.json`은 pi 분류기로 생성한 결과를 저장한 것. 없으면 필터 없이 진행)
4. 라우터 별칭·축 `install_router.py`(멱등)
5. 카드 `write_catalog.py` → `prompt-guides/cards/catalog/` (사람이 고친 카드는 건너뜀)
6. 대장 `build_xlsx.py` → `prompt-guides/card-ledger.xlsx` (상태·메모 이월)
7. 검증 `python3 prompt-guides/verify.py`
