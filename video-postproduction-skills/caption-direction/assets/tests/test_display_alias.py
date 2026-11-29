import pytest
from pydantic import ValidationError
from caption_design.models import TextEvent,DisplayAlias

def test_transcript_is_separate_from_explicit_display_alias():
    e=TextEvent(id='a',text='Pokémon 등에',transcript_text='포켓몬 등에',display_aliases=(DisplayAlias(start=0,end=3,replacement='Pokémon',reference='user-approved spelling'),),start_frame=0,end_frame=30)
    assert e.transcript_text=='포켓몬 등에'
    assert e.text=='Pokémon 등에'
    assert TextEvent.model_validate_json(e.model_dump_json())==e

def test_undocumented_or_out_of_range_alias_is_rejected():
    with pytest.raises(ValidationError):
        TextEvent(id='a',text='바뀐 문장',transcript_text='원문',start_frame=0,end_frame=30)
    with pytest.raises(ValidationError):
        TextEvent(id='a',text='Pokémon',transcript_text='포켓몬',display_aliases=(DisplayAlias(start=0,end=30,replacement='Pokémon',reference='user'),),start_frame=0,end_frame=30)
