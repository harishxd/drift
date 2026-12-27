"""Windows: put the program in its place, start it at sign-in, remove it again."""
import os, shutil, subprocess, sys, time, urllib.request, webbrowser
from pathlib import Path
from . import config

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
HOME = config.DATA / "app"
EXE = HOME / "Drift.exe"
URL = f"http://127.0.0.1:{config.PORT}"


def running():
    try:
        return urllib.request.urlopen(URL + "/icon.svg", timeout=2).status == 200
    except OSError:
        return False


def install():
    import winreg
    me = Path(sys.executable)
    if getattr(sys, "frozen", False) and me != EXE:
        if running():
            subprocess.run(["taskkill", "/F", "/IM", "Drift.exe", "/FI", f"PID ne {os.getpid()}", "/FI", f"PID ne {os.getppid()}"], capture_output=True, creationflags=0x08000000)
            time.sleep(1)
        HOME.mkdir(parents=True, exist_ok=True)
        shutil.copy2(me, EXE)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as k:
        winreg.SetValueEx(k, "Drift", 0, winreg.REG_SZ, f'"{EXE}" watch')
    if not running():
        # The one-file program unpacks itself; the copy must unpack its own, not reuse ours.
        subprocess.Popen([str(EXE), "watch"], env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"), creationflags=0x00000008, close_fds=True)
        for _ in range(40):
            if running():
                break
            time.sleep(0.5)
    webbrowser.open(URL)


def uninstall():
    """Stops it and removes the program. The recorded data stays."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, "Drift")
    except FileNotFoundError:
        pass
    subprocess.run(["taskkill", "/F", "/IM", "Drift.exe", "/FI", f"PID ne {os.getpid()}", "/FI", f"PID ne {os.getppid()}"], capture_output=True, creationflags=0x08000000)
    time.sleep(1)
    if Path(sys.executable) != EXE:
        shutil.rmtree(HOME, ignore_errors=True)
