#!/usr/bin/env python3
"""Refresh stable Omarchy wallpaper paths. Never select a different background."""

import calendar
from datetime import datetime, timedelta, timezone
import fcntl
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zlib


# Both archives ship this file. Keep the existing local service's path so
# upgrades and offline rollback never have to rename or enable a second unit.
LOCAL = Path(__file__).name == "kame.py"
APP = "four-stars" if LOCAL else "four-stars-omarchy"
SLUG = "dragon-ball" if LOCAL else "four-stars-omarchy"
UNIT = "four-stars-kame" if LOCAL else "four-stars-omarchy-solar"
FRAME_DIR = "kame-house" if LOCAL else "solar"
FRAMES = (("1-amanhecer.jpg", "2-meio-dia.jpg", "3-por-do-sol.jpg", "4-crepusculo.jpg", "5-noite.jpg")
          if LOCAL else ("1-dawn.jpg", "2-day.jpg", "3-sunset.jpg", "4-dusk.jpg", "5-night.jpg"))
WALLPAPER = "10-kame-house-dinamica.jpg" if LOCAL else "4-atlantic-light.jpg"
HOME = Path.home()
CURRENT = HOME / ".local/state/omarchy/current"
TARGET = HOME / ".config/omarchy/backgrounds" / SLUG / WALLPAPER
ROOT = Path(__file__).resolve().parent.parent
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SCHEDULE = RUNTIME / "systemd/user" / (UNIT + ".timer.d") / "50-four-stars-solar.conf"


def degrees(value, digits):
    """Signed DDMM[SS] or DDDMM[SS] from the system zone table."""
    whole = int(value[1:digits+1])
    minutes = int(value[digits+1:digits+3])
    seconds = int(value[digits+3:] or 0)
    return (whole + minutes / 60 + seconds / 3600) * (-1 if value[0] == "-" else 1)


def zone_location(zone, table):
    for line in table.splitlines():
        if line.startswith("#"):
            continue
        columns = line.split("\t")
        if len(columns) >= 3 and columns[2] == zone:
            match = re.fullmatch(r"([+-]\d{4}(?:\d{2})?)([+-]\d{5}(?:\d{2})?)", columns[1])
            if match:
                return degrees(match[1], 2), degrees(match[2], 3)
    return None


def location():
    # No GPS, IP lookup or network dependency. Do not log coordinates.
    for path in (HOME / ".config" / APP / "location.json",
                 HOME / ".local/state/omarchy/settings/weather.json"):
        try:
            data = json.loads(path.read_text())
            lat, lon = float(data["latitude"]), float(data["longitude"])
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return lat, lon
        except (OSError, KeyError, TypeError, ValueError):
            continue
    try:
        zones = Path("/usr/share/zoneinfo")
        zone = str(Path("/etc/localtime").resolve().relative_to(zones))
        coords = zone_location(zone, (zones / "zone.tab").read_text())
        if coords:
            return coords
    except (OSError, ValueError):
        pass
    return 38.72, -9.14  # Lisbon if even the zone table is unavailable.


def sun(now, latitude, longitude):
    """Approximate geometric elevation and morning flag, using NOAA solar equations."""
    utc = now.astimezone(timezone.utc)
    minutes = utc.hour * 60 + utc.minute + utc.second / 60
    year = 366 if calendar.isleap(utc.year) else 365
    angle = math.tau / year * (utc.timetuple().tm_yday - 1 + (minutes - 720) / 1440)
    sin, cos = math.sin, math.cos
    correction = 229.18 * (0.000075 + 0.001868 * cos(angle) - 0.032077 * sin(angle)
                            - 0.014615 * cos(2 * angle) - 0.040849 * sin(2 * angle))
    decl = (0.006918 - 0.399912 * cos(angle) + 0.070257 * sin(angle)
            - 0.006758 * cos(2 * angle) + 0.000907 * sin(2 * angle)
            - 0.002697 * cos(3 * angle) + 0.00148 * sin(3 * angle))
    hour = math.radians(((minutes + correction + 4 * longitude) % 1440) / 4 - 180)
    lat = math.radians(latitude)
    vertical = sin(lat) * sin(decl) + cos(lat) * cos(decl) * cos(hour)
    return math.degrees(math.asin(max(-1, min(1, vertical)))), hour < 0


def slot(elevation, morning):
    """Dawn, morning, afternoon, sunset, twilight and night."""
    if elevation >= 10:
        return 1 if morning else 2
    if morning:
        return 0 if elevation >= -6 else 5
    if elevation >= -2:
        return 3
    return 4 if elevation >= -10 else 5


SOLAR_FRAME = (0, 1, 1, 2, 3, 4)


def phase(elevation, morning):
    return FRAMES[SOLAR_FRAME[slot(elevation, morning)]]


def transitions(now, coords):
    """Find today's phase changes in UTC, refining each minute crossing to a second."""
    midnight = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    def at(second):
        elevation, morning = sun(midnight + timedelta(seconds=second), *coords)
        return slot(elevation, morning) if LOCAL else phase(elevation, morning)

    previous = at(0)
    for end in range(60, 86401, 60):
        current = at(end)
        if current == previous:
            continue
        left, right = end - 60, end
        while right - left > 1:
            middle = (left + right) // 2
            if at(middle) == previous:
                left = middle
            else:
                right = middle
        if right < 86400:
            yield midnight + timedelta(seconds=right)
        previous = current


def rain_hours(data, start):
    """Open-Meteo's hourly rain and showers cover the hour ending at time."""
    hourly = data["hourly"]
    wet = []
    available = False
    for end, rain, showers in zip(hourly["time"], hourly["rain"], hourly["showers"], strict=True):
        begin = end - 3600
        if start <= begin < start + 86400 and (begin - start) % 3600 == 0:
            amounts = [v for v in (rain, showers) if type(v) in (int, float) and 0 <= v < 1000]
            if amounts:
                available = True
                if any(amounts):
                    wet.append(int(begin))
    if not available:
        raise ValueError("Sem previsão para hoje.")
    return sorted(set(wet))


def forecast(now, coords):
    """Reserve today's one request before I/O, even across restarts or timeouts."""
    day = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = int(day.timestamp())
    query = f"latitude={coords[0]:.1f}&longitude={coords[1]:.1f}"
    key = zlib.crc32(query.encode())
    cache = HOME / ".local/state" / APP / "rain.json"
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(cache, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "r+") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            stream.seek(0)
            try:
                cached = json.loads(stream.read())
                if cached["day"] == start:
                    if cached.get("place") != key or not isinstance(cached.get("wet"), list):
                        return []
                    return [t for t in cached["wet"] if isinstance(t, int)
                            and start <= t < start + 86400 and t % 3600 == 0]
            except (ValueError, KeyError, TypeError):
                pass

            def save(hours):
                stream.seek(0)
                json.dump({"day": start, "place": key, "wet": hours}, stream)
                stream.truncate()
                stream.flush()

            save(None)
            url = ("https://api.open-meteo.com/v1/forecast?" + query
                   + "&hourly=rain,showers&timeformat=unixtime&timezone=GMT&forecast_days=2")
            result = subprocess.run(
                ["curl", "--disable", "--silent", "--fail", "--max-time", "6",
                 "--max-filesize", "65536", "--config", "-"],
                input=f'url = "{url}"\n', capture_output=True, text=True, timeout=8, check=True)
            hours = rain_hours(json.loads(result.stdout), start)
            save(hours)
            return hours
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        return []


def schedule(now, coords, wet=()):
    # The drop-in is the cache. Bind its exact bytes to the day and location,
    # without storing raw coordinates. Include only changes in the rain forecast.
    day = now.astimezone(timezone.utc).date()
    boundaries = set(wet) ^ {t + 3600 for t in wet}
    key = f"v3|{APP}|{day}|{coords[0]}|{coords[1]}|{sorted(boundaries)}|".encode()

    def header(body):
        # A local cache only needs to catch stale or damaged data.
        return f"# four-stars {zlib.crc32(key + body):08x}".encode()

    if SCHEDULE.is_file():
        stamp, separator, body = SCHEDULE.read_bytes().partition(b"\n")
        if separator and stamp == header(body):
            return

    times = set(transitions(now, coords))
    for second in boundaries:
        event = datetime.fromtimestamp(second, timezone.utc)
        if event.date() == day and event.hour:
            times.add(event)  # Midnight is already covered by the timer unit.
    events = "".join(f"OnCalendar={event:%Y-%m-%d %H:%M:%S} UTC\n" for event in sorted(times))
    body = ("[Timer]\n" + events).encode()
    SCHEDULE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=SCHEDULE.parent, delete=False) as tmp:
        pending = Path(tmp.name)
        try:
            tmp.write(header(body) + b"\n" + body)
            tmp.flush()
            pending.replace(SCHEDULE)
        finally:
            pending.unlink(missing_ok=True)
    try:
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        SCHEDULE.unlink(missing_ok=True)
        raise


def publish(source, target):
    # Keep one stable, regular path in the selector. Omarchy resolves symlinks.
    if target.is_symlink():
        raise RuntimeError(f"Unexpected symlink at {target}")
    if target.exists():
        old, new = target.stat(), source.stat()
        if (old.st_size, old.st_mtime_ns) == (new.st_size, new.st_mtime_ns):
            return False
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        shutil.copy2(source, tmp_path)
        tmp_path.replace(target)
    finally:
        tmp_path.unlink(missing_ok=True)
    return True


def ipc(*args):
    omarchy = os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy"
    result = subprocess.run(
        [str(Path(omarchy) / "bin/omarchy-shell"), *args],
        capture_output=True, text=True, timeout=5, check=True,
        env=dict(os.environ, OMARCHY_PATH=omarchy),
    )
    return result.stdout.strip()


def refresh(current, target, stamp, call):
    # Another wallpaper may already be queued while the symlink is still old.
    link = current / "background"
    name = current / "theme.name"
    if (not name.is_file() or name.read_text().strip() != SLUG
            or not link.is_symlink() or link.resolve() != target):
        return
    token = f"{target.name} {link.lstat().st_mtime_ns} {target.stat().st_ino} {target.stat().st_mtime_ns}"
    if stamp.exists() and stamp.read_text() == token:
        return
    if call("shell", "selectedBackground") == str(target):
        # A forced local reload bypasses the shell's same-filename pixmap cache.
        call("background", "setInstant", str(target))
        stamp.write_text(token)


def sources(now, coords, cycles, wet):
    index = slot(*sun(now, *coords))
    house = ROOT / FRAME_DIR / FRAMES[SOLAR_FRAME[index]]
    if not cycles:
        return {TARGET: house}
    base = json.loads((ROOT / ".theme-installed").read_text())
    hidden = set(base.get("hidden", []))
    images = {}
    for name in base["files"]:
        match = re.fullmatch(r"dragon-ball/backgrounds/([0-9]+)-[^/\n]+\.jpg", name)
        if match:
            folder = ROOT / "variants" if name in hidden else HOME / ".config/omarchy/themes" / SLUG / "backgrounds"
            images[int(match[1])] = folder / Path(name).name
    spring = (3, 4, 5) if coords[0] >= 0 else (9, 10, 11)
    if int(now.timestamp()) // 3600 * 3600 in wet:
        house = images[22]
    elif index in (1, 2) and now.astimezone().month in spring:
        house = images[21]
    result = {TARGET: house}
    for name, sequence in cycles.items():
        if not re.fullmatch(r"[0-9]+-[a-z-]+-dinamic[ao]\.jpg", name) or name == TARGET.name:
            raise ValueError("Nome inválido para o fundo dinâmico.")
        result[TARGET.parent / name] = images[sequence[index]]
    return result


def main():
    now = datetime.now(timezone.utc)
    coords = location()
    marker = ROOT / ".kame-installed"
    state = json.loads(marker.read_text()) if LOCAL and marker.is_file() else {}
    cycles = state.get("cycles", {})
    setting = HOME / ".config" / APP / "rain.enabled"
    wet = []
    if cycles and not setting.is_symlink() and setting.is_file() and setting.read_bytes() == b"open-meteo\n":
        wet = forecast(now, coords)
    schedule(now, coords, wet)
    # Serialize selection checks with the same lock as Omarchy's own switcher.
    with (RUNTIME / "omarchy-theme-set.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for target, source in sources(now, coords, cycles, wet).items():
            publish(source, target)
            refresh(CURRENT, target, RUNTIME / (UNIT + ".applied"), ipc)


if __name__ == "__main__":
    main()
