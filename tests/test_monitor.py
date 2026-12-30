import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest

monitor = runpy.run_path(str(Path(__file__).resolve().parents[1] / "omarchy/monitor.py"))


class MonitorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def battery(self, name, **values):
        device = self.root / "supplies" / name
        device.mkdir(parents=True, exist_ok=True)
        for key, text in values.items():
            (device / key).write_text(text + "\n")
        return device

    def test_auto_follows_laptop_battery_only(self):
        def power():
            return monitor["power"](self.root / "supplies", self.root / "policy")

        self.assertEqual(power(), "normal")
        self.battery("keyboard", type="Battery", scope="Device", status="Discharging")
        self.battery("hid-abc", type="Battery", status="Discharging")
        battery = self.battery("BAT0", type="Battery", status="Discharging", present="0")
        self.assertEqual(power(), "normal")
        (battery / "present").write_text("1")
        self.assertEqual(power(), "eco")
        (self.root / "policy").write_text("normal")
        self.assertEqual(power(), "normal")
        (self.root / "policy").write_text("auto")
        self.assertEqual(power(), "eco")
        for status in ("Charging", "Full", "Unknown", "Not charging"):
            self.battery("BAT0", status=status)
            self.assertEqual(power(), "normal")
        (self.root / "policy").write_text("eco")
        self.assertEqual(power(), "eco")

    def test_drm_duplicate_clients_multiple_engines_and_devices(self):
        fd = self.root / "fdinfo"
        fd.mkdir()
        self.assertEqual(monitor["engines"](self.root), {})
        for i, device in enumerate(("0000:01:00.0", "0000:01:00.0", "0000:02:00.0")):
            (fd / str(i)).write_text(
                f"drm-pdev:\t{device}\ndrm-client-id:\t8\ndrm-engine-render:\t{100+i} ns\n"
                "drm-engine-blitter: 7 ns\ndrm-engine-capacity-render: 1\ndrm-resident-vram: 321 KiB\n")
        (fd / "4").write_text("drm-engine-gfx: 18 ns\n")
        self.assertCountEqual(monitor["engines"](self.root).values(), [101, 102, 7, 7])

    def test_per_process_units_and_missing_counters(self):
        ticks = os.sysconf("SC_CLK_TCK")
        start = (8.0, "35", 72, 8096, {"render": 7})
        end = (10.0, "35", 72 + ticks, 8500, {"render": 120000007})
        summary = monitor["summary"]
        data = summary(start, end, {"normal"})
        self.assertEqual(data, dict(gpu_ms_s=60, seconds=2, cpu=50, peak_kib=8500, power="normal"))
        self.assertIsNone(summary(start, (8.01, *end[1:]), {"eco"}))
        self.assertIsNone(summary(start, (10, "new", *end[2:]), {"eco"}))
        for counters in ({}, {"render": 3}, {"render": 17, "copy": 0}):
            partial = summary(start, (*end[:-1], counters), {"normal", "eco"})
            self.assertIsNone(partial["gpu_ms_s"])
            self.assertEqual(partial["power"], "mixed")

    def test_private_summary_never_follows_a_symlink(self):
        private = self.root / "personal"
        private.write_text("unchanged")
        result = self.root / "performance-four-stars.json"
        result.symlink_to(private)
        monitor["save"]("four-stars", {"seconds": 2}, self.root)
        self.assertEqual(private.read_text(), "unchanged")
        self.assertEqual(result.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(result.read_text()), {"seconds": 2})

    def test_proc_sample_uses_only_renderer_counters(self):
        self.assertIsNone(monitor["sample"](self.root))
        (self.root / "stat").write_text("22 (a (b) c) S " + "0 " * 10 + "30 12 " + "0 " * 6 + "100")
        (self.root / "status").write_text("VmRSS: 512 kB\nVmHWM: 8192 kB\n")
        self.assertEqual(monitor["sample"](self.root)[1:], ("100", 42, 8192, {}))
