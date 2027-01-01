"""Compare archive batch sizes at ~12k tokens on the patched server. Usage: rows.py <server-binary> <cache-dir> <rows,...>  (0 = stock)"""

import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from eval import chat
from tune import go

binary, cache, order = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
R = Path.home() / "models/millie-runtime/millie-runtime-0.4.0-macos-arm64/share/millie2/flash"
M = Path.home() / "models/Millie-Qwen4-35B-A3B-Q4/Millie-Qwen4-35B-A3B-Q4-00001-of-00008.gguf"
DIGEST = "a1755b8aadb44e9fae408b5b79308707ee9ee8a7d56d9370fe9471640d9395d5"
swap = lambda: float(
    re.search(
        r"used = ([\d.]+)M", subprocess.run(["sysctl", "vm.swapusage"], capture_output=True, text=True).stdout
    ).group(1)
)
for rows in order:
    env = {
        **os.environ,
        "DF_MODEL": str(R / "radix-q8.gguf"),
        "MILLIE_FLASH_CACHE_GIB": "2",
        "MILLIE_FLASH_WIDE_PREFILL": "1",
        "MILLIE_FLASH_ARCHIVE_ROWS": rows,
    }
    p = subprocess.Popen(
        [binary, str(M), str(R / "metal-profile.json"), cache, "28297", DIGEST],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=open("server.log", "w"),
    )
    peak = [0]
    s0 = swap()

    def mem():
        while p.poll() is None:
            m = re.search(
                r"Footprint:\s+([\d.]+)\s*(MB|GB)",
                subprocess.run(["footprint", "-p", str(p.pid)], capture_output=True, text=True).stdout,
            )
            if m:
                peak[0] = max(peak[0], float(m.group(1)) * (1024 if m.group(2) == "GB" else 1))
            time.sleep(4)

    try:
        for _ in range(120):
            try:
                urllib.request.urlopen("http://127.0.0.1:28297/v1/models", timeout=2)
                break
            except OSError:
                if p.poll() is not None:
                    raise SystemExit(f"server exited {p.returncode}")
                time.sleep(1)
        threading.Thread(target=mem, daemon=True).start()
        chat([{"role": "user", "content": "hi"}], 5)
        go(f"rows={rows}", 12000)
        print(f"   peak={peak[0]:.0f}MB swap {s0:.0f}->{swap():.0f}MB", flush=True)
    finally:
        p.terminate()
        p.wait(30)
