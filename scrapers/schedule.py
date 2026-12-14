import json
import os
import re

import requests
from bs4 import BeautifulSoup

FORM_URL = "https://wish.wis.ntu.edu.sg/webexe/owa/AUS_SCHEDULE.main_display1"
CODE_RE = re.compile(r"^[A-Z]{2}\d{4}[A-Z]?$")   # e.g. SC1015, CC0001, MH1810


def fetch(course_yr="DSAI;;1;F", acadsem="2026;2"):
    """Send the same form the website sends and return the HTML."""
    form = {
        "acadsem": acadsem,
        "r_course_yr": course_yr,
        "r_subj_code": "Enter Keywords or Course Code",
        "r_search_type": "F",
        "boption": "CLoad",
        "staff_access": "false",
    }
    resp = requests.post(FORM_URL, data=form, timeout=30)
    resp.raise_for_status()
    resp.encoding = "windows-1252"
    return resp.text


def cells(row):
    """Return the cleaned text of every cell in a table row."""
    return [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    courses = []

    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if not rows:
            continue
        first = cells(rows[0])

        # Module header, e.g. ['CC0001', 'INQUIRY & ...', '2.0 AU']
        if first and CODE_RE.match(first[0]):
            au_text = next((c for c in first if "AU" in c), "0 AU")
            courses.append({
                "code": first[0],
                "title": first[1].rstrip("*~# ").strip() if len(first) > 1 else "",  # CHANGED
                "au": float(au_text.replace("AU", "").strip()),
                "classes": [],
            })

        # Class table: INDEX TYPE GROUP DAY TIME VENUE REMARK
        elif "INDEX" in first and "TYPE" in first and courses:
            last_index = None
            for row in rows[1:]:
                c = cells(row)
                if len(c) < 7:
                    continue
                index = c[0] or last_index
                last_index = index
                courses[-1]["classes"].append({
                    "index": index, "type": c[1], "group": c[2],
                    "day": c[3], "time": c[4], "venue": c[5], "remark": c[6],
                })

    return courses


if __name__ == "__main__":                               
    os.makedirs("data", exist_ok=True)
    programmes = ["DSAI;;1;F", "GLOAD;CSC;X;F"]          

    all_courses = {}
    for p in programmes:
        for course in parse(fetch(course_yr=p)):
            all_courses[course["code"]] = course          
        print(p, "->", len(all_courses), "modules so far")

    with open("data/schedule.json", "w", encoding="utf-8") as f:
        json.dump(list(all_courses.values()), f, indent=2)
    print(len(all_courses), "modules saved")
    