#!/usr/bin/python3 -I
"""Four Stars · Selecionar ou experimentar um protetor de ecrã do Dragon Ball."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HOME = Path.home()
APP = HOME / ".local/share/four-stars/omarchy"
SHELL = APP / "screensaver/shell.qml"
OMARCHY = HOME / ".local/state/omarchy"
STATE = HOME / ".local/state/four-stars"
CONFIG = HOME / ".config/four-stars/screensaver"
NEXT = STATE / "screensaver.next"
SCENES = {
    "four-stars": "Four Stars",
    "dragon-radar": "Dragon Radar",
    "kame-house": "Kame House",
    "super-saiyan": "Son Goku · Super Guerreiro",
}
ORDER = tuple(SCENES)
MODES = {"auto": "Rotação automática", **SCENES}


def read(path):
    return path.read_text().strip() if path.is_file() else ""


def mode():
    name = read(CONFIG)
    return name if name in MODES else "auto"


def upcoming(choice):
    name = read(NEXT) if choice == "auto" else choice
    return name if name in SCENES else ORDER[0]


def select(name):
    if CONFIG.is_symlink() or CONFIG.parent.is_symlink():
        raise ValueError("Ligação simbólica inesperada na configuração dos protetores.")
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=CONFIG.parent, delete=False) as tmp:
        pending = Path(tmp.name)
        try:
            tmp.write((name + "\n").encode())
            tmp.flush()
            pending.replace(CONFIG)
        finally:
            pending.unlink(missing_ok=True)
    return f"Modo · {MODES[name]}"


def configure(enabled):
    command = [sys.executable, "-I", APP / "installer.py", "--saver", "on" if enabled else "off"]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip())
    return result.stdout.strip()


def integrated():
    profile = HOME / ".bash_profile"
    return (profile.is_file() and not profile.is_symlink()
            and b"# >>> Four Stars screensaver >>>" in profile.read_bytes())


def blocked():
    return any((OMARCHY / flag).is_file() for flag in ("toggles/screensaver-off", "indicators/stay-awake"))


def status():
    print("Integração no Omarchy ·", "ativa" if integrated() else "inativa")
    print("Tema Dragon Ball ·", "ativo" if read(OMARCHY / "current/theme.name") == "dragon-ball" else "inativo")
    choice = mode()
    print("Modo ·", MODES[choice])
    print("Seguinte ·", SCENES[upcoming(choice)])
    if blocked():
        print("O Omarchy tem o protetor automático desativado ou está em «Manter acordado».")


def launch(force=False, preview=None):
    # The stock menu passes 'force'. It can override the idle switches, but
    # our overlay never runs over a locked or unverifiable session.
    if not force and blocked():
        return
    ready = SHELL.is_file() and SHELL.with_name("Scenes.js").is_file() and shutil.which("qs")
    if not preview and (not ready or read(OMARCHY / "current/theme.name") != "dragon-ball"):
        stock = "omarchy-launch-screensaver"
        os.execvp(stock, [stock] + (["force"] if force else []))
    if not ready:
        raise ValueError("Falta o Quickshell ou a instalação dos protetores está incompleta.")
    locked = subprocess.run(["omarchy-shell", "lock", "isLocked"], capture_output=True,
                            text=True, timeout=3, check=True)
    if locked.stdout.strip() != "false":
        return
    STATE.mkdir(exist_ok=True, parents=True)
    choice = mode()
    index = ORDER.index(preview or upcoming(choice))
    advance = preview is None and choice == "auto"
    if advance and NEXT.is_symlink():
        raise ValueError("Ligação simbólica inesperada no estado da rotação.")
    os.environ["FOUR_STARS_SCENE"] = str(index)
    os.environ["FOUR_STARS_NEXT"] = ORDER[(index + 1) % len(ORDER)] if advance else ""
    # Replace this process so signals from Omarchy reach the overlay. One
    # Quickshell instance covers every output and commits the next scene.
    os.execvp("qs", ["qs", "--no-duplicate", "--path", str(SHELL)])


def notify(message):
    print(message)
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "Four Stars", "Four Stars", message], timeout=3)


def menu():
    # omarchy-menu-select returns the selected label. Avoid shell interpolation.
    current = mode()
    start = f"Iniciar agora · {SCENES[upcoming(current)]}"
    options = {MODES["auto"]: "auto", **{f"Fixar · {label}": key for key, label in SCENES.items()}}
    previews = {f"Ver · {label}": key for key, label in SCENES.items()}
    selected = next(label for label, key in options.items() if key == current)
    enabled = integrated()
    toggle = ("Desativar" if enabled else "Ativar") + " integração no Omarchy"
    result = subprocess.run(["omarchy-menu-select", "Four Stars · Protetores de ecrã",
                             start, *options, *previews, toggle, "--", "--selected", selected, "--width", "580"],
                            capture_output=True, text=True)
    if result.returncode == 1:  # Escape
        return
    result.check_returncode()
    choice = result.stdout.strip()
    if choice == start:
        launch(force=True)
    elif choice in options:
        notify(select(options[choice]))
    elif choice in previews:
        launch(force=True, preview=previews[choice])
    elif choice == toggle:
        notify(configure(not enabled))


def main():
    # The idle service invokes the program with no arguments.
    if not sys.argv[1:]:
        return launch()
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("menu", help="Abrir o seletor do Omarchy.")
    actions.add_parser("status", help="Consultar o modo e o próximo protetor.")
    actions.add_parser("enable", help="Ativar a integração com o tema Dragon Ball.")
    actions.add_parser("disable", help="Repor o protetor original do Omarchy.")
    actions.add_parser("force", help="Abrir o próximo protetor pelo menu.")
    actions.add_parser("select", help="Rodar automaticamente ou fixar um favorito.").add_argument("mode", choices=MODES)
    actions.add_parser("preview", help="Ver uma animação sem avançar a rotação.").add_argument("scene", choices=SCENES)
    args = parser.parse_args()
    if args.action == "status":
        status()
    elif args.action == "force":
        launch(force=True)
    elif args.action == "menu":
        menu()
    elif args.action == "select":
        print(select(args.mode))
    elif args.action == "preview":
        launch(force=True, preview=args.scene)
    else:
        print(configure(args.action == "enable"))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        if sys.argv[1:] == ["menu"]:
            notify(str(error))
        sys.exit(f"Four Stars · {error}")
