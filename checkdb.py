import sqlite3

from agent.tools import check_prereqs, get_module

db = sqlite3.connect("data/ntu.db")

print("1. counts:", db.execute("SELECT COUNT(*) FROM modules").fetchone(),
      db.execute("SELECT COUNT(*) FROM classes").fetchone())

print("2. SC2002 prereqs:", get_module("SC2002").get("prereqs"))
print("   SC1007 description:", get_module("SC1007").get("description", "")[:80])
print("   SC2002 with SC1007:", check_prereqs("SC2002", ["SC1007"]))

print("3. missing title/AU:", db.execute(
    "SELECT code FROM modules WHERE title = '' OR au IS NULL").fetchall()[:20])