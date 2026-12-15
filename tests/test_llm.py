"""M5 LLM clients: requests, retries and errors (FR2, reliability NFR).

White-box tests: urlopen is replaced by a fake, so no request leaves the computer and no API key
is needed. The tests follow the code's branches: success, retryable error, fatal error, give up.
"""
import io
import json
import urllib.error

import pytest

from src import llm
from src.config import Model
from src.llm import GroqClient

pytestmark = pytest.mark.whitebox

GROQ = Model("test-groq", "groq", "org/test-model")
GROQ_OK = {"choices": [{"message": {"content": "مرحبا"}}]}


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")


class FakeResponse:
    def __init__(self, data):
        self.body = json.dumps(data).encode("utf-8")

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def http_error(code, message="error"):
    return urllib.error.HTTPError("https://api.test", code, "error", {}, io.BytesIO(message.encode()))


@pytest.fixture
def server(monkeypatch):
    """Replaces urlopen. Set server.outcomes to a list: a dict is returned as JSON, an Exception is raised."""
    class Server:
        outcomes, requests, sleeps = [], [], []

    def fake_urlopen(request, timeout):
        Server.requests.append(request)
        outcome = Server.outcomes[min(len(Server.requests), len(Server.outcomes)) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(outcome)

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(llm.time, "sleep", Server.sleeps.append)   # record each wait instead of waiting
    return Server


def test_rate_limit_is_retried_then_succeeds(server):
    server.outcomes = [http_error(429), GROQ_OK]
    assert GroqClient(GROQ).ask("system", "سؤال") == "مرحبا"
    assert len(server.requests) == 2
    assert len(server.sleeps) == 1


def test_gives_up_after_five_attempts(server):
    server.outcomes = [http_error(503, "overloaded")]
    with pytest.raises(RuntimeError, match="HTTP 503"):
        GroqClient(GROQ).ask("system", "سؤال")
    assert len(server.requests) == 5
    assert len(server.sleeps) == 4                             # no wait after the last attempt


def test_error_message_never_shows_the_key(server):
    server.outcomes = [http_error(401, "invalid api key")]
    with pytest.raises(RuntimeError) as error:
        GroqClient(GROQ).ask("system", "سؤال")
    assert "test-groq-key" not in str(error.value)
