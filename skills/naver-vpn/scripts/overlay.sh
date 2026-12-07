#!/usr/bin/env bash
# 화면 glow·커서 오버레이(overlay.swift) 제어. 오버레이는 표시 전용이고 입력을 막지 않는다.
# usage:
#   overlay.sh start [ownerPid=$PPID] [ttl초=900]   owner가 끝나면 오버레이도 스스로 종료
#   overlay.sh focus <x> <y> <w> <h> [label]        좌상단 원점 전역 좌표(pt)로 강조·커서 이동
#   overlay.sh focus-window <process> [label]       프로세스 첫 창 전체를 강조(System Events)
#   overlay.sh blur                                 강조·커서 숨김
#   overlay.sh mode <idle|input>                    input = 키보드 입력 중 경고색
#   overlay.sh stop | status
# 오버레이가 꺼져 있으면 focus·mode는 아무것도 하지 않는다(exit 0).
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/Library/Caches/naver-vpn-overlay"
BIN="$STATE/overlay-bin"
PIDFILE="$STATE/pid"

running() { [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; }
# 부분 쓰기를 오버레이가 읽지 않게 임시 파일 → mv
put() { running || exit 0; printf '%s\n' "$2" >"$STATE/.$1.tmp" && mv "$STATE/.$1.tmp" "$STATE/$1"; }

case "${1:-}" in
  start)
    mkdir -p "$STATE"
    if running; then echo '{"ok":true,"started":false}'; exit 0; fi
    if [ ! -x "$BIN" ] || [ "$DIR/overlay.swift" -nt "$BIN" ]; then
      swiftc -O -o "$BIN" "$DIR/overlay.swift" 2>"$STATE/build.log" || { echo "overlay build failed: $STATE/build.log" >&2; exit 1; }
    fi
    : >"$STATE/focus"; echo idle >"$STATE/mode"
    nohup "$BIN" "$STATE" "${2:-$PPID}" "${3:-900}" >/dev/null 2>&1 &
    echo $! >"$PIDFILE"
    echo '{"ok":true,"started":true}'
    ;;
  focus)
    [ $# -ge 5 ] || { echo "usage: overlay.sh focus x y w h [label]" >&2; exit 64; }
    put focus "$2 $3 $4 $5 ${6:-}"
    ;;
  focus-window)
    running || exit 0
    # 대상이 없으면 osascript 생략 — System Events 첫 기동이 ~6초라 OTP 구간을 늦춤
    pgrep -xq "${2:?process}" || pgrep -fq "/$2.app/Contents/MacOS/" || exit 0
    b="$(osascript -e "tell application \"System Events\" to tell process \"${2:?process}\" to get {position, size} of window 1" 2>/dev/null | tr -d ',' || true)"
    [ "$(echo "$b" | wc -w)" -eq 4 ] || exit 0
    put focus "$b ${3:-}"
    ;;
  blur) put focus "" ;;
  mode) put mode "${2:?idle|input}" ;;
  stop)
    if running; then kill "$(cat "$PIDFILE")" 2>/dev/null || true; fi
    rm -f "$PIDFILE"
    ;;
  status) running && echo '{"running":true}' || echo '{"running":false}' ;;
  *) sed -n '2,10p' "$0" >&2; exit 64 ;;
esac
