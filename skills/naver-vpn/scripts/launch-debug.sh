#!/usr/bin/env bash
# VPN 앱을 CDP 디버그 포트(기본 9229)를 붙여 띄운다. 이미 포트가 열려 있으면 아무것도 하지 않는다.
# 포트 없이 떠 있는 앱은 종료 후 다시 띄운다. 이때 VPN이 연결돼 있으면 끊기므로 --force 없이는 멈춘다(exit 5).
# usage: launch-debug.sh [--force]
set -euo pipefail

APP="NAVER Cloud SSL VPN"
PORT="${VPN_CDP_PORT:-9229}"
MAIN="/Applications/$APP.app/Contents/MacOS/$APP"

port_up() { curl -s --max-time 2 "http://127.0.0.1:$PORT/json/version" >/dev/null; }
main_pid() { pgrep -xf "$MAIN( .*)?" | head -1 || true; }
# 실제 터널 프로세스(root 소유 openvpn). osascript 명령줄의 문자열과 헷갈리지 않게 comm으로 찾는다.
tunnel_up() { ps -axo user=,comm= | grep -qE '^root +.*/Contents/vpn/openvpn$'; }

if port_up; then echo '{"ok":true,"launched":false}'; exit 0; fi

pid="$(main_pid)"
if [ -n "$pid" ]; then
  if tunnel_up && [ "${1:-}" != "--force" ]; then
    echo "VPN이 연결된 채 디버그 포트 없이 떠 있음. 재시작하면 끊긴다. 허락 받고 --force로 다시 실행." >&2
    exit 5
  fi
  # quit 이벤트는 무시되므로(트레이로 숨음) 프로세스를 직접 종료한다.
  kill "$pid" 2>/dev/null || true
  for _ in $(seq 1 10); do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
  kill -0 "$pid" 2>/dev/null && kill -9 "$pid" 2>/dev/null || true
  sleep 1
fi

open -a "$APP" --args "--remote-debugging-port=$PORT" "--remote-allow-origins=http://127.0.0.1"
for _ in $(seq 1 30); do port_up && { echo '{"ok":true,"launched":true}'; exit 0; }; sleep 0.5; done
echo "debug port $PORT did not open" >&2
exit 1
