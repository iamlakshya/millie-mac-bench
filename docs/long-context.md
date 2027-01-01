# Long context on a 16 GB Mac

Official Millie Runtime v0.4.0, Mac mini M4 16 GB, 2026-12-31. Raw output is in `logs/`.

## Recommendation

- Run the official v0.4.0 with `MILLIE_FLASH_WIDE_PREFILL=1` (`start.sh` does this).
- Up to ~8K tokens is comfortable. 32K works if the context grows step by step.
- Add to the end of a conversation. Editing or branching earlier messages forces a full reread.

## Growing one conversation to 32K

Each step adds text and asks for every code planted so far, then for a tool call. One run (`ladder.py`).

| Context | Tokens added | First token | Codes recalled | Tool call | Tool call first token |
|---|---|---|---|---|---|
| 4,259 | 3,874 | 19 s | 1/1 | pass | 5.4 s |
| 7,905 | 3,621 | 22 s | 2/2 | pass | 1.7 s |
| 11,886 | 3,950 | 65 s | 3/3 | pass | 3.1 s |
| 15,918 | 3,995 | 76 s | 4/4 | pass | 3.5 s |
| 23,994 | 8,033 | 160 s | 5/5 | pass | 4.3 s |
| 31,963 | 7,919 | 168 s | 6/6 | pass | 3.6 s |

Reading all of it took about 8.5 minutes in total. Exact recall of planted codes does not show how well the model reasons over long documents. Nothing above 32K was tested.

## Wide prefill for small additions

By default, fewer than 512 unread tokens use the slow narrow mode. Growing conversation, two runs per cell (`small.py`).

| Added | Default | Wide |
|---|---|---|
| 185-266 tokens | 9.2, 11.3 s | 4.3, 3.9 s |
| 450-457 tokens | 18.5, 18.0 s | 5.9, 5.8 s |

## Regression check for wide

Same 106 questions, temperature 0 (`regress.py`, answers in `results-wide.jsonl`). No question that passed by default failed with wide.

| Suite | Default | Wide |
|---|---|---|
| HumanEval | 24/25 | 24/25 |
| GSM8K | 24/25 | 24/25 |
| MMLU | 30/40 | 32/40 |
| Tools | 8/8 | 8/8 |
| Instructions | 8/8 | 8/8 |

80 of 106 answers were identical word for word. The MMLU gain is too small to mean anything.

## New 12K prompt: archive batch size (experimental patch)

Past 8,192 tokens, v0.4.0 reads in 64-token batches on Macs under 24 GB. `patches/archive-rows.patch` makes that adjustable. Two runs each (`rows.py`).

| Rows | New ~12.2K prompt | Adding ~1.1K |
|---|---|---|
| 64 (stock) | 166, 172 s | 25.8, 27.6 s |
| 256 | 144, 174 s | 17.9, 19.5 s |
| 512 | 126, 139 s | 15.9, 17.1 s |

Peak footprint stayed at 4.1 to 4.3 GB. Not recommended for now: it needs a custom build and answer quality was not evaluated.

## Prefill mode at ~4K

| Mode | New prompt | Adding ~1.1K |
|---|---|---|
| wide | 18.6, 34.8 s | 7.3, 15.0 s |
| auto | 33.3 s | 12.0 s |
| narrow | 138.9 s | 44.3 s |

Auto already uses wide for 512 or more unread tokens. The spread between identical runs is large.

## Why it is slow

1. A large prompt batch touches almost every expert, so most of the model is loaded ([PR 15](https://github.com/llmsforall/millie-runtime/pull/15)).
2. The model does not fit in RAM. Experts come from the SSD (2.76 GB/s measured) or the macOS file cache.
3. Past 8,192 tokens, older context is streamed and batches shrink.

## Avoid

- Raising `PHONE_HISTORY_WINDOW` above 8192 on v0.4.0. `Session.mm` hardcodes matching buffer sizes.
- Later source builds, which lose the request's tools past ~16K tokens on macOS ([issue 23](https://github.com/llmsforall/millie-runtime/issues/23)).

## Alternative checked: Nemotron-Labs Cascade-3 30B

[NVIDIA's own table](https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B) puts it level with or behind the original Qwen4 35B on Terminal-Bench and DeepSWE, and ahead on NL2Repo. The regular GGUFs checked are 18 GB or more. A [13 GB pruned version](https://huggingface.co/anik-jha/Nemotron-Labs-Cascade-3-30B-A3B-16GB-GGUF) needs about 13.4 GB and scored 19/25 against 23/25 in its author's check. Not run here.
