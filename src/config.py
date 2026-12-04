"""Settings: folders, models and the scoring rubric. To change the models, edit CHATBOTS and JUDGES."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Model:
    """One language model we can call."""
    name: str          # the label we use in tables and charts
    provider: str      # "groq" or "gemini"
    model_id: str      # the id the provider's API expects


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB_PATH = DATA / "bench.db"             # SQLite: questions, answers, scores
POLICY_DIR = DATA / "policies"          # the three fictional company policy sheets