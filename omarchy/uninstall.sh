#!/usr/bin/env bash
set -euo pipefail
base="$HOME/.local/share/four-stars-omarchy"
units="$HOME/.config/systemd/user"
current="$HOME/.local/state/omarchy/current/background"
target="$HOME/.config/omarchy/backgrounds/four-stars-omarchy/4-atlantic-light.jpg"
unit=four-stars-omarchy-solar
[[ -f $base/.solar-installed ]] || { echo "O complemento não está instalado."; exit 0; }
if [[ $(readlink -f "$current" || :) == "$target" ]]; then
  echo "Escolhe outro fundo com Super + Ctrl + W antes de remover o complemento." >&2
  exit 1
fi
systemctl --user disable --now "$unit.timer"
systemctl --user stop "$unit.service"
rm -f -- "$units/$unit.service" "$units/$unit.timer"
schedule_dir="${XDG_RUNTIME_DIR:-/run/user/$UID}/systemd/user/$unit.timer.d"
rm -f -- "$schedule_dir/50-four-stars-solar.conf"
rmdir -- "$schedule_dir" 2>/dev/null || true
systemctl --user daemon-reload
rm -f -- "$target" "$base/omarchy/solar.py" "$base/.solar-installed"
rm -f -- "$base"/solar/{1-dawn,2-day,3-sunset,4-dusk,5-night}.jpg
rm -f -- "${XDG_RUNTIME_DIR:-/run/user/$UID}/four-stars-omarchy-solar.applied"
rmdir -- "$base/omarchy" "$base/solar" "$base" 2>/dev/null || true
echo "Complemento removido. Os fundos fixos mantêm-se disponíveis."
