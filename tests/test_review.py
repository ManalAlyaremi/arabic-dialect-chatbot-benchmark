import csv
import pytest
from src import config
from src.models import Answer, Verdict
from src.review import HumanReview, plain_text
from helpers import make_intent, verdict_json

JUDGE_A, JUDGE_B = "judge-a", "judge-b"


@pytest.fixture
def review(db):
    for number in range(5):
        db.add_entries(make_intent(f"I{number}"))
        for variety in config.VARIETIES:
            for bot in ("bot-a", "bot-b", "bot-c"):
                db.save_answer(Answer(f"I{number}-{variety}", bot, "**جواب**"))
    return HumanReview(db, fraction=1.0)


def read_sheet(review):
    with open(review.sheet_path, newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def fill_sheet(review, score):
    rows = read_sheet(review)
    for number, row in enumerate(rows):
        row.update({criterion: score(number) for criterion in config.CRITERIA})
    with open(review.sheet_path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    return rows


@pytest.mark.whitebox
def test_sheet_order_is_mixed_and_repeatable(review):
    order = [row.chatbot for row in review._pick_sample()]
    assert sum(a != b for a, b in zip(order, order[1:])) > 10  # blocks would change only twice
    assert order == [row.chatbot for row in review._pick_sample()]


@pytest.mark.blackbox
def test_sheet_hides_chatbot_and_markdown(review):
    review.make_sheet()
    rows = read_sheet(review)
    assert "chatbot" not in rows[0]
    assert {row["chatbot_response"] for row in rows} == {"جواب"}


@pytest.mark.blackbox
def test_plain_text_keeps_the_words():
    text = "## الرسوم\n*   **الإصدار:** 5 دولار\n1.  افتح `App`\n| أ | ب |\n|---|---|\n| 1 | 2 |"
    assert plain_text(text) == "الرسوم\n- الإصدار: 5 دولار\n1. افتح App\nأ - ب\n1 - 2"


@pytest.mark.blackbox
def test_kappa_is_separate_for_each_judge_and_variety(review):
    review.make_sheet()
    sample = review.db.sample()
    seen = {}                                                  # variety -> rows so far

    def human_score(row):                                      # 2, 4, 2, 4 ... within each variety
        seen[row["variety"]] = seen.get(row["variety"], 0) + 1
        return 4 if seen[row["variety"]] % 2 == 0 else 2

    scores = [human_score(row) for row in read_sheet(review)]
    for row, human in zip(fill_sheet(review, lambda number: scores[number]), scores):
        for judge, score in ((JUDGE_A, human), (JUDGE_B, 6 - human)):   # A always agrees, B never does
            category = "incomplete" if score == 2 else "none"
            verdict = Verdict.parse(verdict_json(*[score] * 5, category=category))
            review.db.save_score(*sample[row["item_id"]], judge, verdict)
    table = review.compare_by_judge()
    assert list(table.loc[JUDGE_A].index) == ["All"] + config.VARIETIES
    assert (table.loc[JUDGE_A, "kappa"] == 1).all()
    assert (table.loc[JUDGE_B, "kappa"] < 0).all()
    assert table.loc[(JUDGE_A, "All"), "ratings"] == 60 * 5    # 60 answers x 5 criteria
    assert review.compare()["ratings"] == 60 * 5


@pytest.mark.blackbox
def test_unscored_sheet_has_nothing_to_compare(review):
    review.make_sheet()
    assert review.compare() is None
    assert review.compare_by_judge() is None
