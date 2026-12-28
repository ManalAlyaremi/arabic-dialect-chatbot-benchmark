import json                   # judges reply with JSON text
from . import config
from dataclasses import dataclass   # this to dataclasses write the constructor, and make read only == for small data classes

def first_json_object(text):
    start = text.find("{")
    while start != -1:
        try:
            return json.JSONDecoder().raw_decode(text, start)[0]   # reads one object and stops at its end
        except json.JSONDecodeError:
            start = text.find("{", start + 1)               # not valid JSON from here: try the next {
    raise ValueError("the reply contains no complete JSON object")




@dataclass(frozen=True)   # frozen: an Entry cannot be changed after it is made
class Entry:
    
    entry_id: str        # the unique id of this question
    intent_id: str   # what the customer wants; the 4 varieties of one intent share it
    domain: str           # "banking", "telecom" or "government"
    request_type: str      # "informational", "procedural" or "problem"
    variety: str         # "MSA", "Egyptian", "Yemeni" or "Arabizi"
    question: str          # the customer's message
    reference_answer: str   # the correct answer, taken from the policy sheet


@dataclass(frozen=True)
class Answer:
    
    entry_id: str        # the question that was asked
    chatbot: str           # the label of the chatbot that answered
    text: str          # its reply
    seconds: float = 0.0   # how long the reply took

@dataclass(frozen=True)
class Verdict:
    
    intent: int      # did the chatbot understand what the customer wants? (0-4)
    accuracy: int         # are the facts correct and taken from the policy? (0-4)
    completeness: int              # does it cover the key points of the reference answer? (0-4)
    task: int        # could the customer act on it right away? (0-4)
    language: int                     # is the Arabic clear, polite and natural? (0-4)
    category: str       # the error type, or "none"
    rationale: str = ""    # the judge's short reason

    @property
    def scores(self):
      
        return [getattr(self, criterion) for criterion in config.CRITERIA]

    @property
    def total(self):
        return sum(self.scores)     # 0 to 20

    @classmethod                  # called on the class: Verdict.parse(text) returns a new Verdict
    def parse(cls, text):
       
        data = first_json_object(text)                      # ValueError if there is none
        for criterion in config.CRITERIA:
            value = data.get(criterion)                             # None if the judge left it out
            if type(value) is not int or not 0 <= value <= 4:             # a whole number 0-4: not 3.5, not "3"
                raise ValueError(f"{criterion} must be a whole number 0-4, got {value!r}")
        category = data.get("error_category")
        if category not in config.CATEGORIES:                  # only the known error types
            raise ValueError(f"bad error_category {category!r}")
        scores = {criterion: data[criterion] for criterion in config.CRITERIA}   # the five scores by name
        if min(scores.values()) > config.LOW_SCORE:                       # no score is 2 or lower ...
            category = "none"                                   # ... so there is no error to name
        elif category == "none":                                                 # a low score must name its error
            raise ValueError(f"a score of {config.LOW_SCORE} or lower needs an error_category")
        return cls(**scores, category=category, rationale=str(data.get("rationale", ""))[:500])   # reason cut to 500 characters