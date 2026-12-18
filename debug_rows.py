from scrapers.details import fetch_details, cells
from bs4 import BeautifulSoup

html = fetch_details(subj_code="CC0007", boption="Search")
for row in BeautifulSoup(html, "html.parser").find_all("tr"):
    c = [x for x in cells(row) if x]
    if c:
        print(c)