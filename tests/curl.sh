#!/usr/bin/env bash
# No network. Verify the public endpoint, canonical tag, edition and curl constraints.
set -eu
url=${!#}
if [[ $url == - && "$*" == *"--config -"* ]]; then
  grep -q '^url = "https://api.open-meteo.com/'
  echo call >> "$HOME/weather"
  exit 28
fi
printf '%s\n' "$url" >> "$HOME/requests"
[[ $1 == --disable && "$*" == *"--proto =https --proto-redir =https"* ]]
[[ "$*" == *"--max-filesize "* && "$*" != *"Authorization"* ]]
[[ ! -e $HOME/network-failure ]] || exit 22
if [[ $url == https://api.github.com/repos/fabiocostagomes/four-stars-omarchy/releases/latest ]]; then
  cat "$HOME/release.json"
else
  [[ $url == https://github.com/fabiocostagomes/four-stars-omarchy/releases/download/v*/* ]]
  [[ ${@: -3:1} == --output ]]
  cp "$HOME/${url##*/}" "${@: -2:1}"
fi
