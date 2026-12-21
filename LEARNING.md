# Learning Log: NTU Course Scheduler Agent

A daily record of what I built, what I learned, and what broke (and how I fixed it).
Format for each day: **Built**, **Learned**, **Broke and fixed**, **In my own words**.

---

## Day 1: Wed 9 Dec 2026, setup + Ng Module 1 + scraping the class schedule

### Built
- GitHub repo `ntu-course-agent`, a Python virtual environment, and a `.env` file for secrets.
- `hello.py`, my first LLM API call (Gemini through the `openai` package).
- `scrapers/schedule.py`, which downloads NTU's Class Schedule and saves it as `data/schedule.json`.
- Result: **62 modules** (DSAI Year 1 + the CSC list) with every index and class time.

### Learned
**Setup**
- A **virtual environment** (`.venv`) keeps this project's packages separate from other projects. It has to be activated in every new terminal.
- **`.env`** holds secrets such as the API key. It's listed in `.gitignore`, so it never reaches GitHub.
- An **OpenAI-compatible API** lets me use the `openai` package with Gemini. Switching providers only means changing 3 lines in `.env`.

**Ng Module 1: agentic workflows**
- An **agent** is an LLM in a loop: think, act (call a tool), observe the result, repeat.
- **Task decomposition:** "plan my timetable" breaks into steps, and each step becomes a tool:
  1. Find out what I've completed.
  2. List the modules I need.
  3. Check prerequisites.
  4. Pick indexes with no clashes.
  5. Check the AU total.

**Web scraping**
- A scraper sends **the same request the browser sends**. I found that request in Chrome DevTools: F12, then Network, then click the request, then the Headers and Payload tabs.
- The Class Schedule uses a **POST** request to `AUS_SCHEDULE.main_display1` with form fields: `acadsem`, `r_course_yr`, `r_subj_code`, `r_search_type`, `boption`, `staff_access`.
- `r_course_yr` picks the programme, e.g. `DSAI;;1;F` (DSAI, Year 1, full-time) or `GLOAD;CSC;X;F`.
- NTU's pages use the **`windows-1252`** text encoding (shown in the response headers), so I set `resp.encoding` to match.
- **BeautifulSoup** turns HTML into a tree I can search: `find_all("table")`, `find_all("tr")`, `get_text()`.

**How my parser works**
- It checks the **first row of each table** to decide what kind of table it is:
  - If it starts with a module code (matched by the regex `^[A-Z]{2}\d{4}[A-Z]?$`), it's a module header: start a new module.
  - If it contains `INDEX` and `TYPE`, it's a class table: add the rows to the last module (`courses[-1]`).
- A blank INDEX cell means the row belongs to the index above it: `index = c[0] or last_index`.
- `rstrip("*~# ")` removes NTU's note symbols from titles (`DATA STRUCTURES~` becomes `DATA STRUCTURES`).
- Results go into a **dict keyed by module code**, so a module that appears in two programmes is only stored once.
- `if __name__ == "__main__":` makes the scraping run only when I run the file directly, not when another file imports it.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| The Gemini base URL showed a 404 in my browser | It's an API address for code, not a webpage | Nothing to fix. Just paste it into `.env` |
| I posted my API key in a doc comment | Mistake | Deleted the comment and **made a new key**. Never share keys anywhere |
| `openai.NotFoundError: 404` | Wrong model name | Listed the available models with `client.models.list()` and picked a plain `flash` one |
| The script hung with no output | No timeout set, and I ran it through the debugger | Added `timeout=30, max_retries=0` and ran it with `python hello.py` in the terminal |
| `FileNotFoundError: data/raw_schedule.html` | The `data` folder didn't exist | `os.makedirs("data", exist_ok=True)` |
| Only 37 modules, and the DSAI ones were missing | I replaced the DSAI value instead of adding a second one | Used a `programmes` list with **both** values in a loop |
| Titles ended in `~` | NTU's note symbols | `rstrip("*~# ")` |

### In my own words
- **Why does `index = c[0] or last_index` work?**
  It makes sure the parser doesn't mistake the extra rows of an index for a new index. On NTU's timetable, extra rows for the same index (like 82001's Week 10 ONLINE row) leave the INDEX cell blank. `a or b` returns `a` if it isn't empty, otherwise `b`, and an empty string counts as false. So on a normal row `c[0]` is `"82001"` and that's used; on a blank row it falls back to `last_index`. `last_index = index` then carries the value down to the next row.
- **What does `courses[-1]` mean, and why is it the right module to add classes to?**
  `courses[-1]` is the last module added to the list. On NTU's page, each module's header table comes just before its class table, so when the parser reaches a class table, the module it belongs to is always the most recent one.
- **Why does saving the JSON overwrite the file, and why is that a good thing here?**
  So it's always up to date and doesn't create copies of the same module every time the scraper runs. Opening the file with `"w"` replaces it completely, so the file always matches NTU's current timetable. The catch: anything not in the `programmes` list disappears on the next run.

---

## Day 2: Thu 10 Dec 2026, module details + database

### Built
- `scrapers/details.py`, which gets each module's description, prerequisites and mutually exclusive modules from Content of Courses and saves them to `data/details.json` (68 modules).
- `load_db.py`, which builds `data/ntu.db` with two tables:
  - `modules`: code, title, au, description, prereqs, exclusive
  - `classes`: code, idx, type, grp, day, start, end, venue, remark
- Result: **62 modules, 3,599 class rows**.

### Learned
**SQLite**
- `sqlite3.connect("file.db")` opens (or creates) a database stored in one file.
- `CREATE TABLE`, `INSERT`, and `SELECT ... WHERE` are the core commands. `PRIMARY KEY` stops duplicates.
- **`?` placeholders** put Python values into SQL safely. Never glue strings together to build SQL.
- `conn.commit()` saves changes. Without it, inserts are lost when the script ends.
- `DROP TABLE IF EXISTS` lets me rebuild the database from scratch every time I run the script.
- `INDEX` and `GROUP` are reserved words in SQL, so my columns are called `idx` and `grp`.

**Storing times as minutes**
- `"0830"` becomes 510 (8 × 60 + 30). Clash checks then become simple number comparisons.

**Scraping Content of Courses**
- Its results load inside a **frame**, so the request was hidden inside DevTools' "Group by frame" folder.
- Loading a whole programme (`boption=CLoad`) gets every module's details in one request, using the same `r_course_yr` values as the timetable.
- The form sends `acadsem` **twice**. A Python dict can only hold one value per key, so I send the form as a **list of pairs**, which `requests` accepts.
- The details parser reads every table row top to bottom and keeps track of the current module and the last label it saw. That's how it handles a prerequisite split across rows ("... OR ...").

**Prerequisite format**
- `MH1812 & SC1007 OR SC1007 & SC1124` means (MH1812 and SC1007) or (SC1007 and SC1124).

**Found: NTUMods** (ntumods.com/developers)
- An unofficial site that already offers NTU module data, an API and an MCP server. It's useful for cross-checking my data and for exam dates.
- My project is different: NTUMods provides **data**, while my agent **plans and verifies** timetables.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| The first Content of Courses payload had empty fields | I'd copied the starting-page request, not the results request | Loaded a programme and found the request inside the frame folder |
| 68 modules with details vs 62 with timetables | Content of Courses also lists modules not running this semester | Only modules that have classes go into the database |
| 11 modules have no details | They come from other programmes' pages | **TODO (Mon 14 Dec):** search each missing code individually |
| SC1007's lecture row appears twice under index 10088 | NTU lists some rows twice | `check_clash` only compares classes from different modules |

### In my own words
- **Why store times as minutes instead of `"0830"` strings?**
  They're easier to compare when checking for clashes, and they let me do maths: durations (`end - start`), gaps between classes, and rules like "no classes before 10am" become `start >= 600`. Zero-padded strings like `"0830" < "1030"` do compare correctly as text, but you can't subtract them or add minutes to them.
- **Why send the form as a list of pairs instead of a dict?**
  A dict can't hold the same key twice: a repeated key overwrites the earlier value. NTU's form sends `acadsem` twice, so I use a list of pairs, which keeps both and copies the browser's request exactly. (In the end both values were the same, so a dict would probably have worked, but matching the real request removes one thing that could go wrong.)

---

## Day 3: Fri 11 Dec 2026, tools as plain Python

### Built
`agent/tools.py`, with six functions that read `ntu.db` and return dicts:

| Tool | What it does |
| --- | --- |
| `search_modules(keyword)` | Finds modules whose code or title contains the keyword (code, title, AU only) |
| `get_module(code)` | Returns all details for one module, or `{"error": ...}` if it doesn't exist |
| `list_indexes(code)` | Returns every index and its class times |
| `check_prereqs(code, completed)` | Returns `{"ok": True/False/None, "missing": [...]}` |
| `count_aus(codes)` | Returns `{"total_au": ...}` |
| `check_clash(indexes)` | Returns `{"clash": True/False, "clashes": [...]}` |

### Learned
- **Tools are just normal functions.** The LLM only chooses which one to call and with what arguments; my code does the work.
- `conn.row_factory = sqlite3.Row` plus `dict(row)` returns dicts with column names, so the LLM can see what each value means.
- Search tools should return only short fields. Sending every description wastes tokens.
- **Return errors instead of crashing:** `{"error": "XX9999 not found"}` lets the agent recover.
- `code.upper()` handles lowercase input, because the LLM won't always use capitals.

**`check_prereqs`**
1. Split the rule on `OR` into groups.
2. Pull the module codes out of each group with a regex.
3. If every code in **any one** group is completed, the student is eligible.
4. If not, report the group they're closest to finishing (the fewest missing codes).
5. Return `ok: None` when it can't be sure (no data, or a rule with no codes in it). Never guess "OK".

**`check_clash`**
1. Collect every class time for the chosen indexes.
2. Compare each pair once, skipping pairs from the same module.
3. Two classes clash if they're on the same day and `a.start < b.end and b.start < a.end`.
4. Store clashes in a `set` so a repeated row can't produce duplicates.

### Testing (pytest)
- `tests/test_tools.py` has **6 tests, all passing**:
  - AU total (8.0)
  - a real clash: CC0001 index 82001 vs CC0003 index 82501, both Monday 10:30–12:20
  - a module never clashing with itself
  - missing prerequisites
  - prerequisites met
  - an unknown module returning an error
- Run tests with **`python -m pytest` from the repo root**. It finds every `test_*.py` file and every function starting with `test_`.
- Two empty files make imports work: `agent/__init__.py` (marks `agent` as a package) and `conftest.py` in the root (tells pytest where the project starts).
- **A test that can't fail proves nothing.** My first clash test used `assert len(result) > 0`. That passed even with fake modules, because the result dict always has 2 keys. Now it asserts the exact value: `result["clash"] is True`.
- **Break it on purpose:** I changed `is True` to `is False` and the test failed (`assert True is False`), which proves it really checks for a clash.
- I found a real clashing pair by letting SQL do the work: I joined the `classes` table with itself, matching on the same day, different modules, and overlapping times.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| Nothing printed | `def __main__():` defines a function that nothing calls | `if __name__ == "__main__":` |
| `list_indexes` would crash | It queried a table `indexes` with a column `module_code`, and neither exists | `SELECT ... FROM classes WHERE code = ?` |
| Results were plain tuples with no labels | The default row format | `row_factory = sqlite3.Row` and `dict(r)` |
| The `check_prereqs` placeholder always said OK | It was unfinished | Wrote the real OR/& logic |
| `count_aus` returned `None` | `pass` does nothing | Looked up each module's AU and added them |
| `ModuleNotFoundError: No module named 'agent'` | I ran the test file with the Run button, so Python started inside `tests/` | `python -m pytest` from the repo root, plus `agent/__init__.py` and `conftest.py` |
| `NameError: name 'cur' is not defined` | The connection lines weren't at the top level of `tools.py`, so they didn't run on import | Put `conn` and `cur` at the top of the file, unindented |
| `TypeError: '>' not supported between dict and int` | The test compared the `count_aus` dict with 0 | `count_aus(...)["total_au"] == 8.0` |
| Test modules gave 0 AU | SC1015 and MH1810 are Semester 1 modules, not in my Semester 2 database | Used SC1007, MH1812 and CC0001 |
| `Unable to initialize device PRN` | I pasted Python code into PowerShell, which ran Windows' `print` command (a printer) | Run Python code after `>>>` (type `python` first) or in a `.py` file |
| A script printed nothing at all | The file was empty because it wasn't saved | Ctrl + S. A ● on the tab means unsaved |
| `cannot import name 'get_module'`, then `'check_clash'` | The file on disk only had some functions. The editor showed the full code but hadn't saved all of it | Checked the disk with `Select-String -Path agent\tools.py -Pattern "^def "`, replaced the file, and turned on **Auto Save** |

### Lessons
- **`>>>` means Python, and `PS C:\...>` means PowerShell.** Python code only runs after `>>>` or in a `.py` file.
- **The editor isn't always the file.** When a fix doesn't work, check what's actually saved on disk.
- **Code inside `if __name__ == "__main__":` doesn't run when the file is imported**, so setup code (like the database connection) must be outside it.

### Reflection
- It's normal not to be able to write all of these from scratch in Year 1. What matters is being able to **read, explain and change** them.
- It's also normal to forget code. Notes, comments on the tricky lines, and using things again soon are what help it stick.

### In my own words
- **Explain the overlap condition `a.start < b.end and b.start < a.end` with an example.**
  SC1001 10:30–12:30 and CC0001 11:30–13:30: SC1001 starts before CC0001 ends, and CC0001 starts before SC1001 ends, so they clash.
  Counter-example: SC1001 10:30–12:30 and CC0001 13:00–15:00. SC1001 starts before CC0001 ends (true), but CC0001 doesn't start before SC1001 ends (13:00 < 12:30 is false), so there's no clash. **Both conditions must be true.**
  Edge case: 08:30–10:20 and 10:20–12:20 don't clash, because `1020 < 1020` is false. Using `<` instead of `<=` means back-to-back classes are allowed.
- **Why should `check_prereqs` return `None` instead of `True` when it isn't sure?**
  It's better to flag it to be checked separately than to wrongly mark it as true. A wrong "True" could get a student into a module they aren't eligible for, while `None` makes the agent say "check this one manually".
- **What goes wrong if I remove `if a["code"] == b["code"]: continue`?**
  A module would be compared with itself. NTU lists some classes twice (e.g. SC1007 index 10088's lecture), and two identical rows overlap, so the tool would report a fake clash. (Classes from the same module at *different* times wouldn't clash anyway. The duplicate rows are the real problem.)

---

## Day 4: Sat 12 Dec 2026, Ng Module 3 (Tool Use) + the agent loop

### Built
- `agent/agent.py`: a command-line chat agent that calls my tools through function calling.
- One schema per tool, built with a `tool_schema()` helper, plus a `FUNCS` dict that maps each tool name to its Python function.

### Learned
- **Function calling:** I send the model a menu of tools (`TOOLS`). It replies with `tool_calls` (a name plus JSON arguments) instead of text. My code runs the tool and sends back the result as a `role: "tool"` message, linked by `tool_call_id`.
- **The agent loop** in `run()`:
  1. **Think:** send the whole history and `TOOLS` to the model.
  2. If there are no `tool_calls`, it's the final answer, so return it.
  3. **Act:** run each requested tool with `call_tool()`.
  4. **Observe:** add each result to the history, then go back to step 1.
  5. Stop after 8 steps (the safety cap).
- **The model is stateless.** `history` lives outside the loop, and the whole conversation is re-sent on every call.
- **`TOOLS` is what the model can see; `FUNCS` is what my code can run.** The names must match exactly.
- **Tool descriptions matter most.** The model reads them to decide *when* to use a tool, e.g. "use when the student mentions a topic instead of a code".
- `**args` unpacks a dict into keyword arguments: `f(**{"code": "SC1007"})` is the same as `f(code="SC1007")`.
- `call_tool()` wraps every tool in `try/except`, so a crash or an invented tool name becomes an error message the model can read.
- `msg.model_dump(exclude_none=True)` stores the model's reply as a plain dict, which avoids errors from the Gemini endpoint.

### In my own words
- What do `TOOLS`, `FUNCS` and `tool_call_id` each do?
- Why does the loop need a step cap?

---

## Day 5: Sun 13 Dec 2026, Ng Module 2 (Reflection) + `submit_timetable`

### Built (I wrote `submit_timetable` myself, over 4 rounds of fixes)
- `submit_timetable(indexes, explanation, completed, au_min=0, au_max=30)`:
  1. Run `check_clash`, and add one readable sentence per clash to `problems`.
  2. For each module, run `check_prereqs`, and add a problem for an error, `ok is False` or `ok is None`.
  3. Run `count_aus`, and add a problem if the total is outside `au_min`–`au_max`.
  4. Return `{"accepted": ..., "total_au": ..., "problems" or "explanation": ...}`.
- `list_indexes(code, day=None, not_before=None)`: optional filters, a cap of **20 indexes**, and a dict with `rows`, `total_indexes` and `note` returned every time.
- In `agent.py`: a schema for `submit_timetable`, a stronger system prompt ("you MUST call submit_timetable"), tool-result sizes in the `[tool]` lines, and `try/except` around `run()`.

### Learned
- **Reflection with external feedback:** the model proposes, my code checks it, and the model fixes what the check reports. A real check catches what the model's own opinion misses.
- **Collect every problem, don't return at the first one,** so the model can fix them all in one round.
- **Tools should return what the model needs, not everything.** `list_indexes("CC0001")` returned about 300 rows and made the model time out. Filters plus a cap fixed it.
- **Measure before fixing:** printing `len(json.dumps(result))` showed which tool was too big.
- **Build SQL in pieces:** `day = NULL` is never true in SQL, so only add `AND day = ?` when a day was given.
- `if x:` is fine for strings, but numbers need `if x is not None:`, because `0` counts as false.
- **The final check can be exact even when exploration is approximate:** the filters hide some rows of an index, but `submit_timetable` checks the full index against the database.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| `if check_clash(indexes):` was always true | A non-empty dict counts as true | `clash_result["clash"]` |
| `indexes.items()` crashed | `indexes` is a list of dicts, not a dict | `codes = [item["code"] for item in indexes]` |
| `f"{}..."` | An empty f-string expression is a syntax error | Put a value inside the braces |
| Only the first module was checked | `return` was indented inside the `for` loop | Moved the AU check and `return` out of the loop |
| `KeyError: 'note'` / `'missing'` / `'error'` | Each `check_prereqs` result has different keys | Check `.get("error")` first, then `elif` on `ok` |
| `explanation.append(...)` | Strings have no `.append` | Returned `total_au` as its own key |
| `ReadTimeout` | `list_indexes` sent about 400 rows into the history | Filters plus the 20-index cap |
| 503 | Google's server was overloaded | Waited and retried |
| 429 | Free-tier rate limit | `max_retries=3`, fewer tests in a row, a lighter model for testing |
| 404 on `gemini-3.8-flash-lite` | That model name doesn't exist for my key | Used `gemini-3.5-flash-lite` |
| Old `agent.py` still running | The downloaded file hadn't replaced the old one | `Select-String` to check what's on disk, then restarted the agent |

### Manual test results
| # | Prompt | Result |
| --- | --- | --- |
| 4 | Can I take SC2002 if I've done SC1007? | PASS (after Monday's fix) |
| 6 | CC0001 and CC0003, both on Monday mornings | PASS (partial): found the clash, tested alternatives and submitted an accepted timetable, but see failures 1–4 |
| 8 | CC0001 only, at least 19 AUs | PASS: said honestly that it can't be done |

---

## Day 6: Mon 14 Dec 2026, buffer day: missing details, parser fix, full catalogue

### Built
- `fetch_details(course_yr="", subj_code=..., boption="CLoad")` can now also **search for one module** (`boption="Search"`).
- `details.py` works out which modules are missing **from `schedule.json`** and searches for each one.
- `check_db.py`: a health check to run after every rebuild (counts, SC2002's prerequisites, SC1007's description, missing fields).
- `get_programmes()`: reads all **683** programme values from the Class Schedule dropdown.
- Both scrapers now loop over every programme, with `try/except` for each one, a progress update every 25, and a 1-second pause between requests.
- Tolerant AU parsing: a regex pulls out the first number instead of a strict `float()`.

### Learned
- **A function with no `return` gives back `None`,** and a second `def` with the same name **replaces** the first.
- **Circular dependency:** `details.py` read `ntu.db`, which is built from `details.json`, the very file `details.py` writes. Reading from `schedule.json` instead fixed it.
- **Cleaning data can throw away information you need.** Dropping empty cells turned a prerequisite continuation row (`["", "SC1007"]`) into what looked like a new module. That created fake modules and saved SC2002's description to SC1007. The fix was to check the **raw** first cell, and require at least 3 columns.
- **One `if`, then only `elif`s.** A second `if` starts a separate check that runs on its own.
- **`f` refers to a function; `f()` runs it.** `conn.commit` without brackets saved nothing, and Python didn't warn me. My tests caught it.
- **The same connection can see its own unsaved changes,** so `load_db.py` printed 62 modules while every other program saw empty tables.
- **Watch pytest's "collected N items" line.** I had accidentally replaced my 6 tests with 4.
- **PowerShell mangles quotes inside quotes,** so write checks as `.py` scripts instead of `python -c`.
- `requests.get` opens a page; `requests.post` submits a form.
- **Long-running loops need to be sturdy:** `try/except`, progress output, pauses, and the error message in failure logs.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| `BeautifulSoup(None)` TypeError | `...` pasted literally, plus a duplicate `def` with no `return` | One `fetch_details` with the request and `return` lines |
| `time.sleep(1)` only ran once | It was outside the loop | Indented it inside the loop |
| `missing: []` while 11 were missing | A circular dependency on `ntu.db` | Worked out what's missing from `schedule.json` |
| 9 SC modules "NOT FOUND" and SC1007's description wrong | A continuation row created a fake module | Checked `raw[0]` and `len(raw) >= 3` |
| All tools said "not found" | `conn.commit` was missing its `()` | `conn.commit()` |
| `KeyError: 'prereqs'` | The database was empty (same cause) | Same fix |
| `ValueError` on most programmes | A strict `float()` on unusual AU text | `NUM_RE.search(...)`, with 0.0 if there's no number |

### Results
- `missing details: []`: every timetable module has a description and prerequisites.
- 62 real modules (the earlier 68 included 6 fake ones).
- `check_db.py` passes, and 10 tests pass.
- Full 683-programme scrape: completed on Tue 15 Dec (see Day 7).

---

## Day 7: Tue 15 Dec 2026, full catalogue + RAG

### Built
- **The full NTU catalogue:** 683 programmes scraped, giving **1,071 modules** and **10,643 classes** (up from 62 and 3,599).
- `load_db.py` with tolerant time parsing: `TIME_RE` matches exactly `HHMM-HHMM`, and anything else is **skipped and counted** (19 classes with no fixed time).
- `check_db.py` in the repo root: counts, SC2002's prerequisites, SC1007's description, the OR logic, and missing fields.
- `agent/rag.py`: a ChromaDB index built **from `ntu.db`**, plus a `semantic_search(query, k=5)` tool.
- `semantic_search` added to the agent (schema plus `FUNCS`), with `k` optional and typed as an integer.

### Learned
**Concepts (after the videos)**
- **Embedding:** a list of numbers that represents the meaning of text, an image or audio. The embedding model is trained so that similar meanings get vectors pointing in similar directions, measured with cosine similarity.
- **Vector database vs SQL `LIKE`:** `LIKE` only finds exact matching text. A vector database finds the closest **meanings** quickly, so "psychology, no coding" finds HP1000 even though its title doesn't contain those words.
- **Top-k:** too small and relevant results get missed; too large and irrelevant results get in, all of which are sent to the LLM and waste tokens. About 5 is a reasonable start.

**Building it**
- **One source of truth:** the descriptions are in `details.json` and the titles and AUs in `schedule.json`, but `ntu.db` already merges them, so the index reads from the database.
- The first run of Chroma **downloads its embedding model** (all-MiniLM-L6-v2, about 80 MB) to `~/.cache/chroma`. Later runs reuse it.
- **Metadata:** `au` and `level` (the first digit of the code number, e.g. SC**2**001 gives 2) are stored with each module for filtering tomorrow.
- **Embeddings are bad at negation.** "No coding" sits close to "coding" in vector space, so the search matched on "psychology" and largely ignored the "no". Filters, or the agent reading the descriptions, handle that part instead.
- **Retrieval plus checking:** the agent used `semantic_search` to find candidates, then `get_module` for the real facts. The snippet isn't treated as the source of truth.
- `build_index()` must only run inside `if __name__ == "__main__":`, otherwise the index is rebuilt every time the agent imports `rag`.
- A schema parameter that has a default should **not** be in `required`, so the model can leave it out.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| `FileNotFoundError: data/modules.json` | That file doesn't exist; the data is split across two JSON files | Built the index from `ntu.db` instead |
| `KeyError: 'description'` | `schedule.json` has no descriptions | Same fix: read from `ntu.db` |
| `Non-empty lists are required ... in add` | The `modules` table was empty because a crashed `load_db.py` never committed | Fixed `load_db.py` first, then rebuilt |
| `ValueError: not enough values to unpack` | Some classes in the full catalogue have no `HHMM-HHMM` time | `TIME_RE` match, skipping and counting the bad ones |
| `RecursionError` | The new class-loop code was pasted **inside** `to_minutes`, so it called itself | Replaced `load_db.py` with a clean version |
| `python -m load_db.py` | `-m` is for modules inside packages | `python load_db.py` for plain scripts |
| Three commands pasted at once ran on a broken database | PowerShell ran them back to back even after the first one failed | Run one command at a time |
| The parser bug came back (SC2002 prerequisite cut off at `SC1003 OR`, SC1007 with the wrong description) | The new `details.py` was built from an older copy without the `raw[0]` fix | Restored the fix, re-ran `details.py`, and `check_db.py` confirmed it |

### Lessons
- **When you replace a file with a new version, check that your earlier fixes are still in it.** `check_db.py` caught the regression straight away, which is why it exists.
- **Run long pipelines one step at a time,** and check each step before starting the next.
- **Semantic search finds candidates; tools confirm the facts.**

### Manual test
| # | Prompt | Result |
| --- | --- | --- |
| RAG | `semantic_search("psychology, no coding")` | Returned 5 psychology modules with HP1000 first; also included level 4 labs (HP4061, HP4031) and ignored "no coding" |
| 11 | Suggest an easy BDE about psychology | PASS: `semantic_search`, then `get_module`, then recommended HP1000 with the correct AU and no prerequisites. But it said HP1000 *is* a BDE without any data to back that up (failure #8) |

---

## Day 8: Wed 16 Dec 2026, measuring and improving retrieval

### Built
- `evals/retrieval.txt`: **16 test queries**, one per line, in the format `query -> expected code`, with an optional third part `-> max level`.
- `evals/check_codes.py`: checks that every expected code exists in the database.
- `evals/test_retrieval.py` (**written myself**): runs `semantic_search(query, k=3)` for each line and reports **hit rate @3** and **@1**.
- `semantic_search(query, k=5, max_level=None)`: an optional **metadata filter**, `where={"level": {"$lte": max_level}}`.
- `evals/__init__.py`, so the scripts run with `python -m evals.<name>`.

### Results
| | Baseline | With the `max_level` filter |
| --- | --- | --- |
| Hit rate @3 | 14/16 | **15/16** |
| Hit rate @1 | 9/16 | **10/16** |

- **Fixed by the filter:** `psychology module without labs` went from three level 4 lab modules (HP4031, HP4061, HP4021) to **HP1000 at #1**. The filter works **around** the negation problem; it doesn't solve negation in general.
- **Cleaner results:** `easy intro to AI for first years` no longer includes SC5002.
- **Still failing:** `how computers manage processes and memory`, which should return SC2005.
- **Passing, but low in the ranking (2nd or 3rd):** SC2002, SC2207, SC4000, MH2510, ML0004.

### Error analysis: why SC2005 failed
1. SC2005 wasn't even in the **top 10**, so this wasn't a near miss.
2. The results came from two directions: **hardware** modules (SC1006, SC2107) and **psychology** modules (HP2600, HP4061). The word "memory" pulled in human memory.
3. SC2005's description is only **212 characters** and generic ("fundamental concepts and principles of modern operating systems"). It never mentions processes or memory.
4. So **the query and the document had almost no words in common.** No search method can match text that isn't there.
5. The easy version, `operating systems concepts`, finds SC2005 at #1.

### Learned
- **Retrieval can only be as good as the documents.** Short, generic descriptions are hard to find with specific queries.
- **Hit rate @1 is stricter than @3.** Several passes only came in 3rd, so @3 alone made things look better than they were. Measure both.
- **A test set needs hard cases.** 9/10 on easy queries left no room to show improvement. Adding queries for exact codes, levels, negation, vague wording and similar topics gave a real baseline.
- **Look before you change anything:** checking SC2005's rank at k=10 and reading its description showed the real cause.
- **Starting each document with its code** made the exact-code query (`SC2005`) pass, which I hadn't expected.
- **Measurements can tell you what *not* to build.** None of the @1 misses share words with their module's title, so **hybrid keyword search wouldn't help** yet. I decided to skip it for now.
- **Embedding model limit:** all-MiniLM-L6-v2 reads only about the first 256 tokens of each document, and it's a small model. A stronger embedding model is the most likely way to improve @1.
- **Query rewriting** (the agent turning a student's words into likely topic and title words) would help hard cases like SC2005.
- `True`/`False` count as 1/0, so `hits += passed` works.
- Files that import from `agent` must run as `python -m folder.file` from the repo root, never with the Run button or `python folder/file.py`.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'agent'` | Ran `python evals/check_codes.py` and used the Run button, so Python started inside `evals/` | `evals/__init__.py` plus `python -m evals.check_codes` |
| `can't open file check_codes.py` | The file was in `evals/`, not the repo root | Ran it as a module from the root |

### In my own words
- **Why is @1 a better measure than @3 for an agent that usually takes the top result?**
  @3 checks whether the right module is found at all; @1 checks whether it's ranked first. The agent tends to trust and check the top results, so a correct #1 means fewer wrong picks and fewer extra tool calls. @1 is stricter, and it shows improvements that @3 hides.
- **Why didn't hybrid keyword search make sense for these failures?**
  Keyword search only helps when the query contains the module's actual words. None of the @1 misses did: "sql" isn't in "Introduction to Databases", and SC2005's short description doesn't mention processes or memory. Hybrid search had nothing to match on, so building it wouldn't have improved the scores.
- **What is the difference between *working around* negation and *solving* it?**
  The level filter fixed the psychology case by coincidence. Solving it means handling the "not" part separately: the agent searches for the **topic** only ("introductory psychology", leaving out "without labs"), then checks the excluded thing itself with a tool (`list_indexes` to look for LAB classes). That works for any negation, not just when a level filter happens to help.

---

## Day 9: Thu 17 Dec 2026, Ng Module 4 (evals) + a 25-case eval set

### Built
- `evals/cases.jsonl`: **25 end-to-end cases**, one JSON object per line: 10 easy, 10 tricky, 5 impossible. Each has a `request`, an optional `completed` list, and `checks`.
- `evals/CHECKS.md`: what each check type means (`answer_contains`, `answer_contains_any`, `answer_not_contains`, `tool_called`, `tool_called_any`, `submitted`, `no_clash`, `must_include`, `must_not_include`, `au_min`, `au_max`, `no_start_before`, `no_end_after`, `expect_impossible`).
- `scrapers/details.py` rewrite: a **strict continuation-row regex** (`CONT_RE`, codes and `OR`/`AND`/`&` only) and `LABEL_RE` for label rows, plus a test mode (`python scrapers/details.py test`) for MA2006, SC2002 and CC0007.

### Learned
- **An end-to-end eval tests the whole agent** (prompt + tools + model), not one function. A retrieval eval only tests search.
- **Checks should be things code can verify**, like "SC1007 is in the accepted timetable", not "the answer is good".
- **Include impossible cases.** An agent that always produces *something* will fail them, and those are the failures that mislead students most.
- **Parser rules that are too loose fail quietly:** CC0007's description started with its own code, so the old regex treated it as a prerequisite line.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| MA2006's description was appended to its prerequisites | A short description row looked like a continuation row | `LABEL_RE` + description branch |
| CC0007's description was added to "mutually exclusive" | `CONT_RE` matched any row starting with a code | Strict codes-only `CONT_RE` |

---

## Day 10: Fri 18 Dec 2026 (into Sat 19, 2am), eval runner, baseline, error analysis

### Built
- `evals/run_evals.py`: runs every case with a **fresh history**, records a **trace** of every tool call, scores each check in code, and saves `evals/results.json`. Run one case with `python -m evals.run_evals 11`.
- `agent.run(..., return_trace=True)` returns `(answer, trace)`.
- The eval checks timetables **against the database directly** (`class_times`), not through the agent's tools, so it has no 20-index cap and can't share the agent's bugs.
- `submit_timetable` now checks **`no_start_before` / `no_end_after`** and says which class breaks the rule and by how much.
- `list_indexes` returns **HH:MM times**, and its time filters (`not_before`, `end_by`) remove **whole indexes**: an index only appears if every one of its classes fits.
- `to_minutes` reads `'10:00'`, `'10am'`, `'2:30pm'`, `'1000'`; `day` accepts `'Monday'` as well as `'MON'`.
- `scrapers/schedule.py` **merges** classes from every programme instead of overwriting (CC0001: 6 → **306** classes; DB: 10,643 → **13,395** classes).
- Tests: **14** (time-rule rejection, whole-index filtering, time parsing, full day names).

### Results
| | Score |
| --- | --- |
| First full run | 21/25 |
| **Honest baseline** (after fixing 1 bad case and 2 eval bugs, and counting case 12's "Stopped after 8 steps" as a fail) | **22/25** |
| After the fixes, rerunning the failures | Cases 11, 12, 16, 21 pass; case 20 still fails |

Error analysis of the first full run:
- **Bad case (my case was wrong):** case 10 expected SC1002, which needs SC1001.
- **Eval bugs:** case 15 ("could not **be** found" didn't match the phrase list); case 20 (`must_not_include` checked the answer text, so explaining *why* SC2001 was left out counted as including it).
- **Real agent failures:** case 21 ran out of steps; case 12 passed but the student got no answer; case 20 didn't plan the module it could take.

### Learned
- **A FAIL can mean three different things:** the agent is wrong, the check is wrong, or the case is wrong. Sort them before fixing anything.
- **A PASS only means the checks passed.** Every case needs at least one check that a wrong answer would fail.
- **Reflection only works if the feedback covers the rule.** The model doubted its own answer ("Wait!"), but once the tool said "accepted", it went ahead anyway.
- **Checks belong in code, not in the prompt.** After a rejection, the model invented a wrong time conversion and resubmitted the same timetable, trying to argue past the checker. Code can't be talked round.
- **Give the model what it reads well.** Raw minutes made it do arithmetic and get it wrong; HH:MM fixed that.
- **A filter must match the meaning of the rule.** "No classes before 10am" is about whole indexes, not single class rows.
- **Check the data against a second source.** NTUMods showed 153 CC0001 indexes when my DB had 1–3; without that, I'd have "fixed" the agent for a data bug.
- **Running a case twice catches false "impossible" answers:** case 12 passed in one run and claimed "impossible" in the next.
- **503 = server overloaded, 429 = rate limit.** Neither is my code; `max_retries=3` and pauses between cases handle them.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| `class_times` would always return `[]` | Wrong keys (`"indexes"`, `"index"`) and the 20-index cap | Query the DB directly |
| A missing check failed every timetable | `.get("no_end_after", 0)` | Only run checks the case has |
| A run with no timetable passed the time checks | `all([])` is `True` | Fail timetable checks when nothing was accepted |
| Case 11 looked impossible | Scraper overwrote CC0001 with each programme's few indexes | Merge classes across programmes |
| The merge fix "didn't work" | The file wasn't saved before rescraping | Save, then check with `Select-String` |
| 3 tests failed after the rescrape | Same overwrite bug: index 82001 was missing | Rescrape + reload |
| Every result had `"category": null` | Cases use `kind`, the runner read `category` | `case.get("kind")` |
| New tests: `NameError: tools` | Test file imports functions by name | `from agent import tools` |

### In my own words
- Why must the eval check timetables against the DB instead of through the agent's own tools?
- Why is a confident false "impossible" worse than a refusal?
- How do I tell a bad case from an agent failure?

---

## Day 11: Sat 19 – Sun 20 Dec 2026, full reruns, Pydantic constraints, plan step

### Built
- **Full reruns:** 24/25 across two runs (after the 429 retries), then **25/25** once case 15's phrase list was saved.
- `submit_timetable` checks that **every index really belongs to its module** (`SELECT 1 ... WHERE code = ? AND idx = ?`), before any other check.
- `agent/constraints.py`: a **Pydantic `Constraints` model** (`completed`, `want`, `au_min`, `au_max`, `no_start_before`, `no_end_after`, `free_days`) and `parse_constraints()`, which asks the LLM for **only JSON**, validates it with `model_validate_json`, and on a `ValidationError` sends its bad reply plus the error back and asks again (up to 3 tries).
- `run()` now goes **parse → plan → tool loop**:
  1. parse the student's message into `Constraints`;
  2. ask for a short numbered plan (one call, no tools);
  3. run the normal tool loop.
- **My code sets the checker's inputs:** before `submit_timetable` runs, `completed`, the AU range, the time rules and `free_days` are overwritten with the parsed constraints. The model can't change them.
- `submit_timetable` checks **`free_days`**.
- **Guards in the loop:** the agent can't finish on a rejected or crashed submission (it's sent back with the problems), an empty reply gets a nudge, and the step-limit fallback says honestly when nothing was accepted.
- `run_evals.py`: `PAUSE = 20`, one 60-second retry on 429, and results grouped by `kind`.
- Tests: **17**, including fake indexes, free days, and *every schema in `TOOLS` has a function in `FUNCS`*.

### Learned
- **Never let the model control inputs the checker trusts.** It added SC1001 to `completed` itself so the checker would accept SC1002. The fix wasn't a prompt rule: it was taking that argument away from the model.
- **Pydantic = a schema plus a checker for JSON.** `model_validate_json` either returns a typed object or raises an error that names the field and the problem, which makes it perfect feedback to send back to the LLM.
- **A prompt for JSON needs:** every key with its type and default, "only use what the student said", one worked example, and "no markdown fences" (and strip fences in code anyway).
- **Methods need `()`:** `e.json` is the method itself; `e.json()` and `str(e)` are text.
- **Gemini's OpenAI endpoint is stricter than OpenAI's:** a `system` message after the first turn, or a conversation ending on an `assistant` message, gives a **400**.
- **A model ending its turn with no text and no tool call is possible.** Code has to handle `None`.
- **Free-tier limits are per model and per day** (they reset around 4pm Singapore time). A full run costs ~200 calls, so I run single cases while fixing and full runs only at checkpoints.
- **A case that passes once isn't fixed.** Case 10 failed 3 times in 3 different ways before it passed reliably.
- **Open requests need data the agent doesn't have.** "24 AUs, no classes before 2pm" names no modules, and the agent wandered through 8 steps of guesses. Without programme data, it should suggest modules and ask.

### Broke and fixed
| Problem | Cause | Fix |
| --- | --- | --- |
| 14 cases ERROR with 429 | Runs got faster, so 5 s between cases was too short | `PAUSE = 20` + one retry after 60 s |
| 404 | Used up the daily quota on two models, then tried a name that doesn't exist | List models with `client.models.list()` |
| `UnboundLocalError: problems` | The index check was above `problems = []` | `problems = []` first |
| 400 Bad Request | Constraints sent as a mid-conversation `system` message; the conversation ended on the plan | `user` role + "Now carry out the plan." |
| `parse_constraints` never returned | No `return` on success; the error was appended to the reply object | Return on success; append to `messages` |
| Every `submit_timetable` "technical error" | Override passed `free_days`, the function didn't accept it | Add the parameter + test |
| Every `search_modules` returned 40 chars | Missing from `FUNCS` (`unknown tool`) | Add it + a schema-vs-`FUNCS` test |
| `Agent: None` | Model replied with no text | Nudge on empty replies; fallback text |

### Results
| | Score |
| --- | --- |
| Before today | 22/25 (honest baseline) |
| Sat 19 morning reruns | 24/25, then 25/25 |
| After parse + plan | Case 10 passes with an **accepted** timetable; full rerun still to do |

### In my own words
- **Why is overwriting `completed` in code better than a prompt rule saying "don't change the completed list"?**
  A prompt rule is a request; code is a guarantee. For that argument, the model's behaviour no longer matters. If it's wrong, it's my bug, and a test can catch it.
- **What does `model_validate_json` give the LLM that "your JSON was wrong" doesn't?**
  When the JSON is valid, it returns a `Constraints` object to my code, with everything typed. When it isn't valid, it raises a `ValidationError`, and I send `str(e)` to the LLM. That error names which field, what was expected and what it got. "Your JSON was wrong" doesn't tell the LLM what exactly the problem is.
- **Why did `call_tool`'s try/except make the `free_days` and `FUNCS` bugs harder to find?**
  The error message did say exactly what was wrong (`unknown tool search_modules`). It just went to the model, not to me: my terminal only showed `-> 40 chars`. A silent failure. Fix: print tool errors in `call_tool` as well as returning them.

---

## Failure list
1. Said a timetable was "Monday mornings" when it had a 12:30 class. `submit_timetable` doesn't check time-of-day yet.
2. Wrote 740 minutes as 12:30 (it's 12:20). The model converts times unreliably.
3. Showed raw minutes ("630 – 740 minutes") despite the system prompt.
4. Claimed "there are no 08:30 slots" from capped `list_indexes` results, without using the filters.
5. Stated "NTU registration rules" and "usually 5–7 modules" without using a tool.
6. Timed out because `list_indexes` returned about 300 rows (fixed: filters plus the cap).
7. A vague request ("add more modules") led to a very broad `search_modules("SC")`.
8. Said HP1000 "is a BDE" without any data on which modules count as BDEs (an unchecked claim).
9. Semantic search included level 4 lab modules for an "easy" request (needs a level filter).
10. Retrieval misses SC2005 for "how computers manage processes and memory"; its description doesn't mention those topics.
11. Semantic search returned three lab modules for "psychology module without labs" (negation; worked around with `max_level`).
12. Claimed a module had "no labs" without calling `list_indexes`. It's non-deterministic: one run checked, another didn't (fix: SYSTEM rule + repeated runs).
13. Case 11: accepted a timetable with a tutorial ending 20:50 when asked to finish by 12:30, because `submit_timetable` didn't check times. Its own explanation said "Wait! … 750 minutes!" and it submitted anyway. After the time check was added, it resubmitted the same timetable with an invented conversion (fixed: time check + HH:MM).
14. The scraper overwrote modules shared across programmes, so CC0001 had 6 classes instead of 306, and a possible case looked impossible. Found by checking NTUMods (fixed: merge).
15. Case 12: claimed "impossible" for no classes before 10am, although a valid timetable exists. `not_before` filtered single rows, and the list was capped (fixed: whole-index filters + a louder cap note).
16. Case 16 passed while answering "no indexes", because the check was too loose (fixed: `answer_contains: ["82001"]`).
17. Ended with "Stopped after 8 steps" and no answer (cases 12, 21) (fix: one last call with no tools).
18. Case 20: worked out that SC1007 was possible, then asked instead of planning it (fixed: SYSTEM rule "plan those right away, don't ask first").
19. Case 10: added SC1001 to `completed` and used an SC1007 index for SC1002 so the checker would accept (fixed: index-exists check + `completed` from parsed constraints).
20. Case 10: showed the student a timetable that `submit_timetable` never accepted (fixed: the loop won't finish on a rejected submission).
21. `submit_timetable` crashed on every call because the override passed `free_days` and the function didn't take it; `call_tool`'s try/except hid it as a "technical error" (fixed: parameter + test).
22. `search_modules` was missing from `FUNCS`, so every call returned "unknown tool" (fixed: added + a test that every schema has a function).
23. "24 AUs, no classes before 2pm" with no modules named: 8 steps of guessing, no timetable. **Open:** SYSTEM rule to suggest modules and ask; real fix needs programme data.

---

## Open items
- [x] Fill in details for the 11 missing modules.
- [x] Write `tests/test_tools.py`: 10 tests, all passing.
- [x] Finish the full 683-programme scrape, then rebuild `ntu.db` (1,071 modules).
- [x] Add a `max_level` filter to `semantic_search` (Wed 16).
- [x] Expose `max_level` in the agent's `semantic_search` schema.
- [ ] Add an `au` filter to `semantic_search`.
- [ ] Try a stronger embedding model and compare @1.
- [ ] Tell the agent to rewrite queries into topic and title words before searching.
- [ ] Store which programmes list each module, so BDE claims can be checked.
- [x] Fill in missing details (only ET5053 left, which is fine).
- [ ] Rewrite `count_aus` and `check_clash` from memory.
- [ ] Add a test for two indexes that definitely **don't** clash.
- [x] Add time-of-day checks (`no_start_before`, `no_end_after`) to `submit_timetable`.
- [x] Have `list_indexes` return HH:MM times (fixes failures 2 and 3).
- [x] Fix failure 18: plan the modules that *can* be taken without asking first.
- [x] Rerun all 25 cases (25/25 across Sat 19 runs).
- [ ] Full rerun after parse + plan (27 cases).
- [ ] SYSTEM rule for requests that name no modules; add cases 26 and 27.
- [ ] Commit and push; tag v0.1 with `requirements.txt` from `pip freeze`.

## Next up
- **Sun 20 Dec:** memory: keep `Constraints` between turns and **merge** follow-ups ("actually, keep Fridays free") instead of replacing them. Test a 3-turn conversation by hand, rerun the evals, commit.