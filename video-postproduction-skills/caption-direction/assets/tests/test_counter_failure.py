import pytest
from caption_design.models import CounterData,InputError
def test_unrepresentable_counter_is_a_typed_failure():
    with pytest.raises(InputError):
        CounterData(start=1e30,end=1e31,decimals=0).display(1)
