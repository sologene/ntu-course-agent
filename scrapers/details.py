import json
import re

import requests
from bs4 import BeautifulSoup

SUBJ_URL = "https://wis.ntu.edu.sg/webexe/owa/AUS_SUBJ_CONT.main_display1"
CODE_RE = re.compile(r"^[A-Z]{2}\d{4}[A-Z]?$")


def fetch_details(course_yr):
    form = [                                   # list of pairs: keeps both acadsem fields
        ("acadsem", "2026_2"),
        ("r_course_yr", course_yr),
        ("r_subj_code", "Enter Keywords or Course Code"),
        ("boption", "CLoad"),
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
        c = [x for x in cells(row) if x]        # drop empty cells
        if not c:
            continue

        if CODE_RE.match(c[0]):                 # new module: code, title, AU, ...
            current = {"code": c[0], "prereqs": "", "exclusive": "", "description": ""}
            modules[c[0]] = current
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
        elif len(c) == 1 and len(c[0]) > 80:    # one long cell = the description
            current["description"] = c[0]
            last_key = None
        elif last_key:                          # extra line of a prereq, e.g. "OR SC1003"
            current[last_key] += " " + " ".join(c)

    return modules


if __name__ == "__main__":
    programmes = ["DSAI;;1;F", "GLOAD;CSC;X;F"]
    details = {}
    for p in programmes:
        details.update(parse_details(fetch_details(p)))
        print(p, "->", len(details), "modules so far")

    with open("data/details.json", "w", encoding="utf-8") as f:
        json.dump(details, f, indent=2)

    for code in ["CC0001", "SC2001"]:           # spot-check one with and one without prereqs
        print(json.dumps(details.get(code), indent=2)[:500])