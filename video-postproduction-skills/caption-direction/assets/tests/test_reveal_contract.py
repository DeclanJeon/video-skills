"""Both renderers consume the same complete ordered visibility ranges."""
import pytest
from pydantic import ValidationError
from caption_design.models import TextEvent,Reveal,InputError

@pytest.mark.parametrize("ranges",[
    (Reveal(start=0,end=2,frame=0),),
    (Reveal(start=3,end=5,frame=0),Reveal(start=0,end=2,frame=15)),
])
def test_partial_or_backward_ranges_cannot_change_content_between_backends(ranges):
    with pytest.raises((ValidationError,InputError)):
        TextEvent(id="a",text="안녕 세계",start_frame=0,end_frame=30,recipe="word_reveal",reveals=ranges)

def test_disjoint_segments_accumulate_not_overlapping_prefixes():
    event=TextEvent(id="a",text="안녕 세계",start_frame=0,end_frame=30,recipe="word_reveal",
        reveals=(Reveal(start=0,end=2,frame=0),Reveal(start=3,end=5,frame=15)))
    assert event.reveals[-1].start==3
