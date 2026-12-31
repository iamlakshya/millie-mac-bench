"""Benchmark a local Millie server. Usage: python3 bench.py <server_pid>"""
import json, re, subprocess, sys, threading, time, urllib.request

URL = "http://127.0.0.1:28297/v1/chat/completions"
MODEL = "llmsforall/Millie-Qwen4-35B-A3B-Q4"
PID = sys.argv[1]
peak = {"footprint_mb": 0.0, "swap_mb": 0.0}
stop = threading.Event()


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def swap_mb():
    return float(re.search(r"used = ([\d.]+)M", sh("sysctl", "vm.swapusage")).group(1))


def footprint_mb():
    m = re.search(r"phys_footprint:\s+([\d.]+)\s*(KB|MB|GB)", sh("footprint", "-p", PID, "-f", "formatted"))
    if not m:
        m = re.search(r"Footprint:\s+([\d.]+)\s*(KB|MB|GB)", sh("footprint", "-p", PID))
    return float(m.group(1)) * {"KB": 1 / 1024, "MB": 1, "GB": 1024}[m.group(2)] if m else 0.0


def sample():
    while not stop.is_set():
        peak["footprint_mb"] = max(peak["footprint_mb"], footprint_mb())
        peak["swap_mb"] = max(peak["swap_mb"], swap_mb())
        stop.wait(2)


def ask(name, prompt, max_tokens, **extra):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}, **extra}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    start = time.time()
    first = last = None
    text, usage, finish = "", {}, None
    with urllib.request.urlopen(req, timeout=1800) as resp:
        for raw in resp:
            line = raw.decode().strip()
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            event = json.loads(line[5:])
            usage = event.get("usage") or usage
            for choice in event.get("choices", []):
                delta = choice.get("delta", {})
                piece = (delta.get("content") or "") + (delta.get("reasoning_content") or "")
                finish = choice.get("finish_reason") or finish
                if piece:
                    last = time.time()
                    first = first or last
                    text += delta.get("content") or ""
    out = usage.get("completion_tokens", 0)
    prompt_tokens = usage.get("prompt_tokens", 0)
    ttft = (first or time.time()) - start
    decode = (out - 1) / (last - first) if out > 1 and last > first else 0
    print(json.dumps({"test": name, "prompt_tokens": prompt_tokens, "output_tokens": out,
                      "ttft_s": round(ttft, 2), "prefill_tok_s": round(prompt_tokens / ttft, 1),
                      "decode_tok_s": round(decode, 1), "finish": finish,
                      "usage": usage}), flush=True)
    return text


CODE = """Write a Python function `merge_intervals(intervals)` that takes a list of [start, end] lists in any
order and returns the merged, sorted list of lists. Touching intervals such as [1,2] and [2,3] merge. Do not mutate
the input. Reply with only one Python code block."""

CHECK = """
src = [[5,7],[1,2],[2,3],[6,9],[20,21]]
copy = [list(x) for x in src]
assert [list(x) for x in merge_intervals(src)] == [[1,3],[5,9],[20,21]]
assert src == copy
assert merge_intervals([]) == []
assert [list(x) for x in merge_intervals([[1,10],[2,3]])] == [[1,10]]
print("PASS")
"""

print("swap before MB", swap_mb(), flush=True)
threading.Thread(target=sample, daemon=True).start()

ask("warmup", "Say hello.", 32)
for i in range(3):
    ask(f"short_chat_{i+1}", f"Variant {i+1}: explain how a hash map works in about 150 words.", 220)
code = ask("code", CODE, 400)
long_answer = ask("long_answer", "Write a detailed 1000 word guide to planning a week of hiking in the Alps.", 1024)
filler = "\n".join(f"Log {i}: service node-{i % 37} finished job {i * 7919 % 10007} in {i * 31 % 977} ms with status ok."
                   for i in range(1, 161))
needle = "\nLog X: the maintenance password for the blue door is 'copper-falcon-82'.\n"
doc = filler[:len(filler) // 3] + needle + filler[len(filler) // 3:]
recall = ask("long_prompt", doc + "\n\nWhat is the maintenance password for the blue door? Answer with only the password.", 40)

stop.set()
print("recall:", "PASS" if "copper-falcon-82" in recall else "FAIL", repr(recall[:100]))
block = re.search(r"```(?:python)?\n(.*?)```", code, re.S)
print("--- generated code ---\n" + (block.group(1) if block else code))
print("--- long answer (first 600 chars) ---\n" + long_answer[:600])
print("peak", json.dumps(peak), "swap after MB", swap_mb())
with open(__file__.replace("bench.py", "generated_code.py"), "w") as f:
    f.write((block.group(1) if block else code) + CHECK)
