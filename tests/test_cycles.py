from datetime import datetime, timedelta, timezone
import importlib.util
import json
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from omarchy import installer, solar


class CyclesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        script = self.root / "omarchy/kame.py"
        script.parent.mkdir()
        shutil.copyfile(solar.__file__, script)
        spec = importlib.util.spec_from_file_location("local_solar", script)
        self.service = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.service)
        self.assertTrue(self.service.LOCAL)
        self.service.HOME = self.root
        self.now = datetime(2026, 4, 17, 12, 45, tzinfo=timezone.utc)
        self.day = int(self.now.replace(hour=0, minute=0).timestamp())
        self.h = self.day + 12 * 3600
        self.coords = (40.1234, -3.6789)
        self.cache = self.root / ".local/state/four-stars/rain.json"
        files = [f"dragon-ball/backgrounds/{i}-picture.jpg" for i in installer.GROUPED]
        (self.root / ".theme-installed").write_text(json.dumps({"files": files, "hidden": files}))

    def test_all_phases_including_solar_noon(self):
        day = self.now.replace(month=1)
        stages = [(1, True), (25, True), (25, False), (1, False), (-5, False), (-15, False)]
        expected = [(18, 3, 23, 24), (1, 3, 23, 24), (1, 3, 23, 25),
                    (1, 20, 6, 25), (19, 20, 6, 26), (19, 3, 6, 26)]
        for position, ids in zip(stages, expected, strict=True):
            with patch.object(self.service, "sun", return_value=position):
                scenes = self.service.sources(day, self.coords, installer.CYCLES, [])
                self.assertEqual(scenes.pop(self.service.TARGET).name, self.service.phase(*position))
                self.assertEqual([p.name for p in scenes.values()], [f"{i}-picture.jpg" for i in ids])
                self.assertTrue(all(p.parent == self.root / "variants" for p in scenes.values()))

    def test_rain_has_priority_then_spring_by_hemisphere_then_sun(self):
        def frame(month=4, lat=38, wet=()):
            return self.service.sources(self.now.replace(month=month), (lat, 0), installer.CYCLES, wet)[self.service.TARGET].name
        self.assertEqual(frame(wet=[self.h]), "22-picture.jpg")
        self.assertEqual(frame(wet=[self.h - 3600]), "21-picture.jpg")
        self.assertEqual(frame(lat=-38), "2-meio-dia.jpg")
        self.assertEqual(frame(lat=-38, month=10), "21-picture.jpg")
        self.assertEqual(frame(month=10), "2-meio-dia.jpg")
        night = self.now.replace(hour=0)
        self.assertEqual(self.service.sources(night, self.coords, installer.CYCLES, [])[self.service.TARGET].name, "5-noite.jpg")
        self.assertEqual(len(self.service.sources(self.now, self.coords, {}, [])), 1)

    def test_rain_data_rounded_coordinates_and_one_request_per_day(self):
        response = {"hourly": {"time": [self.day, self.h, self.h+3600, self.h+7200, self.h+10800],
                               "rain": [1, 0, 0.3, 0, None], "showers": [1, 0, 0, 2, None]}}
        with patch("subprocess.run") as request:
            request.return_value.stdout = json.dumps(response)
            for offset in range(10):
                self.assertEqual(self.service.forecast(self.now + timedelta(hours=offset), self.coords),
                                 [self.h, self.h + 3600])
            self.assertEqual(self.service.forecast(self.now, (39.0, -9.0)), [])
            request.assert_called_once()
            self.assertIn("latitude=40.1&longitude=-3.7&", request.call_args.kwargs["input"])
            self.assertNotIn("40.1234", str(request.call_args))
            self.assertNotIn("40.1", self.cache.read_text())
            self.assertEqual(self.cache.stat().st_mode & 0o777, 0o600)
            self.assertEqual(self.service.forecast(self.now + timedelta(days=1), self.coords), [])
            self.assertEqual(request.call_count, 2)

    def test_failed_or_malformed_forecast_never_retries_that_day(self):
        with patch("subprocess.run") as request:
            for i, bad in enumerate((subprocess.TimeoutExpired("curl", 8), OSError(), "{}", "bad json")):
                now = self.now + timedelta(days=i)
                request.side_effect = None if isinstance(bad, str) else bad
                request.return_value.stdout = bad
                for _ in range(3):
                    self.assertEqual(self.service.forecast(now, self.coords), [])
                self.assertEqual(request.call_count, i + 1)

    def test_missing_forecast_is_distinct_from_a_dry_day(self):
        response = {"hourly": {"time": [self.h], "rain": [None], "showers": [None]}}
        with self.assertRaises(ValueError):
            self.service.rain_hours(response, self.day)
        response["hourly"]["rain"] = [0]
        self.assertEqual(self.service.rain_hours(response, self.day), [])

    def test_one_timer_adds_only_edges_of_rainy_spells(self):
        path = self.root / "schedule"
        with patch.object(self.service, "SCHEDULE", path), patch("subprocess.run") as reload:
            wet = [self.h, self.h + 3600]
            self.service.schedule(self.now, self.coords, wet)
            self.service.schedule(self.now, self.coords, wet)
            reload.assert_called_once()
            lines = path.read_text()
            self.assertIn("12:00:00 UTC", lines)
            self.assertNotIn("13:00:00 UTC", lines)
            self.assertIn("14:00:00 UTC", lines)
            self.service.schedule(self.now, self.coords, [])
            self.assertNotIn("14:00:00 UTC", path.read_text())
            self.assertEqual(reload.call_count, 2)
            self.assertEqual(lines.count("OnCalendar="), 8)
