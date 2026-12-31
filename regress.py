"""Rerun the quality suite against the running server and compare item by item with results.jsonl."""
import json, eval as E
from pathlib import Path
base={r["id"]:r for r in map(json.loads,open("results.jsonl")) if r["ok"] is not None}
E.OUT=Path(__file__).parent/"results-wide.jsonl"; E.done={json.loads(l)["id"] for l in E.OUT.open()} if E.OUT.exists() else set()
E.quality(*E.load())
new={r["id"]:r for r in map(json.loads,E.OUT.open())}
print("\nSUMMARY")
for s in dict.fromkeys(r["suite"] for r in base.values()):
    ids=[i for i in base if base[i]["suite"]==s]; print(s,"default",sum(base[i]["ok"] for i in ids),"wide",sum(new[i]["ok"] for i in ids),"/",len(ids),"lost",[i for i in ids if base[i]["ok"] and not new[i]["ok"]],"gained",[i for i in ids if new[i]["ok"] and not base[i]["ok"]])
