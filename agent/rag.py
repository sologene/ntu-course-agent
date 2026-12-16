import json, chromadb

client = chromadb.PersistentClient(path="data/chroma")
col = client.get_or_create_collection("modules")

import sqlite3

def build_index():
    db = sqlite3.connect("data/ntu.db")
    db.row_factory = sqlite3.Row
    mods = [dict(r) for r in db.execute(
        "SELECT code, title, au, description FROM modules WHERE description != ''")]

    col.add(
        ids=[m["code"] for m in mods],
        documents=[f"{m['code']} {m['title']}. {m['description']}" for m in mods],
        metadatas=[{"au": m["au"], "level": int(m["code"][2])} for m in mods],
    )
    print(len(mods), "modules indexed")

def semantic_search(query, k=5, max_level=None):
    where = {"level": {"$lte": max_level}} if max_level is not None else None
    res = col.query(query_texts=[query], n_results=int(k), where=where)
    return [{"code": i, "snippet": d[:200]} for i, d in zip(res["ids"][0], res["documents"][0])]

if __name__ == "__main__":
    build_index()
    print(semantic_search("psychology, no coding"))