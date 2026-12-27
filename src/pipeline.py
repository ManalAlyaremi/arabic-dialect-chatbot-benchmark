import time                 # pauses between calls, and timing of answers
from . import config
from .database import Database
from .llm import client_for
from .models import Answer, Entry, Verdict
from .prompts import PromptBuilder


def pick_sample(entries, sample):
   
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
   

    def __init__(self, db: Database, sample=0, chatbots=None, judges=None, pause=0.5):
        self.db = db
        self.sample = sample
        self.chatbots = chatbots or config.CHATBOTS         # the models in config unless others are given
        self.judges = judges or config.JUDGES
        self.pause = pause                                  # seconds between calls, to be kind to free tiers
        self.prompts = PromptBuilder()
        self._clients = {}                                  # model name -> its client, made when first needed

    # ------------------------------------------- what will run
    def entries(self):
       
        return pick_sample(self.db.entries(), self.sample)

    def summary(self):
        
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

         # ------------------------------------------------------------ chatbots answer
    def collect(self):
        
        for entry in self.entries():
            system = self.prompts.chatbot_system(entry)     # the same instructions for every chatbot
            for chatbot in self.chatbots:
                if not self.db.has_answer(entry.entry_id, chatbot.name):   # skip work that is saved
                    self._collect_one(entry, chatbot, system)

    def _collect_one(self, entry: Entry, chatbot, system):
        label = f"{entry.entry_id} x {chatbot.name}"        # shown in the progress log
        try:
            started = time.time()
            text = self._client(chatbot).ask(system, entry.question)   # one new, single-turn request
            seconds = round(time.time() - started, 1)
            self.db.save_answer(Answer(entry.entry_id, chatbot.name, text, seconds))   # saved at once
            print(f"ok    {label}")
        except Exception as error:                          # nothing saved, so a re-run retries it
            print(f"FAIL  {label}: {str(error)[:120]}")
        time.sleep(self.pause)                              # a short pause before the next call
# --------------------------------------- judges score
    def judge(self):
       
        for entry in self.entries():
            for answer in self.db.answers_for(entry.entry_id):        # only answers that were collected
                message = self.prompts.judge_message(entry, answer.text)
                for judge in self.judges:
                    if not self.db.has_score(entry.entry_id, answer.chatbot, judge.name):   # skip saved scores
                        self._judge_one(entry, answer, judge, message)

    def _judge_one(self, entry: Entry, answer: Answer, judge, message):
        label = f"{entry.entry_id} x {answer.chatbot} judged by {judge.name}"
        for attempt in (1, 2):                              # one retry if the verdict is invalid
            try:
                reply = self._client(judge).ask(self.prompts.judge_system, message)
                verdict = Verdict.parse(reply)              # ValueError if the reply is not a valid verdict
                self.db.save_score(entry.entry_id, answer.chatbot, judge.name, verdict)
                print(f"ok    {label}")
                break                                       # saved: no second try needed
            except ValueError as error:                     # an invalid verdict: ask the judge once more
                    if attempt == 2:                            # report only after the second failure
                            print(f"FAIL  {label}: {str(error)[:120]}")
            except Exception as error:                      # the call failed: the client has already retried it
                        print(f"FAIL  {label}: {str(error)[:120]}")
                        break  
        time.sleep(self.pause)

    def _client(self, model):
                
                if model.name not in self._clients:
                    self._clients[model.name] = client_for(model)
                return self._clients[model.name]
    
        