import json

d = json.load(open("data/schedule.json", encoding="utf-8"))
print(type(d).__name__, len(d))
print("Keys:", list(d[0].keys()))

cc = [m for m in d if m.get("code") == "CC0001"]
print("CC0001 entries:", len(cc))
for m in cc[:3]:
    # show lists as their length, so the output stays short
    print({k: (len(v) if isinstance(v, list) else v) for k, v in m.items()})