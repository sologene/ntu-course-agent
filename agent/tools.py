import re
import sqlite3

conn = sqlite3.connect("data/ntu.db")
conn.row_factory = sqlite3.Row
cur = conn.cursor()

def hhmm(m):
    """750 -> '12:30'"""
    return f"{m // 60:02d}:{m % 60:02d}"


def to_minutes(t):
    """'10:00', '10am', '2:30pm', '1000' or 1000 -> minutes after midnight.
    A number is read as HHMM (like NTU's '1030-1220'), not as minutes."""
    s = str(t).strip().lower().replace(" ", "")
    pm, am = s.endswith("pm"), s.endswith("am")
    s = s.rstrip("apm")
    if ":" in s:
        h, m = s.split(":")
    elif len(s) in (3, 4):          # '1000' or '930' = HHMM
        h, m = s[:-2], s[-2:]
    else:                           # '10' (from '10am')
        h, m = s, "0"
    h, m = int(h), int(m)
    if pm and h != 12:
        h += 12
    if am and h == 12:
        h = 0
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError(f"Can't read time '{t}'. Use HH:MM, e.g. '10:00'.")
    return h * 60 + m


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


def list_indexes(code, day=None, not_before=None, end_by=None, avoid_days=None, fits_with=None):
    """List a module's indexes. Filters remove WHOLE indexes:
    an index only appears if every one of its classes fits."""
    code = code.upper()
    sql = "SELECT idx, type, day, start, end, venue FROM classes WHERE code = ?"
    params = [code]

    # 1. SQL filters
    if day:                                   # indexes with a class on that day
        sql += " AND day = ?"
        params.append(day.upper()[:3])       # 'Monday' / 'mon' -> 'MON'

    if not_before is not None:                # drop indexes with ANY class starting earlier
        sql += " AND idx NOT IN (SELECT idx FROM classes WHERE code = ? AND start < ?)"
        params += [code, to_minutes(not_before)]

    if end_by is not None:                    # drop indexes with ANY class ending later
        sql += " AND idx NOT IN (SELECT idx FROM classes WHERE code = ? AND end > ?)"
        params += [code, to_minutes(end_by)]

    if avoid_days:                            # drop indexes with ANY class on these days
        days = [d.upper()[:3] for d in avoid_days]
        sql += f" AND idx NOT IN (SELECT idx FROM classes WHERE code = ? AND day IN ({','.join('?' * len(days))}))"
        params += [code] + days

    # 2. One query, with every filter
    cur.execute(sql, params)
    rows = [dict(r) for r in cur.fetchall()]
    idx_list = list(dict.fromkeys(r["idx"] for r in rows))   # unique indexes, in order

    # 3. Drop indexes that clash with what's already chosen
    if fits_with:
        idx_list = [i for i in idx_list
                    if not check_clash(fits_with + [{"code": code, "index": i}])["clash"]]
        rows = [r for r in rows if r["idx"] in idx_list]

    # 4. Cap at 20 indexes
    keep = set(idx_list[:20])
    note = ""
    if len(idx_list) > 20:
        note = (f"Showing 20 of {len(idx_list)} matching indexes. This list is INCOMPLETE. "
                "Add filters (day, not_before, end_by, avoid_days, fits_with) to narrow it "
                "before concluding that no index fits.")

    # 5. Format times last
    for row in rows:
        row["start"] = hhmm(row["start"])
        row["end"] = hhmm(row["end"])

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


def submit_timetable(indexes, explanation, completed, au_min=0, au_max=30,
                     no_start_before=None, no_end_after=None, free_days=None, keep_indexes = None):
    """Verify a proposed timetable."""
    problems = []
    if not indexes:
        problems.append("The timetable is empty. Only submit when at least one module can be taken.")
    
    for code, idx in (keep_indexes or {}).items():
        chosen = {i["code"].upper(): str(i["index"]) for i in indexes}
        if chosen.get(code.upper()) != str(idx):
            problems.append(f"The student requires {code} index {idx}; you used {chosen.get(code.upper())}.")

    for item in indexes:
        code, idx = item["code"].upper(), str(item["index"])
        found = cur.execute("SELECT 1 FROM classes WHERE code = ? AND idx = ?",
                            (code, idx)).fetchone()
        if not found:
            problems.append(f"{code} has no index {idx}. Use list_indexes to pick a real one.")
    clash_result = check_clash(indexes)
    for c in clash_result["clashes"]:
        problems.append(f"{c['a']} clashes with {c['b']} on {c['day']}")

    start_limit = to_minutes(no_start_before) if no_start_before else None
    end_limit = to_minutes(no_end_after) if no_end_after else None
    if start_limit is not None or end_limit is not None:
        for item in indexes:
            code, idx = item["code"].upper(), str(item["index"])
            rows = cur.execute(
                "SELECT DISTINCT type, day, start, end FROM classes WHERE code = ? AND idx = ?",
                (code, idx)).fetchall()
            for r in rows:
                if start_limit is not None and r["start"] < start_limit:
                    problems.append(f"{code} {idx} {r['type']} {r['day']} starts "
                                    f"{hhmm(r['start'])}, before {hhmm(start_limit)}")
                if end_limit is not None and r["end"] > end_limit:
                    problems.append(f"{code} {idx} {r['type']} {r['day']} ends "
                                    f"{hhmm(r['end'])}, after {hhmm(end_limit)}")
    free = {d.upper()[:3] for d in (free_days or [])}
    if free:
        for item in indexes:
            code, idx = item["code"].upper(), str(item["index"])
            for r in cur.execute("SELECT DISTINCT type, day FROM classes WHERE code = ? AND idx = ?",
                                 (code, idx)).fetchall():
                if r["day"] in free:
                    problems.append(f"{code} {idx} {r['type']} is on {r['day']}, which should be free")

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
    print(get_module("SC2002")["prereqs"])