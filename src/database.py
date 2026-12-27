import re
import sqlite3
from pathlib import Path

import pandas as pd

from . import config
from .models import Answer, Entry, Verdict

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
    problems, intents = [], {}
    for entry in entries:
        allowed = {"domain": config.COMPANIES, "request_type": config.REQUEST_TYPES,
                   "variety": config.VARIETIES}
        for field, values in allowed.items():
            if getattr(entry, field) not in values:
                problems.append(f"{entry.entry_id}: unknown {field} {getattr(entry, field)!r}")
        if PERSONAL_DATA.search(entry.question):
            problems.append(f"{entry.entry_id}: the question looks like it contains personal data")
        intents.setdefault(entry.intent_id, []).append(entry)
    for intent_id, group in intents.items():
        problems += _intent_problems(intent_id, group)
    return problems


def _intent_problems(intent_id, group):
    problems = []
    varieties = [entry.variety for entry in group]
    missing = set(config.VARIETIES) - set(varieties)
    if missing:
        problems.append(f"{intent_id}: missing {sorted(missing)}")
    if len(varieties) != len(set(varieties)):
        problems.append(f"{intent_id}: a variety appears more than once")
    for field in ("domain", "request_type", "reference_answer"):
        if len({getattr(entry, field) for entry in group}) > 1:
            problems.append(f"{intent_id}: {field} differs between its varieties")
    return problems


class Database:

    def __init__(self, path=None):
        self.path = Path(path or config.DB_PATH)
        self.path.parent.mkdir(exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.executescript(SCHEMA)
        print("database:", f"{self.path.parent.name}/{self.path.name}")

    # ------------------------------------------------------------ general
    def query(self, sql, params=()):
        return pd.read_sql_query(sql, self.conn, params=params)

    def table_counts(self):
        tables = ["entries", "answers", "scores", "sample"]
        counts = {t: self.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        return pd.DataFrame({"rows": counts})

    def reset(self):
        with self.conn:
            for table in ("answers", "scores", "sample"):
                self.conn.execute(f"DELETE FROM {table}")

    # ------------------------------------------------------------ questions
    def entries(self):
        rows = self.query("SELECT * FROM entries ORDER BY entry_id").to_dict("records")
        entries = [Entry(**row) for row in rows]
        if not entries:
            raise ValueError("no questions in the database yet: add some with db.add_entries([...])")
        problems = find_problems(entries)
        if problems:
            raise ValueError("\n".join(problems))
        return entries

    def add_entries(self, entries):
        with self.conn:                                     # an error inside undoes everything
            before = {entry.entry_id: entry for entry in self._read_entries()}
            self.conn.executemany("INSERT OR REPLACE INTO entries VALUES (?,?,?,?,?,?,?)",
                                  [tuple(vars(entry).values()) for entry in entries])
            problems = find_problems(self._read_entries())
            if problems:
                raise ValueError("\n".join(problems))
            for entry in entries:
                self._delete_outdated_results(before.get(entry.entry_id), entry)

    def _read_entries(self):
        rows = self.conn.execute("SELECT * FROM entries ORDER BY entry_id").fetchall()
        return [Entry(*row) for row in rows]

    def _delete_outdated_results(self, old, new):
        if old is None:
            return
        if old.question != new.question:
            tables = ["answers", "scores", "sample"]
        elif old.reference_answer != new.reference_answer:
            tables = ["scores"]
        else:
            return
        for table in tables:
            self.conn.execute(f"DELETE FROM {table} WHERE entry_id=?", (new.entry_id,))

    def distribution(self):
        counts = self.query("""SELECT domain, request_type, COUNT(DISTINCT intent_id) AS intents
                               FROM entries GROUP BY domain, request_type""")
        table = counts.pivot(index="domain", columns="request_type", values="intents")
        return table.reindex(columns=list(config.REQUEST_TYPES)).fillna(0).astype(int)

    # ------------------------------------------------------------ answers
    def has_answer(self, entry_id, chatbot):
        row = self.conn.execute("SELECT 1 FROM answers WHERE entry_id=? AND chatbot=?",
                                (entry_id, chatbot)).fetchone()
        return row is not None

    def save_answer(self, answer: Answer):
        with self.conn:
            self.conn.execute("INSERT INTO answers VALUES (?,?,?,?)",
                              (answer.entry_id, answer.chatbot, answer.text, answer.seconds))

    def answers_for(self, entry_id):
        rows = self.conn.execute("SELECT entry_id, chatbot, text, seconds FROM answers "
                                 "WHERE entry_id=? ORDER BY chatbot", (entry_id,)).fetchall()
        return [Answer(*row) for row in rows]

    def answers_with_questions(self):
        return self.query("""SELECT a.entry_id, a.chatbot, a.text, e.variety, e.question, e.reference_answer
                             FROM answers a JOIN entries e USING (entry_id)
                             ORDER BY a.entry_id, a.chatbot""")

    # ------------------------------------------------------------ scores
    def has_score(self, entry_id, chatbot, judge):
        row = self.conn.execute("SELECT 1 FROM scores WHERE entry_id=? AND chatbot=? AND judge=?",
                                (entry_id, chatbot, judge)).fetchone()
        return row is not None

    def save_score(self, entry_id, chatbot, judge, verdict: Verdict):
        with self.conn:
            self.conn.execute("INSERT INTO scores VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                              (entry_id, chatbot, judge, *verdict.scores, verdict.total,
                               verdict.category, verdict.rationale))

    def judge_scores_for(self, entry_id, chatbot):
        columns = ", ".join(config.CRITERIA)
        rows = self.conn.execute(f"SELECT {columns} FROM scores WHERE entry_id=? AND chatbot=?",
                                 (entry_id, chatbot)).fetchall()
        return [list(row) for row in rows]

    # ------------------------------------------------------------ human-check sample
    def replace_sample(self, items):
        with self.conn:
            self.conn.execute("DELETE FROM sample")
            self.conn.executemany("INSERT INTO sample VALUES (?,?,?)", items)

    def sample(self):
        rows = self.conn.execute("SELECT item_id, entry_id, chatbot FROM sample").fetchall()
        return {item_id: (entry_id, chatbot) for item_id, entry_id, chatbot in rows}
