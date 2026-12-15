import json
import re
import sqlite3

TIME_RE = re.compile(r"^(\d{4})-(\d{4})$")       # exactly 'HHMM-HHMM'


def to_minutes(hhmm):
    """'0830' -> 510 (minutes after midnight)."""
    return int(hhmm[:2]) * 60 + int(hhmm[2:])


schedule = json.load(open("data/schedule.json", encoding="utf-8"))
details = json.load(open("data/details.json", encoding="utf-8"))

conn = sqlite3.connect("data/ntu.db")
cur = conn.cursor()

cur.executescript("""
DROP TABLE IF EXISTS modules;
DROP TABLE IF EXISTS classes;
CREATE TABLE modules (
    code TEXT PRIMARY KEY, title TEXT, au REAL,
    description TEXT, prereqs TEXT, exclusive TEXT
);
CREATE TABLE classes (
    code TEXT, idx TEXT, type TEXT, grp TEXT, day TEXT,
    start INTEGER, end INTEGER, venue TEXT, remark TEXT
);
""")

skipped = 0
for m in schedule:                                  # only modules that have classes
    d = details.get(m["code"], {})                  # {} if no details were found
    cur.execute(
        "INSERT INTO modules VALUES (?, ?, ?, ?, ?, ?)",
        (m["code"], m["title"], m["au"],
         d.get("description", ""), d.get("prereqs", ""), d.get("exclusive", "")),
    )
    for c in m["classes"]:
        match = TIME_RE.match(c["time"].strip())
        if not match:
            skipped += 1                            # no fixed time: can't be clash-checked
            continue
        start, end = match.groups()                 # ('1030', '1220')
        cur.execute(
            "INSERT INTO classes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (m["code"], c["index"], c["type"], c["group"], c["day"],
             to_minutes(start), to_minutes(end), c["venue"], c["remark"]),
        )

conn.commit()                                       # brackets! saves everything

print("modules:", cur.execute("SELECT COUNT(*) FROM modules").fetchone()[0])
print("classes:", cur.execute("SELECT COUNT(*) FROM classes").fetchone()[0])
print("classes skipped (no fixed time):", skipped)
missing = [r[0] for r in cur.execute("SELECT code FROM modules WHERE description = ''")]
print("missing details:", len(missing), missing[:20])
conn.close()