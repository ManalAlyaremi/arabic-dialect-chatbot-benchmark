"""The Benchmark class: the two steps that call models (chatbots answer, judges score)."""
import time                 # pauses between calls, and timing of answers

from . import config
from .database import Database
from .llm import client_for
from .models import Answer, Entry, Verdict
from .prompts import PromptBuilder


def pick_sample(entries, sample):
    """Keep `sample` intents (0 = keep everything). Every chosen intent keeps all its varieties.

    Intents are taken in a fixed order that spreads them over domains and request types:
    3 intents cover the 3 domains and the 3 request types, 9 cover every combination.
    A bigger sample always contains the smaller one, so saved work is reused.
    """
    if not isinstance(sample, int) or sample < 0:
        raise ValueError("sample must be 0 (all) or a number of intents")
    if sample == 0:
        return entries
    domains, types = list(config.COMPANIES), list(config.REQUEST_TYPES)
    groups = {}                                             # (domain, type) -> its intent ids
    for intent_id, domain, request_type in sorted({(e.intent_id, e.domain, e.request_type) for e in entries}):
        groups.setdefault((domains.index(domain), types.index(request_type)), []).append(intent_id)
    # first intent of each group before any second one; each batch of 3 has every domain once
    ranked = sorted((position, (t - d) % len(types), d, intent_id)
                    for (d, t), intent_ids in groups.items()
                    for position, intent_id in enumerate(intent_ids))
    chosen = {intent_id for *_, intent_id in ranked[:sample]}   # the first `sample` intents of that order
    return [entry for entry in entries if entry.intent_id in chosen]   # all four varieties of each

class Benchmark:
    """Runs the benchmark. Every result is saved at once, so a failed run can simply be repeated:
    work that is already saved is skipped.

    sample = 0 runs all questions; sample = N runs N intents (each in all 4 varieties).
    """

    def __init__(self, db: Database, sample=0, chatbots=None, judges=None, pause=0.5):
        self.db = db
        self.sample = sample
        self.chatbots = chatbots or config.CHATBOTS         # the models in config unless others are given
        self.judges = judges or config.JUDGES
        self.pause = pause                                  # seconds between calls, to be kind to free tiers
        self.prompts = PromptBuilder()
        self._clients = {}                                  # model name -> its client, made when first needed

    # ------------------------------------------------------------ what will run
    def entries(self):
        """The questions of this run (all of them, or the sample)."""
        return pick_sample(self.db.entries(), self.sample)

    def summary(self):
        """Print the size of this run and how much of it is already saved."""
        entries = self.entries()
        answers = [(e.entry_id, bot.name) for e in entries for bot in self.chatbots]        # every question x chatbot
        verdicts = [(*answer, judge.name) for answer in answers for judge in self.judges]   # every answer x judge
        saved_answers = sum(self.db.has_answer(*answer) for answer in answers)              # True counts as 1
        saved_verdicts = sum(self.db.has_score(*verdict) for verdict in verdicts)
        intents = sorted({e.intent_id for e in entries})
        print("sample :", "all" if self.sample == 0 else ", ".join(intents))
        print(f"size   : {len(intents)} intents = {len(entries)} questions")
        print(f"answers: {len(answers)} needed, {saved_answers} already saved")
        print(f"scores : {len(verdicts)} needed, {saved_verdicts} already saved")

        