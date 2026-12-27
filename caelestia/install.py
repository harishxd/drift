#!/usr/bin/env python3
"""Puts a Screen time tab in the drop-down panel of the Caelestia shell, in the place of Weather.

    python3 install.py            put it in, or renew it after getting a newer Drift
    python3 install.py --remove   take it out

Caelestia itself is not changed. It looks in ~/.config/quickshell/caelestia before /etc/xdg, so this makes a
copy there with the tab added. When Caelestia is updated, the copy is made again. If the tab does not fit the
new version, the copy is deleted and you have the normal shell back, with Weather.

A bar that is running is left alone, so everything here shows at the next login. Commands like "caelestia shell -r"
find the bar by its folder: if that changed under a running bar, they would start a second one on top of it."""
import hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
COPY = CONFIG / "quickshell/caelestia"
MARK = ".drift-tab"      # in every copy made here, so that nobody else's is ever touched
KEEP = Path.home() / ".local/share/drift/caelestia"      # this script and the tab, for renewing the copy later
UNITS = CONFIG / "systemd/user"
LOCK = Path(os.environ.get("DRIFT_PACMAN_LOCK", "/var/lib/pacman/db.lck"))
PANEL = "modules/dashboard/Content.qml"
CHANGES = [("""                component: weatherComponent,
                iconName: "cloud",
                text: Tr.tr("Weather"),
                enabled: Config.dashboard.showWeather
""", """                component: screenTimeComponent,
                iconName: "hourglass_top",
                text: "Screen time",
                enabled: true
"""), ("""                id: weatherComponent

                WeatherTab {}
""", """                id: screenTimeComponent

                ScreenTimeLoader {
                    screenState: root.screenState
                }
""")]


def stock():
    """Where the shell itself is installed"""
    for d in (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":"):
        if d and (Path(d) / "quickshell/caelestia/shell.qml").is_file():
            return Path(d) / "quickshell/caelestia"


def ours():
    return not COPY.is_symlink() and (COPY / MARK).is_file()


def in_use(folder):
    """Whether a bar is running from this folder"""
    try:
        out = subprocess.run(["qs", "-p", str(folder), "list", "-j", "--any-display"], capture_output=True, text=True, timeout=10).stdout
        return bool(json.loads(out))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False      # it says so in words, or there is no Quickshell


def drop():
    if ours():
        shutil.rmtree(COPY)


def state(shell):
    """Changes when the shell or the tab does"""
    h = hashlib.sha256()
    for root in (shell, HERE):
        for f in sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            s = f.stat()
            h.update(f"{f.relative_to(root)} {s.st_size} {s.st_mtime_ns}\n".encode())
    return h.hexdigest()


def build(shell, new):
    shutil.copytree(shell, new)
    for f in (p for p in (HERE / "shell").rglob("*") if p.is_file()):
        to = new / f.relative_to(HERE / "shell")
        if to.exists():
            raise ValueError(f"Caelestia now has its own {to.name}")
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, to)
    text = (new / PANEL).read_text(encoding="utf-8")
    for old, own in CHANGES:
        if text.count(old) != 1:
            raise ValueError("the panel has changed")
        text = text.replace(old, own)
    (new / PANEL).write_text(text, encoding="utf-8")


def renew():
    """Makes the copy, unless it is already right"""
    while LOCK.exists():      # an update is still putting files in place
        time.sleep(1)
    shell = stock()
    if not shell:
        drop()
        sys.exit("Caelestia is not installed.")
    now = state(shell)
    if ours() and (COPY / MARK).read_text() == now:
        return
    new, old = COPY.with_name(".caelestia-new"), COPY.with_name(".caelestia-old")
    for d in (new, old):
        shutil.rmtree(d, ignore_errors=True)
    try:
        COPY.parent.mkdir(parents=True, exist_ok=True)
        build(shell, new)
        (new / MARK).write_text(now)
    except (OSError, ValueError) as problem:
        shutil.rmtree(new, ignore_errors=True)
        if not in_use(COPY):      # if it is, the next login does this
            drop()      # the normal shell is always better than an old copy
        say = f"The screen time tab does not fit this version of Caelestia: {problem}. The normal shell is used."
        try:
            subprocess.run(["notify-send", "-a", "Drift", "Screen time tab", say], timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
        sys.exit(say)
    if in_use(shell):      # then the next login does it, now it was only to see whether the tab fits
        shutil.rmtree(new)
        return
    if ours():
        COPY.rename(old)
    new.rename(COPY)
    shutil.rmtree(old, ignore_errors=True)


def systemctl(*args):
    subprocess.run(["systemctl", "--user", *args], check=False)


def at_login(how):
    UNITS.mkdir(parents=True, exist_ok=True)
    (UNITS / "drift-caelestia.service").write_text(f"""[Unit]
Description=Screen time tab in Caelestia
# Runs next to the login and never holds it up
DefaultDependencies=no

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 "{KEEP}/install.py" {how}

[Install]
# The second one is for logging in again so soon that the first is still there
WantedBy=default.target graphical-session-pre.target
""")


def install():
    global HERE
    shell = stock()
    if not shell:
        sys.exit("Caelestia is not installed.")
    if (COPY.exists() or COPY.is_symlink()) and not ours():
        sys.exit(f"You already have your own version of the shell in {COPY}. Nothing was changed.")
    if HERE != KEEP:
        shutil.rmtree(KEEP, ignore_errors=True)
        shutil.copytree(HERE, KEEP, ignore=shutil.ignore_patterns("__pycache__"))
        HERE = KEEP
    renew()
    at_login("--renew")
    (UNITS / "drift-caelestia.path").write_text(f"""[Unit]
Description=Renew the screen time tab when Caelestia is updated

[Path]
PathChanged={shell}/shell.qml
PathChanged={shell}/{PANEL}

[Install]
WantedBy=default.target
""")
    systemctl("daemon-reload")
    systemctl("enable", "-q", "drift-caelestia.service")
    systemctl("enable", "-q", "--now", "drift-caelestia.path")
    print("Done. The Screen time tab is there the next time you log in.")


def remove():
    systemctl("disable", "-q", "--now", "drift-caelestia.path")
    if ours() and in_use(COPY):
        at_login("--remove")
    else:
        drop()
        shutil.rmtree(KEEP, ignore_errors=True)
        systemctl("disable", "-q", "drift-caelestia.service")      # not --now: at login this is that service
        for n in ("drift-caelestia.path", "drift-caelestia.service"):
            (UNITS / n).unlink(missing_ok=True)
    systemctl("daemon-reload")
    print("Done. Weather is back the next time you log in.")


if __name__ == "__main__":
    how = sys.argv[1:]
    if how == []:
        install()
    elif how == ["--remove"]:
        remove()
    elif how == ["--renew"]:
        renew()
    else:
        sys.exit(__doc__)
