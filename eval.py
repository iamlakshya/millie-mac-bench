"""Speed + quality eval for the local Millie server. Results append to results.jsonl; finished items are skipped on rerun."""

import gzip
import json
import random
import re
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "results.jsonl"
URL = "http://127.0.0.1:28297/v1/chat/completions"
MODEL = "llmsforall/Millie-Qwen4-35B-A3B-Q4"
done = {json.loads(l)["id"] for l in OUT.open()} if OUT.exists() else set()
rng = random.Random(42)


def chat(messages, max_tokens, **extra):
    body = {
        "model": MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        **extra,
    }
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.time()
    first = last = None
    text = ""
    usage = {}
    finish = None
    calls = {}
    with urllib.request.urlopen(req, timeout=900) as r:
        for raw in r:
            s = raw.decode().strip()
            if not s.startswith("data:") or s.endswith("[DONE]"):
                continue
            e = json.loads(s[5:])
            usage = e.get("usage") or usage
            for c in e.get("choices", []):
                d = c.get("delta", {})
                finish = c.get("finish_reason") or finish
                if d.get("content") or d.get("tool_calls") or d.get("reasoning_content"):
                    last = time.time()
                    first = first or last
                text += d.get("content") or ""
                for tc in d.get("tool_calls") or []:
                    x = calls.setdefault(tc.get("index", 0), {"name": "", "args": ""})
                    f = tc.get("function", {})
                    x["name"] += f.get("name") or ""
                    x["args"] += f.get("arguments") or ""
    n = usage.get("completion_tokens", 0)
    p = usage.get("prompt_tokens", 0)
    ttft = (first or time.time()) - t0
    return {
        "text": text,
        "calls": list(calls.values()),
        "finish": finish,
        "prompt": p,
        "out": n,
        "ttft": round(ttft, 2),
        "cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0),
        "decode": round((n - 1) / (last - first), 1) if n > 1 and last > first else 0,
    }


def save(id, suite, ok, r, **kw):
    row = {"id": id, "suite": suite, "ok": ok, **r, **kw}
    with OUT.open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(
        id,
        "PASS" if ok else "FAIL" if ok is False else "",
        f"p={r['prompt']} cached={r['cached']} out={r['out']} ttft={r['ttft']} dec={r['decode']} {r['finish']}",
        flush=True,
    )


def run_code(code):
    prof = '(version 1)(allow default)(deny network*)(deny file-write*)(deny file-read* (subpath "/Users"))'
    try:
        p = subprocess.run(
            ["sandbox-exec", "-p", prof, "/usr/bin/python3", "-I", "-"],
            input="import resource\nresource.setrlimit(resource.RLIMIT_CPU,(10,10))\n" + code + "\nprint('ALL_OK')",
            capture_output=True,
            text=True,
            timeout=20,
            cwd="/",
        )
        return "ALL_OK" in p.stdout, p.stderr[-300:]
    except subprocess.TimeoutExpired:
        return False, "timeout"


def fetch(name, url):
    p = HERE / "data" / name
    if not p.exists():
        p.write_bytes(urllib.request.urlopen(url, timeout=60).read())
    return p


def load():
    he = [
        json.loads(l)
        for l in gzip.open(
            fetch("humaneval.gz", "https://github.com/openai/human-eval/raw/master/data/HumanEval.jsonl.gz"), "rt"
        )
    ]
    gs = [
        json.loads(l)
        for l in fetch(
            "gsm8k.jsonl",
            "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl",
        ).open()
    ]
    off = rng.sample(range(14042), 40)

    def row(o):
        p = fetch(
            f"mmlu_{o}.json",
            f"https://datasets-server.huggingface.co/rows?dataset=cais%2Fmmlu&config=all&split=test&offset={o}&length=1",
        )
        return o, json.loads(p.read_text())["rows"][0]["row"]

    with ThreadPoolExecutor(4) as ex:
        mm = list(ex.map(row, off))
    return rng.sample(he, 25), rng.sample(list(enumerate(gs)), 25), mm


def speed():
    for size in (500, 2000, 4000, 8000):
        if f"speed_{size}" in done:
            continue
        n = size // 28
        doc = f"Report {size}-{time.time()}\n" + "\n".join(
            f"Log {i}: service node-{(i * size) % 37} finished job {i * 7919 % 10007} in {i * 31 % 977} ms with status ok."
            for i in range(n)
        )
        m = [{"role": "user", "content": doc + "\n\nDescribe the format of these logs in about 80 words."}]
        r = chat(m, 128, conversation_id=f"speed{size}")
        save(f"speed_{size}", "speed", None, r)
        m += [
            {"role": "assistant", "content": r["text"]},
            {"role": "user", "content": "Now give a regex that parses one line."},
        ]
        save(f"speed_{size}_followup", "speed", None, chat(m, 128, conversation_id=f"speed{size}"))


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": n,
            "description": d,
            "parameters": {"type": "object", "properties": p, "required": list(p)},
        },
    }
    for n, d, p in [
        ("get_weather", "Get current weather for a city", {"city": {"type": "string"}}),
        ("read_file", "Read a file from disk", {"path": {"type": "string"}}),
        ("run_command", "Run a shell command", {"command": {"type": "string"}}),
        (
            "create_event",
            "Create a calendar event",
            {
                "title": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "time": {"type": "string", "description": "HH:MM, 24 hour"},
            },
        ),
    ]
]
TC = [
    ("What's the weather in Oslo right now?", "get_weather", {"city": "oslo"}),
    ("Show me what is in /etc/hosts", "read_file", {"path": "/etc/hosts"}),
    ("Open src/main.py so we can review it.", "read_file", {"path": "src/main.py"}),
    ("Run the command `git status` for me.", "run_command", {"command": "git status"}),
    (
        "Schedule 'Dentist' on 2027-02-03 at 3:30 pm.",
        "create_event",
        {"title": "dentist", "date": "2027-02-03", "time": "15:30"},
    ),
    ("Execute `ls -la /tmp`.", "run_command", {"command": "ls -la /tmp"}),
    ("What is 2 + 2?", None, {}),
    ("Write a one-line haiku-like sentence about rain.", None, {}),
]


def js(t):
    try:
        return json.loads(re.sub(r"^```(?:json)?|```$", "", t.strip(), flags=re.M))
    except Exception:
        return None


IF = [
    ("Reply with exactly three words describing the sea.", lambda t: len(t.split()) == 3),
    (
        "List five fruits, one per line, with no numbering, bullets or other text.",
        lambda t: len(t.strip().splitlines()) == 5 and not re.search(r"^[\s]*[-*\d•]", t, re.M),
    ),
    (
        'Return only JSON with keys "name" (string) and "age" (integer) for a fictional person.',
        lambda t: isinstance(js(t), dict) and set(js(t)) == {"name", "age"} and isinstance(js(t)["age"], int),
    ),
    (
        "Describe a forest in two sentences without using the letter sequence 'tree' anywhere.",
        lambda t: "tree" not in t.lower() and len(re.findall(r"[.!?](?:\s|$)", t.strip())) == 2,
    ),
    (
        "Answer in all lowercase letters: what is the capital of France? Use one sentence.",
        lambda t: t == t.lower() and "paris" in t,
    ),
    (
        "Write a sentence about cars that ends with the word 'blue' followed by a period.",
        lambda t: t.strip().lower().endswith("blue."),
    ),
    (
        "Say hello in French, Spanish and German, separated only by semicolons.",
        lambda t: t.count(";") == 2 and "\n" not in t.strip(),
    ),
    (
        "Write exactly 4 bullet points about tea. Each bullet must start with '* '.",
        lambda t: len([l for l in t.strip().splitlines() if l.startswith("* ")]) == 4,
    ),
]


def quality(he, gs, mm):
    for i, (q, name, args) in enumerate(TC):
        if f"tool_{i}" in done:
            continue
        r = chat([{"role": "user", "content": q}], 200, tools=TOOLS)
        if name is None:
            ok = not r["calls"] and bool(r["text"])
        else:
            try:
                a = json.loads(r["calls"][0]["args"])
                ok = (
                    len(r["calls"]) == 1
                    and r["calls"][0]["name"] == name
                    and all(v in str(a.get(k, "")).lower() for k, v in args.items())
                )
            except Exception:
                ok = False
        save(f"tool_{i}", "tools", ok, r)
    for i, (q, f) in enumerate(IF):
        if f"if_{i}" not in done:
            r = chat([{"role": "user", "content": q}], 200)
            save(f"if_{i}", "instructions", bool(f(r["text"].strip())), r)
    for o, x in mm:
        if f"mmlu_{o}" in done:
            continue
        q = (
            x["question"]
            + "\n"
            + "\n".join(f"{l}. {c}" for l, c in zip("ABCD", x["choices"]))
            + "\n\nReply with only the letter of the correct answer."
        )
        r = chat([{"role": "user", "content": q}], 16)
        g = re.search(r"\b([ABCD])\b", r["text"])
        save(f"mmlu_{o}", "mmlu", bool(g) and g.group(1) == "ABCD"[x["answer"]], r, subject=x["subject"])
    for x in he:
        id = "he_" + x["task_id"].split("/")[1]
        if id in done:
            continue
        r = chat(
            [
                {
                    "role": "user",
                    "content": "Complete this Python function. Reply with only one Python code block containing the full function and any imports.\n\n```python\n"
                    + x["prompt"]
                    + "```",
                }
            ],
            700,
        )
        b = re.search(r"```(?:python)?\n(.*?)```", r["text"], re.S)
        code = b.group(1) if b else r["text"]
        ok, err = run_code(x["prompt"] + "\n    pass\n\n" + code + "\n" + x["test"] + f"\ncheck({x['entry_point']})")
        save(id, "humaneval", ok, r, err=err)
    for i, x in gs:
        if f"gsm_{i}" in done:
            continue
        r = chat(
            [
                {
                    "role": "user",
                    "content": x["question"] + "\n\nSolve it step by step, briefly. End with a line: Answer: <number>",
                }
            ],
            500,
        )
        g = re.findall(r"Answer:\D*?(-?[\d,]*\.?\d+)", r["text"].replace("*", ""))
        w = float(x["answer"].split("####")[1].replace(",", ""))
        try:
            ok = float(g[-1].replace(",", "")) == w
        except Exception:
            ok = False
        save(f"gsm_{i}", "gsm8k", ok, r, want=w)


if __name__ == "__main__":
    data = load()
    if "--check" in sys.argv:  # validate graders with the reference solutions, no model needed
        with ThreadPoolExecutor(6) as ex:
            res = list(
                ex.map(
                    lambda x: run_code(
                        x["prompt"] + x["canonical_solution"] + "\n" + x["test"] + f"\ncheck({x['entry_point']})"
                    ),
                    data[0],
                )
            )
        print("reference solutions passing:", sum(a for a, _ in res), "/", len(res), [e for a, e in res if not a])
        print("bad code rejected:", not run_code("assert False")[0])
        print("mmlu", len(data[2]), "gsm", len(data[1]))
        sys.exit()
    pid = subprocess.run(["pgrep", "-f", "bin/millie-serve-flash"], capture_output=True, text=True).stdout.split()[0]
    peak = [0, 0]

    def mem():
        while True:
            m = re.search(
                r"Footprint:\s+([\d.]+)\s*(KB|MB|GB)",
                subprocess.run(["footprint", "-p", pid], capture_output=True, text=True).stdout,
            )
            if m:
                peak[0] = max(peak[0], float(m.group(1)) * {"KB": 1 / 1024, "MB": 1, "GB": 1024}[m.group(2)])
            peak[1] = max(
                peak[1],
                float(
                    re.search(
                        r"used = ([\d.]+)M",
                        subprocess.run(["sysctl", "vm.swapusage"], capture_output=True, text=True).stdout,
                    ).group(1)
                ),
            )
            time.sleep(5)

    threading.Thread(target=mem, daemon=True).start()
    t = time.time()
    speed()
    quality(*data)
    rows = [json.loads(l) for l in OUT.open()]
    print("\nSUMMARY")
    for s in dict.fromkeys(r["suite"] for r in rows if r["ok"] is not None):
        x = [r for r in rows if r["suite"] == s]
        print(
            s,
            sum(r["ok"] for r in x),
            "/",
            len(x),
            "failed:",
            [r["id"] for r in x if not r["ok"]],
            "truncated:",
            sum(r["finish"] == "length" for r in x),
        )
    d = sorted(r["decode"] for r in rows if r["out"] >= 50)
    print("median decode", d[len(d) // 2], "range", d[0], d[-1])
    print("peak footprint MB, swap MB", peak, "seconds", round(time.time() - t))
