"""The SQLite database. All SQL for saving and loading data is in the Database class."""
import re                  # regular expressions, to spot personal data
import sqlite3             # SQLite comes with Python: no server is needed
from pathlib import Path

import pandas as pd        # query results are returned as tables

from . import config
from .models import Answer, Entry, Verdict

# The four tables. "IF NOT EXISTS" means running this again never deletes data.
SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (          -- the questions (4 varieties per intent)
    entry_id TEXT PRIMARY KEY, intent_id TEXT, domain TEXT, request_type TEXT,
    variety TEXT, question TEXT, reference_answer TEXT);
CREATE TABLE IF NOT EXISTS answers (          -- what each chatbot replied
    entry_id TEXT, chatbot TEXT, text TEXT, seconds REAL,
    PRIMARY KEY (entry_id, chatbot));
CREATE TABLE IF NOT EXISTS scores (           -- what each judge thought of each answer
    entry_id TEXT, chatbot TEXT, judge TEXT,
    intent INT, accuracy INT, completeness INT, task INT, language INT, total INT,
    category TEXT, rationale TEXT,
    PRIMARY KEY (entry_id, chatbot, judge));
CREATE TABLE IF NOT EXISTS sample (           -- answers picked for the human check
    item_id TEXT PRIMARY KEY, entry_id TEXT, chatbot TEXT);
"""


# An e-mail address, or 7 or more digits in a row (phone, card or ID number; Arabic digits too).
PERSONAL_DATA = re.compile(r"[\w.+-]+@[\w-]+\.\w+|(?:\d[\s-]?){7,}")


def find_problems(entries):
    """Check a set of questions. Returns a list of every problem found (empty = all good)."""
    problems, intents = [], {}                        # intents: intent_id -> its entries
    for entry in entries:
        allowed = {"domain": config.COMPANIES, "request_type": config.REQUEST_TYPES,
                   "variety": config.VARIETIES}       # the values each field may have
        for field, values in allowed.items():
            if getattr(entry, field) not in values:   # for example a misspelled variety
                problems.append(f"{entry.entry_id}: unknown {field} {getattr(entry, field)!r}")
        if PERSONAL_DATA.search(entry.question):      # a question must never hold real personal data
            problems.append(f"{entry.entry_id}: the question looks like it contains personal data")
        intents.setdefault(entry.intent_id, []).append(entry)   # group the entries by intent
    for intent_id, group in intents.items():
        problems += _intent_problems(intent_id, group)          # check each intent's four varieties
    return problems


def _intent_problems(intent_id, group):
    """One intent needs exactly one entry per variety, all sharing domain, type and reference answer."""
    problems = []
    varieties = [entry.variety for entry in group]
    missing = set(config.VARIETIES) - set(varieties)  # varieties this intent does not have
    if missing:
        problems.append(f"{intent_id}: missing {sorted(missing)}")
    if len(varieties) != len(set(varieties)):         # a set drops repeats, so a shorter set means a repeat
        problems.append(f"{intent_id}: a variety appears more than once")
    for field in ("domain", "request_type", "reference_answer"):
        if len({getattr(entry, field) for entry in group}) > 1:   # more than one different value
            problems.append(f"{intent_id}: {field} differs between its varieties")
    return problems