# arabic-dialect-chatbot-benchmark
An Automated Benchmark for AI Chatbots in Dialectal Arabic (Modern Standard, Egyptian, and Yemeni) and Arabizi

Most Arabic benchmarks test MSA. Real customers write in their own dialect, or in Arabizi on their phones.
This project asks the same question in all four varieties and measures how much a chatbot's answer quality drops compared with MSA.

> MSIT 5910 Capstone Project, University of the People. Author: Manal Al Yaremi.

## Research question
How well do existing AI chatbots understand and answer customer-service requests in MSA, Egyptian Arabic (Cairene), Yemeni Arabic (Sana'ani), and Arabizi?

## Key results
Final run, December 2026: all **720 answers** collected and all **1,440 verdicts** saved.

**Mean score (% of 20), averaged over both judges**

| Chatbot | MSA | Egyptian | Yemeni | Arabizi | Arabizi gap to MSA |
|---|---|---|---|---|---|
| gemini-3.5-flash-lite | 97.9 | 98.7 | 97.9 | 96.4 | −1.5 |
| gpt-oss-120b | 95.3 | 94.5 | 94.9 | 91.2 | −4.2 |
| qwen3.8-27b | 96.0 | 95.1 | 96.0 | 84.8 | **−11.2** |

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
arabic-dialect-chatbot-benchmark/
├── benchmark.ipynb          the notebook that runs every step and shows the results
├── src/                     the Python code
│   ├── config.py            settings: models, varieties, companies, rubric, .env loading
│   ├── models.py            data classes: Entry, Answer, Verdict (with judge-reply checks)
│   ├── database.py          SQLite database and question-set checks
│   ├── question_file.py     CSV export and import of the questions
│   ├── prompts.py           the instructions for the chatbots and the judges
│   ├── llm.py               Groq and Gemini clients, with retries
│   ├── pipeline.py          sampling, collecting answers and judging them
│   ├── metrics.py           response time, throughput and completion
│   ├── results.py           score tables, gaps to MSA and judge comparison
│   ├── charts.py            Plotly charts
│   ├── review.py            blinded review sheet and weighted kappa
│   └── __init__.py          the names the notebook uses
├── tests/                   automated tests (pytest)
├── data/
│   ├── policies/            the three fictional policy sheets
│   └── questions.csv        the questions (one row per question)
├── design/                  architecture and workflow diagrams (draw.io)
├── docs/                    documentation
├── requirements.txt         libraries, with fixed versions
├── requirements-dev.txt     the same, plus the testing tools
├── Dockerfile               optional container
├── .dockerignore
├── .env.example             template for the API keys
└── .gitignore
```

data/bench.db (the results database), data/review_sheet.csv (the human scores) and .env (the keys) are created on the computer and are never committed.


## About the author
I am Manal Al Yaremi, a Master of Science in Information Technology student at University of the People. I designed the system, wrote the code and tests, built the question set, ran the benchmark, and analyzed the results.

Skills used: Python, SQLite, pandas, Plotly, pytest, Docker, Git, LLM APIs, prompt design, and statistical evaluation.

