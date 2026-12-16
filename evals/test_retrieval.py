from agent.rag import semantic_search

hits = 0
hits1 = 0
total = 0
for line in open("evals/retrieval.txt", encoding="utf-8"):
    if not line.strip():
        continue                                   # skip blank lines
    if len(line.strip().split(" -> ")) != 3:
        query, expected = line.strip().split(" -> ")
        levels = None
    else:
        query, expected, levels = line.strip().split(" -> ")
    total += 1

    results = semantic_search(query, k=3, max_level=int(levels) if levels is not None else None)
    codes = [r["code"] for r in results]
    passed = expected in codes
    if passed:
        hits += 1
    if codes and codes[0] == expected:
        hits1 += 1

    print(f"{'PASS' if passed else 'FAIL'}  {query!r}  expected {expected}, got {codes}")

print(f"\nHit rate @3: {hits}/{total}")
print(f"First result hit rate: {hits1}/{total}")

