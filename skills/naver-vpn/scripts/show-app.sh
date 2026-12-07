#!/usr/bin/env bash
# VPN 앱 창을 앞으로 가져와 사용자가 진행 상황을 볼 수 있게 한다(최소화돼 있으면 복원).
# - 앱을 활성화하므로 키보드 포커스가 VPN 앱으로 간다 — with-overlay.sh의 glow가 켜진 동안에만 쓴다
# - 창이 다른 창에 가려져 있으면 페이지가 hidden이 되어 오버레이 커서가 생략되므로, 보일 때까지 확인한다
# usage: show-app.sh
set -uo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
APP="NAVER Cloud SSL VPN"
MAIN="/Applications/$APP.app/Contents/MacOS/$APP"

pgrep -xf "$MAIN( .*)?" >/dev/null || { echo '{"ok":false,"error":"app not running"}'; exit 0; }

osascript -e "tell application \"System Events\" to tell process \"$APP\" to set value of attribute \"AXMinimized\" of window 1 to false" >/dev/null 2>&1 || true
open -a "$APP"

for _ in $(seq 1 10); do
  v="$(node "$DIR/vpn-cdp.mjs" state 2>/dev/null | jq -r '.visible' 2>/dev/null || true)"
  [ "$v" = "true" ] && { echo '{"ok":true,"visible":true}'; exit 0; }
  sleep 0.3
done
echo '{"ok":true,"visible":false}'
