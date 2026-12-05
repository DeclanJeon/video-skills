# 프리비즈 번들 후속 작업 (2026-12-06 인계)

이 문서는 DES-39(프리비즈 유도 모션 번들) 작업을 멈춘 지점과 다음에 할 일을 남긴다. 근거·수치는 [실험 기록](../../research/2026-12-05-previs-bundle-g8/README.md), 설계는 [DES-39](../../../video-preproduction-skills/docs/design/39-previs-guided-motion-bundle.md).

## 완료된 것 (요약)

- 모션 번들: 정적 이미지(≤5장) + 프리비즈 플레이트 영상 + 컴파일된 프롬프트를 `gflow video edit`로 **함께** 올린다. 컷 패널 우선, 인물 ≤3명, 조용한 탈락 금지, 원장 해시 대조, QA4 검사 BN01–BN08.
- 실측 결론: 외형 전환·회색 누출 제거(100%→1~3%)·피사체 동선(오차 1~2%, 상관 ≥0.9966)은 재현. **카메라 이동량은 재현되지 않는다**(같은 프롬프트 4회에서 2~22%, 목표 30%). 프롬프트 문장·1.5배 지시·입체 참조 모두 편차를 넘지 못했다.
- 후처리 보정(`--stage fix`, 무료): 측정값을 주면 목표에 28~34%로 도달. 자동 ORB 측정은 이 컷들에서 불신뢰(-19%~+89%, 마스크 시 -100%).
- 부수 수정: 다중 줄 프롬프트 제출 거절, `gait:false`/`subject_tracks`/포즈 키 모션 분류, 과금 후 다운로드 실패(`BLOCKED(recover_download)` + 무료 회수 안내, 재제출 금지), 이동 피사체 컷의 자동 카메라 지표 `auto_na`.

## 다음 작업 (권장 순서)

| # | 작업 | 비용 | 선행·비고 |
|---|---|---|---|
| 1 | 후처리 보정본을 **실제 포스트 파이프라인**에 연결해 최종 타임라인에서 카메라 이동이 연속으로 보이는지 확인 | 없음(포스트 작업) | `v2v_<cut>.fixed.mp4`와 매니페스트 `v2v.post_camera_fix`가 입력. 프레임 가장자리 잘림·해상도 손실을 실제 재생으로 확인 |
| 2 | 실사풍 참조·다인물에서 같은 편차 실험(같은 프롬프트 3회 이상) | 유료, 5~7컷 ≈ 105~245 크레딧(관측 15~35/컷) | §8.3 고지·승인. 편차를 알아야 어떤 개선도 판정 가능 |
| 3 | 컷당 N회 생성 후 명세에 가장 가까운 것을 고르는 방식의 비용 대비 효과 | 유료 | #2의 편차 분포가 먼저 필요 |
| 4 | 자동 카메라 측정 개선(정적 소품 템플릿 트래킹, 다축 분리 측정) | 없음(오프라인) | 현재는 측정값을 사람이 넣는다. 클립이 축별로 다르게 확대되므로 **축별** 측정이 필요 |
| 5 | `previs_i2v` 폴백의 **실행 단계** 구현(현재는 명령 빌더만) | 없음(구현) | DES-39 §10, `gflow_runner.build_i2v_command` |
| 6 | 회색 누출 자동 지표, 다른 공급자(Higgsfield 등)의 영상+이미지 동시 입력 조사 | 없음 | DES-39 §11 미구현 목록 |
| 7 | 하네스 훅(B6) 실제 등록: Pi extension / Claude Code settings / OpenCode plugin | 없음 | 지금은 어댑터 CLI와 지침만. 판정 로직은 `cp2/stage_gate.py` 한 곳 |

## 열린 문제 (다른 세션·환경)

1. **`ad-kb/*` 8개 파일이 미추적**이라 작업 트리에서 `md-links`가 7건 실패한다(광고 작업 문서들이 `ad-kb`를 링크). 해당 세션이 `ad-kb`를 커밋하면 해소된다. 이 세션은 그 파일들을 커밋하지 않았다(다른 세션 소유).
2. **`routing-contract` 테스트**가 저장소의 실제 절대 경로를 요구해 git worktree 체크아웃에서는 항상 실패한다. 상대 경로 검사로 바꾸는 것이 후보.
3. **크레딧 단가**가 15(5회)와 35(2회)로 갈렸고 원인을 확인하지 못했다(공유 Flow 프로필). 고지할 때는 "15~35 관측, 견적 아님"으로 쓴다.
4. **`backup/before-adkb-fix` 브랜치**: `ad-kb`가 잘못 섞인 이력을 되돌리기 전 상태. 정리 여부 결정 필요.
5. 계정 잔액: 실험 후 약 4,389 크레딧(공유 프로필, 다른 세션 사용 포함).

## 재개 방법

```bash
# 현재 상태 진단(읽기 전용)
python3 scripts/stage_bridge.py --project <ROOT> --plan --json

# 프리비즈 컷 재실행 순서 (프리 무료 → 프로 유료)
python3 video-preproduction-skills/scripts/previs_v2v/pipeline.py --project <ROOT> --cut <CUT> --stage plate  --json
python3 video-preproduction-skills/scripts/previs_v2v/pipeline.py --project <ROOT> --cut <CUT> --stage bundle --json
python3 scripts/credit_estimate.py report  --project <ROOT> --model omni-1.2-flash --credits-per-clip 35
python3 scripts/credit_estimate.py approve --project <ROOT> --statement "<사용자 승인 문구>"
python3 video-preproduction-skills/scripts/previs_v2v/pipeline.py --project <ROOT> --cut <CUT> --stage v2v --json
python3 video-preproduction-skills/scripts/previs_v2v/pipeline.py --project <ROOT> --cut <CUT> --stage fix --measured-growth 0.09 --json
python3 video-preproduction-skills/scripts/previs_v2v/pipeline.py --project <ROOT> --cut <CUT> --stage qa  --visual-verdict REVIEW --visual-evidence compare.png --json
```

주의: `--stage fix`의 `measured-growth`는 **구도상 중요한 축**의 값이다(보통 세로). 자동 측정값은 신뢰도가 낮으면 쓰지 않는다.
