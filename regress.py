"""Rerun the quality suite on the running server and compare it with results.jsonl. Usage: regress.py <new-output.jsonl>"""

import json
import sys
from pathlib import Path

import eval as E

BASELINE = E.OUT
if len(sys.argv) != 2:
    sys.exit(__doc__)
E.OUT = Path(sys.argv[1])
if E.OUT.exists():
    sys.exit(f"{E.OUT} already exists. Use a new file so every question is asked again.")
E.done = set()
E.quality(*E.load())

base = {r["id"]: r for r in map(json.loads, BASELINE.open()) if r["ok"] is not None}
new = {r["id"]: r for r in map(json.loads, E.OUT.open())}
print("\nSUMMARY")
for suite in dict.fromkeys(r["suite"] for r in base.values()):
    ids = [i for i in base if base[i]["suite"] == suite]
    lost = [i for i in ids if base[i]["ok"] and not new[i]["ok"]]
    gained = [i for i in ids if new[i]["ok"] and not base[i]["ok"]]
    passed = [sum(rows[i]["ok"] for i in ids) for rows in (base, new)]
    print(suite, "before", passed[0], "now", passed[1], "/", len(ids), "lost", lost, "gained", gained)
