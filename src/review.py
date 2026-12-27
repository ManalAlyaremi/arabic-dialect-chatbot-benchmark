import csv
import random
import re
from hashlib import sha256
import pandas as pd
from . import config
from .database import Database


def plain_text(text):
    """Remove markdown, because its style can show which chatbot wrote the answer."""
    lines = []
    for line in text.splitlines():
        if re.fullmatch(r"\s*\|?[\s:|-]*-{3,}[\s:|-]*", line):          # the |---|---| row of a table, or a --- line
            continue
        line = re.sub(r"^\s*(#{1,6}|>)\s+", "", line)                   # headings and quotes
        line = re.sub(r"^\s*[*+-]\s+", "- ", line)                      # every bullet looks the same
        line = re.sub(r"^\s*(\d+)\.\s+", r"\1. ", line)                # every numbered step too
        if line.strip().startswith("|"):                                # a table row becomes: cell - cell - cell
            line = " - ".join(cell.strip() for cell in line.strip().strip("|").split("|"))
        lines.append(re.sub(r"\*+|`+", "", line).rstrip())              # bold, italic and code marks
    return "\n".join(lines).strip()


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
                                 plain_text(row.text)] + [""] * len(config.CRITERIA))
        return self.sheet_path, len(picked)

    def _pick_sample(self):
        groups = {}
        for row in self.db.answers_with_questions().itertuples():
            groups.setdefault((row.chatbot, row.variety), []).append(row)
        rng, picked = random.Random(self.seed), []
        for _, rows in sorted(groups.items()):
            picked += rng.sample(rows, max(1, round(self.fraction * len(rows))))
        rng.shuffle(picked)                                 # mixed order, so the rows do not show the chatbot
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

    def compare_by_judge(self):
        """Weighted kappa for each judge and each variety, or None if nothing can be compared yet."""
        sample = self.db.sample()
        ratings = {}                                        # (judge, variety) -> (human scores, judge scores)
        with open(self.sheet_path, newline="", encoding="utf-8-sig") as file:
            for row in csv.DictReader(file):
                if not all((row.get(c) or "").strip() for c in config.CRITERIA):
                    continue                                # the reviewer has not scored this row yet
                verdicts = self.db.query("SELECT * FROM scores WHERE entry_id=? AND chatbot=?",
                                         sample[row["item_id"]])
                for verdict in verdicts.to_dict("records"):
                    for variety in ("All", row["variety"]):
                        human, judge = ratings.setdefault((verdict["judge"], variety), ([], []))
                        human += [int(row[c]) for c in config.CRITERIA]
                        judge += [int(verdict[c]) for c in config.CRITERIA]
        if not ratings:
            return None
        order = ["All"] + config.VARIETIES
        rows = [{"judge": judge, "variety": variety, "ratings": len(human),
                 "kappa": round(self.weighted_kappa(human, scores), 3)}
                for (judge, variety), (human, scores)
                in sorted(ratings.items(), key=lambda item: (item[0][0], order.index(item[0][1])))]
        return pd.DataFrame(rows).set_index(["judge", "variety"])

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