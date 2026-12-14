import json
import re
from sys import modules
import time

import requests
from bs4 import BeautifulSoup

SUBJ_URL = "https://wis.ntu.edu.sg/webexe/owa/AUS_SUBJ_CONT.main_display1"
CODE_RE = re.compile(r"^[A-Z]{2}\d{4}[A-Z]?$")


def fetch_details(course_yr="", subj_code="Enter Keywords or Course Code", boption="CLoad"):
    """Load a whole programme (boption=CLoad) or search one module (boption=Search)."""
    form = [                                   # list of pairs: keeps both acadsem fields
        ("acadsem", "2026_2"),
        ("r_course_yr", course_yr),
        ("r_subj_code", subj_code),
        ("boption", boption),
        ("acad", "2026"),
        ("semester", "2"),
        ("acadsem", "2026_2"),
    ]
    resp = requests.post(SUBJ_URL, data=form, timeout=30)
    resp.raise_for_status()
    resp.encoding = "windows-1252"
    return resp.text


def cells(row):
    return [c.get_text(" ", strip=True) for c in row.find_all("td")]


def parse_details(html):
    soup = BeautifulSoup(html, "html.parser")
    modules = {}
    current = None      # the module we're filling in
    last_key = None     # the last label seen, e.g. "prereqs"

    for row in soup.find_all("tr"):
        raw = cells(row)
        c = [x for x in raw if x]
        if not c:
            continue

        if raw and CODE_RE.match(raw[0]) and len(raw) >= 3:   # a real module row
            current = {"code": raw[0], "prereqs": "", "exclusive": "", "description": ""}
            modules[raw[0]] = current
            last_key = None
        elif current is None:
            continue
        elif c[0].lower().startswith("prerequisite"):
            last_key = "prereqs"
            current["prereqs"] = " ".join(c[1:])
        elif c[0].lower().startswith("mutually exclusive"):
            last_key = "exclusive"
            current["exclusive"] = " ".join(c[1:])
        elif c[0].endswith(":"):
            last_key = None
        elif len(c) == 1 and len(c[0]) > 80:
            current["description"] = c[0]
            last_key = None
        elif last_key:
            current[last_key] += " " + " ".join(c)
    return modules


if __name__ == "__main__":
    # 1. Load whole programmes
    programmes = ["DSAI;;1;F", "GLOAD;CSC;X;F"]
    details = {}
    for p in programmes:
        details.update(parse_details(fetch_details(p)))
        print(p, "->", len(details), "modules so far")

    # 2. Find timetable modules still missing a description (from schedule.json, not ntu.db)
    schedule = json.load(open("data/schedule.json", encoding="utf-8"))
    missing = [m["code"] for m in schedule
               if not details.get(m["code"], {}).get("description")]
    print("missing:", missing)

    # 3. Search each missing module on its own
    for code in missing:
        module_html = fetch_details(subj_code=code, boption="Search")
        details.update(parse_details(module_html))
        found = bool(details.get(code, {}).get("description"))
        print(code, "->", "found" if found else "NOT FOUND")
        time.sleep(1)                           # pause between requests

    # 4. Save after both loops
    with open("data/details.json", "w", encoding="utf-8") as f:
        json.dump(details, f, indent=2)
    print(len(details), "modules saved to data/details.json")
    