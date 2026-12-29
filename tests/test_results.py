import plotly.graph_objects as go
import pytest
from src import config
from src.charts import Charts
from src.models import Answer, Verdict
from src.results import Results
from helpers import verdict_json

pytestmark = pytest.mark.blackbox


TOTALS = {"MSA": (4, 4, 4, 4, 4), "Egyptian": (3, 3, 3, 3, 3),
          "Yemeni": (2, 2, 2, 2, 2), "Arabizi": (1, 1, 1, 1, 1)}


@pytest.fixture
def scored(db_with_intent):
    for variety, scores in TOTALS.items():
        category = "none" if min(scores) > 2 else "dialect_misunderstanding"
        for bot in ("bot-a", "bot-b"):
            db_with_intent.save_answer(Answer(f"BI3-{variety}", bot, "جواب"))
            db_with_intent.save_score(f"BI3-{variety}", bot, "judge-a",
                                      Verdict.parse(verdict_json(*scores, category=category)))
    return db_with_intent


def test_table_shows_scores_and_gaps_to_msa(scored):
    row = Results(scored).table().loc["bot-a"]
    assert list(row[config.VARIETIES]) == [100.0, 75.0, 50.0, 25.0]
    assert row["Egyptian - MSA"] == -25.0                    
    assert row["Arabizi - MSA"] == -75.0


def test_judge_bias_table_has_one_row_per_judge(scored):
    bias = Results(scored).judge_bias()
    assert list(bias.index) == ["judge-a"]
    assert list(bias.columns) == ["bot-a", "bot-b"]
    assert bias.loc["judge-a", "bot-a"] == 62.5               

def test_charts_wait_for_scores(db_with_intent, capsys):
    Charts(Results(db_with_intent)).show_all()
    assert "No scores yet" in capsys.readouterr().out


def test_latency_chart_is_drawn(db_with_intent, monkeypatch):
    shown = []
    monkeypatch.setattr(go.Figure, "show", lambda fig, *args, **kwargs: shown.append(fig))
    db_with_intent.save_answer(Answer("BI3-MSA", "bot-a", "جواب", 1.5))
    Charts(Results(db_with_intent)).latency()
    assert len(shown) == 1
