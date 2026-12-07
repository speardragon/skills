#!/usr/bin/env bash
# OTP 제출 뒤 뜨는 macOS 관리자 인증 창(SecurityAgent)을 기다렸다가 앞으로 끌어와 Mac 암호를 넣는다.
# 인증 창은 다른 모니터에 포커스 없이 뜨는 일이 있어서 frontmost로 올린 직후 바로 입력해야 한다.
# 포커스는 이 순간만 잠깐 가져가고 마우스는 움직이지 않는다.
# usage: admin-auth.sh [대기초=20]
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
WAIT="${1:-20}"

for _ in $(seq 1 "$WAIT"); do pgrep -x SecurityAgent >/dev/null && break; sleep 1; done
if ! pgrep -x SecurityAgent >/dev/null; then echo '{"ok":true,"prompt":false}'; exit 0; fi

# 키보드 포커스를 가져가는 구간 — 오버레이를 경고색으로(오버레이가 꺼져 있으면 무시됨)
"$DIR/overlay.sh" mode input || true
trap '"$DIR/overlay.sh" mode idle || true; "$DIR/overlay.sh" blur || true' EXIT
"$DIR/overlay.sh" focus-window SecurityAgent '관리자 암호 입력' || true

for attempt in 1 2; do
  sleep 1
  osascript -e 'tell application "System Events" to set frontmost of process "SecurityAgent" to true' >/dev/null
  sleep 0.8
  if "$DIR/paste-admin-password.sh" >/dev/null; then echo "{\"ok\":true,\"prompt\":true,\"attempt\":$attempt}"; exit 0; fi
done
echo "admin password entry failed" >&2
exit 3
