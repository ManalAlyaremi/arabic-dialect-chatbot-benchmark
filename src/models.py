"""Small data classes that are passed between the other modules."""
import json                         # judges reply with JSON text
from dataclasses import dataclass   # writes __init__, __repr__ and == for us

from . import config                # the criteria and the error categories


@dataclass(frozen=True)             # frozen: an Entry cannot be changed after it is made
class Entry:
    """One customer question: one variety of one intent."""
    entry_id: str           # the unique id of this question
    intent_id: str          # what the customer wants; the 4 varieties of one intent share it
    domain: str             # "banking", "telecom" or "government"
    request_type: str       # "informational", "procedural" or "problem"
    variety: str            # "MSA", "Egyptian", "Yemeni" or "Arabizi"
    question: str           # the customer's message
    reference_answer: str   # the correct answer, taken from the policy sheet


@dataclass(frozen=True)
class Answer:
    """What one chatbot replied to one question."""
    entry_id: str           # the question that was asked
    chatbot: str            # the label of the chatbot that answered
    text: str               # its reply
    seconds: float = 0.0    # how long the reply took