from . import config
from .database import Database


class Results:
    

    def __init__(self, db: Database):
        self.db = db

    def scores(self):
        
        # JOIN adds each question's variety; pct turns the total (out of MAX_TOTAL = 20) into a percent
        return self.db.query("""SELECT s.entry_id, e.variety, s.chatbot, s.judge, s.intent, s.accuracy,
                                       s.completeness, s.task, s.language, s.total,
                                       100.0 * s.total / ? AS pct, s.category
                                FROM scores s JOIN entries e USING (entry_id)""", (config.MAX_TOTAL,))

    def table(self):
     
        table = self.scores().pivot_table(index="chatbot", columns="variety", values="pct")   # mean per cell
        table = table.reindex(columns=config.VARIETIES)              # columns in the order MSA, Egyptian, ...
        for variety in config.VARIETIES[1:]:                         # every variety except MSA
            table[f"{variety} - MSA"] = table[variety] - table["MSA"]   # negative = worse than in MSA
        return table.round(1)

    def judge_bias(self):
        
        return self.scores().pivot_table(index="judge", columns="chatbot", values="pct").round(1)

    