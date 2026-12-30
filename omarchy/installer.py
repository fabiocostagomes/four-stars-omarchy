"""Install, verify and roll back Four Stars in the current user's home."""

import argparse
from contextlib import ExitStack, nullcontext
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import NamedTuple
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
# Both Dragon Ball packages use the same installation and updater. Only
# the complete one includes a manifest for the 30 approved JPEG exports.
BUNDLE = (ROOT / "LOCAL_COLLECTION").is_file()
LOCAL = ROOT == HOME / ".local/share/four-stars" or BUNDLE
COMPLETE = BUNDLE and (ROOT / "JPEG.sha256").is_file()
CODE_ONLY = LOCAL and not COMPLETE
SLUG = "dragon-ball" if LOCAL else "four-stars-omarchy"
APP = "four-stars" if LOCAL else "four-stars-omarchy"
UNIT = "four-stars-kame" if LOCAL else "four-stars-omarchy-solar"
WALLPAPER = "10-kame-house-dinamica.jpg" if LOCAL else "4-atlantic-light.jpg"
PREFIX = "dragon-ball/" if LOCAL else ""
FRAME_DIR = "kame-house" if LOCAL else "solar"
SOLAR_SCRIPT = "omarchy/kame.py" if LOCAL else "omarchy/solar.py"
THEME = HOME / ".config/omarchy/themes" / SLUG
DATA = HOME / ".local/share" / APP
STATE = HOME / ".local/state" / APP
OMARCHY = HOME / ".local/state/omarchy"
UNITS = HOME / ".config/systemd/user"
TARGET = HOME / ".config/omarchy/backgrounds" / SLUG / WALLPAPER
RAIN = HOME / ".config" / APP / "rain.enabled"
VISIBLE = THEME / "backgrounds"
VARIANTS = DATA / "variants"
SESSION = OMARCHY / "current/theme/backgrounds"
# Dawn, morning, afternoon, sunset, twilight and night. Also stored in the
# installed manifest so the isolated service needs no imports from the theme.
CYCLES = {
    "01-nuvem-magica-dinamica.jpg": [18, 1, 1, 1, 19, 19],
    "03-shenron-dinamico.jpg": [3, 3, 3, 20, 20, 3],
    "06-eclipse-de-vegeta-dinamico.jpg": [23, 23, 23, 6, 6, 6],
    "24-monte-paozu-dinamico.jpg": [24, 24, 25, 25, 26, 26],
}
GROUPED = {2, 21, 22}.union(*CYCLES.values())
UPDATER = HOME / ".local/bin" / f"{APP}-update"
SAVER = HOME / ".local/bin/four-stars-saver"
POST_UPDATE = HOME / ".config/omarchy/hooks/post-update.d/four-stars-compat"
ENABLED = STATE / "screensaver.enabled"
EXECUTABLES = {UPDATER, SAVER, POST_UPDATE}
INTEGRATION = {"omarchy/four-stars-compat": POST_UPDATE,
               "omarchy/monitor.py": DATA / "omarchy/monitor.py"}
SAVERS = {"omarchy/saver.py": SAVER,
          "omarchy/screensaver/Scenes.js": DATA / "omarchy/screensaver/Scenes.js",
          "omarchy/screensaver/shell.qml": DATA / "omarchy/screensaver/shell.qml",
          "omarchy/four-stars-saver.desktop": HOME / ".local/share/applications/four-stars-saver.desktop"}
BASE_STATE = DATA / ".theme-installed"
SOLAR_STATE = DATA / (".kame-installed" if LOCAL else ".solar-installed")
BACKUP = STATE / "previous.zip"
BLOCK = 256 * 1024
TIMER = UNIT + ".timer"
SERVICE = UNIT + ".service"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SCHEDULE = RUNTIME / "systemd/user" / (TIMER + ".d") / "50-four-stars-solar.conf"
FRAMES = (("1-amanhecer.jpg", "2-meio-dia.jpg", "3-por-do-sol.jpg", "4-crepusculo.jpg", "5-noite.jpg")
          if LOCAL else ("1-dawn.jpg", "2-day.jpg", "3-sunset.jpg", "4-dusk.jpg", "5-night.jpg"))
BASE = {PREFIX + "colors.toml": THEME / "colors.toml",
        "omarchy/update.py": UPDATER,
        "omarchy/installer.py": DATA / "omarchy/installer.py"}
SOLAR = {f"{FRAME_DIR}/{f}": DATA / FRAME_DIR / f for f in FRAMES}
SOLAR.update({SOLAR_SCRIPT: DATA / SOLAR_SCRIPT,
              f"omarchy/{TIMER}": UNITS / TIMER, f"omarchy/{SERVICE}": UNITS / SERVICE})


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise ValueError(f"Versão inválida {value!r}")
    return tuple(map(int, value.split(".")))


class Payload(NamedTuple):
    source: Path | zipfile.Path
    checksum: str


def digest(path, output=None):
    """Hash a file or ZIP member, optionally copying that same byte stream."""
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(BLOCK):
            checksum.update(chunk)
            if output is not None:
                output.write(chunk)
    return checksum.hexdigest()


def check_path(path):
    # Reject redirected destinations, including dangling links in parent directories.
    for parent in (path, *path.parents):
        if parent == HOME or parent == RUNTIME:
            break
        if parent.is_symlink():
            raise ValueError(f"Ligação simbólica inesperada em {parent}")
    if path.exists() and not path.is_file():
        raise ValueError(f"Era esperado um ficheiro em {path}")


# Omarchy runs its two saver commands through a non-interactive Bash login
# shell. Limit the override to those calls. No PATH or system files change.
PROFILE = HOME / ".bash_profile"
HOOK = b"""
# >>> Four Stars screensaver >>>
case ${BASH_EXECUTION_STRING-} in
  *omarchy-launch-screensaver|*"omarchy-launch-screensaver force")
    if [[ -x "$HOME/.local/bin/four-stars-saver" && -r "$HOME/.local/state/omarchy/current/theme.name" &&
          $(<"$HOME/.local/state/omarchy/current/theme.name") == dragon-ball ]]; then
      hash -p "$HOME/.local/bin/four-stars-saver" omarchy-launch-screensaver
    fi ;;
esac
# <<< Four Stars screensaver <<<
"""


def saver_profile(enable):
    """Only add/remove this exact block, preserving the rest byte for byte."""
    check_path(PROFILE)
    if not PROFILE.exists():
        if not enable:
            return {}
        if any((HOME / name).exists() for name in (".bash_login", ".profile")):
            raise ValueError("A criação de ~/.bash_profile ocultaria o teu perfil de início de sessão.")
    else:
        info = PROFILE.stat()
        if info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError("O perfil de início de sessão não é um ficheiro pessoal independente.")
    raw = PROFILE.read_bytes() if PROFILE.exists() else b""
    clean = raw.replace(HOOK, b"", 1)
    if b"Four Stars screensaver" in clean:
        raise ValueError("Há um bloco Four Stars duplicado ou modificado em ~/.bash_profile.")
    if enable == (clean != raw):
        return {}
    wanted = raw + HOOK if enable else clean
    subprocess.run(["/usr/bin/bash", "--noprofile", "--norc", "-n"], env={}, input=wanted, check=True)
    return {PROFILE: wanted}


def install_mode(path):
    if path == PROFILE:
        return (path.stat().st_mode & 0o777) if path.exists() else 0o600
    return 0o755 if path in EXECUTABLES else 0o644


def destinations(marker, names, hidden=()):
    """Only these destinations may be written or pruned, even from a saved manifest."""
    if marker == SOLAR_STATE:
        if set(names) != SOLAR.keys() or hidden:
            raise ValueError("O registo do complemento solar está incompleto.")
        return SOLAR
    files = BASE.copy()
    # Older backups have none of the four entries. Accept only a complete set.
    if LOCAL and SAVERS.keys() & set(names):
        files.update(SAVERS)
    if LOCAL and INTEGRATION.keys() & set(names):
        files.update(INTEGRATION)
    numbers = set()
    for name in names:
        if name in files:
            continue
        match = re.fullmatch(re.escape(PREFIX) + r"backgrounds/([0-9]+)-[^/\n]+\.jpg", name)
        if not match or Path(name).name == TARGET.name:
            raise ValueError(f"Nome de fundo inválido {name!r}")
        number = int(match[1])
        if not number or number in numbers or number == (10 if LOCAL else 4):
            raise ValueError(f"Numeração de fundo inválida ou repetida em {name}")
        numbers.add(number)
        if name in hidden and (not LOCAL or number not in GROUPED):
            raise ValueError(f"Variante desconhecida em {name}")
        files[name] = (VARIANTS if name in hidden else VISIBLE) / Path(name).name
    if not set(hidden) <= set(names) - BASE.keys() - SAVERS.keys() - INTEGRATION.keys():
        raise ValueError("Lista de variantes inválida.")
    if not numbers or set(names) != files.keys():
        raise ValueError("Faltam fundos ou ficheiros do tema.")
    return files


def paths(marker, state):
    return destinations(marker, state["files"], state.get("hidden", ()))


def numbered(state):
    return {int(Path(name).name.split("-", 1)[0]): name for name in state["files"]
            if name.startswith(PREFIX + "backgrounds/")}


def active_theme():
    name = OMARCHY / "current/theme.name"
    return name.is_file() and name.read_text().strip() == SLUG


def selected():
    link = OMARCHY / "current/background"
    if link.is_symlink():
        path = link.resolve()
        if path.parent != SESSION or active_theme():
            yield path
        # Omarchy saves a theme's last image when leaving the theme.
        if active_theme() and path.is_file():
            return
    saved = OMARCHY / "theme-backgrounds" / SLUG
    if saved.is_file() and not saved.is_symlink():
        yield Path(saved.read_text().strip())


def layout(state, group, rain):
    """Keep the user's current and remembered fixed choices selectable."""
    pinned = {p.name for p in selected() if p.parent in (VISIBLE, SESSION)}
    hidden = [name for n, name in numbered(state).items()
              if group and n in GROUPED and (n != 22 or rain) and Path(name).name not in pinned]
    return dict(state, hidden=sorted(hidden), grouped=group)


def outputs(solar, base=None):
    """Return each managed output and the source checksums allowed there."""
    result = {TARGET: {f: solar["files"][FRAME_DIR + "/" + f] for f in FRAMES}}
    if solar.get("cycles"):
        if base is None:
            base = read_state(BASE_STATE)
        originals = {n: (Path(key).name, base["files"][key]) for n, key in numbered(base).items()}
        result[TARGET].update(originals[n] for n in (21, 22))
        for name, sequence in solar["cycles"].items():
            result[TARGET.parent / name] = dict(originals[n] for n in sequence)
    return result


def read_state(marker, raw=None):
    state = json.loads(marker.read_bytes() if raw is None else raw)
    version(state["version"])
    hashes = state["files"]
    if not isinstance(hashes, dict) or not all(isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h)
                                               for h in hashes.values()):
        raise ValueError(f"Registo de integridade inválido em {marker.name}")
    paths(marker, state)
    if (LOCAL and marker == BASE_STATE and version(state["version"]) >= (1, 4, 0)
            and not SAVERS.keys() <= hashes.keys()):
        raise ValueError("O registo dos protetores de ecrã está incompleto.")
    if (LOCAL and marker == BASE_STATE and version(state["version"]) >= (1, 4, 1)
            and not INTEGRATION.keys() <= hashes.keys()):
        raise ValueError("O registo de integração com o Omarchy está incompleto.")
    if "cycles" in state and (not LOCAL or marker != SOLAR_STATE or state["cycles"] != CYCLES):
        raise ValueError("Registo de conjuntos dinâmicos inválido.")
    return state


def inspect_files(marker):
    check_path(marker)
    state = read_state(marker)
    issues = []
    for name, path in paths(marker, state).items():
        try:
            check_path(path)
            if digest(path) != state["files"][name]:
                issues.append(f"Conteúdo modificado em {path}")
        except (OSError, ValueError) as error:
            issues.append(str(error))
    if marker == BASE_STATE:
        for path in EXECUTABLES.intersection(paths(marker, state).values()):
            if not os.access(path, os.X_OK):
                issues.append(f"Falta a permissão de execução de {path.name}.")
    if marker == SOLAR_STATE:
        for target, choices in outputs(state).items():
            check_path(target)
            if not target.is_file() or digest(target) not in choices.values():
                issues.append(f"A imagem dinâmica {target.name} está em falta ou foi modificada.")
    return state, issues


def artwork():
    """Reject partial, misnumbered or substituted artwork before changing the installation."""
    expected = {}
    manifest = ROOT / "JPEG.sha256"
    if manifest.is_symlink():
        raise ValueError("Manifesto de imagens inválido.")
    for line in manifest.read_text().splitlines():
        checksum, _, key = line.partition("  ")
        if not re.fullmatch(r"[0-9a-f]{64}", checksum) or key in expected:
            raise ValueError("Manifesto de imagens inválido.")
        expected[key] = checksum
    phases = {f"{FRAME_DIR}/{name}" for name in FRAMES}
    stills = [k for k in expected if k.startswith(PREFIX + "backgrounds/")]
    destinations(BASE_STATE, [*BASE, *stills])
    if (set(expected) != phases.union(stills)
            or set(numbered({"files": stills})) != set(range(1, 27)) - {10}):
        raise ValueError("A coleção requer 25 fundos fixos e 5 fases solares.")
    return expected


def package(marker, release, images=None):
    """The small update keeps registered artwork. The full ZIP can install it afresh."""
    if CODE_ONLY:
        check_path(marker)
        if not marker.is_file():
            raise ValueError("Este pacote só atualiza instalações existentes. Usa Four-Stars-Dragon-Ball-4K.zip ou Four-Stars-Omarchy.zip.")
        previous = read_state(marker)
        if version(previous["version"]) < (1, 1, 0):
            raise ValueError("A coleção local requer a versão 1.1.0 ou posterior.")
        # Do not scan HOME for new pictures, regroup a pinned choice or trust
        # archive-supplied replacements for local files, even in a custom ZIP.
        state = dict(previous, version=release, files=previous["files"].copy())
        names = [k for k in state["files"] if k.startswith("omarchy/")]
        if marker == BASE_STATE:
            names.extend(k for k in (*SAVERS, *INTEGRATION) if k not in names)
    else:
        names = list(SOLAR if marker == SOLAR_STATE else BASE)
        if marker == BASE_STATE:
            if COMPLETE:
                names.extend((*SAVERS, *INTEGRATION))
                names.extend(k for k in images if k.startswith(PREFIX + "backgrounds/"))
            else:
                names.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT / "backgrounds").glob("*.jpg")))
        destinations(marker, names)
        state = {"version": release, "files": {}}
        if COMPLETE and marker == SOLAR_STATE:
            state["cycles"] = CYCLES
    for name in names:
        src = ROOT / name
        if src.is_symlink() or not src.is_file() or not src.stat().st_size:
            raise ValueError(f"Ficheiro em falta ou inválido no pacote {name}")
        state["files"][name] = digest(src)
        if images and name in images and state["files"][name] != images[name]:
            raise ValueError(f"A imagem {name} não coincide com a soma SHA-256 da coleção.")
    return state


def plan(marker, wanted, source, rollback=False):
    """Preflight all paths before writing anything. Never prune an unknown file."""
    check_path(marker)
    old, previous = {}, {}
    if marker.is_file():
        state = read_state(marker)
        if not rollback and version(state["version"]) > version(wanted["version"]):
            raise ValueError("Já existe uma versão mais recente neste computador.")
        old = state["files"]
        previous = paths(marker, state)
    hashes = wanted["files"]
    files = paths(marker, wanted)
    changes = {}
    for name, dest in previous.items():
        if dest == files.get(name):
            continue
        check_path(dest)
        if dest.exists():
            if digest(dest) != old.get(name, hashes.get(name)):
                raise ValueError(f"Ficheiro local diferente em {dest}. Guarda as tuas alterações antes de atualizar.")
            changes[dest] = None
    for name, dest in files.items():
        check_path(dest)
        current = digest(dest) if dest.exists() else None
        if current == hashes.get(name) and (dest not in EXECUTABLES or os.access(dest, os.X_OK)):
            continue
        if current is not None and current not in (old.get(name), hashes.get(name)):
            raise ValueError(f"Ficheiro local diferente em {dest}. Guarda as tuas alterações antes de atualizar.")
        if CODE_ONLY and source == ROOT and not name.startswith("omarchy/"):
            raise ValueError(f"Falta o ficheiro local {dest}. Recupera-o antes de atualizar.")
        # A ZIP can pass its CRC check but disagree with the saved manifest.
        # Reject it before stopping the timer, including during a dry run.
        if rollback and digest(source / name) != hashes[name]:
            raise ValueError(f"Falhou a verificação de {name}")
        changes[dest] = Payload(source / name if source else previous[name], hashes[name])
    raw = json.dumps(wanted, sort_keys=True, indent=2).encode()
    if not marker.exists() or marker.read_bytes() != raw:
        changes[marker] = raw
    return changes


def write(path, content, mode):
    if content is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        pending = Path(tmp.name)
        try:
            if isinstance(content, Path):
                pending.unlink()
                pending.symlink_to(content)
            else:
                if isinstance(content, Payload):
                    if digest(content.source, tmp) != content.checksum:
                        raise ValueError(f"Falhou a verificação de {path}")
                else:
                    tmp.write(content)
                tmp.flush()
                pending.chmod(mode)
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def systemctl(*args, check=True):
    return subprocess.run(["systemctl", "--user", *args], check=check,
                          stdout=subprocess.DEVNULL, timeout=40).returncode == 0


def snapshot(path, saved):
    if path.is_symlink():
        return path.readlink(), 0
    if path.exists():
        with saved.open("xb") as output:
            checksum = digest(path, output)
        return Payload(saved, checksum), path.stat().st_mode & 0o777
    return None


def make_backup(release, include_solar, stage):
    """Build the next backup beside the old one. A dry run only verifies inputs."""
    output = stage / BACKUP.name if stage else None
    with zipfile.ZipFile(output, "x") if output else nullcontext() as archive:
        if archive:
            archive.writestr("UPGRADED_TO", release)
        for marker in ([BASE_STATE, SOLAR_STATE] if include_solar else [BASE_STATE]):
            state = read_state(marker)
            if archive:
                archive.writestr(marker.name, marker.read_bytes())
            for name, path in paths(marker, state).items():
                check_path(path)
                with archive.open(name, "w") if archive else nullcontext() as member:
                    value = digest(path, member)
                if value != state["files"][name]:
                    raise ValueError(f"Não foi possível guardar a versão anterior. Verifica {path}")
    if output:
        output.chmod(0o600)


def restore_plan(archive):
    if archive.testzip():
        raise ValueError("Cópia anterior danificada.")
    current = read_state(BASE_STATE)["version"]
    state = read_state(BASE_STATE, archive.read(BASE_STATE.name))
    if (archive.read("UPGRADED_TO").decode() != current
            or version(state["version"]) >= version(current)):
        raise ValueError("Esta cópia não corresponde à versão instalada.")
    source = zipfile.Path(archive)
    if not SOLAR_STATE.is_file():
        # The user may have removed the add-on since this backup was made.
        state.pop("hidden", None)
        state.pop("grouped", None)
    elif state.get("grouped"):
        state = layout(state, True, RAIN.is_file())
    changes = plan(BASE_STATE, state, source, rollback=True)
    if (SAVER in changes and changes[SAVER] is None and PROFILE.is_file()
            and not PROFILE.is_symlink() and HOOK in PROFILE.read_bytes()):
        changes.update(saver_profile(False))
    solar = None
    if SOLAR_STATE.name in archive.namelist() and SOLAR_STATE.is_file():
        solar = read_state(SOLAR_STATE, archive.read(SOLAR_STATE.name))
        changes.update(plan(SOLAR_STATE, solar, source, rollback=True))
    return state, solar, changes


def preserve_selection(changes):
    """Move a direct reference only when a renamed image is byte-for-byte identical."""
    removed = {path for path, data in changes.items()
               if data is None and path.parent == THEME / "backgrounds"}
    if not removed:
        return
    link = OMARCHY / "current/background"
    remembered = OMARCHY / "theme-backgrounds" / SLUG
    renamed = {data.checksum: path for path, data in changes.items()
               if path.parent == THEME / "backgrounds" and data is not None}
    if link.is_symlink() and (path := link.resolve()) in removed:
        if digest(path) not in renamed:
            raise ValueError("O fundo selecionado vai ser retirado. Escolhe outro antes de continuar.")
        changes[link] = renamed[digest(path)]
    if remembered.is_file() and not remembered.is_symlink():
        saved = Path(remembered.read_text().strip())
        if saved.parent in (THEME / "backgrounds", OMARCHY / "current/theme/backgrounds"):
            old = THEME / "backgrounds" / saved.name
            if old in removed and (new := renamed.get(digest(old))):
                changes[remembered] = (str(saved.with_name(new.name)) + "\n").encode()


def sync_session(changes, base):
    """Update only verified copies of our pictures in Omarchy's active theme."""
    if not base or not SESSION.is_dir() or not active_theme():
        return
    for name in numbered(base).values():
        visible = VISIBLE / Path(name).name
        if visible not in changes:
            continue
        copy = SESSION / visible.name
        check_path(copy)
        if changes[visible] is None:
            if copy.exists() and digest(copy) == base["files"][name]:
                if copy in selected():
                    raise ValueError("A seleção mudou durante a instalação. Volta a tentar.")
                changes[copy] = None
        elif not copy.exists():
            changes[copy] = changes[visible]


def protect_outputs(changes, solar, base):
    """Validate managed images before an upgrade, downgrade or removal."""
    old = {}
    if SOLAR_STATE.exists():
        old = outputs(read_state(SOLAR_STATE))
    wanted = outputs(solar, base) if solar else {}
    for path in old.keys() | wanted.keys():
        check_path(path)
        if path not in wanted and path in selected():
            raise ValueError("Escolhe um fundo fixo antes de remover o conjunto selecionado.")
        if not path.exists():
            continue
        actual = digest(path)
        if path not in old or actual not in old[path].values():
            raise ValueError(f"O fundo em {path} foi alterado localmente.")
        if path not in wanted:
            changes[path] = None
        elif actual not in wanted[path].values():
            # A stopped timer must still display a valid frame after a downgrade.
            name = next((f for f, h in old[path].items() if h == actual and f in wanted[path]),
                        next(iter(wanted[path])))
            frame = (DATA / FRAME_DIR / name if name in FRAMES else
                     paths(BASE_STATE, base)[PREFIX + "backgrounds/" + name])
            changes[path] = changes.get(frame, Payload(frame, wanted[path][name]))
    return set(wanted)


def apply(changes, refresh, new_install, markers, stage, rollback, base, targets):
    """Restore the replaced files and the previous timer state on failure."""
    previous = {}
    created = set()
    if refresh:
        check_path(SCHEDULE)
        systemctl("show-environment")
        running = systemctl("is-active", "--quiet", TIMER, check=False)
    try:
        if refresh and running:
            systemctl("stop", TIMER, SERVICE)
        # Release the switcher's lock before starting the service, which also takes it.
        with ExitStack() as stack:
            if RUNTIME.is_dir() and changes:
                lock = stack.enter_context((RUNTIME / "omarchy-theme-set.lock").open("a"))
                fcntl.flock(lock, fcntl.LOCK_EX)
            preserve_selection(changes)
            sync_session(changes, base)
            if any(path in selected() for path, data in changes.items()
                   if data is None and path.parent == TARGET.parent):
                raise ValueError("A seleção mudou durante a instalação. Volta a tentar.")
            ordered = sorted(changes, key=lambda p: (changes[p] is None, isinstance(changes[p], Path)))
            affected = set(ordered)
            if refresh:
                affected.update(targets | {SCHEDULE})
            previous = {path: snapshot(path, stage / str(i)) for i, path in enumerate(affected)}
            created = {p for path in previous for p in path.parents if not p.exists()}
            if refresh:
                SCHEDULE.unlink(missing_ok=True)
            for path in ordered:
                write(path, changes[path], install_mode(path))
        if refresh:
            systemctl("daemon-reload")
            if running or new_install or any(not p.exists() for p in targets):
                systemctl("start", SERVICE)
                if not TARGET.is_file() or not TARGET.stat().st_size:
                    raise ValueError("O serviço não criou a imagem dinâmica.")
            if new_install:
                systemctl("enable", "--now", TIMER)
            elif running:
                systemctl("start", TIMER)
            if running or new_install:
                systemctl("is-active", "--quiet", TIMER)
        for marker in markers:
            _, problems = inspect_files(marker)
            if problems:
                raise ValueError("\n".join(problems))
        # Commit the backup last. Failures before this point leave the original intact.
        if rollback:
            BACKUP.unlink()
        elif (stage / BACKUP.name).exists():
            (stage / BACKUP.name).replace(BACKUP)
    except (Exception, KeyboardInterrupt):
        if refresh and new_install:
            systemctl("disable", "--now", TIMER, check=False)
        for path, saved in reversed(previous.items()):
            if saved is None:
                path.unlink(missing_ok=True)
            else:
                write(path, *saved)
        for directory in sorted(created, key=lambda p: len(p.parts), reverse=True):
            try:
                directory.rmdir()
            except OSError:
                pass  # Keep a directory if another program put something in it.
        if refresh:
            systemctl("daemon-reload", check=False)
            if running:
                systemctl("start", TIMER, check=False)
        raise


def install(args, stage, archive):
    fresh = not SOLAR_STATE.exists()
    previous = read_state(BASE_STATE) if BASE_STATE.is_file() else None
    solar = None
    changes = {}
    settings = args.group or args.show_all or args.rain_on or args.rain_off
    if settings:
        if not previous or fresh or not read_state(SOLAR_STATE).get("cycles"):
            raise ValueError("Instala primeiro o pacote completo com os conjuntos dinâmicos.")
        check_path(RAIN)
        if RAIN.is_file() and RAIN.read_bytes() != b"open-meteo\n":
            raise ValueError(f"Ficheiro local diferente em {RAIN}.")
        rain = args.rain_on or (RAIN.is_file() and not args.rain_off)
        group = args.group or (previous.get("grouped", True) and not args.show_all)
        base = layout(previous, group, rain)
        changes = plan(BASE_STATE, base, None)
        if rain != RAIN.is_file():
            changes[RAIN] = b"open-meteo\n" if rain else None
        solar = read_state(SOLAR_STATE)
    elif args.rollback:
        base, solar, changes = restore_plan(archive)
    else:
        release = (ROOT / "VERSION").read_text().strip()
        version(release)
        if args.solar_only and not (THEME / "colors.toml").is_file():
            raise ValueError("Instala primeiro o tema Four Stars Omarchy.")
        # A code update must never add a timer. Reinstalling the full edition
        # must also preserve the grouping of an existing solar installation.
        include_solar = not fresh if CODE_ONLY else not args.base_only or (COMPLETE and not fresh)
        images = artwork() if COMPLETE else None
        if include_solar and fresh and any(p.exists() for p in [TARGET, *SOLAR.values()]):
            raise ValueError("Há ficheiros do complemento solar sem identificação do instalador.")
        base = previous if args.solar_only else package(BASE_STATE, release, images)
        if include_solar:
            if COMPLETE:
                base = layout(base, (previous or {}).get("grouped", True), RAIN.is_file())
            solar = package(SOLAR_STATE, release, images)
            changes.update(plan(SOLAR_STATE, solar, ROOT))
        if not args.solar_only:
            changes.update(plan(BASE_STATE, base, ROOT))
        if BASE_STATE in changes and previous and previous["version"] != release:
            check_path(BACKUP)
            make_backup(release, include_solar and not fresh, stage)

    if LOCAL and args.rollback and POST_UPDATE in changes and changes[POST_UPDATE] is None:
        changes.update(saver_preference(False))
    elif (LOCAL and not args.rollback and not settings and not ENABLED.exists()
          and PROFILE.is_file() and not PROFILE.is_symlink() and HOOK in PROFILE.read_bytes()):
        changes.update(saver_preference(True))
    targets = protect_outputs(changes, solar, base) if solar else set()
    refresh = bool(solar and (any(not path.exists() for path in targets) or RAIN in changes
                              or set(SOLAR.values()) & changes.keys() or targets & changes.keys()))
    label = "Dragon Ball" if LOCAL else "Atlantic Light" if args.solar_only else "Four Stars"
    release = (solar if args.solar_only else base)["version"]
    if args.dry_run:
        preserve_selection(changes)
        sync_session(changes, base)
        count = sum(value is None for value in changes.values())
        print(f"{label} {release} · {len(changes) - count} ficheiros a instalar, {count} a retirar. Nada foi alterado.")
        return
    markers = [] if args.solar_only else [BASE_STATE]
    if solar:
        markers.append(SOLAR_STATE)
    apply(changes, refresh, fresh, markers, stage, args.rollback, base, targets)
    if settings:
        print(f"Variantes agrupadas · {len(base['hidden'])} · Chuva automática · {'ativa' if RAIN.is_file() else 'inativa'}")
    else:
        print(f"{label} {release} instalado. O tema e o fundo selecionados foram preservados.")


def remove_addon(stage):
    if not SOLAR_STATE.exists():
        print("O complemento não está instalado.")
        return
    check_path(SOLAR_STATE)
    if SOLAR_STATE.stat().st_size:
        solar = read_state(SOLAR_STATE)
        for key, path in SOLAR.items():
            check_path(path)
            if path.exists() and digest(path) != solar["files"][key]:
                raise ValueError(f"Ficheiro local diferente em {path}.")
    changes = {p: None for p in (*SOLAR.values(), SOLAR_STATE, SCHEDULE, RUNTIME / (UNIT + ".applied"))}
    for path in changes:
        check_path(path)
    protect_outputs(changes, None, None)
    base = None
    if BASE_STATE.is_file():
        base = read_state(BASE_STATE)
        if "grouped" in base:
            base.pop("hidden", None)
            base.pop("grouped")
            changes.update(plan(BASE_STATE, base, None))
    running = systemctl("is-active", "--quiet", TIMER, check=False)
    enabled = systemctl("is-enabled", "--quiet", TIMER, check=False)
    systemctl("disable", "--now", TIMER)
    try:
        systemctl("stop", SERVICE)
        apply(changes, False, False, [BASE_STATE] if base else [], stage, False, base, set())
    except (Exception, KeyboardInterrupt):
        if enabled:
            systemctl("enable", TIMER, check=False)
        if running:
            systemctl("start", TIMER, check=False)
        raise
    systemctl("daemon-reload")
    print("Complemento removido. Todos os fundos fixos estão disponíveis.")


def saver_preference(enable):
    """Remember opt-in independently so a replaced login profile can be detected."""
    check_path(ENABLED)
    if ENABLED.exists() and ENABLED.read_bytes() != b"enabled\n":
        raise ValueError(f"Ficheiro local diferente em {ENABLED}.")
    if ENABLED.exists() == enable:
        return {}
    return {ENABLED: b"enabled\n" if enable else None}


def compatibility():
    """Check the Omarchy call sites, without launching a saver or changing idle settings."""
    issues = []
    raw = PROFILE.read_bytes() if PROFILE.is_file() and not PROFILE.is_symlink() else b""
    if b"Four Stars screensaver" not in raw and not ENABLED.exists():
        print("Integração dos protetores inativa por opção.")
        return issues
    if raw.count(HOOK) != 1 or raw.count(b"Four Stars screensaver") != 2:
        issues.append("Bloco Four Stars em falta ou alterado em ~/.bash_profile.")
    for command in ("qs", "omarchy-shell", "omarchy-menu-select", "omarchy-launch-screensaver"):
        if not shutil.which(command):
            issues.append(f"Comando indisponível · {command}")
    base = Path(os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy")
    # Require the known launch contract, not a particular distribution version.
    login = r'"bash"\s*,\s*"-lc"\s*,\s*command\b'
    checks = {
        "shell/plugins/services/idle/Service.qml": (login, r'\bomarchy-launch-screensaver["\']'),
        "shell/Commons/Util.qml": (login,),
        "default/omarchy/omarchy-menu.jsonc": (r'"action"\s*:\s*"omarchy-launch-screensaver force"',),
    }
    for relative, patterns in checks.items():
        try:
            content = (base / relative).read_text()
            if all(re.search(pattern, content) for pattern in patterns):
                continue
        except (OSError, UnicodeError):
            pass
        issues.append(f"Confirmar o comando de arranque em {relative}.")
    if active_theme():
        try:
            result = subprocess.run(["/usr/bin/bash", "-lc", "type -p omarchy-launch-screensaver"],
                                    capture_output=True, timeout=4, check=True)
            if result.stdout.splitlines()[-1:] != [os.fsencode(SAVER)] or not os.access(SAVER, os.X_OK):
                issues.append("O Bash do Omarchy não selecionou four-stars-saver.")
        except (OSError, subprocess.SubprocessError):
            issues.append("Não foi possível verificar o Bash de início de sessão.")
    else:
        print("Tema Dragon Ball inativo · resolução do comando adiada.")
    if not issues:
        print("Compatibilidade com o Omarchy · menu e inatividade reconhecidos.")
    return issues


def doctor():
    """Inspect installed files and timer locally. Do not repair or change the selection."""
    issues = []

    def inspect(marker, title):
        state, problems = inspect_files(marker)
        issues.extend(problems)
        print(f"{title} {state['version']} · {len(state['files'])} ficheiros registados")
        return state

    base = inspect(BASE_STATE, "Four Stars")
    count = sum(name.startswith(PREFIX + "backgrounds/") for name in base["files"])
    print(f"Fundos fixos · {count} · variantes agrupadas · {len(base.get('hidden', []))}")
    if LOCAL and "omarchy/saver.py" in base["files"]:
        print("Protetores de ecrã · 4 · four-stars-saver menu")
        issues.extend(compatibility())
    current = OMARCHY / "current"
    if active_theme():
        if not (current / "background").is_file():
            issues.append("A seleção do fundo está incompleta. Escolhe um fundo com Super + Ctrl + W.")
        else:
            print(f"Fundo selecionado · {(current / 'background').resolve().name}")
    if SOLAR_STATE.exists():
        solar = inspect(SOLAR_STATE, "Complemento solar")
        for target, choices in outputs(solar, base).items():
            image = digest(target) if target.is_file() else None
            frame = next((f for f, h in choices.items() if h == image), None)
            print(f"{target.name} · {frame or 'por verificar'}")
        if solar.get("cycles") and RAIN.is_file():
            status = "previsão indisponível, ciclo solar"
            try:
                cached = json.loads((STATE / "rain.json").read_text())
                today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
                if cached["day"] == today.timestamp() and isinstance(cached["wet"], list):
                    status = f"previsão de hoje · {len(cached['wet'])} h de chuva"
            except (OSError, KeyError, ValueError, TypeError):
                pass
            print(f"Chuva automática · Open-Meteo · {status}")
        elif LOCAL:
            print("Chuva automática inativa.")
        if systemctl("is-active", "--quiet", TIMER, check=False):
            next_run = subprocess.run(["systemctl", "--user", "show", TIMER, "--value",
                                       "-p", "NextElapseUSecRealtime"], text=True,
                                      capture_output=True, timeout=10, check=True).stdout.strip()
            print(f"Temporizador ativo · próxima execução {next_run or 'desconhecida'}")
            if not next_run or next_run == "n/a":
                issues.append("Não há uma próxima execução agendada.")
            if version(solar["version"]) >= (1, 0, 2) and not SCHEDULE.is_file():
                issues.append(f"Falta o horário solar. Executa systemctl --user start {SERVICE}.")
        else:
            issues.append("Temporizador parado. Se foi intencional, podes mantê-lo assim.")
        if not systemctl("is-enabled", "--quiet", TIMER, check=False):
            issues.append("O temporizador não está configurado para iniciar com a sessão.")
        if systemctl("is-failed", "--quiet", SERVICE, check=False):
            issues.append(f"O serviço falhou. Consulta systemctl --user status {SERVICE}.")
    else:
        print("Complemento solar não instalado.")
    if BACKUP.exists():
        check_path(BACKUP)
        with zipfile.ZipFile(BACKUP) as archive:
            saved = read_state(BASE_STATE, archive.read(BASE_STATE.name))["version"]
            if archive.testzip() or archive.read("UPGRADED_TO").decode() != base["version"]:
                issues.append("A cópia anterior não é válida para esta instalação.")
            else:
                print(f"Versão anterior guardada · {saved}")
    if issues:
        for problem in issues:
            print(f"Verificar · {problem}", file=sys.stderr)
        sys.exit(1)
    print("Diagnóstico concluído sem problemas.")


def service_stats():
    """Read the manager's last measurements without starting or waking any unit."""
    keys = ("Id,ActiveState,CPUUsageNSec,MemoryPeak,ExecMainStartTimestamp,"
            "ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic,"
            "NextElapseUSecRealtime,WakeSystem")
    try:
        result = subprocess.run(
            ["systemctl", "--user", "show", SERVICE, TIMER, "--property=" + keys, "--no-pager"],
            capture_output=True, text=True, timeout=5, env=dict(os.environ, LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return {}
    units = {}
    for group in result.stdout.split("\n\n"):
        props = dict(line.split("=", 1) for line in group.splitlines() if "=" in line)
        if props.get("Id") in (SERVICE, TIMER):
            units[props["Id"]] = props
    return units


def performance():
    """Show logical sizes and measured systemd counters. Never decode images or run a benchmark."""
    def size(path):
        check_path(path)
        return path.stat().st_size if path.exists() else 0

    def footprint(marker, state):
        return size(marker) + sum(size(path) for path in paths(marker, state).values())

    def mib(value):
        return f"{value / 2**20:.2f} MiB"

    base = read_state(BASE_STATE)
    theme = footprint(BASE_STATE, base)
    solar = 0
    if SOLAR_STATE.exists():
        state = read_state(SOLAR_STATE)
        solar = footprint(SOLAR_STATE, state) + sum(size(p) for p in outputs(state, base))
    backup = size(BACKUP)
    print(f"Four Stars {base['version']} · tamanho lógico dos ficheiros")
    print(f"Tema e ferramentas · {mib(theme)}")
    print(f"Fundos dinâmicos · {mib(solar)}")
    print(f"Cópia anterior · {mib(backup)}")
    print(f"Total · {mib(theme + solar + backup)}")
    if LOCAL and "omarchy/saver.py" in base["files"]:
        check_path(SAVER)
        if SAVER.is_file() and digest(SAVER) == base["files"]["omarchy/saver.py"]:
            sys.stdout.flush()
            subprocess.run([sys.executable, "-I", SAVER, "performance"], check=True, timeout=5)
        else:
            print("Métricas dos protetores indisponíveis. Verifica a instalação com --doctor.")
    if not solar:
        print("Complemento solar não instalado.")
        return

    units = service_stats()
    service, timer = units.get(SERVICE, {}), units.get(TIMER, {})
    if not units:
        print("Métricas do systemd indisponíveis nesta sessão.")
        return
    unknown = "indisponível"

    def counter(key):
        raw = service.get(key, "")
        # UINT64_MAX marks an unavailable cgroup counter.
        return int(raw) if raw.isdecimal() and int(raw) < 2**64 - 1 else None

    start = counter("ExecMainStartTimestampMonotonic")
    end = counter("ExecMainExitTimestampMonotonic")
    duration = f"{(end - start) / 1000:.1f} ms" if start and end and end >= start else unknown
    cpu, peak = counter("CPUUsageNSec"), counter("MemoryPeak")
    states = {"active": "ativo", "inactive": "inativo", "failed": "falhou", "activating": "a iniciar"}
    print(f"Serviço solar · {states.get(service.get('ActiveState'), unknown)}")
    print(f"Último arranque · {service.get('ExecMainStartTimestamp') or unknown}")
    print(f"Duração · {duration}")
    print("Tempo de CPU ·", f"{cpu / 1e6:.1f} ms" if cpu is not None else unknown)
    print("Pico de memória ·", mib(peak) if peak is not None else unknown)
    print(f"Temporizador · {states.get(timer.get('ActiveState'), unknown)}")
    print(f"Próxima execução · {timer.get('NextElapseUSecRealtime') or unknown}")
    wake = {"yes": "sim", "no": "não"}.get(timer.get("WakeSystem"), unknown)
    print(f"Acorda o computador · {wake}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    parser.set_defaults(solar_only=False, group=False, show_all=False, rain_on=False, rain_off=False)
    # Earlier updaters pass --base-only when the solar add-on is absent.
    mode.add_argument("--base-only", action="store_true",
                      help=argparse.SUPPRESS if CODE_ONLY else "Instalar só os fundos fixos e o atualizador.")
    if LOCAL:
        mode.add_argument("--compatibility", action="store_true", help="Verificar o arranque pelo Omarchy.")
        mode.add_argument("--saver", choices=("on", "off"), help=argparse.SUPPRESS)
        mode.add_argument("--show-all", action="store_true", help="Mostrar também todas as variantes fixas.")
        mode.add_argument("--group", action="store_true", help="Agrupar as variantes dos fundos dinâmicos.")
        mode.add_argument("--rain-on", action="store_true", help="Ativar a previsão diária do Open-Meteo.")
        mode.add_argument("--rain-off", action="store_true", help="Desativar a previsão e voltar ao ciclo solar.")
    else:
        mode.add_argument("--solar-only", action="store_true", help="Instalar apenas o complemento solar.")
    mode.add_argument("--rollback", action="store_true", help="Repor a versão local anterior.")
    mode.add_argument("--doctor", action="store_true", help="Verificar a instalação sem a alterar.")
    mode.add_argument("--performance", action="store_true", help="Consultar tempos, memória e espaço local.")
    mode.add_argument("--remove-addon", action="store_true", help="Remover o complemento solar.")
    parser.add_argument("--dry-run", action="store_true", help="Procurar conflitos sem instalar.")
    args = parser.parse_args()
    if args.remove_addon and args.dry_run:
        parser.error("--remove-addon não aceita --dry-run")
    if getattr(args, "compatibility", False):
        problems = compatibility()
        for problem in problems:
            print(f"Verificar · {problem}", file=sys.stderr)
        sys.exit(int(bool(problems)))
    if args.doctor:
        return doctor()
    if args.performance:
        return performance()
    with ExitStack() as stack:
        stage = archive = None
        if not args.dry_run:
            path = STATE / "install.lock"
            check_path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            lock = stack.enter_context(path.open("a"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=STATE, prefix=".install-")))
        if getattr(args, "saver", None):
            enable = args.saver == "on"
            if enable and (not os.access(SAVER, os.X_OK) or not shutil.which("qs")):
                raise ValueError("Instala a edição Dragon Ball e o Quickshell antes de ativar os protetores.")
            changes = saver_profile(enable)
            changes.update(saver_preference(enable))
            if not args.dry_run:
                apply(changes, False, False, [], stage, False, None, set())
            print("Protetores Four Stars ·", "ativados" if enable else "desativados",
                  "· simulação" if args.dry_run else "")
            return
        if args.remove_addon:
            return remove_addon(stage)
        if args.rollback:
            check_path(BACKUP)
            if not BACKUP.is_file():
                raise ValueError("Não há uma versão anterior guardada.")
            archive = stack.enter_context(zipfile.ZipFile(BACKUP))
        install(args, stage, archive)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        sys.exit(f"Não foi possível concluir a operação. {error}")
