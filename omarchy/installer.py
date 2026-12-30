"""Install, verify and roll back Four Stars in the current user's home."""

import argparse
from contextlib import ExitStack, nullcontext
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import NamedTuple
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
THEME = HOME / ".config/omarchy/themes/four-stars-omarchy"
DATA = HOME / ".local/share/four-stars-omarchy"
STATE = HOME / ".local/state/four-stars-omarchy"
OMARCHY = HOME / ".local/state/omarchy"
UNITS = HOME / ".config/systemd/user"
TARGET = HOME / ".config/omarchy/backgrounds/four-stars-omarchy/4-atlantic-light.jpg"
UPDATER = HOME / ".local/bin/four-stars-omarchy-update"
BASE_STATE = DATA / ".theme-installed"
SOLAR_STATE = DATA / ".solar-installed"
BACKUP = STATE / "previous.zip"
BLOCK = 256 * 1024
TIMER = "four-stars-omarchy-solar.timer"
SERVICE = "four-stars-omarchy-solar.service"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SCHEDULE = RUNTIME / "systemd/user" / (TIMER + ".d") / "50-four-stars-solar.conf"
FRAMES = ("1-dawn.jpg", "2-day.jpg", "3-sunset.jpg",
          "4-dusk.jpg", "5-night.jpg")
BASE = {"colors.toml": THEME / "colors.toml",
        "omarchy/update.py": UPDATER,
        "omarchy/installer.py": DATA / "omarchy/installer.py"}
SOLAR = {f"solar/{f}": DATA / "solar" / f for f in FRAMES}
SOLAR.update({"omarchy/solar.py": DATA / "omarchy/solar.py",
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


def destinations(marker, names):
    """Only these destinations may be written or pruned, even from a saved manifest."""
    if marker == SOLAR_STATE:
        if set(names) != SOLAR.keys():
            raise ValueError("O registo do complemento solar está incompleto.")
        return SOLAR
    files = BASE.copy()
    numbers = set()
    for name in names:
        if name in files:
            continue
        match = re.fullmatch(r"backgrounds/([0-9]+)-[^/\n]+\.jpg", name)
        if not match or Path(name).name == TARGET.name:
            raise ValueError(f"Nome de fundo inválido {name!r}")
        number = int(match[1])
        if number in (0, 4) or number in numbers:
            raise ValueError(f"Numeração de fundo inválida ou repetida em {name}")
        numbers.add(number)
        files[name] = THEME / "backgrounds" / Path(name).name
    if not numbers or set(names) != files.keys():
        raise ValueError("Faltam fundos ou ficheiros do tema.")
    return files


def read_state(marker, raw=None):
    state = json.loads(marker.read_bytes() if raw is None else raw)
    version(state["version"])
    hashes = state["files"]
    if not isinstance(hashes, dict) or not all(isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h)
                                               for h in hashes.values()):
        raise ValueError(f"Registo de integridade inválido em {marker.name}")
    destinations(marker, hashes)
    return state


def inspect_files(marker):
    check_path(marker)
    state = read_state(marker)
    issues = []
    for name, path in destinations(marker, state["files"]).items():
        try:
            check_path(path)
            if digest(path) != state["files"][name]:
                issues.append(f"Conteúdo modificado em {path}")
        except (OSError, ValueError) as error:
            issues.append(str(error))
    if marker == BASE_STATE and not os.access(UPDATER, os.X_OK):
        issues.append("Falta a permissão de execução do atualizador.")
    if marker == SOLAR_STATE:
        check_path(TARGET)
        actual = digest(TARGET) if TARGET.exists() else None
        if not any(actual == state["files"][f"solar/{f}"] for f in FRAMES):
            issues.append("A imagem dinâmica está em falta ou não corresponde a nenhuma fase.")
    return state, issues


def package(marker, release):
    names = list(SOLAR if marker == SOLAR_STATE else BASE)
    if marker == BASE_STATE:
        names.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT / "backgrounds").glob("*.jpg")))
    files = destinations(marker, names)
    hashes = {}
    for name in files:
        src = ROOT / name
        if src.is_symlink() or not src.is_file() or not src.stat().st_size:
            raise ValueError(f"Ficheiro em falta ou inválido no pacote {name}")
        hashes[name] = digest(src)
    return {"version": release, "files": hashes}


def plan(marker, wanted, source, rollback=False):
    """Preflight all paths before writing anything. Never prune an unknown file."""
    check_path(marker)
    old = {}
    if marker.is_file():
        state = read_state(marker)
        if not rollback and version(state["version"]) > version(wanted["version"]):
            raise ValueError("Já existe uma versão mais recente neste computador.")
        old = state["files"]
    hashes = wanted["files"]
    files = destinations(marker, hashes)
    previous = destinations(marker, old) if old else {}
    changes = {}
    for name, dest in {**previous, **files}.items():
        check_path(dest)
        current = digest(dest) if dest.exists() else None
        if current == hashes.get(name) and (dest != UPDATER or os.access(dest, os.X_OK)):
            continue
        if current is not None and current not in (old.get(name), hashes.get(name)):
            raise ValueError(f"Ficheiro local diferente em {dest}. Guarda as tuas alterações antes de atualizar.")
        if name not in files:
            changes[dest] = None
            continue
        # A ZIP can pass its CRC check but disagree with the saved manifest.
        # Reject it before stopping the timer, including during a dry run.
        if rollback and digest(source / name) != hashes[name]:
            raise ValueError(f"Falhou a verificação de {name}")
        changes[dest] = Payload(source / name, hashes[name])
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
            for name, path in destinations(marker, state["files"]).items():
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
    changes = plan(BASE_STATE, state, source, rollback=True)
    if SOLAR_STATE.name in archive.namelist() and SOLAR_STATE.is_file():
        solar = read_state(SOLAR_STATE, archive.read(SOLAR_STATE.name))
        changes.update(plan(SOLAR_STATE, solar, source, rollback=True))
    return state["version"], changes


def preserve_selection(changes):
    """Move a direct reference only when a renamed image is byte-for-byte identical."""
    removed = {path for path, data in changes.items()
               if data is None and path.parent == THEME / "backgrounds"}
    if not removed:
        return
    link = OMARCHY / "current/background"
    remembered = OMARCHY / "theme-backgrounds/four-stars-omarchy"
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


def apply(changes, refresh, new_install, markers, stage, rollback):
    """Restore the replaced files and the previous timer state on failure."""
    # Add replacements before migrating references and removing obsolete files.
    ordered = sorted(changes, key=lambda p: (changes[p] is None, isinstance(changes[p], Path)))
    previous = {path: snapshot(path, stage / str(i)) for i, path in enumerate(ordered)}
    if refresh:
        check_path(TARGET)
        check_path(SCHEDULE)
        systemctl("show-environment")
        running = systemctl("is-active", "--quiet", TIMER, check=False)
        if TARGET not in previous:
            previous[TARGET] = snapshot(TARGET, stage / "wallpaper")
        previous[SCHEDULE] = snapshot(SCHEDULE, stage / "schedule")
    created = {p for path in previous for p in path.parents if not p.exists()}
    try:
        if refresh and running:
            systemctl("stop", TIMER, SERVICE)
        if refresh:
            SCHEDULE.unlink(missing_ok=True)
        for path in ordered:
            mode = 0o755 if path == UPDATER else 0o644
            write(path, changes[path], mode)
        if refresh:
            systemctl("daemon-reload")
            if running or new_install or not TARGET.exists():
                systemctl("start", SERVICE)
                if not TARGET.is_file() or not TARGET.stat().st_size:
                    raise ValueError("O serviço não criou a miniatura do farol.")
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
    if args.rollback:
        release, changes = restore_plan(archive)
        solar_requested = SOLAR_STATE in changes
    else:
        release = (ROOT / "VERSION").read_text().strip()
        version(release)
        changes = {}
        solar_requested = not args.base_only
        if args.solar_only and not (THEME / "colors.toml").is_file():
            raise ValueError("Instala primeiro o tema Four Stars Omarchy.")
        if solar_requested and fresh and any(p.exists() for p in [TARGET, *SOLAR.values()]):
            raise ValueError("Há ficheiros do farol sem identificação do instalador.")
        for marker in (BASE_STATE, SOLAR_STATE):
            if (marker == BASE_STATE and args.solar_only) or (marker == SOLAR_STATE and args.base_only):
                continue
            changes.update(plan(marker, package(marker, release), ROOT))
        if BASE_STATE in changes and BASE_STATE.exists() and read_state(BASE_STATE)["version"] != release:
            check_path(BACKUP)
            include_solar = solar_requested and not fresh
            make_backup(release, include_solar, stage)

    preserve_selection(changes)
    refresh = solar_requested and (not TARGET.exists() or bool(set(SOLAR.values()) & changes.keys()))
    if solar_requested:
        check_path(TARGET)
        if TARGET.exists():
            images = [DATA / "solar" / name for name in FRAMES]
            old_frames = {digest(path): path for path in images if path.is_file()}
            selected = old_frames.get(digest(TARGET))
            if selected is None:
                raise ValueError(f"O fundo em {TARGET} foi alterado localmente.")
            if selected in changes:
                changes[TARGET] = changes[selected]

    label = "Farol" if args.solar_only else "Four Stars"
    if args.dry_run:
        count = sum(value is None for value in changes.values())
        print(f"{label} {release} · {len(changes) - count} ficheiros a instalar, {count} a retirar. Nada foi alterado.")
        return
    markers = [] if args.solar_only else [BASE_STATE]
    if solar_requested:
        markers.append(SOLAR_STATE)
    apply(changes, refresh, fresh, markers, stage, args.rollback)
    print(f"{label} {release} instalado. O tema e o fundo selecionados foram preservados.")


def doctor():
    """Inspect installed files and timer locally. Do not repair or change the selection."""
    issues = []

    def inspect(marker, title):
        state, problems = inspect_files(marker)
        issues.extend(problems)
        print(f"{title} {state['version']} · {len(state['files'])} ficheiros registados")
        return state

    base = inspect(BASE_STATE, "Four Stars")
    count = sum(name.startswith("backgrounds/") for name in base["files"])
    print(f"Fundos fixos · {count}")
    current = OMARCHY / "current"
    if (current / "theme.name").is_file() and (current / "theme.name").read_text().strip() == "four-stars-omarchy":
        if not (current / "background").is_file():
            issues.append("A seleção do fundo está incompleta. Escolhe um fundo com Super + Ctrl + W.")
        else:
            print(f"Fundo selecionado · {(current / 'background').resolve().name}")
    if SOLAR_STATE.exists():
        solar = inspect(SOLAR_STATE, "Farol")
        image = digest(TARGET) if TARGET.exists() else None
        frame = next((f for f in FRAMES if solar["files"][f"solar/{f}"] == image), None)
        if frame:
            print(f"Fase da miniatura · {frame}")
        if systemctl("is-active", "--quiet", TIMER, check=False):
            next_run = subprocess.run(["systemctl", "--user", "show", TIMER, "--value",
                                       "-p", "NextElapseUSecRealtime"], text=True,
                                      capture_output=True, timeout=10, check=True).stdout.strip()
            print(f"Temporizador ativo · próxima execução {next_run or 'desconhecida'}")
            if not next_run or next_run == "n/a":
                issues.append("Não há uma próxima execução agendada.")
            if not SCHEDULE.is_file():
                issues.append("Falta o horário solar. Executa systemctl --user start four-stars-omarchy-solar.service.")
        else:
            issues.append("Temporizador parado. Se foi intencional, podes mantê-lo assim.")
        if not systemctl("is-enabled", "--quiet", TIMER, check=False):
            issues.append("O temporizador não está configurado para iniciar com a sessão.")
        if systemctl("is-failed", "--quiet", SERVICE, check=False):
            issues.append("O serviço falhou. Consulta systemctl --user status four-stars-omarchy-solar.service.")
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
        paths = destinations(marker, state["files"]).values()
        return size(marker) + sum(size(path) for path in paths)

    def mib(value):
        return f"{value / 2**20:.2f} MiB"

    base = read_state(BASE_STATE)
    theme = footprint(BASE_STATE, base)
    solar = footprint(SOLAR_STATE, read_state(SOLAR_STATE)) + size(TARGET) if SOLAR_STATE.exists() else 0
    backup = size(BACKUP)
    print(f"Four Stars {base['version']} · tamanho lógico dos ficheiros")
    print(f"Tema e ferramentas · {mib(theme)}")
    print(f"Farol · {mib(solar)}")
    print(f"Cópia anterior · {mib(backup)}")
    print(f"Total · {mib(theme + solar + backup)}")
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
    mode.add_argument("--base-only", action="store_true", help="Instalar só os fundos fixos e o atualizador.")
    mode.add_argument("--solar-only", action="store_true", help="Instalar apenas o complemento solar.")
    mode.add_argument("--rollback", action="store_true", help="Repor a versão local anterior.")
    mode.add_argument("--doctor", action="store_true", help="Verificar a instalação sem a alterar.")
    mode.add_argument("--performance", action="store_true", help="Consultar tempos, memória e espaço local.")
    parser.add_argument("--dry-run", action="store_true", help="Procurar conflitos sem instalar.")
    args = parser.parse_args()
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
