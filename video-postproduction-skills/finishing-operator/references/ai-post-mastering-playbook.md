# AI Video Postproduction Mastering Playbook (DES-106 Canon)

This canonical reference encodes the studio-grade AI postproduction finishing order,
color pipeline, advanced VFX/compositing handoffs, audio polishing rules, and archival
ops from `DES-106`. Machine-checked rules live in `cinematic_fx_ops.py`, `delivery_matrix.py`,
`sensory_split_qc.py`, and `postmortem_feedback.py`.

## 1. Non-Negotiable Pipeline Execution Order (`DV02`)

1. **Ingest & Conform:** Convert mixed VFR/FPS (`16/24/25/30fps`) and resolutions to Constant Frame Rate (`24fps` cinema or `30fps` web) + 10-bit mezzanine (`ProRes 422 HQ` / `DNxHR HQX`), normalize audio to `48kHz` stereo.
2. **Offline Proxy Edit & Picture Lock:** Cut on 1/4-resolution proxies (`960x540` / `1280x720`) through `Assembly -> Rough -> Fine -> Picture Lock`. Trim AI dead head (`0.3-0.5s`) and tail collapse (`1-2s`) to keep only the `Sweet Spot`. Apply `110-135%` retime on floaty non-dialogue AI clips.
3. **Lip-Sync & Facial Patch (Strictly AFTER Picture Lock, BEFORE Grade/Grain):** Run lip-sync (`LatentSync` / `Sync Labs` / `LivePortrait`) on locked edits, composite with feathered mouth/jaw mask + subtle unsharp mask + matching film noise so seam disappears; hide brittle long-speech lip-sync with OTS / reaction / insert L-cuts.
4. **AI Cleanup, Deflicker & Upscale (Strictly BEFORE Color Grade & Film Grain):** Apply cleanup/inpainting/1-2f optical-flow glitch replacement and `20-40%` deflicker (background-masked if moving subject ghosts). For Face Restoration (`CodeFormer`/`GFPGAN`), cap blend opacity at `60-80%` + `0.3-0.5px` micro-blur + matching noise to prevent plastic porcelain skin. Run upscale (`Proteus/Rhea` for live-action, `Gaia/Anime` for 2D/ink) BEFORE grading and grain. Bake heavy nodes via **Render-in-Place** (`ProRes`/`DNxHR`).
5. **Advanced Compositing & VFX Glue:**
   - **Atmosphere Layers:** Continuous dust, mist, smoke, rain, snow, or embers (`Screen`/`Add`, `10-30%` opacity) spanning 3-4 consecutive AI cuts to glue disparate seeds into one world.
   - **Optical Glue:** Light Wrap on bright backlights, subtle Halation/Glow on clipped highlights, edge Chromatic Aberration (`0.5-1px`), gentle Vignetting, and static Paper Texture (`Multiply`, `15-25%`) + `12fps`/`8fps` Posterize Time for 2D/ink.
   - **Hybrid VFX Handoffs:** Planar logo/label tracking for commercial packaging; Smart Vector optical-flow patches for clothing/skin glitches; Normal-Map extraction (`Depth Anything`/`Marigold`) for 3D post relighting when cut lighting mismatches; Z-Depth `Z-Defocus` & Depth Fog for true `85mm f/1.4` bokeh; 3D Camera Projection on high-res matte paintings for 0%-warp architectural moves; Roto/Matting + Light Wrap.
6. **Color Management — 7-Step Node Tree (32-bit Float DWG / ACEScct):**
   - Wrap 8-bit AI Rec.709 sources inside 32-bit Float `DaVinci Wide Gamut` / `ACEScct` (`CST In -> 7 Nodes -> CST Out Rec.709`).
   - Node order: `(1) Denoise / Deband (gradfun/dither) -> (2) Exposure / Black-White Lift/Gain (Waveform) -> (3) White Balance Shot Match (RGB Parade) -> (4) Secondary & Skin Tone Line (10-11 o'clock Vectorscope) -> (5) Power Window (+0.3-0.5 stop face focus) -> (6) Master Look + 90-100 IRE Highlight S-Curve Roll-off -> (7) Halation / Glow / Unified 35mm-16mm Film Grain (10-20%)`.
7. **Audio Micro-Editing, Vocal Chain & Mixing:**
   - **5-Stage Vocal Chain:** `HPF 80-100Hz -> De-noise/De-click -> Subtractive EQ (cut 250-400Hz mud, lift 2-4kHz presence) -> De-esser 5-8kHz -> Compressor (3:1-4:1, 3-6dB GR)` + **Worldizing Reverb** (`5-15%` wet matching scene space).
   - **Micro-Fades & Continuity:** Enforce `3-5ms` zero-crossing micro-fades on every audio clip edge; bridge dialogue gaps with space room tone (never digital `-inf` silence) and preserve natural pre-line inhales.
   - **Balance & Space:** Center-lock VO (`-12 to -6 dBFS`) and Sub-bass; pan ambience (`-35 to -25 dBFS`), foley, SFX (`-10 to -3 dBFS`), and BGM (`-24 to -18 dBFS` under dialogue / `-14 to -10 dBFS` solo) with `1-3kHz` EQ carving + `3-6dB` sidechain ducking; close scenes on beat-matched Music Stinger/Tail instead of lazy fade-out; verify **Mono Phase Compatibility** (`aphasemeter >= 0`).
8. **Encoding, Multi-Format Delivery & Archival Ops (`DV01`-`DV04`):**
   - Never use `ffmpeg -c copy` across heterogeneous AI clips (`DV01`); always full-render with explicit `-colorspace bt709 -color_primaries bt709 -color_trc bt709 -pix_fmt yuv420p -movflags +faststart`, Capped CRF 18, 2-Pass Linear `loudnorm` (`-14 LUFS`, `-1.0 dBTP`), AAC `48kHz 320kbps`.
   - For Shorts/Reels loops, crossfade the final `0.3s` audio tail into `0.0s` start (`apply_micro_fades_and_seamless_loop`).
   - Archive with 24-frame media handles (`Media Consolidate`), keeping 4-tier deliverables (`Archive 4K ProRes Textless + Full/M&E`, `YouTube 4K Soft Sub`, `Shorts 9:16 Burned Safe-Zone`, `Localization Pack: Textless + 5 Stems DX/AMB/FOLEY/SFX/BGM + M&E + Timecoded Script`).
   - Run **Sensory-Split Fresh-Eyes 3-Pass QC** (`Mute Pass`, `Audio-Only Blind Pass`, `Cross-Device Mobile Mono Pass`, `SQ01`-`SQ04`) and log bottlenecks to `postmortem_feedback.py` (`PM01`-`PM02`).

## 2. Silent Cinematic / Animatic 4 Rules

1. **Silent 3-Second Hook:** Open within 3 seconds on stark scale contrast, active crisis motion, or a striking visual mystery prop.
2. **Look-See-React 3-Cut Unit:** `[Character Eyes Widen CU] -> [Off-Screen Clue Insert] -> [Resolved Expression CU]`.
3. **Readable Whole-Body Silhouette:** Convey emotion through spine curvature, shoulder load, hand tension, and stride without dialogue.
4. **Stillness vs Motion Contrast:** Build tension with locked stills / ultra-slow pushes, then unleash full-motion AI clips only at climactic turns.
