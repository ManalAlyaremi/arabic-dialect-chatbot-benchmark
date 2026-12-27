import csv
from dataclasses import replace
import pytest
from src.question_file import COLUMNS, QuestionFile
from helpers import make_intent

pytestmark = pytest.mark.blackbox


def write_csv(path, entries, encoding="utf-8-sig"):
    with open(path, "w", newline="", encoding=encoding) as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        for entry in entries:
            writer.writerow([getattr(entry, column) for column in COLUMNS])


def test_export_then_import_changes_nothing(db_with_intent, tmp_path):
    file = QuestionFile(db_with_intent, tmp_path / "questions.csv")
    file.export()
    assert file.import_file() == {"added": 0, "changed": 0, "unchanged": 4}


def test_problems_are_listed_with_line_numbers_and_nothing_is_saved(db, tmp_path):
    path = tmp_path / "questions.csv"
    entries = make_intent()
    entries[0] = replace(entries[0], question="Ma el mostanadat?")  
    entries[3] = replace(entries[3], question="عايز أفتح حساب")      
    write_csv(path, entries)
    with pytest.raises(ValueError) as error:
        QuestionFile(db, path).import_file()
    message = str(error.value)
    assert "line 2 (BI3-MSA): the question must be in Arabic script" in message
    assert "line 5 (BI3-Arabizi): the question must be in Latin letters" in message
    assert db.table_counts().loc["entries", "rows"] == 0


def test_file_not_saved_as_utf8_gives_a_clear_message(db, tmp_path):
    path = tmp_path / "questions.csv"
    write_csv(path, make_intent(), encoding="cp1256")          
    with pytest.raises(ValueError, match="CSV UTF-8"):
        QuestionFile(db, path).import_file()
