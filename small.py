"""Time small additions to a growing, append-only cached conversation: auto vs wide, ABBA order."""

import time

from eval import chat
from tune import doc

s = time.time_ns()
m = [{"role": "user", "content": doc(2000, s) + "\n\nReply with only: ok"}]
for i, (size, mode) in enumerate(
    [(0, "auto")] + [(z, x) for z in (150, 350) for x in ("auto", "wide", "wide", "auto")]
):
    if size:
        m.append({"role": "user", "content": doc(size, s + i) + "\n\nExplain this log format in about 60 words."})
    r = chat(m, 80, conversation_id=str(s), **({} if mode == "auto" else {"flash_prefill": mode}))
    m.append({"role": "assistant", "content": r["text"]})
    print(
        f"{mode} +{r['prompt'] - r['cached']} of {r['prompt']} ttft={r['ttft']} dec={r['decode']} out={r['out']}",
        flush=True,
    )
