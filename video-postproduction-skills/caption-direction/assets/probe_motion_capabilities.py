# /// script
# requires-python = ">=3.10"
# dependencies = ["pydantic>=2", "typer", "Pillow", "typing_extensions"]
# ///
# How to run: python3 03_스킬/assets/probe_motion_capabilities.py --out NEW_DIR
"""Local, explicit native probes; no installation or support promotion."""
from __future__ import annotations
from pathlib import Path
from typing import Annotated
import typer
from caption_design.capabilities import CapabilityProbeRequest, probe_capabilities
from caption_design.capability_probes import NativeProbeRequest, run_native_probe
from caption_design.typography import FontRequest, resolve_font
from caption_design.output import reserve_output
from caption_design.values import canonical_hash


def main(out: Annotated[Path,typer.Option()]) -> None:
    root=reserve_output(out,canonical_hash(CapabilityProbeRequest(renderer='effectcraft',output_dir=out)))
    font=resolve_font(FontRequest(path=Path(__file__).parent/'fonts'/'WantedSans-Black.ttf',license_ref='OFL'))
    _=probe_capabilities(CapabilityProbeRequest(renderer='effectcraft',output_dir=root/'schema'))
    for radius in (4,8,16,32):
        result=run_native_probe(NativeProbeRequest(font=font,output_dir=root/f'blur-{radius}',blur_amount_px=radius))
        typer.echo(result.model_dump_json())

if __name__=='__main__':
    typer.run(main)
