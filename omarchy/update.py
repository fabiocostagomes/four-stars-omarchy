#!/usr/bin/env python3
"""Check or install a stable release from the Four Stars Omarchy repository."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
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


def github(*args):
    return subprocess.run(["gh", *args], stdout=subprocess.PIPE, text=True,
                          check=True, timeout=180, env=dict(os.environ, GH_PROMPT_DISABLED="1")).stdout


def asset_checksum(release):
    asset = next((a for a in release["assets"] if a["name"] == ASSET), None)
    if not asset or not re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or ""):
        raise ValueError(f"Não foi encontrado {ASSET} com SHA-256 válido.")
    return asset["digest"].removeprefix("sha256:")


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
        ("--performance", "Consultar tempos, memória e espaço local."),
        ("--rollback", "Repor a versão local anterior sem rede."),
    ]
    if LOCAL:
        operations.extend([
            ("--group", "Agrupar variantes dos fundos mantendo a seleção."),
            ("--show-all", "Mostrar todas as variantes fixas."),
            ("--rain-on", "Ativar a consulta diária ao Open-Meteo com coordenadas arredondadas."),
            ("--rain-off", "Desativar a previsão e voltar ao ciclo solar."),
        ])
    for action, description in operations:
        mode.add_argument(action, dest="operation", action="store_const", const=action, help=description)
    mode.add_argument("--offline", nargs=2, metavar=("ZIP", "SHA256"),
                      help="Instalar um pacote local verificado, sem usar o GitHub CLI.")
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
    if not shutil.which("gh"):
        sys.exit("Para atualizar online, usa o GitHub CLI autenticado. Em alternativa, extrai o ZIP e executa bash install.sh.")
    release = json.loads(github("api", "--hostname", "github.com", f"repos/{REPO}/releases/latest"))
    tag = release["tag_name"]
    newest = tag.removeprefix("v")
    if not tag.startswith("v") or release["draft"] or release["prerelease"]:
        raise ValueError("A publicação não é uma versão estável.")
    checksum = asset_checksum(release)
    if version(newest) <= version(current):
        print(f"Four Stars {current} já está atualizado.")
        return
    print(f"Four Stars {current} → {newest}", flush=True)
    if not args.check:
        with tempfile.TemporaryDirectory(prefix="four-stars-") as work:
            github("release", "download", tag, "--repo", f"github.com/{REPO}",
                   "--pattern", ASSET, "--dir", work)
            upgrade(Path(work) / ASSET, checksum, Path(work), current, tag)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        sys.exit(f"Não foi possível concluir a atualização. {error}")
