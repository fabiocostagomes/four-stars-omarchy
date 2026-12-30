"""Exercise both distribution archives without access to anyone's local artwork."""

import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text().strip()
ASSET = "Four-Stars-Local.zip"
BUNDLED = "Four-Stars-Omarchy.zip"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class CollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(workspace.cleanup)
        cls.checkout = Path(workspace.name)
        for name in ("install.sh", "LICENSE", "VERSION", "colors.toml"):
            shutil.copyfile(ROOT / name, cls.checkout / name)
        for name in ("omarchy", "scripts", "backgrounds", "solar"):
            shutil.copytree(ROOT / name, cls.checkout / name)
        # Stray local pictures must never be picked up by a wildcard.
        (cls.checkout / "backgrounds/9-personal.jpg").write_bytes(b"personal")
        subprocess.run(["bash", "scripts/package.sh"], cwd=cls.checkout, check=True,
                       stdout=subprocess.PIPE, timeout=30)
        cls.dist = cls.checkout / "dist"
        cls.unpack = cls.checkout / "update"
        with zipfile.ZipFile(cls.dist / ASSET) as archive:
            archive.extractall(cls.unpack)

    def setUp(self):
        home = tempfile.TemporaryDirectory(prefix="user home ")
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.env = dict(HOME=home.name, XDG_RUNTIME_DIR=home.name, PATH=f"{home.name}:{os.environ['PATH']}")
        with patch.dict(os.environ, self.env):
            self.profile = runpy.run_path(str(self.unpack / "omarchy/installer.py"))
            self.solar = runpy.run_path(str(self.unpack / "omarchy/kame.py"))
        self.updater = self.profile["UPDATER"]
        for name, text in {
            "systemctl": """#!/bin/bash
set -eu
[[ $1 == --user ]]
echo "$*" >> "$HOME/units"
case "$2" in
  start) if [[ $3 == *.service ]]; then python3 -I "$HOME/.local/share/four-stars/omarchy/kame.py"; fi ;;
  is-failed) exit 1 ;;
  show) echo '12:34 UTC' ;;
esac
""",
            "curl": """#!/bin/bash
echo call >> "$HOME/weather"
exit 28
""",
            "gh": """#!/bin/bash
set -eu
echo "$*" >> "$HOME/requests"
if [[ $1 == api ]]; then
  [[ $4 == repos/fabiocostagomes/four-stars-omarchy/releases/latest ]]
  cat "$HOME/release"
else
  [[ $5 == github.com/fabiocostagomes/four-stars-omarchy && $7 == Four-Stars-Local.zip ]]
  cp "$HOME/$7" "$9/$7"
fi
""",
        }.items():
            (self.home / name).write_text(text)
            (self.home / name).chmod(0o755)

    def command(self, *args, fail=False):
        result = subprocess.run(args, env=self.env, cwd=self.home, capture_output=True, text=True, timeout=25)
        self.assertEqual(result.returncode == 0, not fail, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def existing(self):
        """Create the v1.1 layout with distinct bytes in place of the pictures."""
        p = self.profile
        self.assertTrue(p["LOCAL"] and self.solar["LOCAL"])
        self.assertEqual(p["SCHEDULE"], self.solar["SCHEDULE"])
        self.assertEqual(p["TARGET"], self.solar["TARGET"])
        self.assertEqual(p["FRAMES"], self.solar["FRAMES"])
        stills = {n: f"dragon-ball/backgrounds/{n}-sample.jpg" for n in range(1, 27) if n != 10}
        hidden = sorted(stills[n] for n in p["GROUPED"] - {1, 22})
        files = p["destinations"](p["BASE_STATE"], [*p["BASE"], *stills.values()], hidden)
        for marker, paths, extra in (
            (p["BASE_STATE"], files, {"hidden": hidden, "grouped": True}),
            (p["SOLAR_STATE"], p["SOLAR"], {"cycles": p["CYCLES"]}),
        ):
            hashes = {}
            for key, path in paths.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                if path == self.updater:
                    shutil.copyfile(ROOT / key, path)
                    path.chmod(0o755)
                elif key.endswith(".py"):
                    path.write_bytes(b"# earlier build\n" + (self.unpack / key).read_bytes())
                else:
                    path.write_bytes(("fixture " + key).encode())
                hashes[key] = digest(path)
            marker.write_text(json.dumps(dict(version="1.1.0", files=hashes, **extra)))
        current = p["OMARCHY"] / "current"
        current.mkdir(parents=True)
        (current / "theme.name").write_text(p["SLUG"])
        (current / "background").symlink_to(files[stills[1]])
        return [files[k] for k in stills.values()] + [f for f in p["SOLAR"].values() if f.suffix == ".jpg"]

    def test_archive_allowlists(self):
        with zipfile.ZipFile(self.dist / ASSET) as local, zipfile.ZipFile(self.dist / BUNDLED) as standard:
            self.assertCountEqual(local.namelist(), [
                "install.sh", "LICENSE", "VERSION", "LOCAL_COLLECTION", "omarchy/installer.py",
                "omarchy/update.py", "omarchy/kame.py", "omarchy/uninstall.sh",
                "omarchy/four-stars-kame.timer", "omarchy/four-stars-kame.service"])
            self.assertEqual(local.read("omarchy/kame.py"), standard.read("omarchy/solar.py"))
            for name in ("omarchy/installer.py", "omarchy/update.py", "VERSION"):
                self.assertEqual(local.read(name), standard.read(name))
            self.assertFalse(any(n.startswith("docs/") for n in standard.namelist()))
            self.assertCountEqual([n for n in standard.namelist() if n.endswith(".jpg")],
                                  [str(f.relative_to(ROOT)) for d in ("backgrounds", "solar")
                                   for f in (ROOT / d).glob("*.jpg")])

    def test_online_update_uses_only_code_and_preserves_local_choices(self):
        originals = self.existing()
        before = [(f.stat().st_ino, digest(f)) for f in originals]
        choice = self.profile["OMARCHY"] / "current/background"
        selected = choice.lstat().st_ino, choice.resolve()
        shutil.copyfile(self.dist / ASSET, self.home / ASSET)
        assets = [{"name": name, "digest": "sha256:" + digest(self.dist / name)} for name in (BUNDLED, ASSET)]
        (self.home / "release").write_text(json.dumps(dict(tag_name="v" + VERSION, draft=False,
                                                          prerelease=False, assets=assets)))
        self.assertIn(ASSET, self.command(self.updater, "--source"))
        self.assertIn(VERSION, self.command(self.updater, "--check"))
        self.assertNotIn("download", (self.home / "requests").read_text())
        self.command(self.updater)
        self.assertIn("download", (self.home / "requests").read_text())
        self.assertIn("já está atualizado", self.command(self.updater, "--check"))
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)
        self.assertEqual(before, [(f.stat().st_ino, digest(f)) for f in originals])
        self.assertEqual(selected, (choice.lstat().st_ino, choice.resolve()))
        self.assertEqual(len(list(self.profile["TARGET"].parent.glob("*.jpg"))), 5)
        self.assertFalse((self.home / ".local/share/four-stars-omarchy").exists())
        self.assertNotIn("omarchy-solar", (self.home / "units").read_text())
        self.assertIn("sem problemas", self.command(self.updater, "--doctor"))
        self.assertFalse((self.home / "weather").exists())
        self.command(self.updater, "--rain-on")
        self.assertIn("previsão indisponível", self.command(self.updater, "--doctor"))
        self.command(self.updater, "--show-all")
        self.assertEqual(len(list(self.profile["VISIBLE"].glob("*.jpg"))), 25)
        self.command(self.updater, "--group")
        self.assertTrue(choice.exists())
        self.command(self.updater, "--rain-off")
        self.assertEqual((self.home / "weather").read_text(), "call\n")
        self.command(self.updater, "--rollback")
        self.assertEqual(self.command(self.updater, "--version").strip(), "1.1.0")
        self.assertEqual([h for _, h in before], [digest(f) for f in originals])

    def test_missing_asset_or_digest_never_falls_back_to_the_other_package(self):
        self.existing()
        other = {"name": BUNDLED, "digest": "sha256:" + digest(self.dist / BUNDLED)}
        for assets in ([other], [other, {"name": ASSET, "digest": None}]):
            (self.home / "release").write_text(json.dumps(dict(tag_name="v" + VERSION, draft=False,
                                                              prerelease=False, assets=assets)))
            self.assertIn(ASSET, self.command(self.updater, "--check", fail=True))
            self.assertIn(ASSET, self.command(self.updater, fail=True))
        self.assertNotIn("download", (self.home / "requests").read_text())
        self.assertEqual(self.command(self.updater, "--version").strip(), "1.1.0")

    def test_no_collection_never_installs_a_second_theme(self):
        self.assertIn(BUNDLED, self.command("bash", self.unpack / "install.sh", fail=True))
        self.assertFalse(self.updater.exists())
        self.assertFalse((self.home / "units").exists())

    def test_missing_or_changed_asset_aborts_before_install(self):
        originals = self.existing()
        self.assertIn("incompatível", self.command(self.updater, "--offline", self.dist / BUNDLED,
                                                   digest(self.dist / BUNDLED), fail=True))
        originals[2].unlink()
        self.assertIn("Falta o ficheiro local", self.command("bash", self.unpack / "install.sh", fail=True))
        originals[2].write_bytes(b"edited")
        self.assertIn("local diferente", self.command("bash", self.unpack / "install.sh", fail=True))
        self.assertEqual(self.command(self.updater, "--version").strip(), "1.1.0")
        self.assertFalse((self.home / "units").exists())
