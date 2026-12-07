#!/usr/bin/env bash
# VPN 연결·프로필 전환을 한 번에 진행한다. glow·커서 오버레이와 창 표시는 with-overlay.sh가 맡는다.
# usage:
#   connect.sh <별칭>                로그인 → OTP 확보 → OTP 입력 → 관리자 인증 → 연결 확인
#   connect.sh --otp <6자리>         Gmail 등에서 받은 OTP로 남은 단계만 진행(로그인 결과가 needOtp일 때)
# OTP 출처는 config의 otp.source:
#   imessage → 문자 DB에서 자동으로 읽어 끝까지 진행
#   gmail    → 로그인 후 {"needOtp":true,"since":…}로 끝남(exit 10). 에이전트가 Gmail에서 OTP를 찾아 --otp로 이어감
#   both     → 문자를 OTP_WAIT초 기다려 보고, 없으면 gmail과 같이 needOtp
# exit: 0 연결됨 / 10 OTP 필요 / 그 외 실패
set -uo pipefail
S="$(cd "$(dirname "$0")" && pwd)"
OTP_WAIT="${OTP_WAIT:-60}"

finish() {   # OTP 입력부터 연결 확인까지 — OTP가 만료되기 전에 끊김 없이
  "$S/with-overlay.sh" bash -c "set -o pipefail
    node '$S/vpn-cdp.mjs' otp '$1' | jq -c '{step:\"otp\",ok,error,status:.state.status}' || exit 1
    '$S/admin-auth.sh' | jq -c '{step:\"admin\",ok,prompt}' || exit 1
    node '$S/vpn-cdp.mjs' wait 60 | jq -c '{step:\"wait\",ok,error,profile:.state.profile,status:.state.status}'"
}

if [ "${1:-}" = "--otp" ]; then
  [[ "${2:-}" =~ ^[0-9]{6}$ ]] || { echo '{"ok":false,"error":"--otp needs 6 digits"}'; exit 64; }
  finish "$2"; exit $?
fi

ALIAS="${1:?usage: connect.sh <alias> | --otp <code>}"
source_="$(node "$S/vpn-config.mjs" show 2>/dev/null | jq -r '.otp.source // empty')" \
  || { echo '{"ok":false,"error":"config missing — onboarding first"}'; exit 78; }
[ -n "$source_" ] || { echo '{"ok":false,"error":"config missing — onboarding first"}'; exit 78; }
sender="$(node "$S/vpn-config.mjs" show | jq -r '.otp.imessage.sender // empty')"
pattern="$(node "$S/vpn-config.mjs" show | jq -r '.otp.imessage.pattern // empty')"

"$S/launch-debug.sh" >/dev/null; rc=$?
if [ $rc -eq 5 ]; then echo '{"ok":false,"error":"app is connected without debug port — restarting disconnects; ask user, then launch-debug.sh --force"}'; exit 5; fi
[ $rc -eq 0 ] || { echo '{"ok":false,"error":"launch-debug failed"}'; exit 1; }

since=$(date +%s)
"$S/with-overlay.sh" node "$S/vpn-cdp.mjs" login "$ALIAS" | jq -c '{step:"login",ok,error,otpVisible:.state.otpVisible}' \
  || exit 1

if [ "$source_" = "imessage" ] || [ "$source_" = "both" ]; then
  wait_s=$OTP_WAIT; [ "$source_" = "both" ] && wait_s="${OTP_WAIT_BOTH:-25}"
  args=(otp-latest --since "$since" --wait "$wait_s")
  [ -n "$sender" ] && args+=(--sender "$sender")
  [ -n "$pattern" ] && args+=(--pattern "$pattern")
  otp="$("$S/helper.sh" "${args[@]}" | jq -r 'select(.ok) | .otp')"
  if [ -n "$otp" ]; then echo '{"step":"otp-source","from":"imessage"}'; finish "$otp"; exit $?; fi
  [ "$source_" = "imessage" ] && { echo "{\"ok\":false,\"error\":\"no SMS OTP within ${wait_s}s\"}"; exit 1; }
fi

echo "{\"ok\":false,\"needOtp\":true,\"since\":$since,\"sinceUtc\":\"$(date -u -r "$since" +%Y-%m-%dT%H:%M:%SZ)\"}"
exit 10
