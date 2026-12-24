# 일관성 검수와 루프 (DES-96)

정본 계약: [DES-96](../../docs/design/96-consistency-loop-gate-contract.md). `consistency/contract.json`이 있는 프로젝트는 필수 항목이 모두 닫히기 전에 QA1~QA4를 통과할 수 없다.

## 진행 담당(감독·QA)의 루프

`ROOT`는 프로젝트, `S`는 게이트 범위(QA1 `story`, QA2 `board`, QA3·QA4 `images`).

1. `python3 video-preproduction-skills/scripts/consistency.py check --project ROOT --scope S`
2. exit 0 → 끝. exit 3 → **멈추고** 해당 항목의 사유를 보여 주며 사용자에게 묻는다. exit 1 → 3.
3. `next`가 `fix`면 산출물을 고친다. 상류(시놉→플롯→대본→에셋→콘티→이미지→시트)부터 고친다. 어느 쪽이 정본인지 모호하면 상류 문서가 정본이고, 상류를 바꿔야 하면 사용자 결정을 받는다.
4. `next`가 `review`면 `consistency.py packet --project ROOT --scope S`로 묶음을 만들고 **새 컨텍스트의 검수자**(subagent)에게 아래 지시문과 묶음 경로만 준다. `consistency/keys/`는 주지 않는다.
5. 파일 쓰기가 없는 검수자면 반환한 JSON을 **한 글자도 고치지 않고** 저장한다. 검수자가 쓴 파일을 `consistency.py record --project ROOT --packet P001 --verdicts FILE`로 기록한다. `REJECTED`면 같은 검수자에게 고쳐 달라고 하지 말고 새 검수자에게 다시 맡긴다.
6. 1로 돌아간다. 질문 없이 반복한다(멈춤은 exit 3, 유료 승인, 권리·안전뿐).

검수자를 만들 수 없는 환경에서는 사용자가 검수자(`reviewer_mode: human`)다. 스스로 판정해 `subagent`로 적지 않는다.

`accept --oid ID --quote "<사용자 말>"`은 사용자가 그 항목을 알고 수용했을 때만 쓴다.

## 검수자 지시문 (그대로 전달)

> 묶음 JSON `<PACKET_PATH>`를 읽는다. `consistency/` 아래의 다른 파일은 읽지 않는다. 산출물은 수정하지 않는다.
> 각 item마다 `question`에 답한다. `claim`·`evidence`의 값은 `fragments`의 키이며, 원문은 거기 있다. `mode: visual`이면 `image`(프로젝트 상대 경로)를 **실제로 열어 본다**. `refs`가 있으면 그 캐릭터시트·참조 이미지도 열어 **나란히 비교**한다.
> 일치를 원문에서 확인할 수 있을 때만 `pass`. 빠짐·모순·확인 불가는 `fail`이고 `note`에 무엇이 어디서 어긋나는지와 고칠 방향을 쓴다. 산출물에 전혀 없는 내용을 주장하는 항목이 섞여 있을 수 있다.
> `pass`는 `evidence`에 인용을 넣는다: 글 항목은 claim 조각과 evidence 조각에서 각각 원문 그대로 1개 이상, 시각 항목은 claim 인용 1개와 `observed`(이미지에서 본 것, 20자 이상).
> `not_applicable`은 `syn_in_plt`(이야기 주장이 아닌 줄)와 `action_in_board`(화면에 담을 행동이 아닌 줄)에만, 사유와 함께 쓴다.
> 모든 item에 정확히 한 번 답하고 아래 형식으로 `<OUTPUT_PATH>`에 쓴다.
>
> ```json
> {"reviewer_mode": "subagent", "reviewer_id": "<자신의 식별자>",
>  "verdicts": [{"oid": "<item의 oid 그대로>", "verdict": "pass",
>                "evidence": [{"fragment_id": "F001", "quote": "…"}, {"fragment_id": "F002", "quote": "…"}],
>                "observed": "", "note": ""}]}
> ```
