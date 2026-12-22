# NTU Course Planner Agent

An AI agent that plans clash-free NTU timetables from plain-English requests. It works from real AY2026 Semester 2 data that I scraped from NTU's public pages, and every timetable has to pass a checker written in Python before the student sees it.

> **Status: v0.1** · 8 tools · structured constraints with memory · RAG search · **27-case eval suite: 26/27** · 20 unit tests
> Next: LangGraph, a Streamlit web UI and an MCP server (see [Roadmap](#roadmap)).

---

## What it does

```
You: I've done SC1003 and MH1810. Plan SC1007, MH1812, CC0001 and SC2002 with no classes before 2pm.

Agent: SC2002 can't be included: all of its indexes have classes before 2pm
(a Thursday 11:30 lecture and a Wednesday 08:30 lab).

Here is your accepted timetable for the other three (8 AUs):
  SC1007 (10094)  TUT Mon 14:30–15:20 · LEC Tue 14:30–16:20 · LAB Thu 14:30–16:20
  MH1812 (10206)  TUT Fri 14:30–15:20 · LEC Fri 15:30–16:20
  CC0001 (82083)  TUT Wed 14:30–16:20
```

It remembers what you said across turns, so follow-ups update the plan instead of starting over:

```
You: I've done SC1003 and MH1810. Plan SC1007 and MH1812.
  constraints: completed=['SC1003', 'MH1810'] want=['SC1007', 'MH1812'] ...
You: Actually, keep Fridays free.
  constraints: ... free_days=['FRI']
You: Add CC0001 too.
  constraints: ... want=['SC1007', 'MH1812', 'CC0001'] free_days=['FRI']
Agent: Here is your accepted Friday-free timetable with SC1007 and CC0001.
MH1812 can't be included: all 16 of its indexes share a Friday lecture.
```

And it says so when a request can't be met, instead of producing something that breaks your rules.

## How it works

```
Student message
  → parse into Constraints (Pydantic, validated; merged with earlier turns)
  → tool loop: the LLM picks a tool → Python runs it on ntu.db → the result goes back
  → submit_timetable: the checker accepts or rejects, listing every problem
  → guards: the agent can't finish on a rejected timetable, or without submitting one
  → final answer
```

**Tools** (`agent/tools.py`, `agent/rag.py`):

| Tool | What it does |
| --- | --- |
| `search_modules(keyword)` | Finds modules by code or title |
| `semantic_search(query, k, max_level)` | Finds modules by meaning (ChromaDB), e.g. "easy intro psychology" |
| `get_module(code)` | Title, AUs, description, prerequisites, exclusions |
| `list_indexes(code, day, not_before, end_by, avoid_days, fits_with)` | A module's indexes. Every filter removes **whole indexes**, and `fits_with` keeps only indexes that don't clash with what's already chosen |
| `check_prereqs(code, completed)` | Applies NTU's `A & B OR C & D` rules; returns `ok = true / false / null` |
| `count_aus(codes)` | Adds up academic units |
| `check_clash(indexes)` | Finds every overlapping pair of classes from different modules |
| `submit_timetable(...)` | The final checker: real indexes, clashes, prerequisites, AU range, start/end times, free days and kept indexes |

**Design choices**

- **Facts come from code, not the model.** Clashes, prerequisites, AUs and time rules are plain Python, so they're exact. The LLM chooses tools and explains the result.
- **The model doesn't control what the checker trusts.** The student's completed modules, AU range and time rules come from the parsed `Constraints`, and my code passes them to `submit_timetable`. Early on, the model added a module to the "completed" list itself to get a timetable accepted.
- **Rules that matter are enforced in code, not prompts.** Prompt rules worked some of the time; code-level checks and guards work every time.
- **Times are shown as HH:MM.** With raw minutes, the model did the arithmetic and got it wrong.
- **Honest uncertainty.** Missing prerequisite data returns `ok: null`, and the agent tells the student to check.

## Evals

`evals/cases.jsonl` holds 27 end-to-end cases (easy, tricky and impossible), each with checks that code can score: tools called, timetable accepted, no clashes, modules included or excluded, AU range, time rules, and "says it's impossible". `evals/run_evals.py` runs them with a fresh history, checks timetables **against the database directly** (not through the agent's own tools), and saves `evals/results.json`.

| Stage | Score |
| --- | --- |
| First honest baseline | 22/25 |
| After time checks, whole-index filters and a scraper fix | 25/25 |
| After constraints, memory and code-level guards | **26/27** |

Some things the evals found:
- **The model argued with the checker.** After a rejection, it invented a wrong time conversion and resubmitted the same timetable.
- **A "plan first" step made it worse.** In an A/B test it passed 1 of 8 runs with planning on, and 3 of 4 with it off: the plan made it more confident and less likely to verify with tools. It's off (`USE_PLAN = False`).
- **Not every failure was the agent's.** One "impossible" case was a scraper bug: CC0001 had 6 classes in the database instead of 306, because modules shared across programmes were being overwritten.

There's also a retrieval eval for `semantic_search` (`evals/test_retrieval.py`, 16 queries: hit rate @3 15/16, @1 10/16).

Every failure and fix is written up in [LEARNING.md](LEARNING.md).

## Data pipeline

| Step | Script | Output |
| --- | --- | --- |
| 1 | `scrapers/schedule.py` | `data/schedule.json`: every module, index and class, merged across all 683 programmes |
| 2 | `scrapers/details.py` | `data/details.json`: descriptions, prerequisites, mutually exclusive modules |
| 3 | `load_db.py` | `data/ntu.db` (SQLite): 1,070 modules and 13,395 classes, times stored as minutes |
| 4 | `checkdb.py` | Health check: counts, known prerequisites, missing fields |
| 5 | `python -m agent.rag` | `data/chroma/`: the semantic search index |

The scrapers replay the same form requests the browser sends to NTU's Class Schedule and Content of Courses pages, with a 1-second pause between requests.

## Run it locally

**1. Set up** (Python 3.11+):

```bash
git clone https://github.com/sologene/ntu-course-agent.git
cd ntu-course-agent
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Mac/Linux
pip install -r requirements.txt
```

**2. Add an LLM API key.** Create a `.env` file in the project root. Any OpenAI-compatible provider works; this uses Google Gemini's free tier:

```
LLM_API_KEY=your-key-here
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=your-model-name
```

**3. Run the agent** (`data/ntu.db` and the search index are included):

```bash
python -m agent.agent
```

**4. Tests and evals:**

```bash
python -m pytest              # 20 unit tests, no API calls
python -m evals.run_evals     # all 27 cases (uses API quota)
python -m evals.run_evals 11  # one case
```

**Rebuild the data** (optional, about an hour):

```bash
python scrapers/schedule.py
python scrapers/details.py
python load_db.py
python checkdb.py
python -m agent.rag
```

## Project structure

```
ntu-course-agent/
  agent/
    agent.py          # agent loop, tool schemas, guards, system prompt
    tools.py          # the timetable tools and the checker
    constraints.py    # Pydantic Constraints + parsing with retries
    rag.py            # ChromaDB index + semantic_search
  scrapers/
    schedule.py       # class schedule scraper
    details.py        # module details scraper
  evals/
    cases.jsonl       # 27 end-to-end cases
    run_evals.py      # runner and scoring
    results.json      # latest results
    retrieval.txt     # retrieval eval queries
    test_retrieval.py
  tests/
    test_tools.py     # 20 unit tests
  data/               # schedule.json, details.json, ntu.db, chroma/
  load_db.py
  checkdb.py
  LEARNING.md         # daily log: what I built, learned and fixed
```

## Known limitations

- **Requests that name no modules** ("24 AUs, no classes before 2pm") are hard: the agent has no data on which modules a programme requires, so it should suggest options and ask. It doesn't always (the one failing eval case).
- **The checker verifies the timetable, not the wording of the answer.** The model has occasionally mis-described a class in an accepted timetable.
- **Teaching weeks are ignored:** every listed class is treated as weekly when checking clashes.
- **Single semester:** the data is AY2026 Semester 2 only.
- **Free-tier limits:** rate limits (429) and server overload (503) can interrupt runs.

## Roadmap

- [x] Scraped data, SQLite, tools, agent loop, reflection with `submit_timetable`
- [x] RAG: semantic search over module descriptions (ChromaDB) + a retrieval eval
- [x] Evals: 27 cases, automatic scoring, error analysis
- [x] Planning: structured constraints (Pydantic), time and free-day rules
- [x] Memory: follow-ups like "actually, keep Fridays free"
- [ ] LangGraph: rebuild the loop as a graph
- [ ] Web UI: Streamlit chat with a timetable grid, deployed publicly
- [ ] MCP server: use the tools from Claude Desktop
- [ ] Programme data: which modules count as core or BDE for each programme
- [ ] Docker

## Built with

Python · requests · BeautifulSoup · SQLite · ChromaDB · Pydantic · OpenAI-compatible LLM API (Gemini) · pytest

Concepts from Andrew Ng's [Agentic AI](https://www.deeplearning.ai/courses/agentic-ai) course (tool use, reflection, evals, planning).

## Disclaimer

This is a personal learning project, **not affiliated with Nanyang Technological University**. The data comes from NTU's public class schedule and course content pages and may be incomplete or out of date. Always confirm your registration in NTU's official systems.

## License

MIT
