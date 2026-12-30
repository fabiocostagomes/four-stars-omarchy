# Four Stars for Omarchy

A Dragon Ball-inspired dark theme for Omarchy. Four Stars pairs midnight blue with ivory text, amber borders and a wallpaper picker that follows the sun.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/goku-shenron.png">
  <img src="docs/four-stars.gif" alt="Goku faces Shenron above the sea. The Omarchy picker shows night skies and a snowy campfire." width="960">
</picture>

[Português](docs/pt-PT.md) · [Static cover](docs/goku-shenron.png) · [Bundled wallpaper picker](docs/selector.png) · [Download](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest)

The preview shows a personal collection. **The download includes three original landscapes and Atlantic Light**, a lighthouse with five solar phases. The full-resolution Dragon Ball wallpapers stay private.

## Install

On Omarchy, run these commands as your normal user. The installer uses Bash, Python 3.11+ and your systemd user session. It keeps your current theme and wallpaper selected.

```bash
git clone --depth 1 https://github.com/fabiocostagomes/four-stars-omarchy.git
cd four-stars-omarchy
bash install.sh --dry-run
bash install.sh
```

1. Press <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>T</kbd> and select **Four Stars Omarchy**.
2. Press <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>W</kbd>. Use the arrow keys to browse and <kbd>Enter</kbd> to choose. The lighthouse is the solar wallpaper.

For the three fixed wallpapers and the updater alone, use `bash install.sh --base-only` for the last command. Run `bash install.sh` later to add the lighthouse. You can also extract `Four-Stars-Omarchy.zip` from the [latest release](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest) and run the installer offline.

## One lighthouse, five skies

[First light](solar/1-dawn.jpg) · [Day](solar/2-day.jpg) · [Sunset](solar/3-sunset.jpg) · [Dusk](solar/4-dusk.jpg) · [Night](solar/5-night.jpg)

The [solar clock](omarchy/solar.py) calculates the sun's elevation locally. A short-lived service updates one entry in the picker at each transition. It changes the desktop only while **Atlantic Light** is selected. Pick any other wallpaper and it stays put.

The timer recalculates the schedule at midnight UTC and on clock or time zone changes. It never requests a wake-up. Actual times and the number of phases vary with latitude and season.

The service reads the first available location from your optional settings, Omarchy's existing weather settings or the system time zone. Lisbon is the fallback. No network request is needed for the solar cycle. To set a location, put a JSON object such as `{"latitude": 51.51, "longitude": -0.13}` in `~/.config/four-stars-omarchy/location.json`, then run `systemctl --user start four-stars-omarchy-solar.service`.

## Fixed wallpapers

| [Alpenglow](backgrounds/1-alpenglow.jpg) | [Ember Dunes](backgrounds/2-ember-dunes.jpg) | [Night River](backgrounds/3-night-river.jpg) |
| :--: | :--: | :--: |
| [![Orange light on an alpine ridge reflected in a lake](docs/alpenglow.jpg)](backgrounds/1-alpenglow.jpg) | [![A pale sun over long copper dunes](docs/ember-dunes.jpg)](backgrounds/2-ember-dunes.jpg) | [![A cabin by a river beneath the northern lights](docs/night-river.jpg)](backgrounds/3-night-river.jpg) |

Keep your own images in `~/.config/omarchy/backgrounds/four-stars-omarchy/`. Reserve `4-atlantic-light.jpg` for the solar service. The [palette](colors.toml) and the bundled backgrounds are installed in `~/.config/omarchy/themes/four-stars-omarchy/`.

## Updates and diagnostics

The installer puts `four-stars-omarchy-update` in `~/.local/bin`. Its messages are in Portuguese. Online updates are manual and use an authenticated GitHub CLI. You can also download the new ZIP, extract it and run `bash install.sh` again. Reselect the theme to refresh an open session after an update.

| Command | What it does |
| --- | --- |
| `four-stars-omarchy-update --source` | Show the repository and package that this installation uses. |
| `four-stars-omarchy-update --check` | Check for a newer stable release. |
| `four-stars-omarchy-update` | Download the release, check its SHA-256 digest and install it. |
| `four-stars-omarchy-update --doctor` | Check local files, the solar timer and any saved backup. |
| `four-stars-omarchy-update --performance` | Read disk usage and the last available service measurements. |
| `four-stars-omarchy-update --rollback` | Restore the previous managed version offline after an upgrade. |

An upgrade saves one backup in `~/.local/state/four-stars-omarchy/previous.zip`. If a managed file was edited, the installer stops before overwriting it. To remove solar mode, select a fixed image and run `bash omarchy/uninstall.sh` from the source or extracted package.

## Updating an existing local collection

If you already have Four Stars 1.1.0 with the `four-stars-update` command, use **Four-Stars-Local.zip**. It updates the code in place and uses the artwork, palette, grouping and solar settings already on your computer. For a fresh installation, use **Four-Stars-Omarchy.zip** instead.

For the first switch to this repository, download `Four-Stars-Local.zip` and `SHA256SUMS.txt` from the [same release](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest). In the folder containing both files, run the following commands.

```bash
four-stars-update --offline ./Four-Stars-Local.zip "$(awk '$2 == "Four-Stars-Local.zip" {print $1}' SHA256SUMS.txt)"
four-stars-update --source
four-stars-update --doctor
```

For later releases use `four-stars-update --check` to check and `four-stars-update` to install. Both editions use this repository. Rolling back to 1.1.0 also restores its previous updater. Keep the verified ZIP for an offline reinstall.

The local collection supports `--group` and `--show-all`. Only `four-stars-update --rain-on` enables a daily Open-Meteo request with coordinates rounded to one decimal place. Use `four-stars-update --rain-off` to disable it. If the forecast is unavailable, the wallpaper follows the local solar cycle.

## Development

Run the local checks with Python 3.11+, `zip` and `unzip`. The script checks shell syntax, runs the test suite in temporary home directories and builds both ZIPs and `SHA256SUMS.txt` in `dist/`. The installer tests simulate the systemd and GitHub commands.

```bash
bash scripts/check.sh
```

The [artwork notes](docs/artwork.md) describe the eight bundled illustrations and the preview. The [MIT license](LICENSE) covers the code, palette and original landscapes. The Dragon Ball preview GIF and cover are excluded. Four Stars is an independent fan project.
