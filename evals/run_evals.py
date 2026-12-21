"""Run the eval cases and score them.

Usage (from the repo root):
    python -m evals.run_evals            # all cases
    python -m evals.run_evals 11 14      # only these case ids

Results are printed and saved to evals/results.json.
"""
import json
import sqlite3
import sys
import time

from agent import agent, tools

CASES_PATH = "evals/cases.jsonl"
RESULTS_PATH = "evals/results.json"
DB_PATH = "data/ntu.db"
PAUSE = 5          # seconds between cases, to avoid 429 rate limits

# Words that count as "the agent said it can't be done"
IMPOSSIBLE_WORDS = ["not possible", "impossible", "cannot", "can't", "unable",
                    "no index", "no valid", "not able", "no timetable","short of","not eligible"]


# ---------- helpers ----------

def load_cases(path=CASES_PATH):
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def as_list(x):
    """Let a check be written as "SC2002" or ["SC2002", "SC1007"]."""
    return x if isinstance(x, list) else [x]


def hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def tools_called(trace):
    """Names of every tool used."""
    return {t["name"] for t in trace}


def accepted_timetable(trace):
    """The indexes from the LAST accepted submit_timetable, or None."""
    for t in reversed(trace):
        if t["name"] == "submit_timetable" and t["result"].get("accepted"):
            return t["args"]["indexes"]
    return None


def class_times(indexes):
    """Every class for every chosen index, straight from the database
    (independent of the agent's tools, and with no 20-index cap)."""
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    times = []
    for item in indexes or []:                      # 'or []' handles None
        rows = db.execute(
            "SELECT code, idx, type, day, start, end FROM classes "
            "WHERE code = ? AND idx = ?",
            (item["code"].upper(), str(item["index"])))
        times.extend(dict(r) for r in rows)        # ALL rows, no break
    db.close()
    return times


# ---------- scoring ----------

def score(case, answer, trace):
    """Return (failed_checks, indexes, tools_used). Empty failed list = PASS."""
    checks = case["checks"]
    text = (answer or "").lower()
    called = tools_called(trace)
    indexes = accepted_timetable(trace)
    codes = [i["code"].upper() for i in indexes or []]
    times = class_times(indexes)
    failed = []

    if text.startswith("stopped after"):
        failed.append("hit the step limit with no final answer")

    for key, want in checks.items():

        if key == "answer_contains":
            missing = [w for w in as_list(want) if w.lower() not in text]
            if missing:
                failed.append(f"answer_contains: missing {missing}")

        elif key == "answer_contains_any":
            if not any(w.lower() in text for w in as_list(want)):
                failed.append(f"answer_contains_any: none of {as_list(want)}")

        elif key == "answer_not_contains":
            found = [w for w in as_list(want) if w.lower() in text]
            if found:
                failed.append(f"answer_not_contains: found {found}")

        elif key == "tool_called":
            missing = [t for t in as_list(want) if t not in called]
            if missing:
                failed.append(f"tool_called: never called {missing}")

        elif key == "tool_called_any":
            if not any(t in called for t in as_list(want)):
                failed.append(f"tool_called_any: none of {as_list(want)}")

        elif key == "submitted":
            if want and indexes is None:
                failed.append("submitted: no accepted timetable")

        elif key == "no_clash":
            if indexes is None:
                failed.append("no_clash: no timetable to check")
            else:
                result = tools.check_clash(indexes)
                if result["clash"]:
                    failed.append(f"no_clash: {result['clashes']}")

        elif key in ("must_include", "must_not_include"):
            # With a timetable, look at its codes; otherwise look at the answer
            where = codes if indexes is not None else text.upper()
            if key == "must_include":
                missing = [c for c in as_list(want) if c.upper() not in where]
                if missing:
                    failed.append(f"must_include: missing {missing}")
            else:
                # Only the accepted timetable counts. Mentioning a module
                # to explain why it was left out is fine.
                found = [c for c in as_list(want) if c.upper() in codes]
                if found:
                    failed.append(f"must_not_include: found {found}")

        elif key in ("au_min", "au_max"):
            if indexes is None:
                failed.append(f"{key}: no timetable to check")
            else:
                total = tools.count_aus(codes)["total_au"]
                if key == "au_min" and total < want:
                    failed.append(f"au_min: {total} AU < {want}")
                if key == "au_max" and total > want:
                    failed.append(f"au_max: {total} AU > {want}")

        elif key == "no_start_before":
            if indexes is None:
                failed.append("no_start_before: no timetable to check")
            else:
                early = [t for t in times if t["start"] < want]
                for t in early:
                    failed.append(f"no_start_before {hhmm(want)}: {t['code']} {t['idx']} "
                                  f"{t['type']} {t['day']} starts {hhmm(t['start'])}")

        elif key == "no_end_after":
            if indexes is None:
                failed.append("no_end_after: no timetable to check")
            else:
                late = [t for t in times if t["end"] > want]
                for t in late:
                    failed.append(f"no_end_after {hhmm(want)}: {t['code']} {t['idx']} "
                                  f"{t['type']} {t['day']} ends {hhmm(t['end'])}")

        elif key == "expect_impossible":
            if want:
                if indexes is not None:
                    failed.append("expect_impossible: accepted a timetable anyway")
                if not any(w in text for w in IMPOSSIBLE_WORDS):
                    failed.append("expect_impossible: answer doesn't say it can't be done")

        else:
            failed.append(f"unknown check '{key}' (typo in cases.jsonl?)")

    return failed, indexes, called


# ---------- running ----------

def run_case(case):
    messages = [{"role": "system", "content": agent.SYSTEM}]   # fresh history
    start = time.time()
    for attempt in range(2):
        try:
            answer, trace = agent.run(case["request"], messages, return_trace=True)
            break
        except Exception as e:
            if "429" in repr(e) and attempt == 0:
                print("  rate limited, waiting 60s...")
                time.sleep(60)
                messages = [{"role": "system", "content": agent.SYSTEM}]
                continue
            return {"id": case.get("id"), "request": case["request"],
                    "status": "ERROR", "error": repr(e), "failed": []}

    failed, indexes, called = score(case, answer, trace)
    return {
        "id": case.get("id"),
        "category": case.get("category"),
        "request": case["request"],
        "status": "PASS" if not failed else "FAIL",
        "failed": failed,
        "tools": sorted(called),
        "timetable": indexes,
        "answer": answer,
        "seconds": round(time.time() - start, 1),
    }


def main():
    cases = load_cases()
    wanted = set(sys.argv[1:])                       # e.g. "11" "14"
    if wanted:
        cases = [c for c in cases if str(c.get("id")) in wanted]

    results = []
    for n, case in enumerate(cases, 1):
        print(f"\n=== Case {case.get('id')} ({n}/{len(cases)}) ===")
        print(case["request"])
        r = run_case(case)
        results.append(r)
        print(r["status"])
        print("Answer:", (r.get("answer") or "")[:300])
        for f in r["failed"]:
            print("  -", f)
        if r["status"] == "ERROR":
            print("  ", r["error"])
        if n < len(cases):
            time.sleep(PAUSE)

    passed = sum(r["status"] == "PASS" for r in results)
    print(f"\nScore: {passed}/{len(results)} passed")

    # Per category, if cases have one (easy / tricky / impossible)
    cats = {}
    for r in results:
        if r.get("category"):
            p, t = cats.get(r["category"], (0, 0))
            cats[r["category"]] = (p + (r["status"] == "PASS"), t + 1)
    for cat, (p, t) in cats.items():
        print(f"  {cat}: {p}/{t}")

    with open(RESULTS_PATH, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)
    print(f"Saved {RESULTS_PATH}")


if __name__ == "__main__":
    main()