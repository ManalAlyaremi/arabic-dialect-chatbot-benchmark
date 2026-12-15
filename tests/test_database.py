"""M3 Database: checking the question set and saving results (FR1, FR4, privacy NFR).

Black-box tests check find_problems() against the question-set rules.
White-box tests are chosen from the code: the transaction that is rolled back
and the parameterized SQL.
"""
from dataclasses import replace

import pytest

from src.database import find_problems
from src.models import Answer
from helpers import make_intent


# ------------------------------------------------------------ black-box: the question-set rules (FR1)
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
def test_bad_set_saves_nothing(db):
    with pytest.raises(ValueError, match="missing"):
        db.add_entries(make_intent()[:3])                  # incomplete intent
    assert db.table_counts().loc["entries", "rows"] == 0   # the transaction was undone


@pytest.mark.whitebox
def test_reply_text_cannot_change_the_sql(db_with_intent):
    """Parameterized queries: a reply that looks like SQL is stored as plain text (security NFR)."""
    attack = "x'); DROP TABLE answers; --"
    db_with_intent.save_answer(Answer("BI3-MSA", "bot", attack))
    assert db_with_intent.answers_for("BI3-MSA")[0].text == attack
    assert db_with_intent.table_counts().loc["answers", "rows"] == 1
