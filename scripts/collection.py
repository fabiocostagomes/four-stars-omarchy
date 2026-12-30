"""Stage the Dragon Ball update or full edition from an explicit list of files."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import nullcontext
import zipfile


ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "collection"
RELEASES = "https://github.com/fabiocostagomes/four-stars-omarchy/releases/download"
PACKAGE = "Four-Stars-Dragon-Ball-4K.zip"
PROGRAMS = ("LICENSE", "VERSION", "install.sh", "omarchy/uninstall.sh", "omarchy/update.py",
            "omarchy/installer.py", "omarchy/four-stars-kame.service", "omarchy/four-stars-kame.timer",
            "omarchy/saver.py", "omarchy/four-stars-saver.desktop",
            "omarchy/monitor.py", "omarchy/four-stars-compat",
            "omarchy/screensaver/shell.qml", "omarchy/screensaver/Scenes.js")


def copy(path, destination):
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise ValueError(f"Ficheiro em falta ou inválido em {path}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(path, destination)


def images(source, target):
    # Every path and digest comes from this checkout. Never extract a directory
    # or execute scripts from the supplied archive (including a previous release).
    with nullcontext(source) if source.is_dir() else zipfile.ZipFile(source) as files:
        for line in (ART / "JPEG.sha256").read_text().splitlines():
            checksum, _, name = line.partition("  ")
            if not re.fullmatch(r"(dragon-ball/backgrounds|kame-house)/[0-9]+-[a-z0-9-]+\.jpg", name):
                raise ValueError(f"Caminho de imagem inválido {name!r}")
            if isinstance(files, Path):
                path = files / name
                if not path.resolve().is_relative_to(files.resolve()) or path.is_symlink() or not path.is_file():
                    raise ValueError(f"Ficheiro em falta ou inválido em {name}")
                stream = path.open("rb")
            else:
                stream = files.open(name)
            with stream:
                data = stream.read(16 * 1024 * 1024)
            if hashlib.sha256(data).hexdigest() != checksum:
                raise ValueError(f"SHA-256 incorreto para {name}")
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)


def stage(target, source=None):
    target.mkdir()
    for name in PROGRAMS:
        copy(ROOT / name, target / name)
    copy(ROOT / "omarchy/solar.py", target / "omarchy/kame.py")
    if source is None:
        (target / "LOCAL_COLLECTION").write_text("Update for an existing collection. No wallpapers are bundled.\n")
        return
    (target / "LOCAL_COLLECTION").write_text("Dragon Ball · 25 wallpapers and 5 solar phases.\n")
    copy(ROOT / "colors.toml", target / "dragon-ball/colors.toml")
    copy(ART / "JPEG.sha256", target / "JPEG.sha256")
    copy(ART / "ARTWORK.md", target / "ARTWORK.md")
    images(source, target)


def install(args):
    with tempfile.TemporaryDirectory(prefix="four-stars-") as work:
        target = Path(work) / "edition"
        source = args.artwork
        if source is None:
            version = (ROOT / "VERSION").read_text().strip()
            if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
                raise ValueError("Versão inválida.")
            source = Path(work) / PACKAGE
            print(f"Dragon Ball {version} · A transferir e verificar os JPEG 4K…", flush=True)
            subprocess.run(["curl", "--disable", "--fail", "--location", "--show-error", "--silent",
                            "--proto", "=https", "--proto-redir", "=https", "--max-time", "300",
                            "--max-filesize", str(128 * 1024 * 1024), "--output", source,
                            f"{RELEASES}/v{version}/{PACKAGE}"], check=True)
        stage(target, source)
        options = (["--dry-run"] if args.dry_run else []) + (["--base-only"] if args.base_only else [])
        return subprocess.run(["bash", "install.sh", *options], cwd=target).returncode


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(required=True, dest="action")
    build = actions.add_parser("stage")
    build.add_argument("destination", type=Path)
    build.add_argument("source", nargs="?", type=Path)
    setup = actions.add_parser("install", prog="bash install.sh --dragon-ball")
    setup.add_argument("--dry-run", action="store_true", help="Verificar a instalação sem alterar a sessão.")
    setup.add_argument("--base-only", action="store_true", help="Instalar só os 25 fundos fixos e o atualizador.")
    setup.add_argument("--artwork", type=Path, metavar="ZIP", help="Reutilizar um ZIP local sem recorrer à rede.")
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.destination, args.source)
        return 0
    return install(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        sys.exit(f"Não foi possível preparar a coleção. {error}")
