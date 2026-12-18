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
- Why does `index = c[0] or last_index` work?
- What does `courses[-1]` mean, and why is it the right module to add classes to?
- Why does saving the JSON overwrite the file, and why is that a good thing here?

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
- Why is @1 a better measure than @3 for an agent that usually takes the top result?
@3 checks whether the right module is found at all; @1 checks whether it's ranked first. The agent tends to trust and check the top results, so a correct #1 means fewer wrong picks and fewer extra tool calls. @1 is stricter, and it shows improvements that @3 hides.
- Why didn't hybrid keyword search make sense for these failures?
Keyword search only helps when the query contains the module's actual words. None of the @1 misses did: "sql" isn't in "Introduction to Databases", and SC2005's short description doesn't mention processes or memory. Hybrid search had nothing to match on, so building it wouldn't have improved the scores.
- What is the difference between *working around* negation and *solving* it?
Solving it means handling the "not" part separately: the agent searches for the topic only (it searched "introductory psychology" and left out "without labs"), then checks the excluded thing itself with a tool (list_indexes to look for LAB classes). That works for any negation, not just when a level filter happens to help.
---

## Failure list (for evals on Thu 17 Dec)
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

---

## Open items
- [x] Fill in details for the 11 missing modules.
- [x] Write `tests/test_tools.py`: 10 tests, all passing.
- [x] Finish the full 683-programme scrape, then rebuild `ntu.db` (1,071 modules).
- [x] Add a `max_level` filter to `semantic_search` (Wed 16).
- [ ] Add an `au` filter too, and expose `max_level` in the agent's `semantic_search` schema.
- [ ] Try a stronger embedding model and compare @1.
- [ ] Tell the agent to rewrite queries into topic and title words before searching.
- [ ] Store which programmes list each module, so BDE claims can be checked.
- [ ] Fill in the last 3 modules missing details: MA2006, MA4871, ET5053.
- [ ] Rewrite `count_aus` and `check_clash` from memory.
- [ ] Add a test for two indexes that definitely **don't** clash.
- [ ] Add a time-of-day check (`no_start_before`) to `submit_timetable` (Sat 19).
- [ ] Have `list_indexes` return times already formatted as HH:MM (fixes failures 2 and 3).

## Next up
- **Thu 17 Dec:** Ng Module 4 (evals) and a 25-case eval set, using the failure list above.