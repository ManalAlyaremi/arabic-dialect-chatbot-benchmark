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

class Database:
    """Opens the SQLite file (creating the tables if needed) and saves and loads everything."""

    def __init__(self, path=None):
        self.path = Path(path or config.DB_PATH)       # data/bench.db unless another file is given
        self.path.parent.mkdir(exist_ok=True)          # make the folder if it is missing
        self.conn = sqlite3.connect(self.path)         # open the file (SQLite creates it if needed)
        self.conn.executescript(SCHEMA)                # create any missing table
        print("database:", f"{self.path.parent.name}/{self.path.name}")

    # ------------------------------------------------------------ general
    def query(self, sql, params=()):
        """Run any SELECT and get the result as a table (pandas DataFrame)."""
        return pd.read_sql_query(sql, self.conn, params=params)   # each ? in sql is filled from params

    def table_counts(self):
        """How many rows each table holds."""
        tables = ["entries", "answers", "scores", "sample"]
        # the table names are fixed in the line above, so putting them in the SQL text is safe
        counts = {t: self.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        return pd.DataFrame({"rows": counts})

    def reset(self):
        """Delete all answers, scores and the review sample. The questions stay."""
        with self.conn:                                # one transaction: everything is deleted, or nothing
            for table in ("answers", "scores", "sample"):
                self.conn.execute(f"DELETE FROM {table}")

    # ------------------------------------------------------------ questions
    def entries(self):
        """All questions, checked. Raises ValueError if there are none or the set is incomplete."""
        rows = self.query("SELECT * FROM entries ORDER BY entry_id").to_dict("records")   # one dictionary per row
        entries = [Entry(**row) for row in rows]       # ** passes the dictionary as named arguments
        if not entries:
            raise ValueError("no questions in the database yet: add some with db.add_entries([...])")
        problems = find_problems(entries)              # never run the benchmark on a broken set
        if problems:
            raise ValueError("\n".join(problems))
        return entries

    def add_entries(self, entries):
        """Add or replace questions (Entry objects). Nothing is saved if the whole set would have a problem.

        If a question's wording changes, its saved answers and scores are deleted so they are produced
        again. If only the reference answer changes, its scores are deleted.
        """
        with self.conn:                                     # an error inside undoes everything
            before = {entry.entry_id: entry for entry in self._read_entries()}   # the questions as they were
            # a new entry_id is added; a known entry_id is replaced
            self.conn.executemany("INSERT OR REPLACE INTO entries VALUES (?,?,?,?,?,?,?)",
                                  [tuple(vars(entry).values()) for entry in entries])
            problems = find_problems(self._read_entries())  # check the whole set after the change
            if problems:
                raise ValueError("\n".join(problems))       # raising here undoes the insert
            for entry in entries:
                self._delete_outdated_results(before.get(entry.entry_id), entry)   # None for a new question

    def _read_entries(self):
        """All questions as stored, without checking them."""
        rows = self.conn.execute("SELECT * FROM entries ORDER BY entry_id").fetchall()   # a list of tuples
        return [Entry(*row) for row in rows]           # * passes the tuple as arguments, in order

    def _delete_outdated_results(self, old, new):
        if old is None:                                # a new question has no old results
            return
        if old.question != new.question:               # new wording: the old answers no longer fit
            tables = ["answers", "scores", "sample"]
        elif old.reference_answer != new.reference_answer:   # new correct answer: only the scores are wrong
            tables = ["scores"]
        else:
            return                                     # nothing that matters has changed
        for table in tables:
            self.conn.execute(f"DELETE FROM {table} WHERE entry_id=?", (new.entry_id,))

    def distribution(self):
        """Intents per domain and request type. The proposal wants 8 / 8 / 4 in every domain."""
        counts = self.query("""SELECT domain, request_type, COUNT(DISTINCT intent_id) AS intents
                               FROM entries GROUP BY domain, request_type""")   # one row per domain and type
        table = counts.pivot(index="domain", columns="request_type", values="intents")   # turn the types into columns
        return table.reindex(columns=list(config.REQUEST_TYPES)).fillna(0).astype(int)  # fixed order; missing = 0

     # ---------------------------------- answers
    def has_answer(self, entry_id, chatbot):
        row = self.conn.execute("SELECT 1 FROM answers WHERE entry_id=? AND chatbot=?",
                                (entry_id, chatbot)).fetchone()   # None when no row matches
        return row is not None                                    # True if this answer is already saved

    def save_answer(self, answer: Answer):
        with self.conn:                                           # saved at once: a later crash cannot lose it
            self.conn.execute("INSERT INTO answers VALUES (?,?,?,?)",
                              (answer.entry_id, answer.chatbot, answer.text, answer.seconds))

    def answers_for(self, entry_id):
        """All saved answers to one question."""
        rows = self.conn.execute("SELECT entry_id, chatbot, text, seconds FROM answers "
                                 "WHERE entry_id=? ORDER BY chatbot", (entry_id,)).fetchall()
        return [Answer(*row) for row in rows]                     # one Answer object per row

    def answers_with_questions(self):
        """Every answer together with its question (used to build the review sheet)."""
        # JOIN ... USING (entry_id) puts each answer next to its question
        return self.query("""SELECT a.entry_id, a.chatbot, a.text, e.variety, e.question, e.reference_answer
                             FROM answers a JOIN entries e USING (entry_id)
                             ORDER BY a.entry_id, a.chatbot""")

    # ------------------------------------------------------------ scores
    def has_score(self, entry_id, chatbot, judge):
        row = self.conn.execute("SELECT 1 FROM scores WHERE entry_id=? AND chatbot=? AND judge=?",
                                (entry_id, chatbot, judge)).fetchone()
        return row is not None                                    # True if this judge already scored this answer

    def save_score(self, entry_id, chatbot, judge, verdict: Verdict):
        with self.conn:
            # *verdict.scores spreads the five scores into the row
            self.conn.execute("INSERT INTO scores VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                              (entry_id, chatbot, judge, *verdict.scores, verdict.total,
                               verdict.category, verdict.rationale))

    def judge_scores_for(self, entry_id, chatbot):
        """The five scores from every judge for one answer (one list per judge)."""
        columns = ", ".join(config.CRITERIA)                      # "intent, accuracy, completeness, task, language"
        rows = self.conn.execute(f"SELECT {columns} FROM scores WHERE entry_id=? AND chatbot=?",
                                 (entry_id, chatbot)).fetchall()
        return [list(row) for row in rows]

    # ------------------------------------------------------------ human-check sample
    def replace_sample(self, items):
        """Save the picked answers. items = list of (item_id, entry_id, chatbot)."""
        with self.conn:
            self.conn.execute("DELETE FROM sample")               # a new sample replaces the old one
            self.conn.executemany("INSERT INTO sample VALUES (?,?,?)", items)

    def sample(self):
        """The picked answers as {item_id: (entry_id, chatbot)}."""
        rows = self.conn.execute("SELECT item_id, entry_id, chatbot FROM sample").fetchall()
        return {item_id: (entry_id, chatbot) for item_id, entry_id, chatbot in rows}   # find an answer by its item id