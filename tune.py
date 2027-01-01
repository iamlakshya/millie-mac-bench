"""Time a new prompt and a follow-up. Usage: tune.py <auto|wide|narrow>:<tokens> ..."""

import random
import sys
import time

from eval import chat


def doc(n, seed):
    r = random.Random(seed)
    return f"Run {seed}\n" + "\n".join(
        f"Log {i}: service node-{r.randrange(99)} finished job {r.randrange(9999)} in {r.randrange(999)} ms with status ok."
        for i in range(n // 28)
    )


def go(label, size, **kw):
    s = time.time_ns()
    d = doc(size, s)
    d = d[: len(d) // 3] + "\nThe blue door password is copper-falcon-82.\n" + d[len(d) // 3 :]
    m = [
        {
            "role": "user",
            "content": d + "\n\nState the blue door password, then describe the log format in about 60 words.",
        }
    ]
    a = chat(m, 100, conversation_id=str(s), **kw)
    m += [
        {"role": "assistant", "content": a["text"]},
        {"role": "user", "content": "Here is more:\n" + doc(1000, s + 1) + "\n\nReply with one short sentence."},
    ]
    b = chat(m, 40, conversation_id=str(s), **kw)
    new = b["prompt"] - b["cached"]
    print(
        f"{label:18} p={a['prompt']} ttft={a['ttft']}s {a['prompt'] / a['ttft']:.0f}t/s dec={a['decode']} recall={'copper-falcon-82' in a['text']} | +{new} new: ttft={b['ttft']}s {new / b['ttft']:.0f}t/s cached={b['cached']}",
        flush=True,
    )


if __name__ == "__main__":
    chat([{"role": "user", "content": "hi"}], 5)
    for spec in sys.argv[1:]:
        mode, size = spec.split(":")
        go(spec, int(size), **({} if mode == "auto" else {"flash_prefill": mode}))
