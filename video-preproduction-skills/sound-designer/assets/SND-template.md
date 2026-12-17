# SND — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## policy

audio_path (`native` | `separate` | `hybrid` + `hybrid_strategy`: `sfx_native` | `cut_level`) / `model_facts` 근거 / 무음·BGM 포스트 전담(`MUS`는 전 경로 `post_only`, 영상 생성 입력 금지) / 권리·음성 참조(`REF-CHR-*-voice`, `REF-CHR-*-speech-video`, `REF-NAR-voice`) / 요청 범위(설계·텍스트-only·실제 소스 확보)

단계별 준비/등록/영향 판단은 [사운드 통합 정본](../../docs/design/11-sound-sourcing-integration.md)을 따른다. 설계 current와 실제 확보/권리/최종 청취 ready는 다르다. 유료 TTS·음성 클론은 `AP-AUD` 승인 및 `REF-*-rights` 동의 핀 선행 필수.

## speech-rate

측정 또는 추정 / 출처 / 언어 단위

## 큐

VOC / AMB / SFX / MUS / 컷·대사·시간·공간

| cue_id·cue_ref | use_stage | required·근거 | 컷·대사 | 작품 사용 구간(초) | source in/out·실측/추정 길이(초) | 기능·감정·질감 | 루프·끝맺음 | 전경/배경·거리 | 대사 회피·덕킹/J/L 의도 | 금지·무음 사유 |
|---|---|---|---|---|---|---|---|---|---|---|

use_stage: `generation_input` / `post_only` / `design_only`. **`MUS-nn`(BGM/OST) 큐는 전 경로에서 `use_stage = "post_only"`로 강제하며 `generation_input` 승격·업로드를 금지한다(`IX09`).** `rights_ref`·`review_ref` 및 소스 원장의 현재 등록 핀도 기록한다(`REF-CHR-*-voice`/`REF-CHR-*-speech-video`/`REF-NAR-voice` 포함, 등록 순서 `rights -> media -> review`). `generation_input`만 해당 제출의 실제 오디오 입력이며 `post_only`는 포스트프로덕션 배치·최종 선곡·`CueSheet`·믹싱 대상이다.

## 보이스 바이블 (VOC-nn마다)

[보이스 디자인](../references/voice-design.md)의 항목(화자 연결·음역/질감·속도/리듬·말버릇/발음·감정 폭과 넘으면 안 되는 선·비언어 발성·관계별 변조·금지)과 대표 시험 대사 3개, 캐스팅 경로(`AP-AUD` 승인 별도 실행 / 권리 확인된 `REF-*-voice`)와 청취 검수 결과를 적는다. 청취하지 않은 파일은 통과로 적지 않는다.

## 음악 설계 (MUS-nn, post_only)

[음악 설계](../references/music-design.md)의 음악 철학·모티프/테마 맵·스포팅(진입/퇴장/무음)·감정 곡선·팔레트 스펙·금지와 인계 표를 적는다. 후보 메모는 청취 전 후보이며 확보 완료가 아니다. 전 항목 `use_stage = "post_only"`.

## 탐색·후보 비교

- 실제 소스 확보 / 텍스트 전용 / 다운로드 금지의 요청 범위:
- 플랫폼·수익화·유료광고·고객사/수령자 이용 범위와 승인 근거:
- 자료처 정본: 루트 `media-source-registry.csv`(108곳; 라이선스 모델·상업 이용·크레딧·Content ID 위험·약관 확인일; 증명 아님, 작품 사본에서는 실제 정본 위치/버전 기록). 곡·소리 단위 권리는 여전히 아래 소스 원장에서 확인한다.
- 작품의 검색 기록 파일·버전: [검색 기록 양식](audio-search-log-template.csv)
- 필요 유형별 실제 검색한 사이트·검색어·필터·접근 차단·미탐색 범위:
- 큐별 후보 비교·선정/탈락 이유 (제목/태그가 아니라 실제 청취와 요구 적합성 근거):

## 확보 소스·권리·청취

- 작품의 소스 원장 파일·버전: [소스 원장 양식](audio-source-manifest-template.csv)

| cue_id | candidate_id | 로컬 경로·버전·SHA-256 | 원본·저작자 URL | 개별 라이선스·허용 범위·확인일·증빙 | 정확한 크레딧 | Content ID 상태·대응 | 다운로드·decode 상태 | 최종 파일 청취 구간·방법·관측 | 선정 상태·미해결 |
|---|---|---|---|---|---|---|---|---|---|

후보/권리 확인/다운로드/청취/채택 상태는 구분한다. 미확인을 완료로 채우지 않는다. 필수 큐의 파일·권리·최종 파일 청취가 미완이면 소스 확보는 partial/blocked다.

## sonic-dramaturgy

관객의 귀가 경험할 씬/컷 청취 설계([DES-68](../../docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md), craft 레퍼런스: [sonic-dramaturgy](../references/sonic-dramaturgy.md)). 큐 인벤토리가 "무슨 소리가 있는가"라면 이 블록은 "그 순간 관객이 무엇을 먼저 듣고 무엇이 사라지는가"다. 파서는 이 H2부터 다음 H2 전까지의 **첫 JSON fenced block 하나**만 읽는다. 주석·trailing comma·추가 JSON fence 금지.

작성 규칙 요약(전체 계약은 DES-68 §2.4):

- 필수 최상위 키: `schema`(`sonic-dramaturgy-v1`), `status`(`draft|confirmed`), `scene_arcs`, `cut_sound_cards`. 선택: `sonic_motifs`, `voice_moments`.
- 상세 컷 카드는 **우선 컷에만** 둔다: 첫 3초 hook, reveal/turn/button, 의도적 침묵·음악 dropout, 공간 음향 변화, 접촉·물리음 포인트, 감정 피크·subtext, 사운드가 전환을 이끄는 rhythmic anchor. 비우선 컷은 씬 아크를 상속하며 카드를 강제하지 않는다.
- 카드 필수: `cut`, `priority_reasons`, `dramatic_function`, `auditory_pov`, `sonic_focus`(큐 ID 하나 또는 `silence`). 이름만 있는 빈 카드는 설계가 아니다 — `must_hear`/`must_remove`/`silence`/`rhythm`/`take_acceptance`/`post_acceptance`/`post_notes` 중 최소 하나가 더 필요하다.
- `take_acceptance`는 생성 테이크 단계 조건이다. `post_only` 큐를 테이크에 요구하지 않고, 네이티브 우연 폴리는 `if native ...` 조건부로 적는다. `post_acceptance`는 최종 믹스 조건이며 포스트와 listening report가 소비한다.
- 시간은 기본 프로젝트 타임라인 초. 컷 내부 상대시간은 `*_in_cut_s`. picture lock 후 실제 타이밍은 최종 타임라인이 정본이며 이 블록은 의도 추적용이다.
- 음악의 정확한 진입/퇴장은 MSC가 정본이다. 여기에는 서사적 역할과 `dropout_ranges_s`만 적는다.
- `status`는 자체 점검 상태다. `draft`에서는 compile 결과가 `consumable:false`다.

```json
{
  "schema": "sonic-dramaturgy-v1",
  "status": "draft",
  "scene_arcs": [
    {
      "scene": "S01",
      "span_s": [0.0, 90.0],
      "sonic_thesis": "예: 사교적 웅성임이 점차 빠지고 물리적 권위만 남는다",
      "audience_experience": "예: 처음에는 군중 속에 있다가 폭로 장면에서 귀가 목소리에 붙는다",
      "dynamics_curve": [{"t": 0.0, "level": 0.55}, {"t": 68.0, "level": 0.85}],
      "density_curve": [{"t": 0.0, "density": "medium", "trend": "stable"}],
      "silence_plan": [{"range_s": [61.6, 63.4], "function": "pressure_reveal", "must_preserve": true}],
      "music_intent": {"msc_ref": "MSC-01", "role": "pressure_then_absent", "dropout_ranges_s": [[61.6, 69.2]]}
    }
  ],
  "sonic_motifs": [
    {
      "motif_id": "SOM-01",
      "name": "예: ebony_cane_authority",
      "subject": "CHR-08",
      "sound": "ebony cane striking polished marble",
      "meaning": "authority returning into the room",
      "introduced_in": "S01-C26",
      "recurrence_rule": "use only when the character's presence changes power",
      "avoid": ["generic walking rhythm"]
    }
  ],
  "cut_sound_cards": [
    {
      "cut": "S01-C26",
      "priority_reasons": ["reveal", "silence", "acoustic_event"],
      "dramatic_function": "authority_return",
      "auditory_pov": {"mode": "character", "subject": "CHR-01", "note": "주인공이 듣는 홀 기준"},
      "sonic_focus": "SFX-04",
      "motif_refs": ["SOM-01"],
      "layers": {
        "foreground": [{"cue": "SFX-04", "function": "impact_authority"}],
        "midground": [{"cue": "AMB-02", "function": "crowd_hush_and_breath"}],
        "background": [{"cue": "AMB-02", "function": "marble_hall_tail"}]
      },
      "must_hear": [
        {"event": "cane_tap_1", "approx_t_s": 68.2, "quality": "crisp dry attack with marble reflection"},
        {"event": "cane_tap_2", "approx_t_s": 68.9, "quality": "slightly firmer than tap 1"}
      ],
      "must_remove": [
        {"layer": "music", "range_s": [61.6, 69.2], "reason": "지팡이 타격이 홀을 지배해야 한다"}
      ],
      "silence": {"type": "pressure", "target_s": [1.2, 2.0], "before_event": "cane_tap_1"},
      "dynamics": {"before": 0.35, "impact": 0.85, "after": 0.20},
      "rhythm": {"relation_to_cut": "sound_leads_image", "lead_ms": [150, 300]},
      "space": {"loc": "LOC-16", "rt60_class": "hall", "surface": "polished marble", "distance": "medium_far"},
      "transition": {"in": "hard_cut", "out": "hold", "jl_role": "none"},
      "take_acceptance": [
        "if native cane impacts are present, two distinct impacts are audible",
        "no speech or generated music masks the physical impacts"
      ],
      "post_acceptance": [
        "two distinct cane impacts are audible in the final mix",
        "crowd reaction reads as held breath or gasp, not cheering"
      ],
      "post_notes": ["preserve accurate native foley when present"]
    }
  ],
  "voice_moments": [
    {
      "dialogue": "D002",
      "cuts": ["S01-C03"],
      "surface": "calm",
      "truth": "memorized humiliation becoming a threat",
      "breath": {"before_line": "short controlled inhale", "audible": false},
      "pause_after": "I counted every face",
      "pitch_direction": "level",
      "proximity": "close",
      "pace": "slower_than_neutral",
      "take_acceptance": ["no upward pleading inflection"]
    }
  ]
}
```

검증·컴파일: `python3 ../scripts/sonic_dramaturgy.py validate --project <ROOT> --route narrative-drama` 후 `compile`이 `sonic-dramaturgy-compile/1`을 만든다. 초안이 막막하면 `draft` 하위 커맨드가 보드·MSC·LOC를 읽어 병합용 초안을 만든다(SND 자동 수정 없음). 최종 믹스 후에는 `post/qa/listening-report-v1.json`으로 의도 대비 청취 결과를 남기고 `report` 하위 커맨드가 coverage를 검사한다.

## 포스트 인계

| cue_id | 컷·작품 시간 | 소스 in/out·단위 | 루프 구간·단위 | 전환·대사 덕킹 의도 | 파일 핀 | 증빙·크레딧 위치 | 수령자 원본 전달 허용 범위 | 미해결·다음 작업 |
|---|---|---|---|---|---|---|---|---|

- 설계 완료 판정과 근거:
- 필수 소스 확보 완료/partial/blocked 판정과 근거:
- 실제 파일・큐시트・검색/소스 기록・권리 증빙 묶음의 위치:
- 누락된 필수 큐·정확한 재개점:

실제 배치·트리밍·믹싱·마스터 검수는 포스트 담당이다. 위 사용 구간은 편집 지시이며 실제 적용/청취한 상태와 구분한다. 원장 등록은 감독이 수행한다.
