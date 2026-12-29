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


@pytest.mark.parametrize("reply", [verdict_json() + "}",                       # a stray brace after it
                                   "```json\n" + verdict_json() + "\n```",     # inside a code block
                                   "Use {scores}: " + verdict_json()])         # braces in the text before it
def test_verdict_is_found_inside_other_text(reply):
    assert Verdict.parse(reply).total == 20


def test_reply_without_json_gives_a_clear_error():
    with pytest.raises(ValueError, match="no complete JSON object"):
        Verdict.parse("I cannot grade this.")
