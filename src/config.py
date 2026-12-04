"""Settings: folders, models and the scoring rubric. To change the models, edit CHATBOTS and JUDGES."""
import os                           # reads environment variables (the API keys)
from dataclasses import dataclass   # writes __init__, __repr__ and == for small data classes
from pathlib import Path            # file paths that work on Windows, macOS and Linux


@dataclass(frozen=True)             # frozen=True: a Model cannot be changed after it is created
class Model:
    """One language model we can call."""
    name: str          # the label we use in tables and charts
    provider: str      # "groq" or "gemini"
    model_id: str      # the id the provider's API expects


# Folders. Every path is built from ROOT, so the app works wherever the folder is copied.
ROOT = Path(__file__).resolve().parent.parent   # this file is src/config.py, so ROOT is the folder above src/
DATA = ROOT / "data"                    # questions, policy sheets and the database
DB_PATH = DATA / "bench.db"             # SQLite: questions, answers, scores
POLICY_DIR = DATA / "policies"          # the three fictional company policy sheets

# Only free models. The judges also appear as chatbots.
# Model(label in tables, provider, id the provider's API expects)
CHATBOTS = [                                                            # the three models being tested
    Model("gpt-oss-120b", "groq", "openai/gpt-oss-120b"),               # OpenAI open-weight model, run by Groq
    Model("qwen3.8-27b", "groq", "qwen/qwen3.8-27b"),                   # Alibaba Qwen model, run by Groq
    Model("gemini-3.5-flash-lite", "gemini", "gemini-3.5-flash-lite"),  # Google model, Gemini API
]
JUDGES = [                                                              # the two models that score the answers
    Model("gemini-3.5-flash-lite", "gemini", "gemini-3.5-flash-lite"),  # judges answers, including its own
    Model("qwen3.8-27b", "groq", "qwen/qwen3.8-27b"),                   # judges answers, including its own
]
# gpt-oss-120b is never a judge, so it is the fair comparison when step 6 checks for self-preference.
API_KEY_NAMES = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY"}   # provider -> name of its key in .env


# The four ways a customer can write the same question. MSA comes first: every gap is measured against it.
VARIETIES = ["MSA", "Egyptian", "Yemeni", "Arabizi"]
REQUEST_TYPES = {"informational": 8, "procedural": 8, "problem": 4}   # intents wanted per domain
COMPANIES = {  # domain -> (company name, policy file)
    "banking": ("Nakheel Bank", "nakheel_bank.md"),                   # fictional bank
    "telecom": ("Sahab Telecom", "sahab_telecom.md"),                 # fictional phone and internet company
    "government": ("Bawaba Government Services Portal", "bawaba_portal.md"),   # fictional government portal
}


# The scoring rubric the judges follow.
CRITERIA = ["intent", "accuracy", "completeness", "task", "language"]   # each scored 0 to 4
CATEGORIES = ["none", "dialect_misunderstanding", "intent_misread", "inaccurate_or_fabricated",
              "incomplete", "inappropriate_language"]   # the error a judge names; "none" when no score is low
LOW_SCORE = 2        # a score this low (or lower) needs an error category; otherwise the category is "none"
MAX_TOTAL = 4 * len(CRITERIA)   # best total: 5 criteria x 4 points = 20


def load_env():
    """Read KEY=value lines from simple/.env (or the parent folder's .env) into the environment."""
    for path in (ROOT / ".env", ROOT.parent / ".env"):     # the project folder first, then the folder above
        if path.is_file():
            # utf-8-sig drops the invisible mark (BOM) that some Windows editors put at the start of a file
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                if "=" in line and not line.strip().startswith("#"):   # skip comments and lines with no "="
                    key, _, value = line.partition("=")                  # split at the first "=" only
                    # remove spaces and quotes; setdefault never replaces a key that is already set
                    os.environ.setdefault(key.strip(), value.strip().strip("'\""))


load_env()   # runs once, the first time the app imports config