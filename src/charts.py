import pandas as pd
import plotly.express as px     # short commands for common Plotly charts
from . import config
from .metrics import Metrics
from .results import Results

HEIGHT = 450                    # chart height in pixels
TEMPLATE = "plotly_dark"        # dark background; use "plotly_white" for a light one

# The color theme, used by all charts
NAVY, CRIMSON, OLIVE, YELLOW, ORANGE, TEAL = "#0C566F", "#AF1724", "#B1B76D", "#FAC004", "#FB3602", "#03AEC0"
COLORS = [NAVY, CRIMSON, OLIVE, YELLOW, ORANGE, TEAL]   # the order in which series get a color
CATEGORY_COLORS = {                         # fixed, so an error category always has the same color
    "none": OLIVE,
    "dialect_misunderstanding": NAVY,
    "intent_misread": TEAL,
    "inaccurate_or_fabricated": CRIMSON,
    "incomplete": YELLOW,
    "inappropriate_language": ORANGE,
}


class Charts:
  

    def __init__(self, results: Results):
        self.results = results

    def by_variety(self):
      
        if not self._has_scores():
            return
        scores = self.results.table()[config.VARIETIES]       # only the four score columns, not the gaps
        # .T turns the table so the varieties run along the x axis
        fig = px.line(scores.T.rename_axis(index="variety"), markers=True, title="Score by variety",
                      labels={"value": "mean score (% of 20)"}, color_discrete_sequence=COLORS)
        fig.update_yaxes(range=[max(0, scores.min().min() - 10), 120])      # zoomed in: look at the axis values
        fig.update_traces(line_width=4, marker_size=11)                     # thick, easy to see on dark
        self._finish(fig)

    def gap_to_msa(self):
       
        if not self._has_scores():
            return
        table = self.results.table()
        gaps = table[[f"{variety} - MSA" for variety in config.VARIETIES[1:]]]   # only the gap columns
        gaps.columns = pd.Index(config.VARIETIES[1:], name="variety")           # short names on the chart
        fig = px.bar(gaps, barmode="group", title="Gap to MSA",
                     labels={"value": "points of score (% of 20)"}, color_discrete_sequence=COLORS)
        fig.add_hline(y=0, line_width=1)                                         # the zero line
        self._finish(fig)

    def criteria(self):

       
        if not self._has_scores():
            return
        means = self.results.scores().groupby("chatbot")[config.CRITERIA].mean().round(2)   # one row per chatbot
        fig = px.bar(means.T.rename_axis(index="criterion"), barmode="group", title="Mean score per criterion",
                     labels={"value": "score (0-4)"}, color_discrete_sequence=COLORS)
        fig.update_yaxes(range=[0, 4])                       # the full 0-4 scale
        self._finish(fig)

    def errors(self):
       
        if not self._has_scores():
            return
        scores = self.results.scores()
        counts = pd.crosstab(scores["chatbot"], scores["category"])   # how many verdicts per chatbot and category
        fig = px.bar(counts, title="Error categories chosen by the judges",     # bars are stacked
                     labels={"value": "number of verdicts"}, color_discrete_map=CATEGORY_COLORS)
        self._finish(fig)

    def latency(self):
        """Box plot of response times: one box per chatbot and variety."""
        times = Metrics(self.results.db).answers().dropna(subset=["seconds"])
        if times.empty:
            print("No answers yet: run bench.collect() first.")
            return
        fig = px.box(times, x="chatbot", y="seconds", color="variety", title="Response time per chatbot",
                     category_orders={"variety": config.VARIETIES}, labels={"seconds": "seconds per answer"},
                     color_discrete_sequence=COLORS)
        self._finish(fig)


    def show_all(self):
        self.by_variety()
        self.gap_to_msa()
        self.criteria()
        self.errors()

    def _has_scores(self):
        if self.results.scores().empty:                      # nothing has been judged yet
            print("No scores yet: run bench.judge() first.")
            return False
        return True

    @staticmethod
    def _finish(fig):
        fig.update_layout(height=HEIGHT, template=TEMPLATE)   # the same size and theme for every chart
        fig.update_xaxes(title_text="")                       # the labels already say what the x axis is
        fig.show()