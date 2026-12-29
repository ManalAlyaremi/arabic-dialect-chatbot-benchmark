from dataclasses import replace
import pytest
from src.database import find_problems
from src.models import Answer, Verdict
from helpers import make_intent, verdict_json


# ------------------------------------------------------------ black-box: the question-set rules (FR1)
@pytest.mark.blackbox
def test_complete_intent_has_no_problems():
    assert find_problems(make_intent()) == []


@pytest.mark.blackbox
def test_missing_variety_is_reported():
    problems = find_problems(make_intent()[:3])           # no Arabizi
    assert problems == ["BI3: missing ['Arabizi']"]


@pytest.mark.blackbox
def test_variety_used_twice_is_reported():
    entries = make_intent()
    entries[3] = replace(entries[3], entry_id="BI3-extra", variety="MSA")   # two MSA, no Arabizi
    assert any("more than once" in p for p in find_problems(entries))

@pytest.mark.blackbox
@pytest.mark.parametrize("text", ["راسلني على ali@example.com",
                                  "رقمي 0777123456",
                                  "رقمي ٠٧٧٧١٢٣٤٥٦",                # Arabic-Indic digits
                                  "my card is 4111-1111-1111"])
def test_question_with_personal_data_is_refused(text):
    entries = make_intent()
    entries[0] = replace(entries[0], question=text)
    assert any("personal data" in p for p in find_problems(entries))


# ------------------------------------------------------------ white-box: saving and transactions
@pytest.mark.whitebox
def test_complete_intent_is_saved(db):
    db.add_entries(make_intent())
    assert db.table_counts().loc["entries", "rows"] == 4
    assert len(db.entries()) == 4

@pytest.mark.whitebox
def test_bad_set_saves_nothing(db):
    with pytest.raises(ValueError, match="missing"):
        db.add_entries(make_intent()[:3])                  # incomplete intent
    assert db.table_counts().loc["entries", "rows"] == 0   # the transaction was undone

@pytest.mark.whitebox
def test_answer_and_score_are_saved_and_found(db_with_intent):
    db = db_with_intent
    assert not db.has_answer("BI3-MSA", "bot")
    db.save_answer(Answer("BI3-MSA", "bot", "جواب", 1.5))
    assert db.has_answer("BI3-MSA", "bot")
    assert db.answers_for("BI3-MSA") == [Answer("BI3-MSA", "bot", "جواب", 1.5)]

    db.save_score("BI3-MSA", "bot", "judge", Verdict.parse(verdict_json(4, 3, 3, 4, 4)))
    assert db.has_score("BI3-MSA", "bot", "judge")
    assert db.judge_scores_for("BI3-MSA", "bot") == [[4, 3, 3, 4, 4]]


@pytest.mark.whitebox
def test_new_question_wording_deletes_its_old_answers_and_scores(db_with_intent):
    db = db_with_intent
    db.save_answer(Answer("BI3-MSA", "bot", "جواب"))
    db.save_score("BI3-MSA", "bot", "judge", Verdict.parse(verdict_json()))
    changed = [replace(e, question="ما الأوراق اللازمة؟") if e.variety == "MSA" else e for e in make_intent()]
    db.add_entries(changed)
    assert not db.has_answer("BI3-MSA", "bot")             # answered a question that no longer exists
    assert not db.has_score("BI3-MSA", "bot", "judge")

@pytest.mark.whitebox
def test_reply_text_cannot_change_the_sql(db_with_intent):
    """Parameterized queries: a reply that looks like SQL is stored as plain text (security NFR)."""
    attack = "x'); DROP TABLE answers; --"
    db_with_intent.save_answer(Answer("BI3-MSA", "bot", attack))
    assert db_with_intent.answers_for("BI3-MSA")[0].text == attack
    assert db_with_intent.table_counts().loc["answers", "rows"] == 1
