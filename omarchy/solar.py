#!/usr/bin/env python3
"""Refresh one opt-in Omarchy wallpaper. Never select a different background."""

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


FRAMES = ("1-dawn.jpg", "2-day.jpg", "3-sunset.jpg",
          "4-dusk.jpg", "5-night.jpg")
WALLPAPER = "4-atlantic-light.jpg"
HOME = Path.home()
CURRENT = HOME / ".local/state/omarchy/current"
TARGET = HOME / ".config/omarchy/backgrounds/four-stars-omarchy" / WALLPAPER
ROOT = Path(__file__).resolve().parent.parent
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SCHEDULE = RUNTIME / "systemd/user/four-stars-omarchy-solar.timer.d/50-four-stars-solar.conf"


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
    for path in (HOME / ".config/four-stars-omarchy/location.json",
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


def phase(elevation, morning):
    if elevation >= 10:
        return FRAMES[1]
    if morning:
        return FRAMES[0] if elevation >= -6 else FRAMES[4]
    if elevation >= -2:
        return FRAMES[2]
    return FRAMES[3] if elevation >= -10 else FRAMES[4]


def transitions(now, coords):
    """Find today's phase changes in UTC, refining each minute crossing to a second."""
    midnight = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    def at(second):
        return phase(*sun(midnight + timedelta(seconds=second), *coords))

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


def schedule(now, coords):
    # The drop-in is the cache. Bind its exact bytes to the day and location,
    # without storing raw coordinates. Bump v1 if the phase rules change.
    day = now.astimezone(timezone.utc).date()
    key = f"v1|{day}|{coords[0]}|{coords[1]}|".encode()

    def header(body):
        # A local cache only needs to catch stale or damaged data.
        return f"# four-stars {zlib.crc32(key + body):08x}".encode()

    if SCHEDULE.is_file():
        stamp, separator, body = SCHEDULE.read_bytes().partition(b"\n")
        if separator and stamp == header(body):
            return

    events = "".join(f"OnCalendar={event:%Y-%m-%d %H:%M:%S} UTC\n"
                     for event in transitions(now, coords))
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
    if (not name.is_file() or name.read_text().strip() != "four-stars-omarchy"
            or not link.is_symlink() or link.resolve() != target):
        return
    token = f"{link.lstat().st_mtime_ns} {target.stat().st_ino} {target.stat().st_mtime_ns}"
    if stamp.exists() and stamp.read_text() == token:
        return
    if call("shell", "selectedBackground") == str(target):
        # A forced local reload bypasses the shell's same-filename pixmap cache.
        call("background", "setInstant", str(target))
        stamp.write_text(token)


def main():
    now = datetime.now(timezone.utc)
    coords = location()
    schedule(now, coords)
    source = ROOT / "solar" / phase(*sun(now, *coords))
    # Serialize selection checks with the same lock as Omarchy's own switcher.
    with (RUNTIME / "omarchy-theme-set.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        publish(source, TARGET)
        refresh(CURRENT, TARGET, RUNTIME / "four-stars-omarchy-solar.applied", ipc)


if __name__ == "__main__":
    main()
