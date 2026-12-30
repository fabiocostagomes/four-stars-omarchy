"""Exercise the actual entry points under temporary HOME, without a desktop or network."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text().strip()
NEXT = ".".join([*VERSION.split(".")[:2], str(int(VERSION.split(".")[2]) + 1)])
ASSET = "Four-Stars-Omarchy.zip"

SYSTEMCTL = """#!/usr/bin/env bash
set -eu
[[ $1 == --user ]]
shift
echo "$*" >> "$HOME/calls"
case "$1" in
  is-active) test -f "$HOME/running" ;;
  is-enabled) test -f "$HOME/enabled" ;;
  is-failed) test -f "$HOME/failure" ;;
  show)
    if [[ -f $HOME/metrics ]]; then
      cat "$HOME/metrics"
    else
      echo "Tue 2026-03-10 12:00:00 WET"
    fi ;;
  enable) touch "$HOME/enabled" "$HOME/running" ;;
  disable) rm -f "$HOME/enabled" "$HOME/running" ;;
  stop) if [[ $2 == *.timer ]]; then rm -f "$HOME/running"; fi ;;
  start)
    if [[ $2 == *.timer ]]; then
      touch "$HOME/running"
    else
      python3 -I "$HOME/.local/share/four-stars-omarchy/omarchy/solar.py"
      if [[ -f $HOME/failure ]]; then exit 1; fi
      if [[ -f $HOME/tamper ]]; then echo invalid > "$HOME/.local/share/four-stars-omarchy/solar/5-night.jpg"; fi
    fi ;;
  daemon-reload|show-environment) ;;
  *) exit 99 ;;
esac
"""

CURL = (ROOT / "tests/curl.sh").read_text()


class InstallationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="quatro estrelas ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.theme = self.home / ".config/omarchy/themes/four-stars-omarchy"
        self.data = self.home / ".local/share/four-stars-omarchy"
        self.target = self.home / ".config/omarchy/backgrounds/four-stars-omarchy/4-atlantic-light.jpg"
        self.updater = self.home / ".local/bin/four-stars-omarchy-update"
        self.fixed = sorted((ROOT / "backgrounds").glob("*.jpg"))
        self.original = self.fixed[-1].name
        self.renamed = self.original.replace("-", "-renomeado-", 1)
        next_number = max(4, *(int(p.name.split("-", 1)[0]) for p in self.fixed)) + 1
        self.extra = f"{next_number}-extra.jpg"
        self.running = self.home / "running"
        self.calls = self.home / "calls"
        self.current = self.home / ".local/state/omarchy/current"
        self.current.mkdir(parents=True)
        (self.current / "theme.name").write_text("ethereal")
        (self.current / "background").symlink_to(self.home / "escolha pessoal.jpg")
        self.prefs = self.home / ".config/four-stars-omarchy/location.json"
        self.prefs.parent.mkdir(parents=True)
        self.prefs.write_text('{"latitude":40,"longitude":-8}')
        for name, script in (("systemctl", SYSTEMCTL), ("curl", CURL), ("gh", "#!/bin/bash\nexit 88\n")):
            tool = self.home / name
            tool.write_text(script)
            tool.chmod(0o755)
        self.env = dict(HOME=str(self.home), XDG_RUNTIME_DIR=str(self.home),
                        PATH=f"{self.home}:{os.environ['PATH']}", LC_ALL="C.UTF-8")

    def command(self, *args, fail=False):
        result = subprocess.run(args, cwd=self.home, env=self.env, capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode == 0, not fail, result.stderr + result.stdout)
        return result.stdout + result.stderr

    def install(self, *args, **opts):
        return self.command("bash", ROOT / "install.sh", *args, **opts)

    def test_fresh_install_and_idempotence(self):
        self.install("--dry-run")
        self.assertFalse(self.theme.exists() or self.calls.exists() or self.data.exists())
        self.install()
        self.assertTrue(self.running.exists() and (self.home / "enabled").exists())
        self.assertEqual(sorted(p.name for p in (self.theme / "backgrounds").glob("*.jpg")),
                         sorted(p.name for p in (ROOT / "backgrounds").glob("*.jpg")))
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)
        self.assertFalse((self.home / "requests").exists())
        calls = self.calls.read_text()
        self.install()
        self.assertEqual(calls, self.calls.read_text())
        self.assertEqual((self.current / "theme.name").read_text(), "ethereal")
        self.assertEqual((self.current / "background").readlink(), self.home / "escolha pessoal.jpg")
        self.assertEqual(self.prefs.read_text(), '{"latitude":40,"longitude":-8}')

    def test_add_management_to_an_existing_theme_without_restarting(self):
        shutil.copytree(ROOT / "backgrounds", self.theme / "backgrounds")
        shutil.copyfile(ROOT / "colors.toml", self.theme / "colors.toml")
        self.command("bash", ROOT / "omarchy/install.sh")
        (self.current / "theme.name").write_text("four-stars-omarchy")
        link = self.current / "background"
        link.unlink()
        link.symlink_to(self.theme / "backgrounds" / self.fixed[0].name)
        inode = link.lstat().st_ino
        self.calls.unlink()
        self.install()
        self.assertEqual(link.lstat().st_ino, inode)
        self.assertFalse(self.calls.exists())
        self.assertTrue(self.running.exists())
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)

    def test_conflicts_abort_before_writing(self):
        self.theme.mkdir(parents=True)
        color = self.theme / "colors.toml"
        color.write_text("personalizado")
        self.assertIn("Ficheiro local diferente", self.install(fail=True))
        self.assertEqual(color.read_text(), "personalizado")
        color.unlink()
        color.symlink_to(self.prefs)
        self.assertIn("simbólica", self.install(fail=True))
        self.assertFalse(self.calls.exists() or self.updater.exists())
        self.assertFalse((self.theme / "backgrounds").exists())

    def test_fresh_service_failure_rolls_back(self):
        (self.home / "failure").touch()
        self.install(fail=True)
        for file in (self.target, self.updater, self.data / ".solar-installed",
                     self.theme, self.running, self.home / "enabled"):
            self.assertFalse(file.exists(), file)
        (self.home / "failure").unlink()
        self.install()
        self.assertTrue(self.target.exists())

    def make_release(self, *, bad_digest=False, change_phase=False, rename=False, add=False):
        package = self.home / ASSET
        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("VERSION", NEXT + "\n")
            archive.write(ROOT / "install.sh", "install.sh")
            for pattern in ("backgrounds/*.jpg", "omarchy/*.py",
                            "omarchy/*.timer", "omarchy/*.service", "solar/*.jpg"):
                for src in ROOT.glob(pattern):
                    if rename and src.parent.name == "backgrounds" and src.name == self.original:
                        archive.write(src, "backgrounds/" + self.renamed)
                    elif change_phase and src.name == "5-night.jpg":
                        src_data = (ROOT / "solar/2-day.jpg").read_bytes()
                        archive.writestr(str(src.relative_to(ROOT)), src_data)
                    else:
                        archive.write(src, src.relative_to(ROOT))
            if add:
                archive.write(ROOT / "solar/5-night.jpg", "backgrounds/" + self.extra)
            archive.writestr("colors.toml", "# nova paleta")
        digest = "wrong" if bad_digest else hashlib.sha256(package.read_bytes()).hexdigest()
        release = {"tag_name": "v" + NEXT, "draft": False, "prerelease": False,
                   "assets": [{"name": ASSET, "digest": "sha256:" + digest}]}
        (self.home / "release.json").write_text(json.dumps(release))

    def test_release_check_update_and_local_changes(self):
        self.install()
        self.make_release()
        color = self.theme / "colors.toml"
        extra = self.theme / "backgrounds/pessoal.jpg"
        extra.write_bytes(b"local")
        self.assertIn(NEXT, self.command(self.updater, "--check"))
        self.assertNotIn("download", (self.home / "requests").read_text())
        self.assertEqual(color.read_bytes(), (ROOT / "colors.toml").read_bytes())
        self.command(self.updater)
        self.assertEqual(color.read_text(), "# nova paleta")
        self.assertEqual(extra.read_bytes(), b"local")
        self.assertEqual(self.command(self.updater, "--version").strip(), NEXT)
        self.assertIn("já está atualizado", self.command(self.updater))
        self.assertIn("mais recente", self.install(fail=True))

    def test_public_release_rejects_bad_metadata_and_never_uses_gh(self):
        self.install()
        self.make_release()
        release_file = self.home / "release.json"
        valid = json.loads(release_file.read_text())
        self.env["GH_TOKEN"] = "unused"
        # A GitHub CLI failing on every call must have no effect.
        self.assertIn(NEXT, self.command(self.updater, "--check"))
        for bad in ({"tag_name": "v1.4.1/other"}, {"tag_name": "v1.4.1-rc"},
                    {"prerelease": True}, {"draft": True}, {"draft": None},
                    {"assets": valid["assets"] * 2}, {"assets": None}):
            release_file.write_text(json.dumps({**valid, **bad}))
            self.command(self.updater, fail=True)
        for raw in ("[]", "not-json", "{}"):
            release_file.write_text(raw)
            self.command(self.updater, fail=True)
        release_file.write_text(json.dumps(valid))
        (self.home / "network-failure").touch()
        self.assertIn("--offline", self.command(self.updater, fail=True))
        self.assertNotIn("download", (self.home / "requests").read_text())
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)

    def test_wrong_archive_and_mismatched_release_tag(self):
        self.install()
        self.make_release()
        path = self.home / "release.json"
        release = json.loads(path.read_text())
        release["tag_name"] = "v99.1.0"
        path.write_text(json.dumps(release))
        self.assertIn("difere", self.command(self.updater, fail=True))
        (self.home / ASSET).write_bytes(b"edited")
        self.assertIn("SHA-256", self.command(self.updater, fail=True))
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)

    def test_invalid_download_and_local_edits(self):
        self.install()
        self.make_release(bad_digest=True)
        self.assertIn("SHA-256", self.command(self.updater, fail=True))
        self.make_release()
        color = self.theme / "colors.toml"
        color.write_text("manual")
        self.assertIn("Ficheiro local diferente", self.command(self.updater, fail=True))
        self.assertEqual(color.read_text(), "manual")
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)

    def test_offline_update_without_github(self):
        self.install()
        self.make_release()
        package = self.home / ASSET
        sha = hashlib.sha256(package.read_bytes()).hexdigest()
        self.assertIn("SHA-256", self.command(self.updater, "--offline", package, "bad", fail=True))
        self.command(self.updater, "--offline", package, sha)
        self.assertEqual(self.command(self.updater, "--version").strip(), NEXT)
        self.assertFalse((self.home / "requests").exists())

    def test_upgrade_failure_restores_old_release_and_timer(self):
        self.install()
        self.make_release(change_phase=True)
        before = self.target.read_bytes()
        (self.home / "failure").touch()
        self.command(self.updater, fail=True)
        self.assertTrue(self.running.exists() and (self.home / "enabled").exists())
        self.assertEqual(self.target.read_bytes(), before)
        self.assertEqual((self.theme / "colors.toml").read_bytes(), (ROOT / "colors.toml").read_bytes())
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)
        self.assertEqual((self.data / "solar/5-night.jpg").read_bytes(), (ROOT / "solar/5-night.jpg").read_bytes())

    def test_removing_addon_survives_upgrade(self):
        self.install()
        self.command("bash", ROOT / "omarchy/uninstall.sh")
        self.assertFalse(self.target.exists())
        self.make_release()
        self.command(self.updater)
        self.assertFalse(self.target.exists() or self.running.exists())
        self.assertEqual(self.command(self.updater, "--version").strip(), NEXT)

    def test_stopped_timer_stays_stopped(self):
        self.install()
        shutil.copyfile(self.data / "solar/5-night.jpg", self.target)
        self.running.unlink()
        (self.home / "enabled").unlink()
        self.make_release(change_phase=True)
        self.command(self.updater)
        self.assertFalse(self.running.exists() or (self.home / "enabled").exists())
        self.assertEqual(self.target.read_bytes(), (ROOT / "solar/2-day.jpg").read_bytes())

    def test_new_and_renamed_wallpapers_and_offline_rollback(self):
        self.install()
        backgrounds = self.theme / "backgrounds"
        before = {p.name for p in backgrounds.iterdir()}
        personal = backgrounds / "o-meu-fundo.jpg"
        personal.write_bytes(b"pessoal")
        old = backgrounds / self.original
        new = backgrounds / self.renamed
        link = self.current / "background"
        link.unlink()
        link.symlink_to(old)
        (self.current / "theme.name").write_text("four-stars-omarchy")
        remembered = self.current.parent / "theme-backgrounds/four-stars-omarchy"
        remembered.parent.mkdir()
        remembered.write_text(str(old) + "\n")
        self.make_release(rename=True, add=True)
        self.command(self.updater)
        self.assertFalse(old.exists())
        self.assertEqual(link.resolve(), new)
        self.assertEqual(remembered.read_text().strip(), str(new))
        self.assertEqual(len(list(backgrounds.iterdir())), len(before) + 2)
        self.assertTrue((backgrounds / self.extra).is_file())
        self.assertIn(VERSION, self.command(self.updater, "--doctor"))
        (self.home / "requests").unlink()
        self.command(self.updater, "--rollback")
        self.assertFalse((self.home / "requests").exists())
        self.assertEqual(link.resolve(), old)
        self.assertEqual(remembered.read_text().strip(), str(old))
        self.assertEqual(before | {personal.name}, {p.name for p in backgrounds.iterdir()})
        self.assertEqual(personal.read_bytes(), b"pessoal")
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)
        self.assertIn("Não há", self.command(self.updater, "--rollback", fail=True))

    def test_edited_renamed_file_stops_before_writing(self):
        self.install()
        old = self.theme / "backgrounds" / self.original
        old.write_bytes(b"alterado")
        self.make_release(rename=True)
        self.assertIn("local diferente", self.command(self.updater, fail=True))
        self.assertEqual(old.read_bytes(), b"alterado")
        self.assertFalse((self.theme / "backgrounds" / self.renamed).exists())
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)

    def test_rollback_protects_later_edits_and_rejects_bad_backup(self):
        self.install()
        self.make_release()
        self.command(self.updater)
        color = self.theme / "colors.toml"
        color.write_text("respeitar")
        self.assertIn("local diferente", self.command(self.updater, "--rollback", fail=True))
        self.assertEqual(color.read_text(), "respeitar")
        (self.home / ".local/state/four-stars-omarchy/previous.zip").write_bytes(b"danificado")
        self.command(self.updater, "--rollback", fail=True)
        self.assertEqual(self.command(self.updater, "--version").strip(), NEXT)

    def test_rollback_preflight_checks_saved_hashes_even_in_dry_run(self):
        self.install()
        self.make_release(change_phase=True)
        self.command(self.updater)
        before = self.calls.read_bytes()
        backup = self.home / ".local/state/four-stars-omarchy/previous.zip"
        changed = backup.with_suffix(".tmp")
        with zipfile.ZipFile(backup) as src, zipfile.ZipFile(changed, "w") as dst:
            for name in src.namelist():
                dst.writestr(name, b"modificado" if name == "colors.toml" else src.read(name))
        changed.replace(backup)
        for options in (("--dry-run",), ()):
            self.assertIn("Falhou a verificação", self.install("--rollback", *options, fail=True))
            self.assertEqual(self.calls.read_bytes(), before)
            self.assertTrue(backup.exists())
            self.assertEqual(self.command(self.updater, "--version").strip(), NEXT)

    def test_rollback_handles_base_only_and_stopped_timer(self):
        self.install("--base-only")
        self.make_release()
        self.command(self.updater)
        self.command(self.updater, "--rollback")
        self.assertFalse(self.calls.exists())
        self.assertIn("não instalado", self.command(self.updater, "--doctor"))
        self.install()
        self.running.unlink()
        (self.home / "enabled").unlink()
        self.make_release(change_phase=True)
        self.command(self.updater)
        self.command(self.updater, "--rollback")
        self.assertFalse(self.running.exists() or (self.home / "enabled").exists())
        self.assertEqual((self.data / "solar/5-night.jpg").read_bytes(),
                         (ROOT / "solar/5-night.jpg").read_bytes())

    def test_diagnostics_read_only_and_offline(self):
        self.install()
        self.assertIn("sem problemas", self.command(self.updater, "--doctor"))
        self.running.unlink()
        (self.theme / "colors.toml").write_text("minha alteração")
        self.target.unlink()
        problems = self.command(self.updater, "--doctor", fail=True)
        self.assertIn("parado", problems)
        self.assertIn("colors.toml", problems)
        self.assertIn("imagem dinâmica", problems)
        self.assertFalse(self.target.exists() or self.running.exists() or (self.home / "requests").exists())
        self.assertEqual((self.theme / "colors.toml").read_text(), "minha alteração")

    def test_post_install_verification_restores_previous_copy(self):
        self.install()
        self.make_release(change_phase=True)
        (self.home / "tamper").touch()
        self.assertIn("Conteúdo modificado", self.command(self.updater, fail=True))
        self.assertIn("sem problemas", self.command(self.updater, "--doctor"))
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)
        self.assertFalse((self.home / ".local/state/four-stars-omarchy/previous.zip").exists())

    def test_performance_is_read_only_and_tolerates_unavailable_counters(self):
        self.install()
        (self.home / "metrics").write_text(
            "Id=four-stars-omarchy-solar.service\nActiveState=inactive\nMemoryPeak=10485760\n"
            "CPUUsageNSec=32500000\nExecMainStartTimestampMonotonic=5000000\n"
            "ExecMainExitTimestampMonotonic=5125000\n\nId=four-stars-omarchy-solar.timer\n"
            "ActiveState=active\nNextElapseUSecRealtime=07:00 UTC\nWakeSystem=no\n")
        self.calls.unlink()
        original = self.target.stat()
        report = self.command(self.updater, "--performance")
        for expected in ("10.00 MiB", "32.5 ms", "125.0 ms", "07:00 UTC", "Acorda o computador · não"):
            self.assertIn(expected, report)
        self.assertNotIn(str(self.home), report)
        self.assertFalse((self.home / "requests").exists())
        self.assertEqual(self.target.stat(), original)
        self.assertTrue(all(call.startswith("show ") for call in self.calls.read_text().splitlines()))
        (self.home / "metrics").write_text(
            "Id=four-stars-omarchy-solar.service\nMemoryPeak=[not set]\nCPUUsageNSec=18446744073709551615\n")
        report = self.command(self.updater, "--performance")
        self.assertIn("Pico de memória · indisponível", report)
        self.assertIn("Tempo de CPU · indisponível", report)
        (self.home / "metrics").unlink()
        self.assertIn("indisponíveis", self.command(self.updater, "--performance"))

    def test_performance_base_only_never_calls_systemd(self):
        self.install("--base-only")
        report = self.command(self.updater, "--performance")
        self.assertIn("não instalado", report)
        self.assertIn("Total · ", report)
        self.assertFalse(self.calls.exists() or (self.home / "requests").exists())

    def test_peak_python_allocations_stay_bounded_during_backup_and_rollback(self):
        # Measure just the transaction after imports, independently of CI speed.
        probe = """
import runpy, sys, tracemalloc
sys.argv = sys.argv[1:]
main = runpy.run_path(sys.argv[0])["main"]
tracemalloc.start()
main()
print(tracemalloc.get_traced_memory()[1])
"""
        def measure(installer, *args):
            output = self.command(sys.executable, "-BI", "-c", probe, installer, *args)
            self.assertLess(int(output.splitlines()[-1]), 4 * 1024**2)

        measure(ROOT / "omarchy/installer.py")
        self.make_release()
        self.command(self.updater)
        candidate = self.home / "candidate"
        with zipfile.ZipFile(self.home / ASSET) as archive:
            archive.extractall(candidate)
        parts = NEXT.split(".")
        parts[-1] = str(int(parts[-1]) + 1)
        (candidate / "VERSION").write_text(".".join(parts))
        # Change an actual 4K payload in the disposable package, not just VERSION.
        shutil.copyfile(ROOT / "solar/5-night.jpg",
                        candidate / "backgrounds" / self.original)
        previous = self.home / ".local/state/four-stars-omarchy/previous.zip"
        self.assertGreater(previous.stat().st_size, 8 * 1024**2)
        measure(candidate / "omarchy/installer.py")
        measure(self.data / "omarchy/installer.py", "--rollback")
        self.assertEqual(self.command(self.updater, "--version").strip(), NEXT)
        self.assertEqual((self.theme / "backgrounds" / self.original).read_bytes(),
                         (ROOT / "backgrounds" / self.original).read_bytes())

    def test_failed_upgrade_keeps_the_existing_backup_usable(self):
        self.install()
        self.make_release()
        self.command(self.updater)
        previous = self.home / ".local/state/four-stars-omarchy/previous.zip"
        before = previous.stat().st_ino
        self.make_release(change_phase=True)
        candidate = self.home / "candidate"
        with zipfile.ZipFile(self.home / ASSET) as archive:
            archive.extractall(candidate)
        (candidate / "VERSION").write_text("99.0.0")
        (self.home / "failure").touch()
        self.command("bash", candidate / "install.sh", fail=True)
        self.assertEqual(previous.stat().st_ino, before)
        self.assertFalse(list(previous.parent.glob(".install-*")))
        (self.home / "failure").unlink()
        self.command(self.updater, "--rollback")
        self.assertEqual(self.command(self.updater, "--version").strip(), VERSION)


if __name__ == "__main__":
    unittest.main()
