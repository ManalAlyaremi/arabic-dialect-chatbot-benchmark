import json
import pytest
from src.models import Verdict
from helpers import verdict_json

pytestmark = pytest.mark.blackbox


def test_valid_verdict_is_read():
    verdict = Verdict.parse(verdict_json(4, 3, 3, 4, 4))
    assert verdict.scores == [4, 3, 3, 4, 4]         
    assert verdict.total == 18
    assert verdict.category == "none"


@pytest.mark.parametrize("bad", [5, -1, 3.5, "3", True, None])
def test_score_must_be_a_whole_number_from_0_to_4(bad):
    data = json.loads(verdict_json())
    data["accuracy"] = bad                      
    with pytest.raises(ValueError, match="accuracy"):
        Verdict.parse(json.dumps(data))


def test_low_score_needs_an_error_category():
    with pytest.raises(ValueError, match="needs an error_category"):
        Verdict.parse(verdict_json(2, 4, 4, 4, 4, category="none"))
