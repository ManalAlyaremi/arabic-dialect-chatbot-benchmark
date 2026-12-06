# arabic-dialect-chatbot-benchmark
An Automated Benchmark for AI Chatbots in Dialectal Arabic (Modern Standard, Egyptian, and Yemeni) and Arabizi

Most Arabic benchmarks test MSA. Real customers write in their own dialect, or in Arabizi on their phones.
This project asks the same question in all four varieties and measures how much a chatbot's answer quality drops compared with MSA.

> MSIT 5910 Capstone Project, University of the People. Author: Manal Al Yaremi.

## Research question
How well do existing AI chatbots understand and answer customer-service requests in MSA, Egyptian Arabic (Cairene), Yemeni Arabic (Sana'ani), and Arabizi?

## How it works

1. **Questions.** 60 customer-service intents, each written in the 4 varieties: **240 questions**.
2. **Grounding.** Each question belongs to one of three **fictional** companies. The chatbot receives that company's policy sheet and may answer only from it, so invented facts are easy to spot.
3. **Collect.** Three chatbots answer every question in a single turn.
4. **Judge.** Two AI judges score every answer on five criteria, from 0 to 4 each (best total: 20).
5. **Report.** Mean score per chatbot and variety, and the **gap to MSA** for each dialect.
6. **Verify.** A person scores a blinded sample of answers, and weighted kappa measures how far the AI judges  agree with the person.

The architecture and workflow diagrams are in [`design/`](design/) (draw.io files).

### Question set
| Domain | Fictional company | Informational | Procedural | Reporting a problem |
|---|---|---|---|---|
| Banking | Tamkeen Bank | 8 | 8 | 4 |
| Telecom | Tamkeen Telecom | 8 | 8 | 4 |
| Government services | Tamkeen Government Services Portal | 8 | 8 | 4 |

Every intent has one shared **reference answer** (in Arabic), taken from the company's policy sheet.
The questions contain no real personal data. The app refuses any question that looks like it holds an e-mail address or a long number.

### Model
All models are used through free API tiers.

| Role | Model | Provider |
|---|---|---|
| Chatbot | gpt-oss-120b | Groq |
| Chatbot | qwen3.8-27b | Groq |
| Chatbot | gemini-3.5-flash-lite | Google Gemini |
| Judge | gemini-3.5-flash-lite | Google Gemini |
| Judge | qwen3.8-27b | Groq |

Both judges are also chatbots, so the results include a check of whether a judge scores its own model higher.
gpt-oss-120b is never a judge, so it serves as the neutral comparison.

### Scoring rubric
| Criterion | Question the judge answers |
|---|---|
| `intent` | Did the chatbot understand what the customer wants, including dialect or Arabizi wording? |
| `accuracy` | Does every fact match the policy, with nothing invented? |
| `completeness` | Does it cover the key points of the reference answer? |
| `task` | Could the customer act on the answer right away? |
| `language` | Is the reply clear, polite and natural? |

A score of 2 or lower must come with an error category: `dialect_misunderstanding`, `intent_misread`,
`inaccurate_or_fabricated`, `incomplete` or `inappropriate_language`.

---

## Project structure

```
arabic_dialect_chatbot_benchmark/
├── src/                     the Python code
│   ├── config.py            settings: models, varieties, companies, rubric, .env loading
│   ├── models.py            data classes: Entry, Answer, Verdict (with judge-reply checks)
│   ├── database.py          SQLite database and question-set checks
│   ├── question_file.py     CSV export and import of the questions
│   └── __init__.py          the names the notebook uses
├── data/
│   ├── policies/            the three fictional policy sheets
│   ├── question.xlsx        the questions workbook (one row per intent)
│   └── questions.csv        the questions as the app imports them (one row per question)
├── design/                  architecture and workflow diagrams (draw.io)
├── docs/                    documentation
├── requirements.txt
├── .env.example             template for the API keys
└── .gitignore
```

`data/bench.db` (the results database) and `.env` (your keys) are created on the computer and are never committed.

