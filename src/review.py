import csv
import random
from hashlib import sha256
from . import config
from .database import Database


class HumanReview:
    

    def __init__(self, db: Database, fraction=0.2, seed=42):
        self.db = db
        self.fraction = fraction                            # share of answers a human reads
        self.seed = seed                                    # same seed = same sample every time
        self.sheet_path = db.path.parent / "review_sheet.csv"

  
    def make_sheet(self):
       
        picked = self._pick_sample()
        self.db.replace_sample([(self._item_id(row), row.entry_id, row.chatbot) for row in picked])
        with open(self.sheet_path, "w", newline="", encoding="utf-8-sig") as file:   
            writer = csv.writer(file)
            writer.writerow(["item_id", "variety", "question", "reference_answer", "chatbot_response"]
                            + config.CRITERIA)
            for row in picked:
                writer.writerow([self._item_id(row), row.variety, row.question, row.reference_answer,
                                 row.text] + [""] * len(config.CRITERIA))
        return self.sheet_path, len(picked)

    def _pick_sample(self):
        groups = {}
        for row in self.db.answers_with_questions().itertuples():
            groups.setdefault((row.chatbot, row.variety), []).append(row)
        rng, picked = random.Random(self.seed), []
        for _, rows in sorted(groups.items()):
            picked += rng.sample(rows, max(1, round(self.fraction * len(rows))))
        return picked

    def _item_id(self, row):
        return "R" + sha256(f"{self.seed}|{row.entry_id}|{row.chatbot}".encode()).hexdigest()[:8].upper()