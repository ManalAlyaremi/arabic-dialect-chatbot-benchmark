import json
from src import config
from src.models import Entry

QUESTIONS = {
    "MSA": "ما المستندات المطلوبة لفتح حساب جديد؟",
    "Egyptian": "محتاج ورق إيه عشان أفتح حساب جديد؟",
    "Yemeni": "إيش الأوراق المطلوبة عشان أفتح حساب جديد؟",
    "Arabizi": "Me7tag wara2 eh 3ashan afta7 7esab gedeed?",
}
REFERENCE = "أحضر بطاقة الهوية أو جواز السفر وإثبات العنوان إلى أي فرع."


def make_intent(intent_id="BI3", domain="banking", request_type="informational", reference=REFERENCE):
    """The four Entry objects (one per variety) of one intent."""
    return [Entry(f"{intent_id}-{variety}", intent_id, domain, request_type, variety, question, reference)
            for variety, question in QUESTIONS.items()]


def verdict_json(intent=4, accuracy=4, completeness=4, task=4, language=4,
                 category="none", rationale="ok"):
    """A judge reply as the judge prompt asks for it."""
    return json.dumps({"intent": intent, "accuracy": accuracy, "completeness": completeness,
                       "task": task, "language": language, "error_category": category,
                       "rationale": rationale})


class FakeClient:

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []                   

    def ask(self, system, user):
        self.calls.append((system, user))
        reply = self.replies[min(len(self.calls), len(self.replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply


def fake_clients(bench, chatbot_reply="أحضر الهوية وإثبات العنوان.", judge_replies=None):
    
    judge_replies = judge_replies or [verdict_json()]
    clients = {}
    for model in {m.name: m for m in [*bench.chatbots, *bench.judges]}.values():
        clients[model.name] = RoleAwareFake(chatbot_reply, judge_replies)
    bench._clients.update(clients)          
    return clients


class RoleAwareFake(FakeClient):

    def __init__(self, chatbot_reply, judge_replies):
        super().__init__(judge_replies)
        self.chatbot_reply = chatbot_reply
        self.chatbot_calls = 0
        self.judge_calls = 0
        self.chatbot_messages = []        

    def ask(self, system, user):
        if user.startswith("SCORING TASK"):
            self.judge_calls += 1
            self.calls.append((system, user))
            reply = self.replies[min(self.judge_calls, len(self.replies)) - 1]
            if isinstance(reply, Exception):
                raise reply
            return reply
        self.chatbot_calls += 1
        self.chatbot_messages.append(user)  
        if isinstance(self.chatbot_reply, Exception):
            raise self.chatbot_reply
        return self.chatbot_reply


ALL_DOMAINS = list(config.COMPANIES)
ALL_TYPES = list(config.REQUEST_TYPES)
