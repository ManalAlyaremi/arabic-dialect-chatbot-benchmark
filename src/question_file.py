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
