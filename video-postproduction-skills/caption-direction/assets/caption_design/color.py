"""Palette roles and sampled local contrast, not global accessibility claims."""
from __future__ import annotations
from dataclasses import dataclass
from .models import Palette, Sample, Bounds,RecipeId,LayoutConflict

def luminance(color: str) -> float:
    values=[int(color[i:i+2],16)/255 for i in (1,3,5)]
    linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in values]
    return sum(a*b for a,b in zip(linear,(.2126,.7152,.0722)))

def contrast(a: float,b: float) -> float:
    return (max(a,b)+.05)/(min(a,b)+.05)

def validate_render_pairs(recipe: RecipeId,palette: Palette,backing: bool) -> None:
    pairs: tuple[tuple[str,str],...]=()
    if recipe=="marker":
        pairs=((palette.outline,palette.accent),)
    elif recipe=="comparison_panel":
        pairs=((palette.base,palette.backing),(palette.accent,palette.backing))
    elif recipe=="step_card":
        pairs=((palette.base,palette.backing),)
    elif recipe=="progress_bar":
        pairs=((palette.accent,palette.backing),)
    elif backing and recipe in ("karaoke_highlight","underline_sweep"):
        pairs=((palette.base,palette.backing),(palette.accent,palette.backing))
    elif backing:
        foreground=palette.accent if recipe in ("color_emphasis","count_up","connector_arrow") else palette.base
        pairs=((foreground,palette.backing),)
    if any(contrast(luminance(a),luminance(b))<palette.contrast_min for a,b in pairs):
        raise LayoutConflict("locked_palette_contrast_conflict",recipe)

@dataclass(frozen=True,slots=True)
class ColorDecision:
    backing: bool
    reasons: tuple[str,...]
    measured: bool

@dataclass(frozen=True,slots=True)
class ColorRequest:
    palette: Palette
    samples: tuple[Sample,...]
    region: Bounds
    recipe: RecipeId

def choose_color(request: ColorRequest) -> ColorDecision:
    palette,samples,region=request.palette,request.samples,request.region
    # A sample only speaks for the region it was taken from. Samples inside one measured band
    # are valid for every event in that band even when the event's own frame window caught no
    # sample: a 10-event clip with 7 samples otherwise forced an opaque plate on the three
    # events that happened to miss one, which read as a contrast failure rather than the
    # sampling gap it really was. The decision stays honest by reporting sampled=False.
    covering=tuple(s for s in samples if s.region.contains(region))
    if covering:
        measured_samples=covering
        measured=True
    elif samples and all(s.region.contains(region) or region.contains(s.region) for s in samples):
        measured_samples=samples
        measured=False
    else:
        return ColorDecision(backing=True,reasons=("ROI coverage unknown; opaque backing proposed, not measured accessibility",),measured=False)
    fills=(palette.accent,) if request.recipe in ("color_emphasis","count_up","connector_arrow","progress_bar") else (palette.base,)
    if request.recipe in ("comparison_panel","karaoke_highlight","underline_sweep"):
        fills=(palette.base,palette.accent)
    worst=min(contrast(luminance(c),s.luminance) for c in fills for s in measured_samples)
    backing=worst<palette.contrast_min or any(s.edge_density>.15 for s in measured_samples)
    scope="sampled" if measured else "sampled-adjacent"
    return ColorDecision(backing=backing,reasons=(f"{scope} ROI minimum mean-luminance contrast={worst:.2f}; retain palette",),measured=measured)
