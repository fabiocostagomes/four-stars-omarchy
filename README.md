# Four Stars for Omarchy

A dark theme with ivory text, amber window borders and four landscapes. Pick a mountain lake, desert dunes or a river under the aurora. Choose **Atlantic Light** to watch the sky over a lighthouse change with your local sun.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/selector.png">
  <img src="docs/four-stars.gif" alt="The Omarchy wallpaper picker moves from orange dunes to a forest river and a lighthouse. The coast changes from dusk to night, dawn, day and sunset." width="960">
</picture>

[Português](docs/pt-PT.md) · [Still image](docs/selector.png) · [Download](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest) · [MIT license](LICENSE)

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

The timer recalculates the schedule at midnight UTC and on clock or time zone changes. It never requests a wake-up. The sequence in the preview is sped up. Actual times and the number of phases vary with latitude and season.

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
| `four-stars-omarchy-update --check` | Check for a newer stable release. |
| `four-stars-omarchy-update` | Download the release, check its SHA-256 digest and install it. |
| `four-stars-omarchy-update --doctor` | Check local files, the solar timer and any saved backup. |
| `four-stars-omarchy-update --performance` | Read disk usage and the last available service measurements. |
| `four-stars-omarchy-update --rollback` | Restore the previous managed version offline after an upgrade. |

An upgrade saves one backup in `~/.local/state/four-stars-omarchy/previous.zip`. If a managed file was edited, the installer stops before overwriting it. To remove solar mode, select a fixed image and run `bash omarchy/uninstall.sh` from the source or extracted package.

## Development

Run the local checks with Python 3.11+, `zip` and `unzip`. The script checks shell syntax, runs the test suite in temporary home directories and builds a verified installation archive in `dist/`. The installer tests simulate the systemd and GitHub commands.

```bash
bash scripts/check.sh
```

The [artwork notes](docs/artwork.md) include the ImageGen prompts and export settings. The preview uses the Omarchy picker in an isolated session. This independent project is available under the [MIT license](LICENSE).
