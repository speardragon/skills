#!/usr/bin/env bash
# helper.swift를 필요할 때만 빌드해 실행한다. 사용법은 helper.swift 머리말.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
CACHE="$HOME/Library/Caches/naver-vpn"
BIN="$CACHE/helper-bin"
mkdir -p "$CACHE"
if [ ! -x "$BIN" ] || [ "$DIR/helper.swift" -nt "$BIN" ]; then
  swiftc -O -o "$BIN" "$DIR/helper.swift" 2>"$CACHE/helper-build.log" \
    || { echo "{\"ok\":false,\"error\":\"helper build failed: $CACHE/helper-build.log\"}"; exit 1; }
fi
exec "$BIN" "$@"
