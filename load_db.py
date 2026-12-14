import json
import sqlite3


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

for m in schedule:                                  # only modules that have classes
    d = details.get(m["code"], {})                  # {} if no details were found
    cur.execute(
        "INSERT INTO modules VALUES (?, ?, ?, ?, ?, ?)",
        (m["code"], m["title"], m["au"],
         d.get("description", ""), d.get("prereqs", ""), d.get("exclusive", "")),
    )
    for c in m["classes"]:
        start, end = c["time"].split("-")           # '1030-1220' -> '1030', '1220'
        cur.execute(
            "INSERT INTO classes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (m["code"], c["index"], c["type"], c["group"], c["day"],
             to_minutes(start), to_minutes(end), c["venue"], c["remark"]),
        )

conn.commit()

print("modules:", cur.execute("SELECT COUNT(*) FROM modules").fetchone()[0])
print("classes:", cur.execute("SELECT COUNT(*) FROM classes").fetchone()[0])
print("missing details:", [r[0] for r in cur.execute(
    "SELECT code FROM modules WHERE description = ''")])
print(cur.execute("SELECT code, idx, type, day, start, end FROM classes "
                  "WHERE code = 'SC1007' LIMIT 3").fetchall())
conn.close()