"""Check the real files and paths used outside the simulated systemd session."""

from configparser import ConfigParser
from pathlib import Path
import struct
import tomllib
import unittest

from omarchy import installer, solar, update


ROOT = Path(__file__).resolve().parents[1]


def jpeg_size(path):
    # The exports are baseline or progressive JPEGs. Skip EXIF and other segments.
    with path.open("rb") as stream:
        if stream.read(2) != b"\xff\xd8":
            raise ValueError(f"{path} is not a JPEG")
        while stream.read(1) == b"\xff":
            marker = stream.read(1)
            if marker in (b"\xc0", b"\xc2"):
                _, height, width = struct.unpack(">BHH", stream.read(7)[2:])
                return width, height
            length = int.from_bytes(stream.read(2), "big")
            if length < 2:
                break
            stream.seek(length - 2, 1)
    raise ValueError(f"Missing JPEG dimensions in {path}")


class ThemeTests(unittest.TestCase):
    def test_examples_are_distinct_and_widescreen(self):
        static = sorted(ROOT.glob("backgrounds/*.jpg"))
        self.assertGreaterEqual(len(static), 3)
        stages = sorted(ROOT.glob("solar/*.jpg"))
        self.assertEqual([p.name for p in stages], list(solar.FRAMES))
        pictures = static + stages
        self.assertEqual(len({installer.digest(p) for p in pictures}), len(pictures))
        for path in pictures:
            with self.subTest(path=path.name):
                self.assertEqual(jpeg_size(path), (3840, 2160))

    def test_palette_contrast(self):
        colors = tomllib.loads((ROOT / "colors.toml").read_text())
        self.assertEqual(colors["mode"], "dark")

        def luminance(name):
            rgb = bytes.fromhex(colors[name].removeprefix("#"))
            channels = [v / 255 for v in rgb]
            light = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
            return sum(c * w for c, w in zip(light, (.2126, .7152, .0722), strict=True))

        for fg, bg, minimum in (("foreground", "background", 7), ("accent", "background", 3),
                                ("foreground", "selection", 4.5)):
            self.assertGreaterEqual((luminance(fg) + .05) / (luminance(bg) + .05), minimum)

    def test_layout_and_systemd_units_agree(self):
        self.assertEqual(installer.FRAMES, solar.FRAMES)
        self.assertEqual(installer.TARGET, solar.TARGET)
        self.assertEqual(installer.SCHEDULE, solar.SCHEDULE)
        self.assertEqual(installer.DATA, update.DATA)
        self.assertEqual(installer.THEME.name, "four-stars-omarchy")
        self.assertEqual(installer.TARGET.parent.name, installer.THEME.name)
        service = ConfigParser(interpolation=None)
        service.read(ROOT / "omarchy" / installer.SERVICE)
        expected = "%h/" + str((installer.THEME / "colors.toml").relative_to(Path.home()))
        self.assertEqual(service["Unit"]["ConditionPathExists"], expected)
        script = "%h/" + str(installer.SOLAR["omarchy/solar.py"].relative_to(Path.home()))
        self.assertEqual(service["Service"]["ExecStart"], f'/usr/bin/python3 -I "{script}"')
        self.assertEqual(service["Service"]["Type"], "oneshot")
        timer = ConfigParser(interpolation=None)
        timer.read(ROOT / "omarchy" / installer.TIMER)
        self.assertFalse(timer["Timer"].getboolean("WakeSystem"))
        self.assertEqual(timer["Timer"]["OnCalendar"], "*-*-* 00:00:00 UTC")
        self.assertEqual(timer["Install"]["WantedBy"], "timers.target")

    def test_dynamic_slot_is_reserved(self):
        with self.assertRaises(ValueError):
            installer.destinations(installer.BASE_STATE, [*installer.BASE, "backgrounds/4-static.jpg"])
