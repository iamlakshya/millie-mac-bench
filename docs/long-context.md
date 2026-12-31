# Long context on a 16 GB Mac

Status: in progress. Measured results and source findings are kept separate below.

## Why it is slow

1. A large prompt batch touches almost every expert, so most of the model has to be loaded even though one output token needs only a few experts ([PR 15](https://github.com/llmsforall/millie-runtime/pull/15)).
2. The model does not fit in RAM. Experts come from the SSD (2.76 GB/s measured) or the macOS file cache.
3. Past 8,192 tokens, v0.4.0 streams older context and reads new text in 64-token batches on Macs under 24 GB. Macs with 24 GB or more use 512 (`Session.mm`, `archivePrefillWidth`).

## Measured: prefill mode at ~4,000 tokens

Each row is one run. The second figure adds ~1,100 tokens to the cached prompt.

| Mode | New prompt | Follow-up |
|---|---|---|
| wide | 18.6 s | 7.3 s |
| narrow | 138.9 s | 44.3 s |
| auto | 33.3 s | 12.0 s |
| wide, repeat | 34.8 s | 15.0 s |

Narrow is far slower. Auto and wide overlap, because auto already chooses wide at 512 or more unread tokens.

## From the source

- Auto uses narrow for fewer than 512 unread tokens, a common size for tool results. `MILLIE_FLASH_WIDE_PREFILL=1` forces wide. Not yet measured at that size.
- Do not raise `PHONE_HISTORY_WINDOW` above 8192 on v0.4.0. The same number is hardcoded in `Session.mm` buffer sizes.
- Stay on v0.4.0. Later source builds lose the request's tools past ~16K tokens on macOS ([issue 23](https://github.com/llmsforall/millie-runtime/issues/23)).

## Experiment

`patches/archive-rows.patch` adds `MILLIE_FLASH_ARCHIVE_ROWS=128|256|512` to try larger batches past 8,192 tokens. Off by default. Not yet built or tested.
