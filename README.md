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

## Use it

```sh
./start.sh                      # leave open; serves http://127.0.0.1:28297/v1
python3 chat.py [files...]      # terminal chat, in a second window
cd ~/Developer/some-project && pi   # coding agent
```

Pi 1.12.0 (`npm install -g --ignore-scripts @earendil-works/pi-coding-agent@1.12.0`) uses the files in `pi/`, copied to `~/.pi/agent/`.
It fixed a one-line bug in a small test project and ran the tests in 46 s (`logs/pi-bugfix.jsonl`).

## Rerun the tests

Start the server, except for `eval.py --check`. Then, from this repo:

```sh
python3 eval.py --check     # download questions, validate the graders, no model needed
python3 eval.py             # full run, about 20 minutes; finished items in results.jsonl are skipped
python3 recheck.py          # rerun cut-off MMLU answers
python3 regress.py new.jsonl    # ask the quality questions again, compare with results.jsonl
python3 tune.py auto:4000 narrow:4000 auto:12000
```

Generated code runs under `sandbox-exec` with network, file writes and `/Users` reads denied.

## Files

- `eval.py`, `recheck.py`: quality and speed evaluation, and the rerun of cut-off answers
- `tune.py`, `small.py`, `ladder.py`, `rows.py`: prompt reading speed and long-context tests
- `regress.py`: compares the running server with the default results, item by item
- `results.jsonl`, `results-wide.jsonl`: every answer, default and wide prefill
- `pi/`: Pi settings
- `logs/`: raw output
- `patches/`: experimental runtime change
