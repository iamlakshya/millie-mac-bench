#!/usr/bin/env python3
"""Terminal chat with the local Millie server. Attach files: python3 chat.py notes.txt main.py"""

import json
import sys
import time
import urllib.request
from pathlib import Path

history, cid = [], f"chat-{time.time_ns()}"
files = "\n\n".join(f"File {p}:\n{Path(p).read_text()}" for p in sys.argv[1:])
while True:
    try:
        q = input("\nyou> ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        break
    if not q:
        continue
    history.append({"role": "user", "content": f"{files}\n\n{q}" if files else q})
    files = ""
    body = {
        "model": "llmsforall/Millie-Qwen4-35B-A3B-Q4",
        "messages": history,
        "max_tokens": 2048,
        "stream": True,
        "stream_options": {"include_usage": True},
        "conversation_id": cid,
    }
    req = urllib.request.Request(
        "http://127.0.0.1:28297/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    text, usage = "", {}
    with urllib.request.urlopen(req, timeout=1800) as r:
        for raw in r:
            s = raw.decode().strip()
            if not s.startswith("data:") or s.endswith("[DONE]"):
                continue
            e = json.loads(s[5:])
            usage = e.get("usage") or usage
            for c in e.get("choices", []):
                t = c.get("delta", {}).get("content") or ""
                text += t
                print(t, end="", flush=True)
    history.append({"role": "assistant", "content": text})
    print(f"\n[context: {usage.get('prompt_tokens', 0) + usage.get('completion_tokens', 0)} tokens]")
