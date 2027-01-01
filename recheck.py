"""Rerun MMLU answers that hit the 16-token limit, with room to think first."""

import json
import re

from eval import OUT, chat, load

questions = dict(load()[2])
for line in OUT.open():
    row = json.loads(line)
    if row["suite"] != "mmlu" or row["finish"] != "length":
        continue
    item = questions[int(row["id"].split("_")[1])]
    choices = "\n".join(f"{letter}. {choice}" for letter, choice in zip("ABCD", item["choices"]))
    prompt = f"{item['question']}\n{choices}\n\nThink briefly, then end with a line: Answer: <letter>"
    reply = chat([{"role": "user", "content": prompt}], 600)
    found = re.findall(r"Answer:\s*\(?([ABCD])\b", reply["text"].replace("*", ""))
    ok = bool(found) and found[-1] == "ABCD"[item["answer"]]
    print(row["id"], "first", row["ok"], "| now", ok, reply["finish"], reply["out"], flush=True)
