import pytest
from src import config
from src.pipeline import Benchmark
from helpers import fake_clients, make_intent, verdict_json

pytestmark = pytest.mark.whitebox

N_BOTS = len(config.CHATBOTS)


def test_second_run_repeats_no_work(db_with_intent):
    bench = Benchmark(db_with_intent, pause=0)
    clients = fake_clients(bench)
    bench.collect()
    bench.judge()
    calls = sum(c.chatbot_calls + c.judge_calls for c in clients.values())
    bench.collect()
    bench.judge()
    assert sum(c.chatbot_calls + c.judge_calls for c in clients.values()) == calls


def test_failed_answer_is_not_saved_and_is_retried_on_the_next_run(db_with_intent, capsys):
    bench = Benchmark(db_with_intent, pause=0)
    clients = fake_clients(bench)
    broken = config.CHATBOTS[0].name
    clients[broken].chatbot_reply = RuntimeError("HTTP 503: overloaded")
    bench.collect()
    assert "FAIL" in capsys.readouterr().out
    assert db_with_intent.table_counts().loc["answers", "rows"] == 4 * (N_BOTS - 1)

    clients[broken].chatbot_reply = "أحضر الهوية."           
    bench.collect()
    assert db_with_intent.table_counts().loc["answers", "rows"] == 4 * N_BOTS


def test_invalid_verdict_is_asked_once_more(db_with_intent):
    """One chatbot and one judge; only the first answer is judged."""
    bench = Benchmark(db_with_intent, sample=0, chatbots=config.CHATBOTS[:1],
                      judges=config.JUDGES[:1], pause=0)
    judge = fake_clients(bench, judge_replies=["not json", verdict_json()])[config.JUDGES[0].name]
    bench.collect()
    bench.entries = lambda: make_intent()[:1]                  
    bench.judge()
    assert judge.judge_calls == 2
    assert db_with_intent.table_counts().loc["scores", "rows"] == 1


@pytest.mark.parametrize("reply, calls", [(RuntimeError("HTTP 429: rate limit"), 1), ("not json", 2)])
def test_judge_retries_only_invalid_verdicts(db_with_intent, capsys, reply, calls):
    bench = Benchmark(db_with_intent, chatbots=config.CHATBOTS[:1], judges=config.JUDGES[:1], pause=0)
    judge = fake_clients(bench, judge_replies=[reply])[config.JUDGES[0].name]
    bench.collect()
    bench.entries = lambda: make_intent()[:1]                  # judge only the first answer
    bench.judge()
    assert judge.judge_calls == calls
    assert capsys.readouterr().out.count("FAIL") == 1
    assert db_with_intent.table_counts().loc["scores", "rows"] == 0
