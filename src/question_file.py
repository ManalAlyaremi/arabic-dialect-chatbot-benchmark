"""The QuestionFile class: write the questions in a CSV file and import them into the database."""
import csv                              # read and write CSV files
import re                               # regular expressions, to find Arabic letters
from collections import Counter         # counts how often each entry_id appears
from dataclasses import fields          # lists the fields of the Entry class
from pathlib import Path

from .database import Database
from .models import Entry

COLUMNS = [field.name for field in fields(Entry)]   # the CSV columns are the fields of Entry, in the same order
ARABIC_LETTERS = re.compile(r"[؀-ۿ]")               # any character of the Arabic Unicode block


class QuestionFile:
    """data/questions.csv, one row per question. Export it, edit it (for example in Excel), import it.

    Save it as "CSV UTF-8", otherwise the Arabic text is lost.
    """

    def __init__(self, db: Database, path=None):
        self.db = db
        self.path = Path(path) if path else db.path.parent / "questions.csv"   # by default next to the database

    # ------------------------------------------------------------ export
    def export(self, overwrite=False):
        """Write all questions to the file. An existing file is left alone unless overwrite=True."""
        if self.path.exists() and not overwrite:   # protect a file you may have edited
            print(f"kept     {self.path.name} (it already exists; export(overwrite=True) replaces it)")
            return self.path
        rows = self.db.query(f"SELECT {', '.join(COLUMNS)} FROM entries ORDER BY entry_id")   # every question
        rows.to_csv(self.path, index=False, encoding="utf-8-sig")       # BOM: Excel shows Arabic
        print(f"written  {self.path.name}: {len(rows)} questions")
        return self.path


 # ------------------------------------------------------------ import
    def import_file(self):
        """Save the new and changed rows in the database. All or nothing: any problem saves nothing.

        A row removed from the file stays in the database. Changing a question deletes its saved
        answers and scores; changing a reference answer deletes its scores.
        Returns {"added": new questions, "changed": changed questions, "unchanged": the rest}.
        """
        entries = self._read_entries()                      # every row of the file, checked
        # the questions already in the database, by entry_id
        saved = {row[0]: Entry(*row) for row in self.db.conn.execute(f"SELECT {', '.join(COLUMNS)} FROM entries")}
        new = [e for e in entries if e.entry_id not in saved]                            # not in the database yet
        changed = [e for e in entries if e.entry_id in saved and e != saved[e.entry_id]]  # in it, but different
        if new or changed:
            self.db.add_entries(new + changed)              # checks the whole set before saving
        return {"added": len(new), "changed": len(changed),
                "unchanged": len(entries) - len(new) - len(changed)}

    def _read_entries(self):
        """The rows of the file as Entry objects. Raises ValueError listing every bad row."""
        try:
            with open(self.path, newline="", encoding="utf-8-sig") as file:   # utf-8-sig accepts Excel's BOM
                reader = csv.DictReader(file)               # each row becomes a dictionary: column -> value
                missing = [column for column in COLUMNS if column not in (reader.fieldnames or [])]
                rows = list(reader)
        except UnicodeDecodeError:                          # the file was not saved as UTF-8
            raise ValueError(f"{self.path.name}: save the file as 'CSV UTF-8' "
                             "(in Excel: Save As > CSV UTF-8)") from None
        if missing:
            raise ValueError(f"{self.path.name}: missing columns {missing} (the file must be comma separated)")

        entries, problems = [], []
        for line, row in enumerate(rows, start=2):          # line 1 is the header, so data starts at line 2
            cells = {column: (row[column] or "").strip() for column in COLUMNS}   # remove spaces around each value
            if not any(cells.values()):
                continue                                    # an empty line
            entry = Entry(**cells)
            entries.append(entry)
            problems += [f"line {line} ({entry.entry_id}): {p}" for p in self._row_problems(entry)]
        # an entry_id that appears more than once
        repeated = [entry_id for entry_id, n in Counter(e.entry_id for e in entries).items() if n > 1]
        problems += [f"{entry_id}: this entry_id is used on more than one line" for entry_id in repeated]
        if problems:
            raise ValueError("nothing was saved:\n" + "\n".join(problems))   # every problem in one message
        return entries

    @staticmethod                                           # needs no self: it only looks at one entry
    def _row_problems(entry):
        """Checks on one row. Database.add_entries then checks the set as a whole."""
        empty = [column for column in COLUMNS if not getattr(entry, column)]
        if empty:
            return [f"empty columns {empty}"]
        problems = []
        # True == True: Arabic letters in an Arabizi question; False == False: none in another variety
        if bool(ARABIC_LETTERS.search(entry.question)) == (entry.variety == "Arabizi"):
            script = "Latin letters" if entry.variety == "Arabizi" else "Arabic script"
            problems.append(f"the question must be in {script}")
        if not ARABIC_LETTERS.search(entry.reference_answer):   # the reference answer is always Arabic
            problems.append("the reference answer must be in Arabic script")
        return problems