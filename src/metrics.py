import pandas as pd
from . import config
from .database import Database


class Metrics:

    def __init__(self, db: Database, judges=None, pause=0.5):
        self.db = db
        self.judges = judges or config.JUDGES   # the judges every answer should have a verdict from
        self.pause = pause                      # the pause Benchmark waits after each call

    # ------------------------------------------------------------ raw data
    def answers(self):
        return self.db.query("""SELECT a.entry_id, a.chatbot, e.variety, a.seconds
                                FROM answers a JOIN entries e USING (entry_id)""")

    # ------------------------------------------------------------ quantitative: speed
    def latency(self):
        times = self.answers().dropna(subset=["seconds"])
        if times.empty:
            return pd.DataFrame(columns=["answers", "mean_s", "median_s", "p95_s", "max_s"])
        grouped = times.groupby("chatbot")["seconds"]
        table = pd.DataFrame({
            "answers": grouped.count(),
            "mean_s": grouped.mean(),
            "median_s": grouped.median(),
            "p95_s": grouped.quantile(0.95),     # 95% of answers came back faster than this
            "max_s": grouped.max(),
        })
        return table.round(2)

    def latency_by_variety(self):
        times = self.answers().dropna(subset=["seconds"])
        if times.empty:
            return pd.DataFrame(columns=config.VARIETIES)
        table = times.pivot_table(index="chatbot", columns="variety", values="seconds", aggfunc="median")
        return table.reindex(columns=config.VARIETIES).round(2)

    def throughput(self):

        table = self.latency()
        if table.empty:
            return pd.DataFrame(columns=["model_only_per_min", "with_pause_per_min"])
        return pd.DataFrame({
            "model_only_per_min": 60 / table["mean_s"],
            "with_pause_per_min": 60 / (table["mean_s"] + self.pause),
        }).round(1)

    # ------------------------------------------------------------ quantitative: reliability
    def verdict_completion(self):
        expected = len(self.db.query("SELECT 1 FROM answers"))
        saved = self.db.query("SELECT judge, COUNT(*) AS saved FROM scores GROUP BY judge")
        saved = dict(zip(saved["judge"], saved["saved"]))
        rows = []
        for judge in self.judges:
            got = int(saved.get(judge.name, 0))
            rate = 100.0 * got / expected if expected else 0.0
            rows.append({"judge": judge.name, "expected": expected, "saved": got, "rate_pct": round(rate, 1)})
        return pd.DataFrame(rows).set_index("judge")

    def categories(self):
        scores = self.db.query("SELECT chatbot, category FROM scores")
        if scores.empty:
            return pd.DataFrame(columns=config.CATEGORIES)
        table = pd.crosstab(scores["chatbot"], scores["category"], normalize="index") * 100
        return table.reindex(columns=config.CATEGORIES, fill_value=0).round(1)

    # ------------------------------------------------------------ one table for the report
    def summary(self):
        scores = self.db.query("""SELECT s.chatbot, e.variety, 100.0 * s.total / ? AS pct
                                  FROM scores s JOIN entries e USING (entry_id)""", (config.MAX_TOTAL,))
        latency = self.latency()
        chatbots = sorted(set(latency.index) | set(scores["chatbot"]))   # every chatbot with data
        table = pd.DataFrame(index=pd.Index(chatbots, name="chatbot"))
        if not scores.empty:
            table["mean_score_pct"] = scores.groupby("chatbot")["pct"].mean()
            msa = scores[scores["variety"] == "MSA"].groupby("chatbot")["pct"].mean()
            dialects = scores[scores["variety"] != "MSA"].groupby("chatbot")["pct"].mean()
            table["dialect_gap_pts"] = dialects - msa     # negative = worse in dialects than in MSA
        table["median_s"] = latency["median_s"]
        table["p95_s"] = latency["p95_s"]
        table["answers_per_min"] = self.throughput()["with_pause_per_min"]
        return table.round(1)
