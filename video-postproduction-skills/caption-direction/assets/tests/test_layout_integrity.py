from caption_design.qa import check
from caption_design.models import Bounds
from test_review_regressions import plan
def test_forged_smaller_bounds_do_not_hide_overflow():
    p=plan()
    item=p.events[0]
    tiny=Bounds(x=250,y=690,width=1,height=1)
    changed=item.model_copy(update={'layout':item.layout.model_copy(update={'bounds':tiny,'animated_bounds':tiny})})
    assert check(p.model_copy(update={'events':(changed,)})).structural=='FAIL'
