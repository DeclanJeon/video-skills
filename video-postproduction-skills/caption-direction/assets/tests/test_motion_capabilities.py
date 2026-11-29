"""Probe evidence must not turn schema presence into rendered support."""
from __future__ import annotations
from _font_helper import TEST_FONT
from pathlib import Path
import numpy as np
from PIL import Image
from caption_design.typography import FontRequest, resolve_font


def test_actual_native_primitives_reopen_and_change_pixels(tmp_path: Path) -> None:
    from caption_design.capability_probes import NativeProbeRequest, run_native_probe
    font=resolve_font(FontRequest(path=TEST_FONT,license_ref='OFL'))
    result=run_native_probe(NativeProbeRequest(font=font,output_dir=tmp_path/'actual'))
    arrays=[np.asarray(Image.open(path).convert('RGB')) for path in result.images]
    assert arrays[0].max()==0  # explicitly hidden zero mask/opacity, never a full-phrase flash
    assert arrays[-1].max()>200
    assert np.any(arrays[4]!=arrays[3])  # active-range color changed
    assert np.any(arrays[1][180:300]!=arrays[2][180:300])  # isolated body blur, same position/scale/color
    assert np.any(arrays[6]!=arrays[5])  # actual scale keys
    assert np.count_nonzero(arrays[7][180:300])<np.count_nonzero(arrays[8][180:300])  # actual mask path keys
    assert result.project.is_file() and result.property_tree.is_file()


def test_discovery_records_real_runtime_and_only_schema_evidence(tmp_path: Path) -> None:
    from caption_design.capabilities import CapabilityProbeRequest, probe_capabilities
    result=probe_capabilities(CapabilityProbeRequest(renderer='effectcraft',output_dir=tmp_path/'probe'))
    assert result.runtime.version.startswith('effectcraft-cli ')
    assert result.runtime.path.is_file()
    assert len(result.runtime.sha256)==64
    assert {p.id for p in result.primitives}=={'opacity','translation','scale','clip','blur','range_fill','underline'}
    assert all(p.status=='schema_observed' for p in result.primitives)
    assert (tmp_path/'probe'/'capabilities.json').is_file()
