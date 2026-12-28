import pytest
from src import config
from src.metrics import Metrics
from src.models import Answer, Verdict
from helpers import verdict_json

pytestmark = pytest.mark.blackbox

JUDGE = config.JUDGES[0].name
SECONDS = {"MSA": 1.0, "Egyptian": 2.0, "Yemeni": 3.0, "Arabizi": 4.0}   # mean 2.5, median 2.5


@pytest.fixture
def timed(db_with_intent):
    for variety, seconds in SECONDS.items():
        db_with_intent.save_answer(Answer(f"BI3-{variety}", "bot-a", "جواب", seconds))
    for variety in ("MSA", "Egyptian"):                       # the judge scored only two of the four answers
        scores = (4, 4, 4, 4, 4) if variety == "MSA" else (2, 2, 2, 2, 2)
        category = "none" if variety == "MSA" else "dialect_misunderstanding"
        db_with_intent.save_score(f"BI3-{variety}", "bot-a", JUDGE,
                                  Verdict.parse(verdict_json(*scores, category=category)))
    return db_with_intent


def test_latency_reports_mean_median_and_p95(timed):
    row = Metrics(timed).latency().loc["bot-a"]
    assert row["answers"] == 4
    assert row["mean_s"] == 2.5
    assert row["median_s"] == 2.5
    assert row["p95_s"] == pytest.approx(3.85)
    assert row["max_s"] == 4.0


def test_latency_by_variety_keeps_the_variety_order(timed):
    table = Metrics(timed).latency_by_variety()
    assert list(table.columns) == config.VARIETIES
    assert list(table.loc["bot-a"]) == [1.0, 2.0, 3.0, 4.0]


def test_throughput_with_and_without_the_pause(timed):
    row = Metrics(timed, pause=0.5).throughput().loc["bot-a"]
    assert row["model_only_per_min"] == 24.0                  # 60 / 2.5
    assert row["with_pause_per_min"] == 20.0                  # 60 / 3.0


def test_verdict_completion_counts_missing_verdicts(timed):
    table = Metrics(timed).verdict_completion()
    assert table.loc[JUDGE, "expected"] == 4
    assert table.loc[JUDGE, "saved"] == 2
    assert table.loc[JUDGE, "rate_pct"] == 50.0


def test_categories_are_shares_that_add_up_to_100(timed):
    row = Metrics(timed).categories().loc["bot-a"]
    assert row["none"] == 50.0
    assert row["dialect_misunderstanding"] == 50.0
    assert row.sum() == 100.0


def test_summary_has_score_gap_and_speed(timed):
    row = Metrics(timed).summary().loc["bot-a"]
    assert row["mean_score_pct"] == 75.0                      # (100 + 50) / 2
    assert row["dialect_gap_pts"] == -50.0                    # 50 - 100
    assert row["median_s"] == 2.5
    assert row["answers_per_min"] == 20.0


def test_empty_database_gives_empty_tables(db_with_intent):
    metrics = Metrics(db_with_intent)
    assert metrics.latency().empty
    assert metrics.throughput().empty
    assert metrics.categories().empty
    assert metrics.verdict_completion()["rate_pct"].eq(0).all()
