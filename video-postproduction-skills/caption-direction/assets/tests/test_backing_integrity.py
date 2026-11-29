from caption_design.qa import check
from test_ass_render import plan_for
def test_approved_repair_cannot_be_removed_from_unverified_background():
    p=plan_for(recipe='hold')
    assert p.events[0].backing
    changed=p.events[0].model_copy(update={'backing':False})
    assert check(p.model_copy(update={'events':(changed,)})).structural=='FAIL'
