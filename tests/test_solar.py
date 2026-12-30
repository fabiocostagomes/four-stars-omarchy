import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from omarchy import solar


class SunTests(unittest.TestCase):
    def test_warm_schedule_skips_scan_and_rebuilds_invalid_cache(self):
        now = datetime(2026, 6, 21, 10, tzinfo=timezone.utc)
        coords = (38.72, -9.14)
        with tempfile.TemporaryDirectory() as root, patch("subprocess.run") as reload:
            path = Path(root) / "timer.conf"
            with patch.object(solar, "SCHEDULE", path), patch.object(solar, "sun", wraps=solar.sun) as sun:
                solar.schedule(now, coords)
                self.assertLess(sun.call_count, 1600)
                self.assertEqual(len([s for s in path.read_text().splitlines() if s.startswith("OnCalendar=")]), 5)
                original = path.read_bytes()
                inode = path.stat().st_ino
                self.assertNotIn(b"38.72", original)
                self.assertNotIn(b"-9.14", original)
                sun.reset_mock()
                for event in (now + timedelta(hours=h) for h in range(1, 13)):
                    solar.schedule(event, coords)
                sun.assert_not_called()
                reload.assert_called_once()
                self.assertEqual(inode, path.stat().st_ino)
                for damaged in (original[:-20], b"\xff", b"[Timer]\n"):
                    path.write_bytes(damaged)
                    solar.schedule(now, coords)
                    self.assertEqual(path.read_bytes(), original)
                self.assertEqual(reload.call_count, 4)

    def test_cache_survives_resume_but_the_phase_tracks_current_time(self):
        now = datetime(2026, 6, 21, 1, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as root, patch("subprocess.run") as reload:
            runtime = Path(root)
            target = runtime / solar.WALLPAPER
            with (patch.object(solar, "SCHEDULE", runtime / "schedule.conf"),
                  patch.object(solar, "RUNTIME", runtime), patch.object(solar, "CURRENT", runtime),
                  patch.object(solar, "TARGET", target), patch.object(solar, "datetime") as clock,
                  patch.object(solar, "location", return_value=(38.72, -9.14))):
                clock.now.return_value = now
                solar.main()
                self.assertEqual(target.read_bytes(), (solar.ROOT / "solar/5-night.jpg").read_bytes())
                clock.now.return_value = now + timedelta(hours=12)
                with patch.object(solar, "sun", wraps=solar.sun) as sun:
                    solar.main()
                    sun.assert_called_once()
                self.assertEqual(target.read_bytes(), (solar.ROOT / "solar/2-day.jpg").read_bytes())
                reload.assert_called_once()

    def test_daily_schedule_exact_crossings_and_polar_night(self):
        coords = (38.72, -9.14)
        for month in (1, 3, 6, 9, 12):
            now = datetime(2026, month, 21, 14, tzinfo=timezone.utc)
            events = list(solar.transitions(now, coords))
            self.assertEqual(len(events), 5)
            self.assertEqual(events, sorted(events))
            for event in events:
                self.assertEqual(event.date(), now.date())
                self.assertNotEqual(solar.phase(*solar.sun(event - timedelta(seconds=1), *coords)),
                                    solar.phase(*solar.sun(event, *coords)))
            self.assertEqual(events, list(solar.transitions(now.astimezone(timezone(timedelta(hours=11))), coords)))
        self.assertEqual(list(solar.transitions(now, (89, 15))), [])

    def test_runtime_schedule_reloads_only_when_needed(self):
        now = datetime(2026, 6, 21, 5, tzinfo=timezone.utc)
        coords = (38.72, -9.14)
        with tempfile.TemporaryDirectory() as root, patch("subprocess.run") as run:
            path = Path(root) / "schedule.conf"
            with patch.object(solar, "SCHEDULE", path):
                solar.schedule(now, coords)
                self.assertEqual(path.read_text().count("OnCalendar="), 5)
                solar.schedule(now + timedelta(hours=12), coords)
                run.assert_called_once()
                solar.schedule(now + timedelta(days=1), coords)
                self.assertEqual(run.call_count, 2)
                solar.schedule(now + timedelta(days=1), (32, -16))
                self.assertEqual(run.call_count, 3)

    def test_solar_day(self):
        for month in (1, 3, 6, 9, 12):
            with self.subTest(month=month):
                start = datetime(2026, month, 21, tzinfo=timezone.utc)
                changes = []
                for minute in range(0, 1440, 5):
                    now = start + timedelta(minutes=minute)
                    new = solar.phase(*solar.sun(now, 38.72, -9.14))
                    if not changes or changes[-1] != new:
                        changes.append(new)
                self.assertEqual(changes, [solar.FRAMES[-1], *solar.FRAMES])

    def test_timezone_and_seasons(self):
        summer = datetime(2026, 6, 21, 6, 0, tzinfo=timezone.utc)
        winter = summer.replace(month=12)
        sunrise = solar.sun(summer, 38.72, -9.14)
        self.assertEqual(solar.phase(*sunrise), "1-dawn.jpg")
        self.assertEqual(solar.phase(*solar.sun(winter, 38.72, -9.14)), "5-night.jpg")
        local = summer.astimezone(timezone(timedelta(hours=1)))
        self.assertEqual(solar.sun(local, 38.72, -9.14), sunrise)
        # Reference elevations without refraction, Astral 3.2 at 06:00 UTC.
        self.assertAlmostEqual(sunrise[0], 7.449, delta=0.25)
        self.assertAlmostEqual(solar.sun(winter, 38.72, -9.14)[0], -20.866, delta=0.25)

    def test_zone_lookup_and_local_preferences(self):
        table = "PT\t+3843-00908\tEurope/Lisbon\nBR\t-233232-0463759\tAmerica/Sao_Paulo\n"
        lat, lon = solar.zone_location("Europe/Lisbon", table)
        self.assertAlmostEqual(lat, 38.7167, places=3)
        self.assertAlmostEqual(lon, -9.1333, places=3)
        self.assertAlmostEqual(solar.zone_location("America/Sao_Paulo", table)[0], -23.5422, places=3)
        with tempfile.TemporaryDirectory() as root, patch.object(solar, "HOME", Path(root)):
            weather = Path(root) / ".local/state/omarchy/settings/weather.json"
            weather.parent.mkdir(parents=True)
            weather.write_text('{"latitude":40,"longitude":-8}')
            prefs = Path(root) / ".config/four-stars-omarchy/location.json"
            prefs.parent.mkdir(parents=True)
            prefs.write_text('{"latitude":91,"longitude":1}')
            self.assertEqual(solar.location(), (40, -8))
            prefs.write_text('{"latitude":32,"longitude":-16}')
            self.assertEqual(solar.location(), (32, -16))


class WallpaperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.current = Path(self.tmp.name)
        self.dynamic = self.current / "selector" / solar.WALLPAPER
        self.name = self.current / "theme.name"
        self.name.write_text("four-stars-omarchy\n")
        self.link = self.current / "background"
        self.link.symlink_to(self.dynamic)
        self.stamp = self.current / "stamp"
        self.ipc = Mock(return_value=str(self.dynamic))
        self.frames = solar.ROOT / "solar"

    def refresh(self):
        solar.refresh(self.current, self.dynamic, self.stamp, self.ipc)

    def test_all_phases_are_one_entry(self):
        for name in solar.FRAMES:
            src = self.frames / name
            self.assertTrue(solar.publish(src, self.dynamic))
            self.assertFalse(solar.publish(src, self.dynamic))
            self.assertEqual(self.dynamic.read_bytes(), src.read_bytes())
            self.assertEqual(list(self.dynamic.parent.iterdir()), [self.dynamic])
            self.refresh()
            self.ipc.assert_called_with("background", "setInstant", str(self.dynamic))
            self.ipc.reset_mock()
            self.refresh()
            self.ipc.assert_not_called()

    def test_alternate_theme_and_manual_selection_win(self):
        solar.publish(self.frames / solar.FRAMES[1], self.dynamic)
        self.name.write_text("ethereal")
        self.refresh()
        self.ipc.assert_not_called()
        self.name.write_text("four-stars-omarchy")
        self.ipc.return_value = str(self.current / "selected-by-user.jpg")
        self.refresh()
        self.ipc.assert_called_once_with("shell", "selectedBackground")
        self.assertFalse(self.stamp.exists())
        self.link.unlink()
        self.link.symlink_to(self.ipc.return_value)
        self.ipc.reset_mock()
        self.refresh()
        self.ipc.assert_not_called()
        self.assertEqual(os.readlink(self.link), self.ipc.return_value)

    def test_unrelated_file_not_followed(self):
        self.dynamic.parent.mkdir()
        self.dynamic.symlink_to(self.name)
        with self.assertRaises(RuntimeError):
            solar.publish(self.frames / solar.FRAMES[0], self.dynamic)
        self.assertEqual(self.name.read_text(), "four-stars-omarchy\n")
