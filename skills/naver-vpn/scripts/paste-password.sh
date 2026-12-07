#!/usr/bin/env bash
# Paste the VPN password into the focused password field without ever printing it.
# The value goes Keychain -> pbcopy -> cmd+v (System Events) -> clipboard cleared.
# It never reaches stdout or argv.
# The password field must already be focused (click it first with click-rel.sh).
# usage: paste-password.sh <profile alias>
set -euo pipefail

APP="NAVER Cloud SSL VPN"
SERVICE="naver-vpn"
ACCOUNT="vpn:${1:?profile alias}"

cleanup() { pbcopy </dev/null; }
trap cleanup EXIT

if ! security find-generic-password -s "$SERVICE" -a "$ACCOUNT" >/dev/null 2>&1; then
  echo "Keychain item missing: service=$SERVICE account=$ACCOUNT (SKILL.md "온보딩")" >&2
  exit 2
fi

security find-generic-password -s "$SERVICE" -a "$ACCOUNT" -w 2>/dev/null | tr -d '\n' | pbcopy
osascript -e "tell application \"$APP\" to activate" -e 'delay 0.3' \
  -e 'tell application "System Events" to keystroke "v" using command down' >/dev/null 2>&1 || exit 3
echo '{"ok":true}'
sleep 0.3
