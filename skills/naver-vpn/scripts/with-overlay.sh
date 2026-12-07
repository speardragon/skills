#!/usr/bin/env bash
# 명령을 실행하는 동안 화면 glow·커서(overlay.sh)를 켜고, 끝나면(실패·중단 포함) 끈다.
# usage: with-overlay.sh <command...>     여러 명령을 이으려면 with-overlay.sh bash -c '...'
set -uo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"

"$DIR/overlay.sh" start $$ >/dev/null || echo "overlay unavailable, continuing without glow" >&2

cleanup() { "$DIR/overlay.sh" stop || true; }
trap cleanup EXIT
trap 'exit 130' INT TERM

# 진행 상황이 보이게 VPN 창을 앞으로(NAVER_VPN_SHOW=0이면 생략)
[ "${NAVER_VPN_SHOW:-1}" = "0" ] || "$DIR/show-app.sh" >/dev/null || true

"$@"
