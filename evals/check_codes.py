
from agent.tools import get_module

for line in open("evals/retrieval.txt", encoding="utf-8"):
    query, code = line.strip().split(" -> ")
    m = get_module(code)
    print(code, "->", m.get("title", m.get("error")))
    