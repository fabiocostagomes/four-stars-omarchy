"""Observe a single visible Quickshell process. Exit with its stdin pipe."""

import json
import os
from pathlib import Path
import re
import select
import signal
import sys
import tempfile
import time

POWER = Path.home() / ".config/four-stars/screensaver.power"
STATE = Path.home() / ".local/state/four-stars"
SUPPLIES = Path("/sys/class/power_supply")
TICKS = os.sysconf("SC_CLK_TCK")


def read(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return ""


def power(supplies=SUPPLIES, setting=POWER):
    override = read(setting)
    if override in ("eco", "normal"):
        return override
    # Bluetooth mice and keyboards also appear as discharging batteries.
    for source in supplies.glob("*"):
        if (read(source / "type") == "Battery"
                and read(source / "scope") != "Device"
                and not source.name.startswith(("hid-", "hidpp_"))
                and read(source / "present") != "0"
                and read(source / "status") == "Discharging"):
            return "eco"
    return "normal"


def engines(proc):
    """DRM ns counters by GPU, client and engine. Duplicated fds share a client."""
    counters = {}
    for entry in (proc / "fdinfo").glob("*"):
        text = read(entry)
        if "drm-engine-" not in text:
            continue
        fields = dict(re.findall(r"^(drm-[\w-]+):\s*([^\n]+)$", text, re.M))
        client = fields.get("drm-client-id")
        device = fields.get("drm-pdev") or fields.get("drm-driver")
        if not client or not device:
            continue
        for key, value in fields.items():
            value = re.fullmatch(r"(\d+)\s+ns", value.strip())
            if key.startswith("drm-engine-") and value:
                identity = device, client, key
                counters[identity] = max(counters.get(identity, 0), int(value[1]))
    return counters


def sample(proc):
    # After the parenthesized process name, fields 14/15 give utime/stime
    # and field 22 identifies the same process even if its PID is reused.
    fields = read(proc / "stat").rpartition(") ")[2].split()
    rss = re.search(r"^VmHWM:\s*(\d+)\s+kB", read(proc / "status"), re.M)
    if len(fields) < 20 or not rss:
        return None
    return (time.monotonic(), fields[19], int(fields[11]) + int(fields[12]),
            int(rss[1]), engines(proc))


def summary(start, end, modes):
    elapsed = end[0] - start[0]
    if elapsed < 0.5 or end[1] != start[1] or end[2] < start[2]:
        return None
    # Engine time can exceed 1000 ms per second when engines work in parallel.
    gpu = None
    if start[4] and start[4].keys() == end[4].keys():
        deltas = [end[4][key] - initial for key, initial in start[4].items()]
        if min(deltas) >= 0:
            gpu = round(sum(deltas) / 1e6 / elapsed, 2)
    return dict(seconds=round(elapsed, 2), cpu=round(100 * (end[2] - start[2]) / TICKS / elapsed, 2),
                peak_kib=end[3], gpu_ms_s=gpu, power=next(iter(modes)) if len(modes) == 1 else "mixed")


def save(scene, data, state=STATE):
    if not re.fullmatch(r"[a-z0-9-]+", scene) or state.is_symlink() or not state.is_dir():
        return
    with tempfile.NamedTemporaryFile(dir=state, delete=False, mode="w") as stream:
        pending = Path(stream.name)
        try:
            json.dump(data, stream, allow_nan=False)
            stream.flush()
            pending.replace(state / f"performance-{scene}.json")
        finally:
            pending.unlink(missing_ok=True)


class Finished(Exception):
    pass


def stop(*_):
    raise Finished()


def observe(proc, scene):
    # One observer per overlay, shared by every display. No input events,
    # credentials, or data about other processes are collected.
    current = power()
    print(current, flush=True)
    modes = {current}
    first = last = sample(proc)
    signal.signal(signal.SIGTERM, stop)
    try:
        while True:
            if select.select([sys.stdin], [], [], 0.75 if first is last else 3)[0]:
                break
            mode = power()
            if mode != current:
                current = mode
                modes.add(mode)
                print(mode, flush=True)
            point = sample(proc)
            if point:
                if not first:
                    first = point
                last = point
            elif not proc.exists():
                break
    except (Finished, BrokenPipeError):
        pass
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        # One atomic write on dismissal. If the renderer is already gone,
        # retain the last complete interval, never manufacture a zero.
        end = sample(proc) or last
        if first and end and (data := summary(first, end, modes)):
            save(scene, data)


if __name__ == "__main__":
    if sys.argv[1:] == ["--power"]:
        print(power())
        sys.exit(0)
    pid, name = sys.argv[1:]
    if pid.isdecimal() and int(pid) == os.getppid():
        observe(Path("/proc") / pid, name)
