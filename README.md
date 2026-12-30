# Four Stars for Omarchy

A dark Omarchy theme inspired by Dragon Ball, with amber borders and ivory text on midnight blue. Install the collection in the preview or choose a set of original landscapes. Both editions can live side by side.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/goku-shenron.png">
  <img src="docs/four-stars.gif" alt="Goku faces Shenron above the sea. The Omarchy picker shows night skies and a snowy campfire." width="960">
</picture>

[Português](docs/pt-PT.md) · [Roadmap](ROADMAP.md) · [Screensavers](#screensavers) · [Static cover](docs/goku-shenron.png) · [Landscape preview](docs/selector.png) · [Releases and checksums](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest)

## Install

| Choose your download | Wallpapers | Select in Omarchy |
| --- | --- | --- |
| **[Dragon Ball 4K](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest/download/Four-Stars-Dragon-Ball-4K.zip)** | 25 fixed wallpapers and 5 dynamic sets | Dragon Ball |
| **[Four Stars Omarchy](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest/download/Four-Stars-Omarchy.zip)** | 3 landscapes and the solar lighthouse | Four Stars Omarchy |

Extract the ZIP into a new folder. Open a terminal there and run these commands as your regular Omarchy user. Both installers work offline with Bash, Python 3.11+ and a systemd user session. They keep your current theme and selection.

```bash
bash install.sh --dry-run
bash install.sh
```

1. Press <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>T</kbd> to choose the theme.
2. Press <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>W</kbd> to browse wallpapers. Press <kbd>Enter</kbd> to select one.

For fixed wallpapers alone, use `bash install.sh --base-only` on a fresh installation. Run `bash install.sh` later to add the solar sets.

<details>
<summary>Install from Git</summary>

```bash
git clone --depth 1 https://github.com/fabiocostagomes/four-stars-omarchy.git
cd four-stars-omarchy
bash install.sh --dragon-ball
```

This command uses `curl` to fetch the matching release. It reads only the [30 verified JPEGs](collection/JPEG.sha256) from the ZIP. The code comes from your checkout. To reuse a downloaded ZIP, add `--artwork /path/to/Four-Stars-Dragon-Ball-4K.zip`. For the landscape edition use `bash install.sh` without flags.

</details>

## Dragon Ball

Flying Nimbus, Shenron, Vegeta's Eclipse, Kame House and Mount Paozu follow the local sun. A single timer updates all five thumbnails. Only the selected dynamic wallpaper changes on the desktop. The solar clock works offline. Kame House also has a spring scene that follows the local hemisphere.

The picker starts with **13 fixed choices and 5 dynamic sets**. Related variants stay grouped, and your current fixed selection stays visible. The package contains 30 JPEGs at 3840 × 2160. Kame House at dusk serves as both a fixed image and a solar phase, giving 29 distinct illustrations.

| Command | Result |
| --- | --- |
| `four-stars-update --show-all` | Show all 25 fixed variants alongside the five dynamic entries. |
| `four-stars-update --group` | Group related images again. |
| `four-stars-update --rain-on` | Enable rain for Kame House. |
| `four-stars-update --rain-off` | Return to the offline solar cycle. |

Rain is off by default. Enabling it uses `curl` to send coordinates rounded to one decimal place to [Open-Meteo](https://open-meteo.com/) once per UTC day. If the forecast is unavailable, solar mode continues. To set your location for Dragon Ball, use `~/.config/four-stars/location.json` in the format below and run `systemctl --user start four-stars-kame.service`.

Keep personal additions in `~/.config/omarchy/backgrounds/dragon-ball/` with unique names. See [artwork details](collection/ARTWORK.md).

## Screensavers

The Dragon Ball edition includes four silent Quickshell animations. Open **Four Stars Screensavers** in the app launcher or run `four-stars-saver menu`. Choose **Ver** to preview a scene, **Fixar** to keep a favourite or **Rotação automática** to cycle through all four.

| 1 · Four Stars | 2 · Dragon Radar |
|:---:|:---:|
| ![An amber sphere made of terminal characters](docs/screensavers/four-stars.jpg) | ![A green sweep tracks seven signals](docs/screensavers/dragon-radar.jpg) |
| **3 · Kame House** | **4 · Super Saiyan** |
| ![Moonlight and a warm window reflected in the sea](docs/screensavers/kame-house.jpg) | ![Goku rises as his hair turns gold and rocks float around him](docs/screensavers/super-saiyan.jpg) |

Run `four-stars-saver enable` once to connect **System → Screensaver** and Omarchy's idle launcher to the active Dragon Ball theme. Integration is optional. It adds a marked block to `~/.bash_profile` for the two Bash login commands that Omarchy runs. Other themes keep their own screensaver. Run `four-stars-saver disable` to remove the block. The installer leaves this opt-in to you.

Rotation advances once per launch, after the first frame appears. Each computer remembers its next scene locally. A preview or pinned scene leaves that position unchanged. The Goku transformation repeats every 18 seconds. Move the pointer or press a key to dismiss the overlay.

| Command | Action |
| --- | --- |
| `four-stars-saver status` | Check the mode, integration and next scene. |
| `four-stars-saver preview super-saiyan` | Preview the transformation. |
| `four-stars-saver select kame-house` | Pin a scene. Other choices are `four-stars`, `dragon-radar` and `super-saiyan`. |
| `four-stars-saver select auto` | Resume rotation. |
| `four-stars-saver power auto` | Follow the computer's battery status. Use `eco` or `normal` to override it. |
| `four-stars-saver performance` | Show the last measurement for each of the four scenes. |
| `four-stars-update --compatibility` | Check the current Omarchy integration without starting an animation. |

### Battery and performance

Automatic mode halves the redraw rate while a system battery is discharging. The canvas resolution, animation timing and wallpaper files stay the same. The observer checks power changes every three seconds while a scene is visible. You can also choose an energy policy from the screensaver menu.

After dismissal, each scene keeps one local summary in `~/.local/state/four-stars/performance-*.json`. CPU is the average for the Quickshell process (100% equals one logical core). RAM is peak resident memory. GPU is the sum of that process's DRM engine time in milliseconds per second. Engines can run concurrently. Unavailable counters show as **indisponível**. The report excludes the compositor and observer. A scene closed before a usable sample keeps its previous result. No measurements leave the computer.

### Omarchy updates

The Dragon Ball edition installs `~/.config/omarchy/hooks/post-update.d/four-stars-compat`. With integration enabled, this checks the menu and idle commands, utilities and login profile after an Omarchy update. It verifies Bash command resolution when Dragon Ball is active. The hook reports problems locally and leaves your settings alone. Run `four-stars-update --doctor` for the full check.

The animations require a Wayland session with Omarchy's Quickshell, `omarchy-shell` and `omarchy-menu-select`. They run offline only while visible. Omarchy controls the idle and lock timers. **Stay Awake** and the screensaver toggle still apply to automatic launches. You can start a scene manually from the menu while the session is unlocked. The screensaver provides no authentication.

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

Use `four-stars-update` for Dragon Ball and `four-stars-omarchy-update` for landscapes. Both are in `~/.local/bin` and display messages in Portuguese. From 1.4.1, both updaters use `curl` to check GitHub’s public release API on demand. No GitHub account or CLI is required. Each download must match the release asset’s SHA-256 digest. If the public API is unavailable or rate-limited, use the offline procedure below.

| Dragon Ball | Landscapes | Action |
| --- | --- | --- |
| `four-stars-update --check` | `four-stars-omarchy-update --check` | Check for updates. |
| `four-stars-update` | `four-stars-omarchy-update` | Download, verify SHA-256 and update. |
| `four-stars-update --source` | `four-stars-omarchy-update --source` | Show the release source and ZIP. |
| `four-stars-update --doctor` | `four-stars-omarchy-update --doctor` | Verify the local files, timer and backup. |
| `four-stars-update --performance` | `four-stars-omarchy-update --performance` | Read disk and service metrics, plus scene measurements for Dragon Ball. |
| `four-stars-update --rollback` | `four-stars-omarchy-update --rollback` | Restore the previous managed version offline. |

Dragon Ball updates use **Four-Stars-Local.zip** to keep installed JPEGs in place. The full ZIP is for a new installation or restoring missing images. The updater keeps one previous version in `~/.local/state/four-stars/previous.zip` or `~/.local/state/four-stars-omarchy/previous.zip`. Edited files are protected. To remove the solar add-on, select a fixed image and run `bash omarchy/uninstall.sh` from that edition's extracted ZIP.

<details>
<summary>Offline update or migration from Dragon Ball 1.1.0–1.4.0 without GitHub CLI</summary>

Download `Four-Stars-Local.zip` and `SHA256SUMS.txt` from the [same release](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest). Run the following in their folder.

```bash
four-stars-update --offline ./Four-Stars-Local.zip "$(awk '$2 == "Four-Stars-Local.zip" {print $1}' SHA256SUMS.txt)"
four-stars-update --source
four-stars-update --doctor
```

A rollback to 1.1.0 also restores its previous updater. Keep the verified ZIP for an offline reinstall.

</details>

## Development

`bash scripts/check.sh` tests both editions in temporary homes and builds the landscape and code update ZIPs in `dist/`. To also reproduce the 4K package, supply a [released Dragon Ball ZIP](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest/download/Four-Stars-Dragon-Ball-4K.zip) or a directory containing the same JPEG paths. Packaging needs Python 3.11+, `zip` and `unzip`.

```bash
bash scripts/check.sh --dragon-ball /path/to/Four-Stars-Dragon-Ball-4K.zip
(cd dist && sha256sum --strict --check SHA256SUMS.txt)
```

[GitHub Actions](https://github.com/fabiocostagomes/four-stars-omarchy/actions/workflows/checks.yml) runs the suite on Python 3.11 and 3.13 for pushes to `main`, version tags, pull requests and releases. Publishing a release also triggers a rebuild and checksum comparison for all three downloads, including the 30 verified JPEGs.

Run `bash scripts/check-screensavers.sh` to test rotation, input and a simulated lock in a private headless Sway session. Add `--installed` to test a copy of the installed renderer. For a scaled display use `SAVER_TEST_MODE=2880x1800 SAVER_TEST_SCALE=2 bash scripts/check-screensavers.sh`. Set `SAVER_TEST_POWER=eco` to exercise the battery policy. Use `SAVER_TEST_RENDERER=gles2` to request hardware rendering on a compatible system. The default software renderer has no per-scene GPU counters. This optional test needs Sway, Quickshell, D-Bus, `jq`, `grim` and `wtype`.

The [MIT license](LICENSE) covers the code, [palette](colors.toml) and [original landscapes](docs/artwork.md). The [Dragon Ball artwork](collection/ARTWORK.md), screensaver illustrations, captures, GIF and cover are excluded. Four Stars is an independent fan project.
