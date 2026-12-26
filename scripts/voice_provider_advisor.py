#!/usr/bin/env python3
"""No-default user-choice provider advisor (Image / Video / Music / Character Voice).

Core invariant:
- There is NO default generative provider (`default_provider = None`).
- The user ALWAYS chooses which provider to use (including `Other`), even if only
  one provider (e.g. Google Gemini / `gemflow`) is currently subscribed/detected.
- When a user only subscribes to Google Gemini (`gemflow`), the advisor clearly
  surfaces `gemflow` as a selectable all-in-one option for Image / Video / Music
  and still asks the user to confirm/select.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
from typing import Any


VOICE_OPTIONS: list[dict[str, Any]] = [
    {
        "number": 1,
        "id": "fish-audio",
        "label_ko": "Fish Audio (Drama 3 모델) — 자연스러운 연기톤·감정·호흡 표현 추천",
        "label_en": "Fish Audio (Drama 3) — Best for natural acting tone, emotion, and breath",
        "when_to_pick": "자연스러운 연기톤·드라마 대사·감정 기복이 중요할 때",
        "url": "https://fish.audio/",
        "requires": "Fish Audio 구독/API 또는 MCP 연결",
    },
    {
        "number": 2,
        "id": "elevenlabs",
        "label_ko": "ElevenLabs MCP — 이미 있는 보이스 클로닝 / 무료 10,000 크레딧 시작 추천",
        "label_en": "ElevenLabs MCP — Voice cloning & 10,000 free credits for free-tier users",
        "when_to_pick": "이미 만들어 둔 참조 목소리를 클로닝하거나 무료 10,000 크레딧으로 바로 시작할 때",
        "url": "https://elevenlabs.io/",
        "requires": "ElevenLabs 계정(무료 10,000 크레딧) + ElevenLabs MCP 연결",
    },
    {
        "number": 3,
        "id": "typecast",
        "label_ko": "Typecast — 한국어 내레이션·보이스 클로닝 추천",
        "label_en": "Typecast — Korean narration & voice cloning",
        "when_to_pick": "한국어 내레이션·다큐·쇼츠 낭독 또는 기존 보이스 클로닝이 필요할 때",
        "url": "https://typecast.ai/",
        "requires": "Typecast 구독 + Typecast MCP 연결",
    },
    {
        "number": 4,
        "id": "google-ai-studio-tts",
        "label_ko": "Google AI Studio TTS API — Gemini API만 연결해서 별도 TTS 생성",
        "label_en": "Google AI Studio TTS API — Generate TTS directly via Google Gemini API",
        "when_to_pick": "다른 TTS 구독 없이 Google Gemini / AI Studio API만으로 캐릭터 음성을 만들고 싶을 때",
        "url": "https://aistudio.google.com/",
        "requires": "Google AI Studio API 키 (`GEMINI_API_KEY`)",
    },
    {
        "number": 5,
        "id": "native-video-audio",
        "label_ko": "영상 모델 자체 동시 발화 (Native) — 별도 TTS 없이 영상 생성 시 함께 발화",
        "label_en": "Native Video-Model Speech — Generate dialogue directly inside video clips",
        "when_to_pick": "별도 TTS 구독 없이 Google Flow / Veo / Seedance 등 영상 생성 모델의 네이티브 음성으로 진행할 때",
        "url": "https://flow.google.com/",
        "requires": "native_audio 지원 영상 프로바이더 (예: gemflow / Google Flow)",
    },
    {
        "number": 6,
        "id": "other",
        "label_ko": "Other — 직접 입력 (다른 TTS 툴·로컬 녹음·별도 명령 지정)",
        "label_en": "Other — Custom provider, local voice file, or custom instruction",
        "when_to_pick": "위 목록 외 다른 보이스 툴이나 직접 녹음 파일·별도 워크플로우를 사용할 때",
        "url": "",
        "requires": "사용자 직접 지시",
    },
]


def detect_connected_providers(declared: list[str] | None = None) -> dict[str, bool]:
    """Detect available local CLIs/env keys plus any caller-declared MCP servers."""
    dec = {s.strip().lower() for s in (declared or []) if s.strip()}
    return {
        "gemflow": bool(shutil.which("gemflow") or "gemflow" in dec or "gemini" in dec or "google-flow" in dec),
        "flucto": bool(shutil.which("flucto") or "flucto" in dec),
        "fish-audio": bool("fish-audio" in dec or "fish_audio" in dec or os.environ.get("FISH_API_KEY")),
        "elevenlabs": bool("elevenlabs" in dec or os.environ.get("ELEVENLABS_API_KEY")),
        "typecast": bool("typecast" in dec or os.environ.get("TYPECAST_API_KEY")),
        "google-ai-studio-tts": bool("google-ai-studio" in dec or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
        "ace-music": bool("ace-music" in dec or "ace_music" in dec),
        "dreamina": bool(shutil.which("dreamina-canvas") or "dreamina" in dec),
        "wavespeed": bool("wavespeed" in dec),
        "openart": bool("openart" in dec),
        "newtake": bool("newtake" in dec),
    }


def build_routing_and_voice_plan(
    *,
    declared_providers: list[str] | None = None,
    gemini_only: bool = False,
    need_character_voice: bool = True,
) -> dict[str, Any]:
    detected = detect_connected_providers(declared_providers)
    other_media = any(detected[k] for k in ("dreamina", "wavespeed", "openart", "newtake", "ace-music"))
    is_gemini_only = gemini_only or (detected["gemflow"] and not other_media)

    if is_gemini_only:
        media_plan = {
            "mode": "gemini_only_selectable",
            "default_provider": None,
            "user_selection_required": True,
            "selectable_options": {
                "image": ["gemflow (Gemini Agent / Google Flow)", "Other"],
                "video": ["gemflow (Google Flow via='flow')", "Other"],
                "music": ["gemflow (Flow Music)", "Other"],
            },
            "note_ko": "프로바이더 기본값은 없습니다(사용자 직접 선택 필수). Google Gemini(`gemflow`)만 구독 중이라면 이미지·영상·음악을 모두 `gemflow`로 선택해 진행할 수 있습니다(또는 Other 직접 입력).",
            "note_en": "There is NO default provider (explicit user choice required). If you only subscribe to Google Gemini (`gemflow`), you may select `gemflow` for image, video, and music (or choose Other).",
        }
    else:
        media_plan = {
            "mode": "multi_provider_selectable",
            "default_provider": None,
            "user_selection_required": True,
            "selectable_options": {
                "image": ["gemflow", "openart", "wavespeed", "newtake", "dreamina", "Other"],
                "video": ["user-selected via scripts/video_providers.py detect + select", "Other"],
                "music": ["ace-music", "gemflow (Flow Music)", "dreamina", "Other"],
            },
            "note_ko": "프로바이더 기본값은 없습니다. 이미지·영상·음악·보이스 모두 사용자가 감지 목록(또는 Other)에서 직접 선택합니다.",
            "note_en": "There is NO default provider. The user explicitly selects image, video, music, and voice providers (or Other).",
        }

    detected_voice = [k for k in ("fish-audio", "elevenlabs", "typecast", "google-ai-studio-tts") if detected[k]]
    # Always require explicit user choice whenever character voice is needed (no default provider!)
    needs_voice_question = need_character_voice

    question_lines_ko = [
        "어떤 프로바이더를 사용할지는 사용자가 직접 결정합니다 (기본값 없음).",
        "캐릭터 보이스 생성 방식을 선택해 주세요 (번호 선택 또는 6번 Other로 직접 지시):",
        "• 자연스러운 연기톤·감정 표현을 원하시면 → 1번 Fish Audio (Drama 3 모델) 추천",
        "• 이미 만들어둔 목소리 클로닝이나 무료 크레딧(10,000 크레딧)으로 시작하려면 → 2번 ElevenLabs MCP 또는 3번 Typecast 추천",
        "• Gemini만 구독 중이면 → 4번 Google AI Studio TTS API 또는 5번 영상 모델 자체 발화(Native) 선택 가능",
        "",
    ]
    for opt in VOICE_OPTIONS:
        question_lines_ko.append(f"  {opt['number']}. {opt['label_ko']}")

    return {
        "detected": detected,
        "default_provider": None,
        "user_selection_required": True,
        "gemini_only_mode": is_gemini_only,
        "media_plan": media_plan,
        "detected_voice_providers": detected_voice,
        "ask_user_voice_choice": needs_voice_question,
        "voice_options": VOICE_OPTIONS,
        "question_prompt_ko": "\n".join(question_lines_ko),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--providers", default="", help="Comma-separated connected MCP/CLI provider names (e.g. gemflow,elevenlabs)")
    parser.add_argument("--gemini-only", action="store_true", help="Force Google Gemini / gemflow-only routing plan")
    parser.add_argument("--no-voice", action="store_true", help="Project does not need character voice / TTS")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    declared = [p.strip() for p in args.providers.split(",") if p.strip()]
    res = build_routing_and_voice_plan(
        declared_providers=declared,
        gemini_only=args.gemini_only,
        need_character_voice=not args.no_voice,
    )
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"[{res['media_plan']['mode']}] {res['media_plan']['note_ko']}")
        if res["ask_user_voice_choice"]:
            print()
            print(res["question_prompt_ko"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
