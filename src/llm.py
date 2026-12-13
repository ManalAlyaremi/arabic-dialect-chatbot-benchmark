"""Talking to the models. One client class per provider; all share the same ask() method."""
import json        # requests and replies are in JSON
import os                       # the API keys are environment variables
import random                # random part of the wait between retries
import time             # sleep before a retry
import urllib.error   # HTTP errors
import urllib.request        # sends HTTPS requests (no extra package needed)

from . import config
from .config import Model

RETRY_STATUS = {429, 500, 502, 503, 504}          # rate limit and server errors: wait and try again
MAX_TOKENS = 2048                    # the longest reply we accept


class LLMClient:
    """Base class. Sends one message to a model and returns its reply text.

    A subclass only says how its provider wants the request (_build_request) and where the
    reply text is in the answer (_read_text).
    """

    def __init__(self, model: Model, attempts=5):
        self.model = model
        self.attempts = attempts   # how many times a request may be tried

    def ask(self, system, user):
        """Send a system prompt and a user message; return the model's reply text."""
        url, headers, body = self._build_request(self._api_key(), system, user)   # provider-specific
        text = self._read_text(self._post(url, headers, body))                    # send, then find the text
        if not text or not text.strip():
            raise RuntimeError("empty response")   # an empty reply is a failure, not an answer
        return text

    def _api_key(self):
        name = config.API_KEY_NAMES[self.model.provider]    # e.g. GROQ_API_KEY
        key = os.environ.get(name)                 # load_env() put it there from .env
        if not key:
            raise RuntimeError(f"{name} is not set (see .env.example)")
        return key

    def _build_request(self, key, system, user):
        raise NotImplementedError            # each provider's subclass writes this

    def _read_text(self, data):
        raise NotImplementedError       # each provider's subclass writes this

    def _post(self, url, headers, body):
        """POST JSON. On rate limits and server errors, wait (as long as the server says) and retry."""
        headers = {"Content-Type": "application/json", "User-Agent": "arabic-cs-bench-simple", **headers}
        request = urllib.request.Request(url, json.dumps(body).encode("utf-8"), headers)   # with data = a POST
        for attempt in range(1, self.attempts + 1):        # attempt 1, 2, ... 5
            server_wait = 0
            try:
                with urllib.request.urlopen(request, timeout=120) as response:   # give up after 120 seconds
                    return json.loads(response.read().decode("utf-8"))           # success: the reply as a dict
            except urllib.error.HTTPError as error:        # the server answered with an error code
                message = error.read().decode("utf-8", "replace")[:300]
                out_of_credit = "insufficient_quota" in message or "credit balance" in message
                # stop now: an error that waiting cannot fix, the last attempt, or no credit left
                if error.code not in RETRY_STATUS or attempt == self.attempts or out_of_credit:
                    raise RuntimeError(f"HTTP {error.code}: {message}") from None
                server_wait = self._retry_after(error)     # the server may say how long to wait
            except (urllib.error.URLError, TimeoutError) as error:   # no connection, or too slow
                if attempt == self.attempts:
                    raise RuntimeError(f"network error: {error}") from None
            # wait 2, 4, 8 ... seconds (at most 60) times a random 0.5-1, or longer if the server asked (at most 90)
            time.sleep(max(min(60, 2 ** attempt) * random.uniform(0.5, 1), min(server_wait, 90)))

    @staticmethod
    def _retry_after(error):
        """Seconds the server asked us to wait (Retry-After header), or 0."""
        try:
            return float(error.headers.get("Retry-After") or 0)
        except ValueError:               # the header holds a date, not a number
            return 0

        class GroqClient(LLMClient):
    """Groq (OpenAI-style chat API)."""

    def _build_request(self, key, system, user):
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {key}"}       # the key goes in the Authorization header
        body = {"model": self.model.model_id, "max_completion_tokens": MAX_TOKENS,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        return url, headers, body

    def _read_text(self, data):
        return data["choices"][0]["message"]["content"]   # the text of the first reply


class GeminiClient(LLMClient):
    """Google Gemini."""

    def _build_request(self, key, system, user):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model.model_id}:generateContent"
        headers = {"x-goog-api-key": key}                  # Google expects the key in this header
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"maxOutputTokens": MAX_TOKENS}}
        return url, headers, body

    def _read_text(self, data):
        # a reply can come in several parts: join their text
        return "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"])


CLIENT_CLASSES = {"groq": GroqClient, "gemini": GeminiClient}   # provider -> its client class


def client_for(model: Model):
    """The right client for a model."""
    return CLIENT_CLASSES[model.provider](model)   # look up the class, then create a client for this model
