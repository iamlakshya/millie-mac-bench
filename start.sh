#!/bin/sh
# Start Millie-Qwen4 on http://127.0.0.1:28297 (official v0.4.0). Ctrl+C stops it.
cd "$HOME/models/millie-runtime/millie-runtime-0.4.0-macos-arm64" || exit 1
export MILLIE_FLASH_WIDE_PREFILL=1 MILLIE_FLASH_CACHE_GIB=4
exec python3 bin/millie-chat "$HOME/models/Millie-Qwen4-35B-A3B-Q4"
