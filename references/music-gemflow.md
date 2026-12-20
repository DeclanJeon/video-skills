# AI BGM/OST 생성 라우팅 (DES-38 / DES-77)

음악은 **프로덕션 Wave 2(`scripts/production_audio_assets.py`)에서 생성**하고, 포스트프로덕션은 생성된 `MX` 스템의 편집·덕킹·믹싱만 담당한다([DES-38](../video-preproduction-skills/docs/design/38-music-prompt-and-gemflow-routing.md), [DES-77](../video-preproduction-skills/docs/design/77-multimodal-ai-production-consolidation-and-pure-post-boundary.md)). 기본 1순위는 인증된 **`ace-music` MCP**(`create_song` / `continue_score` / `download_song`)이며 `dreamina_music` 및 레거시 `gemflow`를 폴백으로 지원한다. 음악이 필요 없는 컷(`MPR`에 `none_reason`)은 호출하지 않는다.

## 순서 (루트에서 실행)

1. **길이 채우기** — `ace-music` 1순위 경로에서는 `pre:board:`/`pre:animatic:`/`production:` 길이를 채우고, 레거시 `gemflow`는 길이를 정하지 못하므로 포스트 편집 목표로 사용한다.
   ```bash
   python3 scripts/music_route.py set-duration --map <ROOT>/06_prompt/MPR-01.map.json --seconds 32.0 --ref <picture-lock ref>
   ```
2. **린트(포스트 모드)** — error·unverified가 없어야 한다.
   ```bash
   python3 video-preproduction-skills/scripts/music_prompt.py lint --post --map <ROOT>/06_prompt/MPR-01.map.json --vpr <ROOT>/06_prompt/VPR-01.md
   ```
3. **계획 보여 주고 승인받기** — `plan-hash`와 각 `MPR`의 `providers.gemflow.prompt`·`clip`·길이, 현재 gemflow 상태(`gemflow_quota`)를 사용자에게 보인다. 사용자가 동의하면 **그 문장 그대로** 기록한다.
   ```bash
   python3 scripts/music_route.py plan-hash --project <ROOT>
   python3 scripts/music_route.py approve --project <ROOT> --statement "<사용자 승인 원문>"
   ```
4. **호출 패킷 만들기** — 승인·린트·원장 등록이 모두 맞을 때만 `music/MUS-nn.call.json`이 생긴다.
   ```bash
   python3 scripts/music_route.py prepare --project <ROOT> --map <ROOT>/06_prompt/MPR-01.map.json
   ```
5. **실행 호출 1건** — 패킷의 `tool`·`arguments`로 `ace-music` (`mcp__ace-music__create_song`, 또는 2단계 악보 연장 시 `continue_score` → `create_song(score.abc)`)를 1회 호출한다. 레거시 폴백(`--provider gemflow`)일 때만 `mcp__gemflow__gemflow_music`를 사용한다. 결과 JSON을 파일로 저장한다.
6. **분류**
   ```bash
   python3 scripts/music_route.py classify --result <result.json>
   ```
   | `action` | 할 일 |
   |---|---|
   | `wait` | `mcp__gemflow__gemflow_job`에 `job_id`를 넣어 조회한다. **다시 `gemflow_music`을 부르지 않는다** |
   | `ask_user` | `show_user`(모델·예상 비용)를 그대로 보이고, 사용자가 명시적으로 동의한 경우에만 `mcp__gemflow__gemflow_approve(approval_id)` |
   | `blocked_return_mpr` | 구독이 소진됐고 유료 경로가 없다. `MPR`을 돌려주고 멈춘다(다른 공급자로 옮기지 않는다) |
   | `stop` | 원인(`detail`)을 보고하고 멈춘다. 재제출·다른 공급자 금지. `retry_via`가 있으면(결과 없음·일시 오류) 사용자에게 묻고 `mcp__gemflow__gemflow_retry(job_id)`로 **같은 작업**만 다시 시도할 수 있다 |
   | `audition` | 7로 간다 |
7. **기록** — 생성 파일을 프로젝트로 복사하고 sha256과 객관 측정(길이·LUFS·true peak·앞뒤 무음)을 남긴다. `warnings`가 있으면 포스트가 고칠 항목이다.
   ```bash
   python3 scripts/music_route.py record --project <ROOT> --mus MUS-01@v1 --result <result.json>
   ```
8. **듣기** — 사람이 전구간을 듣는다(대사 위 명료도·의도치 않은 보컬·끝맺음·루프 이음). 들었을 때만 `--listened`로 다시 `record`한다. `listened: false`인 결과는 `CueSheet`에 올리지 않는다.
9. **포스트 편집** — `edit_plan`대로 트림·루프·페이드·덕킹하고, 권리·Content ID·크레딧을 `CueSheet`에 settle한다(gemflow 산출물의 상업 이용 약관은 미확인).

## 지켜야 할 것

- 이 절차의 스크립트는 gemflow를 호출·승인·재제출하지 않는다. 호출은 5단계의 1건뿐이다.
- 타임아웃·응답 없음은 실패가 아니다. 먼저 `gemflow_job`/`gemflow jobs`로 기존 작업을 확인한다.
- gemflow가 `needs_approval`을 돌려줘도 `AP-MUS`가 유료 호출을 대신 승인하지 않는다.
- 이 환경에는 `GEMINI_API_KEY`가 없어 구독 소진 시 결과는 `held`다.
- 실측: gemflow 음악은 "30초"를 요구해도 61초짜리 mp3를 줬고, `clip: true`(= ~30초 변형, 스팅어 아님) + "짧은 스팅어" 요청도 31초 트랙을 줬다. 길이는 항상 편집으로 맞춘다. 성공률도 100%가 아니다(5회 중 1회는 Gemini가 텍스트로만 답해 실패).
- 스모크 결과는 -11.2 LUFS로 큰 편이고 true peak이 +0.2 dBFS였다. 믹스 전에 게인을 낮춘다.
