import pytest
from src.database import Database
from helpers import make_intent

@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "test.db")
    yield database
    database.conn.close()


@pytest.fixture
def db_with_intent(db):
    db.add_entries(make_intent())
    return db


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda seconds: None)
