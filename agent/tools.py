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


def list_indexes(code):
    cur.execute(
        "SELECT idx, type, day, start, end, venue FROM classes WHERE code = ?",
        (code.upper(),),
    )
    return [dict(r) for r in cur.fetchall()]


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


if __name__ == "__main__":
    print(search_modules("DISCRETE"))
    print(check_prereqs("SC2001", ["SC1007"]))
    print(count_aus(["SC1007", "MH1812", "CC0001"]))