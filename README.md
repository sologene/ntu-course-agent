# NTU Course Planner Agent

An AI agent that plans clash-free NTU timetables from plain-English requests. It uses real AY2026 Semester 2 data that I scraped from NTU's public pages, and it checks its own answers before showing them.

> **Status: v0.1** — a command-line agent with 7 tools and a self-check loop. RAG search, evals, a web UI and an MCP server are in progress (see [Roadmap](#roadmap)).

---

## What it does

Ask it something like:

```
I've done SC1003. Give me a timetable with CC0001 and CC0003, both on Monday mornings
```

The agent:

1. **Checks prerequisites** against each module's real prerequisite rules.
2. **Looks up indexes** for each module, filtered by day and time.
3. **Checks for clashes,** using exact time arithmetic in Python rather than the model's own judgement.
4. **Submits the timetable for verification.** If it's rejected, the agent fixes the problems and tries again.
5. **Explains the result,** including when a request can't be met.

## Demo

```
You: I've done SC1003. Give me a timetable with CC0001 and CC0003, both on Monday mornings
  [tool] check_prereqs({'code': 'CC0001', 'completed': ['SC1003']})
  [tool] check_prereqs({'code': 'CC0003', 'completed': ['SC1003']})
  [tool] list_indexes({'code': 'CC0001'})
  [tool] list_indexes({'code': 'CC0003'})
  [tool] check_clash({... CC0001 82001, CC0003 82501 ...})   -> clash on Monday
  [tool] check_clash({... CC0001 82001, CC0003 82503 ...})   -> no clash
  [tool] check_clash({... CC0001 82009, CC0003 82501 ...})   -> no clash
  [tool] count_aus({'codes': ['CC0001', 'CC0003']})
Agent: It is not possible to schedule both CC0001 and CC0003 on Monday morning:
the only Monday morning slot for both is 10:30–12:20, so any combination clashes.
Two clash-free alternatives:
  Option 1: CC0001 82001 (Mon 10:30) + CC0003 82503 (Mon 12:30)
  Option 2: CC0003 82501 (Mon 10:30) + CC0001 82009 (Mon 12:30)
Total: 4.0 AUs
```

The agent found the clash itself, tested alternatives with a real tool, and said honestly that the exact request couldn't be met.

## How it works

```
Student request
   → LLM decides which tool to call          (think)
   → Python runs the tool against ntu.db     (act)
   → result goes back to the LLM             (observe)
   → repeat until submit_timetable accepts   (reflection)
   → final answer
```

**Tools** (`agent/tools.py`):

| Tool | What it does |
| --- | --- |
| `search_modules(keyword)` | Finds modules by code or title |
| `get_module(code)` | Full details: title, AUs, description, prerequisites, exclusions |
| `list_indexes(code, day, not_before)` | A module's indexes and class times, filtered and capped at 20 |
| `check_prereqs(code, completed)` | Applies NTU's `A & B OR C & D` prerequisite rules; returns `ok = true / false / null` |
| `count_aus(codes)` | Adds up academic units |
| `check_clash(indexes)` | Finds every overlapping pair of classes from different modules |
| `submit_timetable(...)` | The final check: clashes, prerequisites and AU range. Lists **every** problem so the agent can fix them all at once |

**Design choices:**

- **Facts come from code, not the model.** Clash detection, prerequisite logic and AU totals are plain Python, so they're always exact. The LLM only decides which tool to call and what to change.
- **External feedback for reflection.** `submit_timetable` checks against the real database, which is far more reliable than asking the model whether its own answer looks right.
- **Honest uncertainty.** When prerequisite data can't be confirmed, the tool returns `ok: null`, and the agent tells the student to check, rather than guessing.
- **Small tool outputs.** `list_indexes` filters and caps its results. Early versions sent about 300 rows and made the model time out.

## Data pipeline

| Step | Script | Output |
| --- | --- | --- |
| 1 | `scrapers/schedule.py` | `data/schedule.json`: every module, index and class time, across all 683 programmes |
| 2 | `scrapers/details.py` | `data/details.json`: descriptions, prerequisites, mutually exclusive modules |
| 3 | `load_db.py` | `data/ntu.db` (SQLite): `modules` and `classes` tables, with times stored as minutes after midnight |
| 4 | `check_db.py` | A health check: counts, known prerequisites, no missing fields |

The scrapers replay the same form requests the browser sends to NTU's Class Schedule and Content of Courses pages. They pause 1 second between requests.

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

**2. Add an LLM API key.** Create a `.env` file in the project root. Any OpenAI-compatible provider works; this example uses Google Gemini's free tier:

```
LLM_API_KEY=your-key-here
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=your-model-name
```

**3. Build the data** (optional, since `data/ntu.db` is included; the full scrape takes about an hour):

```bash
python scrapers/schedule.py
python scrapers/details.py
python load_db.py
python check_db.py
```

**4. Run the agent:**

```bash
python -m agent.agent
```

**5. Run the tests:**

```bash
python -m pytest
```

## Project structure

```
ntu-course-agent/
  agent/
    agent.py        # agent loop, tool schemas, system prompt
    tools.py        # the 7 tools
  scrapers/
    schedule.py     # class schedule scraper
    details.py      # module details scraper
  tests/
    test_tools.py   # 10 unit tests
  data/             # schedule.json, details.json, ntu.db
  load_db.py
  check_db.py
  LEARNING.md       # daily learning log: what I built, learned and fixed
```

## Known limitations (v0.1)

- **No time-of-day constraints yet.** `submit_timetable` doesn't check rules like "mornings only", so the agent can claim a request is met when it isn't.
- **Time conversion.** The model sometimes converts minutes to HH:MM wrongly, or shows raw minutes.
- **Teaching weeks are ignored.** Every listed class is treated as weekly when checking clashes.
- **Free-tier limits.** Rate limits (429) and server overload (503) can interrupt longer sessions.

## Roadmap

- [x] **v0.1:** scraped data, SQLite, 7 tools, agent loop, reflection with `submit_timetable`, 10 unit tests
- [ ] **RAG:** semantic search over module descriptions (ChromaDB), plus hybrid keyword search
- [ ] **Evals:** a 25-case test suite with automatic scoring, and error analysis to choose what to fix
- [ ] **Planning:** parse requests into structured constraints (Pydantic); time-of-day rules
- [ ] **Memory:** follow-ups like "actually, keep Fridays free"
- [ ] **LangGraph:** rebuild the agent loop as a graph
- [ ] **MCP server:** use the tools from Claude Desktop
- [ ] **Web UI:** Streamlit chat with a timetable grid, deployed publicly

## Built with

Python · requests · BeautifulSoup · SQLite · OpenAI-compatible LLM API (Gemini) · pytest

Concepts from Andrew Ng's [Agentic AI](https://www.deeplearning.ai/courses/agentic-ai) course (tool use, reflection, evals, planning).

## Disclaimer

This is a personal learning project, **not affiliated with Nanyang Technological University**. The data comes from NTU's public class schedule and course content pages, and it may be incomplete or out of date. Always confirm your registration in NTU's official systems.

## License

MIT
