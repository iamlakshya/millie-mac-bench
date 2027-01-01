"""Grow one conversation to ~32k tokens. At each size check recall of early and middle facts and a tool call."""

import time

from eval import TOOLS, chat
from tune import doc

s = time.time_ns()
m = [{"role": "system", "content": "You are a coding agent. Use the tools when asked to act."}]
total = 0
facts = []
for k, target in enumerate((4000, 8000, 12000, 16000, 24000, 32000)):
    code = f"{['copper', 'violet', 'amber', 'silver', 'indigo', 'crimson'][k]}-{(s // 1000 + k * 317) % 900 + 100}"
    facts.append(code)
    m.append(
        {
            "role": "user",
            "content": doc(target - total - 150, s + k)
            + f"\nThe code for section {k + 1} is {code}.\n\nReply with only the codes for all sections so far, comma separated.",
        }
    )
    r = chat(m, 100, tools=TOOLS, conversation_id=str(s))
    total = r["prompt"] + r["out"]
    m.append({"role": "assistant", "content": r["text"]})
    print(
        f"size={r['prompt']} +{r['prompt'] - r['cached']} ttft={r['ttft']}s dec={r['decode']} codes={sum(f in r['text'] for f in facts)}/{len(facts)}",
        flush=True,
    )
    m.append({"role": "user", "content": f"Run the command `git log -{k + 3}` for me."})
    t = chat(m, 80, tools=TOOLS, conversation_id=str(s))
    ok = (
        len(t["calls"]) == 1 and t["calls"][0]["name"] == "run_command" and f"git log -{k + 3}" in t["calls"][0]["args"]
    )
    print(
        f"   tool={'PASS' if ok else 'FAIL ' + repr((t['calls'], t['text'][:120]))} +{t['prompt'] - t['cached']} ttft={t['ttft']}s",
        flush=True,
    )
    if t["calls"]:
        m += [
            {
                "role": "assistant",
                "content": t["text"],
                "tool_calls": [
                    {
                        "id": f"c{k}",
                        "type": "function",
                        "function": {"name": t["calls"][0]["name"], "arguments": t["calls"][0]["args"]},
                    }
                ],
            },
            {"role": "tool", "tool_call_id": f"c{k}", "content": "a1b2c3 Fix typo"},
        ]
    else:
        m.append({"role": "assistant", "content": t["text"]})
    total = t["prompt"] + t["out"]
