"""The Charts class: interactive Plotly charts of the results."""
import pandas as pd
import plotly.express as px     # short commands for common Plotly charts

from . import config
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
    """Each method draws one chart. Call show_all() for all of them.

    The charts are interactive: hover for values, click a legend item to hide or show it.
    """

    def __init__(self, results: Results):
        self.results = results

    def by_variety(self):
        """Score by variety: one line per chatbot."""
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
        """Gap to MSA: below zero means the chatbot did worse than in MSA."""
        if not self._has_scores():
            return
        table = self.results.table()
        gaps = table[[f"{variety} - MSA" for variety in config.VARIETIES[1:]]]   # only the gap columns
        gaps.columns = pd.Index(config.VARIETIES[1:], name="variety")           # short names on the chart
        fig = px.bar(gaps, barmode="group", title="Gap to MSA",
                     labels={"value": "points of score (% of 20)"}, color_discrete_sequence=COLORS)
        fig.add_hline(y=0, line_width=1)                                         # the zero line
        self._finish(fig)

        