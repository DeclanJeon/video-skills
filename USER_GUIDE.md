# 🎬 Video Skills — User Guide

**From a single idea to script, character voices, AI video generation, postproduction, and mastered delivery.**  
Designed to be intuitive and simple so you can understand your setup and produce your first video within 5 minutes.

---

## 1. Three Essentials Before You Start

1. **YOU decide which provider to use — there is NO default provider.**
   - `video-skills` has **no hardcoded default provider** for image, video, music, or character voice generation.
   - The agent will never silently pick a paid service for you; it always presents your detected/available options plus **`Other`** and runs exclusively with the provider you choose.
2. **Full automation requires provider subscriptions (or API keys) + MCP/CLI connections.**
   - `video-skills` is the studio orchestrator (Director + Production Supervisor + Postproduction Suite).
   - To generate actual AI images, videos, music, and voices automatically, connect the **MCP server or CLI** of the AI providers you choose to subscribe to.
   - Local editing, compositing, subtitles, and `-14 LUFS` audio mastering run **100% locally and free** via the open-source **ArtCraft Suite (`FilmCraft`, `EffectCraft`, `SoundCraft`) + FFmpeg**.
3. **Even a single subscription (e.g., Google Gemini only) works end-to-end!**
   - You do NOT need to subscribe to every provider. Just select the provider you already have (e.g. `gemflow`), and `video-skills` will build around your choice.

---

## 2. Recommended Setups by Subscription

### ✅ Plan A — "I only subscribe to Google Gemini" (Best All-in-One Value)
With just a Google Gemini / Google Flow subscription + **`gemflow`**, you cover images, videos, and music out of the box:

| Stage | Provider | What it does |
|---|---|---|
| **Images** | **`gemflow`** (Gemini Agent / Flow) | Character sheets, references, start/end keyframes |
| **Video** | **`gemflow`** (Google Flow) | Veo cinematic video clip generation |
| **Music / OST** | **`gemflow`** (Flow Music) | Scene-matched background score |
| **Character Voice** | **Google AI Studio TTS API**, **ElevenLabs MCP (10,000 free credits)**, or **Native Video Speech** | See Section 3 below |
| **Postproduction** | **ArtCraft 3-App Suite + FFmpeg** | Free local editing, VFX, subtitles, and mixing |

> **Tip:** Run `gemflow auth login --account main` once, and your agent can drive Gemini, Google Flow, and Flow Music automatically.

---

### ✅ Plan B — Full Studio Multi-Provider Stack
| Role | Recommended MCP / CLI | Why |
|---|---|---|
| **Video Generation** | **Google Flow (`gemflow`)**, **Dreamina (Seedance)**, **Newtake**, **WaveSpeed**, **OpenArt** | Pick by number right before production |
| **Expressive Acting Voices** | **Fish Audio (`Drama 3` model)** | Top-tier natural acting tone, breath, and emotional nuance |
| **Voice Cloning / Free Start** | **ElevenLabs MCP** *(💡 10,000 free credits on the free tier!)* | Ideal for instant voice cloning and free-tier prototyping |
| **Narration & Cloning** | **Typecast MCP** | Clean narration and voice cloning |
| **BGM / OST** | **Ace-Music MCP** or **Google Flow Music (`gemflow`)** | Dedicated scene-length scores |
| **Research & Clip Gathering** | **Flucto CLI** | Search YouTube/SNS references, download MP4/MP3, extract transcripts |
| **Postproduction** | **ArtCraft (`FilmCraft`, `EffectCraft`, `SoundCraft`) + FFmpeg** | Headless CLI automation + full desktop GUI editing |

---

## 3. How Character Voice Selection Works (Interactive Advisor)

When character voices are needed and no voice provider is locked yet, `video-skills` automatically asks you with clear numbered choices (`python3 scripts/voice_provider_advisor.py`):

1. **Want natural, expressive acting delivery?** → **Fish Audio** (featuring the **`Drama 3`** acting model)
2. **Already have a reference voice to clone, or want free starter credits?** → **ElevenLabs MCP** *(10,000 free credits for free users!)* or **Typecast**
3. **Only using Google Gemini?** → **Google AI Studio TTS API** (`GEMINI_API_KEY`) or **Native Video-Model Speech** (`audio_path="native"`)
4. **Prefer something else?** → Choose **`6. Other`** to specify your own TTS tool, local recording, or custom instruction.

---

## 4. How to Use It (3 Simple Steps)

1. **Verify your environment (once):**
   ```bash
   python3 scripts/preflight.py --mode onboarding --onboarding
   python3 scripts/quickstart_smoke.py
   ```
2. **Prompt your AI agent naturally:**
   - *Gemini-only example:* `"I only have Google Gemini (gemflow). Produce a 60-second rainy-night mystery drama from preproduction to final video, using ElevenLabs free MCP credits for character voices."`
   - *Preproduction-only example:* `"Create preproduction only (script, characters, storyboard, and 95%+ QA-verified English video prompts)."`
3. **Approve at just 3 Checkpoints (`CP-PRE` → `CP-PRO` → `CP-POST`):**
   - `video-skills` runs autonomously inside each phase and stops only at the 3 major review cards (plus credit/rights approvals).

---

## 5. Recommended Ecosystem Tools

Pair `video-skills` with these companion platforms & tools to supercharge your workflow:

| Tool / Platform | URL | Best For |
|---|---|---|
| **gemflow** | https://github.com/DeclanJeon/gemflow | Automate your existing Google Flow, Gemini, and Flow Music subscription limits |
| **Flucto** | https://github.com/DeclanJeon/flucto | Reference search, MP4/MP3 downloads, and clean transcript extraction |
| **Ponslink MI** | https://mi.ponslink.com | AI media insight & workflow companion platform |
| **FrameAtlas** | https://frameatlas.ponslink.com | **3,600+ curated video directing & camera prompt references** for inspiration and adaptation |
| **ArtCraft Suite** | https://getartcraft.com/ | Free open-source native NLE (`FilmCraft`), VFX (`EffectCraft`), and DAW (`SoundCraft`) |

---

## 6. Versioned Updates & Rollback

```bash
python3 scripts/update_pack.py --list-versions     # List all published versions
python3 scripts/update_pack.py                     # Update to latest (SHA-256 verified + auto-backup)
python3 scripts/update_pack.py --to-version 1.0.1  # Upgrade or pin to a specific version
python3 scripts/update_pack.py --rollback          # Instant rollback to previous version
```
