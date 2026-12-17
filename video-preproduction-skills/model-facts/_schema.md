# 모델 사실 레지스트리 (RR-6)

모델마다 `model-facts/<model-id>.json` 한 파일. 설계에 모델 사실을 고정하지 않고, **확인된 사실만 출처·날짜와 함께** 여기에 둔다.

```json
{
  "model": "<id>", "endpoint": "<선택>",
  "facts": {
    "max_duration_s":   {"value": 10,        "source": "doc:<url>|experiment:<EXP-id>|user", "verified_at": "2026-11-25", "status": "verified"},
    "aspects":          {"value": ["16:9","9:16"], "source": "...", "verified_at": "...", "status": "verified"},
    "native_audio":     {"value": "UNVERIFIED", "status": "unverified"},
    "native_sfx":       {"value": false, "status": "unverified"},
    "dialogue_languages": {"value": [], "status": "unverified"},
    "voice_reference": {"value": {"supported": false, "formats": [], "max_per_request": 0, "min_s": null, "max_s": null}, "status": "unverified"},
    "speech_video_reference": {"value": {"supported": false, "formats": [], "max_per_request": 0, "min_s": null, "max_s": null}, "status": "unverified"},
    "max_dialogue_s":   {"value": null, "status": "unverified"},
    "reference_images_max": {"value": null, "status": "unverified"},
    "mode_reference_caps": {
      "value": {
        "i2v": {"images": 0, "videos": 0, "audio": 0, "entities": false},
        "r2v": {"images": 0, "videos": 0, "audio": 0, "entities": false},
        "video_edit": {"images": 0, "videos": 0, "audio": 0},
        "video_extend": {"images": 0, "videos": 0, "audio": 0}
      },
      "status": "unverified"
    },
    "prompt_chars_max": {"value": null, "status": "unverified"},
    "prompt_tokens_max": {"value": null, "status": "unverified"},
    "external_face_ref_allowed": {"value": null, "status": "unverified"},
    "combat_weapon_policy": {"value": null, "status": "unverified"},
    "duration_quanta": {"value": null, "status": "unverified"},
    "pricing": {"value": null, "status": "unverified"},
    "output_commercial_use": {"value": null, "status": "unverified"},
    "attribution_required": {"value": null, "status": "unverified"},
    "ai_disclosure_required": {"value": null, "status": "unverified"}
  },
  "ttl_days": 30
}
```

규칙
- `external_face_ref_allowed`: 공급자가 외부에서 업로드한 실사 인물 얼굴 이미지를 허용하는지 여부(`true`/`false`). `false`로 검증된 모델(예: Dreamina 외부 실사 얼굴 검수)에서는 `L10`이 외부 `identity_ref` 업로드 전 사전 경고를 낸다.
- `combat_weapon_policy`: `"permissive"` | `"stunt_only"` | `"strict"`. `"strict"`로 검증된 모델(예: Google Flow `omni-1.2-flash`)에서는 `B5`에 무기·타격 서술이 있을 때 `L10`이 사전 경고를 낸다.
- `duration_quanta`: 생성 가능한 클립 길이의 단위. 형식 `{"unit_s": 5, "allowed": [5, 10], "rounding": "ceil"}`. `allowed`가 있으면 그 값만 허용하고, 없으면 `unit_s`의 배수만 허용한다. `rounding`은 요청 길이가 퀀텀에 안 맞을 때의 정책 힌트다. `verified`일 때 스토리보드 게이트(W2-3)가 컷/GEN 길이 정합을 검사한다.
- `pricing`: `{"credits_per_clip": <숫자>, "unit": "credits", "per_second": <숫자|null>, "resolution_multiplier": {"480p": 0.5, "720p": 1.0, "1080p": 1.5}}`. `credits_per_clip`만 있는 모델은 클립 단위, `per_second`가 있으면 초당 가산, `resolution_multiplier`는 해상도 배수다. `credit_estimate`는 이 순서로 합산해 예상 비용의 근거(`basis`)를 표시한다.
- `prompt_chars_max` / `prompt_tokens_max`: 모델이 실제로 읽는 프롬프트 길이 상한(문자 또는 토큰). 입력창이 받는 길이가 아니라 API·문서가 밝힌 상한이나 텍스트 인코더 한도를 적는다. 다만 `endpoint`가 지정된 프로젝트 사실에서는 그 호스트가 모델에 전달하기 전 강제하는 상한도 endpoint-scoped 실행 사실로 기록할 수 있다. 이런 호스트 상한은 canonical prompt profile이나 registry의 모델 스펙으로 승격하지 않는다. DES-47 컴파일러는 이 값을 최우선 압축 목표로 쓰고(토큰은 프로필 `chars_per_token`, 기본 4.0으로 환산), 없거나 미검증이면 프로필 `max_prompt_chars`(검증 상태가 `advisory_seed`면 추정치로 경고) → 기본 2000자 순으로 쓴다. 미검증이면 `provider_doc_sync check`가 `fetch_required`를 세운다.
- `native_audio`의 확인된 값은 `true`(원생 동기 대사 지원) 또는 `false`다. 일반 음향 지원만으로 `true`를 기록하지 않는다(`native_sfx`로 별도 기록).
- `voice_reference`·`speech_video_reference`·`mode_reference_caps`는 모델/엔드포인트의 음성·발화영상 참조 지원 여부와 모드별 슬롯 상한을 기록한다.
- 권리 사실(15회차): `output_commercial_use`(산출물 수익화·광고·고객 납품 가능 여부 bool) / `attribution_required`(제공자 표기 의무 bool) / `ai_disclosure_required`(AI 생성 표시 의무 bool). 다른 사실과 같은 verified 규율(출처+날짜+ttl)을 따르고, 미확인이면 unverified로 정직하게 둔다 — 거짓 clear 금지. `model_facts.rights_facts()`가 상태와 경고를 산출해 크레딧 승인 고지(`credit_gate.build_report`의 `rights_notice`)에 병기된다.
- `status`: `verified`(출처+날짜 있음) / `unverified` / `expired`(verified_at + ttl_days 경과 → 자동 `expired`로 취급).
- `video-prompt-engineer`는 GEN 묶음 전에 필요한 사실(`max_duration_s`, `aspects`, `native_audio`, `dialogue_languages`, `voice_reference`, `speech_video_reference`, `mode_reference_caps`)을 읽고, 사이드카 `model_facts`에 **값과 status를 그대로 복사**한다.
- **제출 차단 규칙:** `max_duration_s`와 `aspects`가 `verified`가 아니면 QA4 4.5는 PASS 불가. 사용자가 위험을 수락한 경우만 `accepted_risk: <사용자 문구>`로 진행하고 QAR에 남긴다. `audio_path == "native"`는 `native_audio` 및 대사 언어가 `verified`여야 하며, `native_audio`가 `UNVERIFIED`이면 `audio_path`는 `separate`(또는 `native_sfx` `verified: true` 시 `hybrid`)로 시작한다.
- 사실의 출처는 (a) 공급자 문서 열람, (b) 짧은 실험 생성(`EXP-`), (c) 사용자 제공 중 하나. 기억이나 추정은 출처가 아니다.
- 이 저장소에는 **검증된 사실을 넣지 않은 빈 템플릿만** 둔다. 사실은 실제 확인 시점에 채운다.
- **참조 한도 카드(DES-62 E1-4):** 참조 이미지·영상의 입력 한도(`mode_reference_caps`, 슬롯 수)는 `references/provider-doc-registry.yaml`의 `official_docs_url` 문서를 열람해 **증거 카드**(URL·열람 시각·locator·요약, `references/evidence-cards/`)로 남기고, 프로젝트 `model-facts`에는 그 카드 ID를 `source`로 적어 `verified`로 올린다. 이 저장소에는 값을 넣지 않고 카드 형식과 연결 규칙만 둔다. 참조 개수의 **품질 영향**(1장 vs N장)은 문서가 아니라 실험 사안이며 `docs/research/2026-12-14-reference-count-experiment.md`에 사전 등록되어 있다(결론 전까지 현행 정책 유지).
