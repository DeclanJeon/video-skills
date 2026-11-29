# Caption Direction v2 — executable reference (new plans2.1)

Project-local; no package installation or global skill registration. Python 3.10+ with compatible Pydantic v2, typing_extensions, Pillow RAQM, numpy, Typer, FFmpeg/ffprobe/fontconfig; native output additionally needs the installed EffectCraft CLI. Run examples from the project root.

## One contract
Runtime definitions: `../assets/caption_design/models.py`, `values.py`, `events.py`; generated schema: `../schemas/direction-v2.schema.json`. Python imports below require `PYTHONPATH=caption-direction/assets`. Fonts bind exact path/hash, family/style, actual charset and license reference: resolve with `resolve_font(FontRequest(path=..., license_ref=...))`, not a guessed family label. A license reference is not rights clearance.

`AnalysisRequest` → `analyze` → `AnalysisReport` → `DesignRequest` → `design` → `DirectionPlan`. Both adapters use the same `CompileRequest` / `PreviewRequest` and results.

```bash
PYTHONPATH=caption-direction/assets python3 -m caption_design.cli --help
PYTHONPATH=caption-direction/assets python3 -m caption_design.cli analyze --request analysis-request.json --out analysis.json
python3 caption-direction/assets/orchestrator.py design --request design-request.json --out direction.json
python3 caption-direction/assets/orchestrator.py check --plan direction.json
python3 caption-direction/assets/orchestrator.py preview --plan direction.json --accepted-plan-hash APPROVED_SHA256 --out preview-new --frames 0,15,29
python3 caption-direction/assets/orchestrator.py compile --plan direction.json --accepted-plan-hash APPROVED_SHA256 --out export-new
```

`design` prints the exact `plan_hash` beside the output path. Obtain human approval of that plan before executing compile/preview. Export exclusively reserves a new or existing-empty output directory; any nonempty directory is refused before artifact writes. FFmpeg output is non-overwriting. Planning/checking does not render. `orchestrator.py analyze/render` remain legacy: v2 analysis uses the package CLI, not the legacy heuristic command. Structured execution errors exit nonzero; unknown renderer/recipe fails validation.

To create real requests without guessing JSON:
```python
from pathlib import Path
from caption_design.models import AnalysisReport, DesignRequest, TextEvent
from caption_design.typography import FontRequest, resolve_font
from caption_design.planner import design

font = resolve_font(FontRequest(path=Path("<OS_INSTALLED_FONT_PATH>"), license_ref="OFL; verify source license"))
event = TextEvent(id="hook", text="포켓몬 등에 올라탄다면", start_frame=0, end_frame=60, recipe="phrase_pop")
request = DesignRequest(analysis=AnalysisReport(width=1080,height=1920,duration_frames=60,events=(event,)), font=font)
Path("design-request.json").write_text(request.model_dump_json(indent=2))
plan = design(request)  # source-free fixture: not evidence about real footage
```

Result schemas: `../schemas/analysis-report-v2.schema.json`, `../schemas/compile-result-v2.schema.json`, `../schemas/preview-result-v2.schema.json`, `../schemas/qa-report-v2.schema.json`.

Request schemas (also generated): `../schemas/analysis-request-v2.schema.json`, `../schemas/design-request-v2.schema.json`, `../schemas/compile-request-v2.schema.json`, `../schemas/preview-request-v2.schema.json`.

Exact DesignRequest keys: required `analysis`, `font`; optional `renderer` (`ass`/`effectcraft`), `profile`, source-pixel `font_px`, hex `accent`, and `allow_disclosures` (default false). Example explicit override: `DesignRequest(analysis=report,font=font,renderer="effectcraft",accent="#00C8FF")`. The plan-only CLI does not accept a separate renderer flag: choose it in this request, then approve the resulting hash. Catalog `evidence_refs` resolve relative to `caption-direction/`.

## Input semantics
For fade/slide/wipe/bounce/shake, active karaoke color, block underline, blur and readable motion windows, **read [motion2.1 semantics](caption-motion-v2.1.md)**. It also defines inspection-only2.0 recovery; a historical schema version being parseable is not execution permission.
- Integer half-open frames `[start_frame,end_frame)`, rational FPS `{num,den}`; zero/reversed/out-of-source intervals fail. `protected` and `reveals` use Python character offsets into the complete logical phrase. Reveal ranges are disjoint, textual-order segments covering every non-space character. In word_reveal their visibility accumulates; in karaoke_highlight the complete phrase stays visible and those ranges select the active color batch. Example `안녕 세계`: `[0,2)` then `[3,5)`, not overlapping `[0,2)` then `[0,5)` prefixes. They are not independent word coordinates.
- Supply semantic labels/avoid regions with references. Evidence origins: measured / observed / inferred / proposed; null is unknown. Local sampling does not detect faces, products, game UI or emotion; no samples is not a quiet-scene observation.
- The neutral profile uses a reference 1080×1920 canvas; safe region and default font scale to source size. Explicit `event.region` and `font_px` are source pixels. Explicit request font/accent outranks the channel profile. Profile version, source/font hashes, all decisions and observations are included in the plan hash.
- Graphic payloads: comparison `left/right`; arrow `start/end` points; steps `labels`; counter numeric `start/end/unit/decimals`; progress `start/end` in0–1. No automatic values. For graphics, event `text` is the descriptive label; payload labels/numbers are visible. Counter decimals are supplied or inferred from endpoints (maximum6); native per-frame Hold keys are bounded to9000 frames. Changing counter/progress data needs at least2 visible frames; steps need at least one frame per label. All distinct counter strings are fit-checked and keep their approved hard lines.
- Sampled ROI mean-luminance contrast/edge/difference are a screen, not a per-pixel accessibility guarantee. Unknown coverage proposes backing; explicit palette retained. Review bright scene changes, small glyphs, UI and actual animation peak in rendered frames.

## Execution dependencies and display semantics
The plan/manifest binds `execution.adapter_version`, selected recipe versions and a source fingerprint of the active adapter/shared runtime. Runtime code/tool/executable/package changes and capability-receipt changes invalidate saved approvals even when text is unchanged; regenerate from the original DesignRequest and reapprove. A DirectionPlan.profile is already source-scaled and is not a safe inverse request. Fingerprints are conservative and may invalidate harmless shared-code edits.

`TextEvent.text` is the complete display phrase; optional `transcript_text` retains original speech. If they differ, ordered `display_aliases` supply source-character start/end, replacement and provenance reference; applying them must exactly produce text. Protected/reveal ranges always address display text. Raw caption CR/LF/tab/control characters are unsupported; line breaks belong to validated layout, not incoming ASS records.

Recipes declare phases, easing, applicability/avoidance, intensity, bounds and compatibility. Planned `phases` are integer entrance/emphasis/hold/exit frame budgets. Phrase-pop reserves a readable hold: auto can choose hold for a short event; an impossible explicit effect fails. Both adapters execute those same phase frames. Native labels compile planned hard lines and outline roles; counters/arrows honor backing. Actual opaque foreground/backing pairs must meet the selected threshold; conflicting locked overrides raise LayoutConflict rather than silently recoloring.

Source analysis counts decoded frames of the selected video stream, not a longer audio/container tail. VFR/unknown frame timing is explicitly unsupported; no silent retiming. ASS uses frame-aware centisecond boundaries and millisecond controls; unrepresentable boundaries fail explicitly rather than shift/collapse events.

## Backend limits and verification
`../catalogs/motion-recipes-v1.json` is the support/evidence index, generated from `motion.recipes()`. ASS and EffectCraft share the original text five and the eight additional text recipes defined in [motion2.1](caption-motion-v2.1.md). EffectCraft additionally supports comparison_panel, connector_arrow, step_card, count_up, progress_bar as native Text/Shape layers. New recipe backend evidence downgrades on source/runtime mismatch; an unavailable backend is blocked independently. Arbitrary 3D, behind-subject, morph/odometer references are not executors. ASS literal braces/backslashes fail explicitly; choose native output rather than altering content. ASS selects and verifies the exact packaged full face rather than generic bold. Native reopening needs the selected font installed; do not install silently.

Compile is not render. Actual preview emits frame files (optional silent video) and `artifacts` with SHA256, actual dimensions, source-frame indexes and decoded video frame count/FPS/duration; `rendered=PASS` establishes exercised local rendering only. Playback/listening/platform/rights stay `NOT_RUN` absent an independent attestation. Candidate alignment remains unreviewed. See base-engine acceptance(별도 아카이브 검증 리포트 참조) and motion expansion acceptance(별도 아카이브 검증 리포트 참조) for actual evidence and residual checks.
