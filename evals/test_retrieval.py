from agent.rag import semantic_search

hits1 = hits3 = total = 0
for line in open("evals/retrieval.txt", encoding="utf-8"):
    if not line.strip():
        continue
    parts = [p.strip() for p in line.split("->")]
    query, expected = parts[0], parts[1]
    max_level = int(parts[2]) if len(parts) > 2 else None    # optional third part
    total += 1

    codes = [r["code"] for r in semantic_search(query, k=3, max_level=max_level)]
    at1, at3 = codes[:1] == [expected], expected in codes
    hits1 += at1
    hits3 += at3

    label = f" (level <= {max_level})" if max_level else ""
    print(f"{'PASS' if at3 else 'FAIL'}  {query!r}{label}  expected {expected}, got {codes}")

print(f"\nHit rate @1: {hits1}/{total}")
print(f"Hit rate @3: {hits3}/{total}")