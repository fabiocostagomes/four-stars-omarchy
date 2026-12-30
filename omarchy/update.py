#!/usr/bin/env python3
"""Check or install a stable release from the Four Stars Omarchy repository."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

REPO = "fabiocostagomes/four-stars-omarchy"
# Keep both existing commands usable, even when both themes are installed.
LOCAL = Path(__file__).name == "four-stars-update"
ASSET = "Four-Stars-Local.zip" if LOCAL else "Four-Stars-Omarchy.zip"
DATA = Path.home() / ".local/share" / ("four-stars" if LOCAL else "four-stars-omarchy")
SOLAR_MARKER = ".kame-installed" if LOCAL else ".solar-installed"


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(256 * 1024):
            checksum.update(chunk)
    return checksum.hexdigest()


def version(value):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise ValueError(f"Versão inválida {value!r}")
    return tuple(map(int, value.split(".")))


def fetch(url, destination=None):
    """Fetch a public release without reading curl configuration or GitHub credentials."""
    archive = destination is not None
    limit = (64 if archive else 1) * 1024 * 1024
    command = ["curl", "--disable", "--silent", "--show-error", "--fail", "--location",
               "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "10",
               "--max-time", "180" if archive else "30", "--max-filesize", str(limit),
               "--user-agent", "four-stars-omarchy-updater"]
    if archive:
        command.extend(["--output", str(destination)])
    else:
        command.extend(["--header", "Accept: application/vnd.github+json"])
    try:
        return subprocess.run([*command, url], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=190 if archive else 35, check=True).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Não foi possível contactar o GitHub com curl. "
                         "Tenta mais tarde ou usa --offline ZIP SHA256.") from error


def latest():
    release = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest"))
    if (not isinstance(release, dict) or release.get("draft") is not False
            or release.get("prerelease") is not False or not isinstance(release.get("tag_name"), str)
            or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", release["tag_name"])):
        raise ValueError("A publicação não é uma versão estável.")
    assets = release.get("assets")
    matches = ([a.get("digest") for a in assets if isinstance(a, dict) and a.get("name") == ASSET]
               if isinstance(assets, list) else [])
    if (len(matches) != 1 or not isinstance(matches[0], str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", matches[0])):
        raise ValueError(f"Não foi encontrado {ASSET} com SHA-256 válido e único.")
    return release["tag_name"], matches[0].removeprefix("sha256:")


def upgrade(package, checksum, destination, current, tag=None):
    if digest(package) != checksum:
        raise ValueError("A soma SHA-256 do pacote não coincide com a esperada.")
    with zipfile.ZipFile(package) as archive:
        for entry in archive.namelist():
            if Path(entry).is_absolute() or ".." in Path(entry).parts:
                raise ValueError("O pacote inclui caminhos inválidos.")
        if ("LOCAL_COLLECTION" in archive.namelist()) != LOCAL:
            raise ValueError(f"Pacote incompatível com esta instalação. Usa {ASSET}.")
        newest = archive.read("VERSION").decode().strip()
        if tag and "v" + newest != tag:
            raise ValueError("A versão do pacote difere da publicação.")
        if version(newest) < version(current):
            raise ValueError("O pacote é mais antigo do que a versão instalada.")
        archive.extractall(destination)
    args = ["bash", "install.sh"]
    if not (DATA / SOLAR_MARKER).exists():
        args.append("--base-only")
    subprocess.run(args, cwd=destination, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Consultar a última versão sem instalar.")
    mode.add_argument("--version", action="store_true", help="Mostrar a versão local sem usar a rede.")
    mode.add_argument("--source", action="store_true", help="Mostrar o repositório e o pacote usados nas atualizações.")
    operations = [
        ("--doctor", "Verificar os ficheiros e o temporizador sem os alterar."),
        ("--performance", "Consultar CPU, memória, GPU dos protetores e espaço local."),
        ("--rollback", "Repor a versão local anterior sem rede."),
    ]
    if LOCAL:
        operations.extend([
            ("--compatibility", "Verificar a integração dos protetores com o Omarchy."),
            ("--group", "Agrupar variantes dos fundos mantendo a seleção."),
            ("--show-all", "Mostrar todas as variantes fixas."),
            ("--rain-on", "Ativar a consulta diária ao Open-Meteo com coordenadas arredondadas."),
            ("--rain-off", "Desativar a previsão e voltar ao ciclo solar."),
        ])
    for action, description in operations:
        mode.add_argument(action, dest="operation", action="store_const", const=action, help=description)
    mode.add_argument("--offline", nargs=2, metavar=("ZIP", "SHA256"),
                      help="Instalar um pacote local verificado, sem rede.")
    args = parser.parse_args()
    if args.source:
        print(f"https://github.com/{REPO} · {ASSET}")
        return
    state = json.loads((DATA / ".theme-installed").read_text())
    current = state["version"]
    if args.operation:
        helper = DATA / "omarchy/installer.py"
        if (helper.is_symlink() or not helper.is_file()
                or digest(helper) != state["files"].get("omarchy/installer.py")):
            raise ValueError("O instalador local foi alterado ou está em falta. Verifica-o no pacote original.")
        sys.exit(subprocess.run([sys.executable, "-I", str(helper), args.operation]).returncode)
    if args.version:
        print(current)
        return
    if args.offline:
        with tempfile.TemporaryDirectory(prefix="four-stars-") as work:
            path, checksum = args.offline
            upgrade(Path(path), checksum, Path(work), current)
        return
    tag, checksum = latest()
    newest = tag.removeprefix("v")
    if version(newest) <= version(current):
        print(f"Four Stars {current} já está atualizado.")
        return
    print(f"Four Stars {current} → {newest}", flush=True)
    if not args.check:
        with tempfile.TemporaryDirectory(prefix="four-stars-") as work:
            package = Path(work) / ASSET
            fetch(f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}", package)
            upgrade(package, checksum, Path(work) / "unpacked", current, tag)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        sys.exit(f"Não foi possível concluir a atualização. {error}")
