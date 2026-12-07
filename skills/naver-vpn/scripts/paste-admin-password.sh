#!/usr/bin/env bash
# macOS 관리자 인증 창(SecurityAgent, "osascript ... 변경하려고 합니다")에 Mac 로그인 암호를 넣고 확인한다.
# 값은 Keychain -> pbcopy -> cmd+v -> 클립보드 비우기 순으로만 흐르고 stdout·argv에 나오지 않는다.
# 인증 창의 암호란에 포커스가 있어야 한다(창이 뜨면 기본으로 암호란에 포커스가 있다).
# usage: paste-admin-password.sh
set -euo pipefail

SERVICE="naver-vpn"
ACCOUNT="system"

cleanup() { pbcopy </dev/null; }
trap cleanup EXIT

if ! security find-generic-password -s "$SERVICE" -a "$ACCOUNT" >/dev/null 2>&1; then
  echo "Keychain item missing: service=$SERVICE account=$ACCOUNT (SKILL.md "온보딩")" >&2
  exit 2
fi

# 인증 창이 실제로 떠 있는지 확인 (보안 입력 모드를 SecurityAgent가 잡고 있어야 한다)
agent_pid="$(pgrep -x SecurityAgent || true)"
secure_pid="$(ioreg -l -w 0 | grep -o '"kCGSSessionSecureInputPID"=[0-9]*' | head -1 | cut -d= -f2 || true)"
if [ -z "$agent_pid" ] || [ "$agent_pid" != "$secure_pid" ]; then
  echo "SecurityAgent 인증 창이 포커스된 상태가 아님 (agent=$agent_pid secure=$secure_pid)" >&2
  exit 4
fi

security find-generic-password -s "$SERVICE" -a "$ACCOUNT" -w 2>/dev/null | tr -d '\n' | pbcopy
# System Events 키 입력 — 포커스된 창(SecurityAgent)으로 감. 값은 클립보드로만 전달되고 argv에 나오지 않음
osascript -e 'tell application "System Events" to keystroke "v" using command down' >/dev/null 2>&1 \
  || { echo "paste failed" >&2; exit 3; }
sleep 0.3
osascript -e 'tell application "System Events" to key code 36' >/dev/null 2>&1 || { echo "return failed" >&2; exit 3; }
echo '{"ok":true}'
