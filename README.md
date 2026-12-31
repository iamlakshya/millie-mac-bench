# millie-mac-bench

Can a 16 GB M4 Mac mini run Millie-Qwen4 35B usefully, and what limits long context?

- Model: `llmsforall/Millie-Qwen4-35B-A3B-Q4` (~25 GB on disk, revision `c429d2c0cffa1bc47aa49f2d749cb12ca8ad6308`)
- Runtime: Millie Runtime v0.4.0, macOS arm64
- Machine: Mac mini M4, 16 GB RAM, 256 GB SSD, macOS 27.2.1, with other apps and agents open
- Date: 2026-12-31

## Results (thinking off, temperature 0)

| Test | Score |
|---|---|
| HumanEval sample, code executed | 24/25 |
| GSM8K sample | 24/25 |
| Tool calling, own checks | 8/8 |
| Instruction following, own checks | 8/8 |
| MMLU sample | 30/40 |

These are small samples of public tests the model may have seen in training. They are a sanity check, not benchmark scores.
Eleven MMLU answers hit the 16-token limit. Rerun with 600 tokens, two of the wrong ones became right.

Decode was a median 21 tok/s (12 to 27) for replies of at least 50 tokens. Peak footprint was 4.4 GB.

| Prompt | First token, new prompt | First token, follow-up |
|---|---|---|
| 508 | 12.4 s | 4.0 s |
| 1,999 | 8.8 s | 4.3 s |
| 3,993 | 18.9 s | 4.4 s |
| 8,074 | 48.3 s | 7.2 s |

Prompt reading speed varies a lot between runs, so compare settings only with repeated runs.
Long-context findings and settings are in [docs/long-context.md](docs/long-context.md).

## Run it

```sh
cd ~/models/millie-runtime/millie-runtime-0.4.0-macos-arm64
MILLIE_FLASH_CACHE_GIB=4 python3 bin/millie-chat ~/models/Millie-Qwen4-35B-A3B-Q4
```

Then, from this repo:

```sh
python3 eval.py --check     # download questions, validate the graders, no model needed
python3 eval.py             # full run, about 20 minutes; finished items in results.jsonl are skipped
python3 tune.py auto:4000 narrow:4000 auto:12000
```

Generated code runs under `sandbox-exec` with network, file writes and `/Users` reads denied.

## Files

- `eval.py`, `recheck.py`: quality and speed evaluation, and the rerun of cut-off answers
- `bench.py`: first smoke test
- `tune.py`: prompt reading speed by mode and size
- `results.jsonl`: every answer from the evaluation
- `logs/`: raw output
- `patches/`: experimental runtime change
