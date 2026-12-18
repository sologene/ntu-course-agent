import json
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

SUBJ_URL = "https://wis.ntu.edu.sg/webexe/owa/AUS_SUBJ_CONT.main_display1"
START_URL = "https://wish.wis.ntu.edu.sg/webexe/owa/aus_schedule.main"

CODE_RE = re.compile(r"^[A-Z]{2}\d{4}[A-Z]?$")         # the whole cell is a module code
CONT_RE = re.compile(r"^(?:(?:OR|AND|&|,|[A-Z]{2}\d{4}[A-Z]?)\s*)+$")   # ONLY codes and OR/AND/&/
LABEL_RE = re.compile(r"^(Not |Offered |Grade |Also )") # short label rows, not descriptions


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


def get_programmes():
    """Read every option in the programme dropdown on the Class Schedule starting page."""
    resp = requests.get(START_URL, timeout=30)
    resp.raise_for_status()
    resp.encoding = "windows-1252"
    soup = BeautifulSoup(resp.text, "html.parser")

    select = soup.find("select", {"name": "r_course_yr"})
    values = []
    for opt in select.find_all("option"):
        value = opt.get("value", "").strip()
        if value and not value.startswith("-"):   # skip '---Select an Option---' and headings
            values.append(value)
    return values


def cells(row):
    return [c.get_text(" ", strip=True) for c in row.find_all("td")]


def parse_details(html):
    soup = BeautifulSoup(html, "html.parser")
    modules = {}
    current = None      # the module we're filling in
    last_key = None     # the last label seen, e.g. "prereqs"

    for row in soup.find_all("tr"):
        raw = cells(row)                        # keep empty cells for the module check
        c = [x for x in raw if x]               # drop empty cells for everything else
        if not c:
            continue
        text = " ".join(c)

        # A real module row: the FIRST cell is a code, and it has code/title/AU columns.
        # A prerequisite continuation row like ['', 'SC1007'] must NOT start a module.
        if raw and CODE_RE.match(raw[0]) and len(raw) >= 3:
            current = {"code": raw[0], "prereqs": "", "exclusive": "", "description": ""}
            modules[raw[0]] = current
            last_key = None
        elif current is None:
            continue                            # rows before the first module
        elif c[0].lower().startswith("prerequisite"):
            last_key = "prereqs"
            current["prereqs"] = " ".join(c[1:])
        elif c[0].lower().startswith("mutually exclusive"):
            last_key = "exclusive"
            current["exclusive"] = " ".join(c[1:])
        elif c[0].endswith(":"):
            last_key = None                     # another label we don't need yet
        elif last_key and CONT_RE.match(text):  # continuation: STARTS with a code, OR or &
            current[last_key] += " " + text
        elif len(c) == 1 and not LABEL_RE.match(c[0]):   # a single cell that isn't a label
            current["description"] = c[0]
            last_key = None

    return modules


def test():
    """Quick check on two known pages before a full scrape: python scrapers/details.py test"""
    for code in ["MA2006", "SC2002", "CC0007"]:
        m = parse_details(fetch_details(subj_code=code, boption="Search")).get(code, {})
        print(code)
        print("  prereqs:    ", m.get("prereqs"))
        print("  description:", (m.get("description") or "")[:80])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test()
        sys.exit()

    # 1. Load every programme
    programmes = get_programmes()
    print(len(programmes), "programmes to load")
    details = {}
    failed = []
    for i, p in enumerate(programmes, start=1):
        try:
            details.update(parse_details(fetch_details(p)))
        except Exception as e:                     # one bad page shouldn't stop the whole run
            failed.append(p)
            print(f"  failed {p}: {type(e).__name__}: {e}")
        if i % 25 == 0:                            # progress every 25 programmes
            print(f"{i}/{len(programmes)} done, {len(details)} modules so far")
        time.sleep(1)                              # be polite to NTU's server
    print(len(details), "modules from programmes;", len(failed), "programmes failed")

    # 2. Find timetable modules still missing a description (from schedule.json, not ntu.db)
    schedule = json.load(open("data/schedule.json", encoding="utf-8"))
    missing = [m["code"] for m in schedule
               if not details.get(m["code"], {}).get("description")]
    print(len(missing), "missing:", missing[:20])

    # 3. Search each missing module on its own
    not_found = []
    for code in missing:
        try:
            details.update(parse_details(fetch_details(subj_code=code, boption="Search")))
        except Exception as e:
            print(f"  search failed {code}: {type(e).__name__}: {e}")
        if not details.get(code, {}).get("description"):
            not_found.append(code)
        time.sleep(1)                              # pause between requests
    print(len(missing) - len(not_found), "found by search;", len(not_found), "not found:", not_found[:20])

    # 4. Save after both loops
    with open("data/details.json", "w", encoding="utf-8") as f:
        json.dump(details, f, indent=2)
    print(len(details), "modules saved " \
    "to data/details.json")
