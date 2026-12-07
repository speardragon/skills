#!/usr/bin/env bash
# Physically click a point given in window-relative points (not screenshot pixels).
# usage: click-rel.sh <x> <y>
set -euo pipefail

APP="NAVER Cloud SSL VPN"
rx="${1:?x}"
ry="${2:?y}"

bounds="$(agent-desktop list-windows --app "$APP" | jq -c '.data[0].bounds')"
[ "$bounds" != "null" ] || { echo "VPN window not found" >&2; exit 1; }

ax="$(jq -n --argjson b "$bounds" --argjson x "$rx" '$b.x + $x | floor')"
ay="$(jq -n --argjson b "$bounds" --argjson y "$ry" '$b.y + $y | floor')"

agent-desktop --headed mouse-click --xy "${ax},${ay}" | jq -c '{ok, point: .data.target.point}'
