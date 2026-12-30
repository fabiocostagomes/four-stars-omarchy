#!/usr/bin/env bash
# Optional rendering test. All input, screenshots and state belong to a
# private headless compositor, including when testing an installed copy.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
saver="$root/omarchy/saver.py"
data="$root/omarchy"
if [[ $# == 1 && $1 == --installed ]]; then
  saver="$HOME/.local/bin/four-stars-saver"
  data="$HOME/.local/share/four-stars/omarchy"
elif (( $# )); then
  echo "Usage: bash scripts/check-screensavers.sh [--installed]" >&2
  exit 2
fi
export PATH=/usr/bin:/bin
for tool in dbus-run-session grim jq python3 qs sway swaymsg timeout wtype; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done

mode=${SAVER_TEST_MODE:-1280x720}
scale=${SAVER_TEST_SCALE:-1}
power=${SAVER_TEST_POWER:-auto}
renderer=${SAVER_TEST_RENDERER:-pixman}
case "$renderer" in
  pixman) backend=software ;;
  gles2) backend=opengl ;;
  *) echo "Invalid test renderer" >&2; exit 2 ;;
esac
[[ $power =~ ^(auto|eco|normal)$ ]] || { echo "Invalid test policy" >&2; exit 2; }
[[ $scale =~ ^[1-3](\.[0-9]+)?$ ]] || { echo "Invalid scale" >&2; exit 2; }
[[ $mode =~ ^[0-9]+x[0-9]+$ ]] || { echo "Expected WIDTHxHEIGHT" >&2; exit 2; }
runtime=$(mktemp -d /tmp/qs-XXXXXXXX)
unset WAYLAND_DISPLAY WAYLAND_SOCKET SWAYSOCK DISPLAY I3SOCK HYPRLAND_INSTANCE_SIGNATURE DBUS_SESSION_BUS_ADDRESS
cleanup() {
  local code=$?
  if [[ -n ${sway_pid:-} ]]; then
    kill "$sway_pid" 2>/dev/null || true
    wait "$sway_pid" 2>/dev/null || true
  fi
  if (( code )); then
    tail -n 20 "$runtime"/*.log >&2 || true
  fi
  rm -rf -- "$runtime"
}
trap cleanup EXIT

export XDG_RUNTIME_DIR="$runtime" HOME="$runtime/home" XDG_CONFIG_HOME="$runtime/home/.config"
export XDG_CURRENT_DESKTOP=sway XDG_SESSION_TYPE=wayland QT_NO_XDG_DESKTOP_PORTAL=1
mkdir -p "$XDG_CONFIG_HOME/xdg-desktop-portal"
printf '[preferred]\ndefault=none\n' > "$XDG_CONFIG_HOME/xdg-desktop-portal/sway-portals.conf"
bin="$HOME/.local/bin"
copy="$HOME/.local/share/four-stars/omarchy"
mkdir -p "$bin" "$copy/screensaver" "$HOME/.local/state/omarchy/current"
install -m 755 "$saver" "$bin/four-stars-saver"
cp "$data"/{installer.py,monitor.py} "$copy/"
cp "$data"/screensaver/{Scenes.js,shell.qml} "$copy/screensaver/"
printf 'dragon-ball\n' > "$HOME/.local/state/omarchy/current/theme.name"
printf 'export PATH="$HOME/.local/bin:$PATH"\n' > "$HOME/.bash_profile"
printf '%s\n' '#!/bin/bash' 'if [[ -f "$HOME/locked" ]]; then echo true; else echo false; fi' > "$bin/omarchy-shell"
chmod 755 "$bin/omarchy-shell"

printf 'output * mode %s\noutput * scale %s\nxwayland disable\n' "$mode" "$scale" > "$runtime/sway.conf"
env -i HOME="$HOME" PATH="$PATH" XDG_RUNTIME_DIR="$runtime" XDG_CONFIG_HOME="$XDG_CONFIG_HOME" \
  XDG_CURRENT_DESKTOP=sway QT_NO_XDG_DESKTOP_PORTAL=1 WLR_BACKENDS=headless \
  WLR_HEADLESS_OUTPUTS=1 WLR_LIBINPUT_NO_DEVICES=1 \
  WLR_RENDERER="$renderer" sway -c "$runtime/sway.conf" >"$runtime/sway.log" 2>&1 &
sway_pid=$!
deadline=$((SECONDS + 8))
while (( SECONDS < deadline )); do
  kill -0 "$sway_pid" || exit 1
  for sock in "$runtime"/sway-ipc.*.sock; do
    if [[ -S $sock ]] && timeout 1s swaymsg -s "$sock" -t get_outputs 2>/dev/null | jq -e '.[0].active' >/dev/null; then
      export SWAYSOCK="$sock"
      break 2
    fi
  done
  sleep .05
done
for display in "$runtime"/wayland-*; do
  if [[ -S $display ]]; then export WAYLAND_DISPLAY="${display##*/}"; break; fi
done
[[ -n ${SWAYSOCK:-} && -n ${WAYLAND_DISPLAY:-} ]] || { echo "Sway did not start" >&2; exit 1; }
kill -0 "$sway_pid"
timeout 1s swaymsg -s "$SWAYSOCK" -t get_outputs >/dev/null

env -i HOME="$HOME" PATH="$bin:$PATH" LANG=C.UTF-8 XDG_RUNTIME_DIR="$runtime" \
  XDG_CONFIG_HOME="$XDG_CONFIG_HOME" XDG_CURRENT_DESKTOP=sway XDG_SESSION_TYPE=wayland \
  QT_NO_XDG_DESKTOP_PORTAL=1 QT_QPA_PLATFORM=wayland QT_QUICK_BACKEND="$backend" SAVER_TEST_POWER="$power" \
  WAYLAND_DISPLAY="$WAYLAND_DISPLAY" SWAYSOCK="$SWAYSOCK" \
  dbus-run-session -- bash -euo pipefail 2>"$runtime/session.log" <<'SESSION'
cd "$XDG_RUNTIME_DIR"
trap 'if [[ -n ${pid:-} ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi' EXIT
cp "$HOME/.bash_profile" original
four-stars-saver enable
four-stars-saver power "$SAVER_TEST_POWER"
[[ $(bash -lc 'type -p omarchy-launch-screensaver') == "$HOME/.local/bin/four-stars-saver" ]]
pointer="$HOME/.local/state/four-stars/screensaver.next"
n=0
for next in dragon-radar kame-house super-saiyan four-stars; do
  n=$((n + 1))
  if (( n == 1 )); then
    bash -lc '[[ $(omarchy-shell lock isLocked 2>/dev/null) == "true" ]] || omarchy-launch-screensaver' >"scene-$n.log" 2>&1 &
  else
    bash -lc 'omarchy-launch-screensaver force' >"scene-$n.log" 2>&1 &
  fi
  pid=$!
  deadline=$((SECONDS + 10))
  until [[ -f $pointer && $(<"$pointer") == "$next" ]]; do
    kill -0 "$pid" && (( SECONDS < deadline )) || exit 1
    sleep .05
  done
  sleep .35
  timeout 4s grim -s 0.5 -t ppm before.ppm
  if (( n == 4 )); then sleep 5.6; else sleep 1; fi
  timeout 4s grim -s 0.5 -t ppm after.ppm
  if (( n == 1 )); then
    # Motion alone misses a cropped static layer on a scaled display.
    # Check that all four quadrants of the sphere contain warm pixels.
    python3 -I - <<'PY'
with open("after.ppm", "rb") as f:
    assert f.readline().strip() == b"P6"
    w, h = map(int, f.readline().split())
    assert f.readline().strip() == b"255"
    rgb = f.read()
for dx in (-1, 1):
    for dy in (-1, 1):
        red = 0
        for i in range(7, 16):
            for j in range(7, 16):
                x = w // 2 + dx * (h * i // 100)
                y = h // 2 + dy * (h * j // 100)
                red += rgb[3 * (w * y + x)]
        if red < 81 * 90:
            raise SystemExit("Incorrect sphere position or display scale")
PY
  fi
  if cmp -s before.ppm after.ppm; then echo "Frozen scene $n" >&2; exit 1; fi
  case "$n" in
    1|4) timeout 2s wtype -s 60 -k space ;;
    2) timeout 2s swaymsg -s "$SWAYSOCK" 'seat seat0 cursor move 120 50' >/dev/null ;;
    3) touch "$HOME/locked" ;;
  esac
  deadline=$((SECONDS + 5))
  while kill -0 "$pid" 2>/dev/null; do
    (( SECONDS < deadline )) || { echo "Scene $n did not exit" >&2; exit 1; }
    sleep .05
  done
  wait "$pid"
  unset pid
  rm -f "$HOME/locked"
  echo "Scene $n animated and dismissed · next $next"
done
four-stars-saver performance | tee performance.log
[[ $(grep -c ' · GPU ' performance.log) == 4 ]]
if [[ $SAVER_TEST_POWER != auto ]]; then
  label=normal
  if [[ $SAVER_TEST_POWER == eco ]]; then label=económico; fi
  [[ $(grep -c " · $label · " performance.log) == 4 ]]
fi
four-stars-saver disable
cmp original "$HOME/.bash_profile"
SESSION
