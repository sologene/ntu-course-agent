import re
import sqlite3

conn = sqlite3.connect("data/ntu.db")
conn.row_factory = sqlite3.Row
cur = conn.cursor()

CODE_RE = re.compile(r"[A-Z]{2}\d{4}[A-Z]?")


def search_modules(keyword):
    cur.execute(
        "SELECT code, title, au FROM modules WHERE code LIKE ? OR title LIKE ?",
        (f"%{keyword}%", f"%{keyword}%"),
    )
    return [dict(r) for r in cur.fetchall()]


def get_module(code):
    cur.execute("SELECT * FROM modules WHERE code = ?", (code.upper(),))
    row = cur.fetchone()
    return dict(row) if row else {"error": f"{code} not found"}


def list_indexes(code, day=None, not_before=None):
    """List a module's indexes, optionally filtered by day and earliest start time."""
    sql = "SELECT idx, type, day, start, end, venue FROM classes WHERE code = ?"
    params = [code.upper()]

    if day:                                  # only filter if a day was given
        sql += " AND day = ?"
        params.append(day.upper())           # 'mon' -> 'MON'

    if not_before is not None:               # numbers: 0 is falsy, so check for None
        sql += " AND start >= ?"
        params.append(not_before)

    cur.execute(sql, params)
    rows = [dict(r) for r in cur.fetchall()]

    idx_list = list(dict.fromkeys(r["idx"] for r in rows))   # unique indexes, in order
    keep = set(idx_list[:20])                                # cap at 20 indexes
    note = ""
    if len(idx_list) > 20:
        note = f"showing 20 of {len(idx_list)} indexes, use day/not_before to narrow"
    return {"rows": [r for r in rows if r["idx"] in keep],
            "total_indexes": len(idx_list), "note": note}


def check_prereqs(code, completed):
    """Can a student take `code`, given the modules they've completed?"""
    module = get_module(code)
    if "error" in module:
        return module

    text = module["prereqs"]
    if not text:
        if not module["description"]:          # one of the 11 with no details yet
            return {"ok": None, "note": "no prerequisite data for this module"}
        return {"ok": True, "missing": []}     # genuinely has no prerequisites

    done = {c.upper() for c in completed}
    groups = []
    for part in text.split("OR"):              # 'A & B OR C & D' -> two groups
        codes = CODE_RE.findall(part)
        if codes:
            groups.append(codes)

    if not groups:                             # e.g. 'Year 2 standing'
        return {"ok": None, "note": f"check manually: {text}"}

    for g in groups:
        if all(c in done for c in g):          # one complete group is enough
            return {"ok": True, "missing": []}

    best = min(groups, key=lambda g: len([c for c in g if c not in done]))
    return {"ok": False, "missing": [c for c in best if c not in done], "rule": text}


def count_aus(codes):
    total = 0
    for code in codes:
        cur.execute("SELECT au FROM modules WHERE code = ?", (code.upper(),))
        row = cur.fetchone()
        if row:
            total += row["au"]
    return {"total_au": total}


def check_clash(indexes):
    """indexes = [{"code": "SC1007", "index": "10088"}, ...]"""
    slots = []
    for item in indexes:
        cur.execute(
            "SELECT code, idx, type, day, start, end FROM classes WHERE code = ? AND idx = ?",
            (item["code"].upper(), str(item["index"])),
        )
        slots.extend(dict(r) for r in cur.fetchall())

    clashes = set()
    for i, a in enumerate(slots):
        for b in slots[i + 1:]:
            if a["code"] == b["code"]:
                continue                       # same module: never a clash
            if a["day"] == b["day"] and a["start"] < b["end"] and b["start"] < a["end"]:
                clashes.add((a["code"], a["idx"], b["code"], b["idx"], a["day"]))

    return {"clash": bool(clashes),
            "clashes": [{"a": f"{x[0]} {x[1]}", "b": f"{x[2]} {x[3]}", "day": x[4]}
                        for x in sorted(clashes)]}


def submit_timetable(indexes, explanation, completed, au_min=0, au_max=30):
    """Verify a proposed timetable."""
    problems = []
    clash_result = check_clash(indexes)
    for c in clash_result["clashes"]:
        problems.append(f"{c['a']} clashes with {c['b']} on {c['day']}")

    codes = [item["code"] for item in indexes]
    for code in codes:
        check_preq = check_prereqs(code, completed)
        if check_preq.get("error"):
            problems.append(check_preq["error"])
        elif check_preq["ok"] is False:
            problems.append(f"{code}: missing {check_preq['missing']}")
        elif check_preq["ok"] is None:
            problems.append(f"{code}: {check_preq['note']}")

    total_au = count_aus(codes)["total_au"]
    if total_au < au_min or total_au > au_max:
        problems.append(f"Total AUs not within the range of {au_min} to {au_max}.")

    if problems:
        return {"accepted": False, "total_au": total_au, "problems": problems}
    else:
        return {"accepted": True, "total_au": total_au, "explanation": explanation}


if __name__ == "__main__":
    print(list_indexes("CC0001", day="MON", not_before=600)["note"] or "no cap needed")
    print(len(list_indexes("CC0001")["rows"]), "rows when capped")
    print(submit_timetable(
        [{"code": "CC0001", "index": "82001"}, {"code": "CC0003", "index": "82501"}],
        "test", ["SC1003"]))