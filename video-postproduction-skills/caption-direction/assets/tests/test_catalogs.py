"""Published machine-readable assets are generated from runtime models."""
from pathlib import Path
import json
import shutil

import pytest
from caption_design.models import DirectionPlan,MotionRecipe,ChannelProfile
from caption_design.motion import recipes
ROOT=Path(__file__).resolve().parents[2]

# recipes() derives evidence state from render-evidence.json plus renderer availability:
# without the private effectcraft renderer the effectcraft entries degrade to blocked, so
# the catalog equality can only hold on a machine with the real renderer (same boundary as
# the render-evidence gate).
needs_effectcraft = pytest.mark.skipif(shutil.which("effectcraft-cli") is None, reason="effectcraft-cli absent — runtime evidence states degrade without the renderer")

def test_schema_has_no_contract_drift():
    assert json.loads((ROOT/"schemas"/"direction-v2.schema.json").read_text())==DirectionPlan.model_json_schema()

@needs_effectcraft
def test_catalog_recipe_support_and_evidence():
    catalog=json.loads((ROOT/"catalogs"/"motion-recipes-v1.json").read_text())
    parsed=tuple(MotionRecipe.model_validate(x) for x in catalog["recipes"])
    assert parsed==recipes()
    from caption_design.values import NEW_RECIPES
    assert all(x.evidence_refs for x in parsed)
    assert all(x.evidence_state=="render_verified" for x in parsed if x.id not in NEW_RECIPES)
    assert all(len(x.backend_evidence)==2 for x in parsed if x.id in NEW_RECIPES)
    for recipe in parsed:
        assert all((ROOT/ref.split("::")[0]).is_file() for ref in recipe.evidence_refs)

def test_neutral_profile_matches_runtime():
    assert ChannelProfile.model_validate_json((ROOT/"catalogs"/"neutral-shortform-v1.json").read_text())==ChannelProfile()
