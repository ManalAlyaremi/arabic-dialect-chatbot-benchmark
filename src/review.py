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
    
    def compare(self):
       
        sample = self.db.sample()
        human, judges = [], []
        with open(self.sheet_path, newline="", encoding="utf-8-sig") as file:
            for row in csv.DictReader(file):
                if not all((row.get(c) or "").strip() for c in config.CRITERIA):
                    continue                                # the reviewer has not scored this row yet
                verdicts = self.db.judge_scores_for(*sample[row["item_id"]])
                if not verdicts:
                    continue                                # no judge has scored this answer yet
                for i, criterion in enumerate(config.CRITERIA):
                    human.append(int(row[criterion]))
                    judges.append(round(sum(v[i] for v in verdicts) / len(verdicts)))
        if not human:
            return None
        return {"ratings": len(human), "kappa": round(self.weighted_kappa(human, judges), 3)}

    @staticmethod
    def weighted_kappa(a, b, levels=5):
    
        n = len(a)
        counts = [[0] * levels for _ in range(levels)]      # counts[x][y]: rater A said x, rater B said y
        for x, y in zip(a, b):
            counts[x][y] += 1
        row_totals = [sum(row) for row in counts]
        col_totals = [sum(counts[i][j] for i in range(levels)) for j in range(levels)]
        cells = [(i, j) for i in range(levels) for j in range(levels)]
        observed = sum(abs(i - j) * counts[i][j] for i, j in cells) / n
        expected = sum(abs(i - j) * row_totals[i] * col_totals[j] for i, j in cells) / n ** 2
        return 1 - observed / expected if expected else 1.0