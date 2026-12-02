# Caption motion2.1 — selection and execution semantics

Use this reference for the eight additional text recipes, typed motion_options, readable motion bounds, karaoke cue color, block underline, blur focus, or historical-plan recovery. Runtime fields/limits come from [the generated schema](../schemas/direction-v2.schema.json); current recipe×backend evidence comes from [the catalog](../catalogs/motion-recipes-v1.json) and actual acceptance(별도 아카이브 검증 리포트 참조).

## Select a purpose, then an explicit recipe

| Purpose | Recipe | Meaningful options |
|---|---|---|
| Quiet continuity | fade | entrance_frames, exit_frames |
| Information change | slide | direction, distance_em, entrance_frames, exit_frames |
| Controlled reveal | wipe_reveal | direction, entrance_frames |
| Small phrase emphasis | bounce | initial_scale, peak_scale, entrance_frames, settle_frames |
| Brief emphatic beat | shake | amplitude_em, cycles, shake_frames |
| Follow supplied speech cues | karaoke_highlight | recipe discriminator only; timing is in reveals |
| Phrase/block emphasis | underline_sweep | gap_em, thickness_em, entrance_frames |
| Title/transition focus | blur_focus | amount_em, entrance_frames |

High measured source activity favors a quieter proposal. Missing measurements remain unknown. Explicit choices retain their intent; conflicting timing/layout returns a typed conflict. Existing auto remains hold for busy samples, otherwise supplied reveal/small legacy phrase entrance; this expansion does not add random full-catalog auto selection.

`motion_options` is optional. When present, its recipe discriminator matches TextEvent.recipe, and only that variant's fields are accepted. Explicit timing is integer source-frame counts; em distances resolve against the actual fitted font size. Omitted timing uses profile/default policy with quantization/shortening reasons. Explicit values are not silently changed. Bounce initial_scale=null/omitted means the resolved default0.96, preserving omission through JSON round trips. With entrance_frames=0, an omitted initial pose permits peak→settle; an explicit initial pose conflicts rather than being ignored. Public callers select a finite preset, not output tracks/native paths/expressions. MotionPlan in a DirectionPlan is resolved output, rederived by structural QA.

## Karaoke: complete text, active color batch

Unlike word_reveal, karaoke_highlight keeps the entire phrase base-visible. Supplied reveals are disjoint, display-ordered character ranges covering every non-whitespace character. Sparse keyword-only cues are not supported. Simultaneous starts form one active batch: all its ranges accent together until the next distinct cue start; the old batch returns to base, and the final batch stays accented through event end. Before the first cue every range is base-colored. No cue hides, scales or independently positions a word.

Runnable event construction (combine with the DesignRequest example in [the execution reference](caption-v2.md)):
```python
from caption_design.models import TextEvent

event = TextEvent.model_validate_json('''{
  "id":"speech", "text":"포켓몬 등에 타자", "start_frame":0, "end_frame":60,
  "recipe":"karaoke_highlight", "motion_options":{"recipe":"karaoke_highlight"},
  "reveals":[{"start":0,"end":3,"frame":5},{"start":4,"end":6,"frame":5},{"start":7,"end":9,"frame":30}]
}''')
```
At frames0–4 all text is base;5–29 both 포켓몬 and 등에 accent;30–59 only 타자 accents. These are display/source-frame cues, not listening-approved alignment.

## Readable body and geometry

Body-affecting effects follow entrance → emphasis/settle → contiguous stable readable body → exit. Reserve at least200ms (ceil to the source grid), fully visible, stationary, sharp and within policy. Default phases can shorten only with reasons; an explicit effect that cannot retain real changing states and its readable window fails instead of becoming static. New schedules are bounded to9000 sampled states/event.

Karaoke color and underline drawing may overlap reading because the body remains complete, stationary and sharp. Underline v1 draws one line left-to-right below the entire block, including a multiline block; it is neither a baseline guess nor one line per word/row. Shared geometry keeps it clear of glyphs and under an appropriate backing when required. Animated marker fill is not this recipe.

blur_focus resolves body blur to zero before readable hold. Backing stays crisp; footage is unchanged. The measured envelope includes stroke and a conservative calibrated blur halo (not a mathematically finite Gaussian support). Actual pixels and the declared raster/alpha tolerance validate it.

Fit the complete phrase with actual font, native spaces and fixed hard lines inside motion-reserved safe geometry. Inspect slide/shake endpoints, bounce peaks, blur halo and underline extents, not just the hold frame. New text/backing/decoration share the group transform. Legacy phrase_pop deliberately retains its stationary peak-sized backing. Do not rewrite legacy visual behavior to impose the new group mechanism.

## Backend proof and approximations

The eight new text recipes have actual ASS/native matrix evidence; five legacy explanatory graphics still require native Text/Shape layers. A schema/property listing alone is not render verification. The executable catalog's new backend evidence is current only when its source fingerprint and tool/executable/package signature match its receipt. A missing renderer is blocked independently; it does not disable the available sibling.

ASS uses explicit source-frame states for the new effects, including clip/range color; unsupported clock grids fail before output. New ASS color composition uses RGB before output encoding to reduce chroma-fringe artifacts. Native uses editable text/shapes, shared sampled values, measured sharp-ink anchors, layer-space masks and Hold cue selectors. Between-frame interpolation and raster/codec pixels need not match ASS exactly. Zero reveal must actually hide the group, not rely on an ignored degenerate mask.

Inspect actual entrance/hold/peak/cue/exit PNGs, saved/reopened native properties and decoded video extent/hashes. A static phone-size sheet is visual evidence only. Rendering, perceptual playback, listening/sync, device/platform and rights each keep their own status.

## Historical2.0 plans

New design emits2.1; existing command/schema filenames retain v2 naming. `check --plan old.json` reports plan_revision_required and the original file-byte hash. Compile/preview of2.0 fails with StaleApproval before output, even with the historical hash. Inspection is not a legacy renderer/structural emulator.

Recover the original DesignRequest plus authoritative source/cue/font/profile choices, then design/check and approve the new hash. If those inputs are missing, ask for them; a saved DirectionPlan is not a lossless inverse request. In particular its profile is already source-scaled: feeding it back as an original reference profile double-scales layout. Never merely retag2.0 or insert defaults to reuse an old approval. Runtime, source, font, recipe or evidence-receipt changes require current acceptance.

## 렌더 증거 영수증 갱신

`assets/caption_design/` 아래 `.py`를 수정하면 `render-evidence.json`이 자동 만료되어 신규 모션 레시피가 `render_verified`에서 `implemented`로 내려간다. 수정 후에는 `python3 assets/record_render_evidence.py`로 실제 렌더 매트릭스(16건)를 다시 통과시켜 기록하고, `python3 assets/record_render_evidence.py --check`로 현재성을 확인한다. 한 건이라도 실패·skip이면 기록하지 않는다. 카탈로그 JSON이나 영수증 해시를 손으로 고치지 않는다.
