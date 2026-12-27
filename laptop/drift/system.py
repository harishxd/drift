"""The parts that differ between computers: active window, idle time, what is playing, notifications."""
import ctypes, ctypes.util, json, os, select, shutil, socket, subprocess, sys, time
from pathlib import Path

WINDOWS = sys.platform == "win32"
APP_TITLES = "ApplicationFrameHost"      # Windows shows store apps under this one name


class Hyprland:
    """Told by the compositor the moment something changes, so nothing is polled."""
    def __init__(self, idle_after):
        from .idle import Idle
        run = Path(os.environ["XDG_RUNTIME_DIR"]) / "hypr"
        sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
        if not sig or not (run / sig).exists():
            sig = max((p for p in run.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime).name
        self.dir = run / sig
        self.events = socket.socket(socket.AF_UNIX)
        self.events.connect(str(self.dir / ".socket2.sock"))
        self.events.setblocking(False)
        self._idle, self._win = Idle(idle_after), self._active()

    def _active(self):
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(2)
            s.connect(str(self.dir / ".socket.sock"))
            s.sendall(b"j/activewindow")
            data = b""
            while chunk := s.recv(65536):
                data += chunk
        w = json.loads(data or b"{}")
        return (w.get("class") or w.get("initialClass") or "", w.get("title") or "") if w else None

    def wait(self, seconds):
        """Returns True if something changed."""
        ready, _, _ = select.select([self.events, self._idle], [], [], seconds)
        changed = self._idle.poll() if self._idle in ready else False
        if self.events in ready:
            data = self.events.recv(65536)
            if not data:
                raise ConnectionError("Hyprland closed")
            if any(k in data for k in (b"activewindow", b"windowtitle", b"closewindow")):
                self._win, changed = self._active(), True
        return changed

    def window(self):
        return self._win

    def idle(self):
        return self._idle.idle


class Polled:
    """Looks once a second. Used where the system has no simple way to be told."""
    last = None

    def wait(self, seconds):
        end = time.time() + seconds
        while True:
            now = (self.window(), self.idle())
            if now != self.last:
                self.last = now
                return True
            left = end - time.time()
            if left <= 0:
                return False
            time.sleep(min(1.0, left))


class Sway(Polled):
    def __init__(self, idle_after):
        from .idle import Idle
        self._idle = Idle(idle_after)
        self.window()

    def window(self):
        out = subprocess.run(["swaymsg", "-rt", "get_tree"], capture_output=True, timeout=5, check=True).stdout
        todo = [json.loads(out)]
        while todo:
            n = todo.pop()
            if n.get("focused") and n.get("pid"):
                return n.get("app_id") or (n.get("window_properties") or {}).get("class") or "", n.get("name") or ""
            todo += n.get("nodes", []) + n.get("floating_nodes", [])
        return None

    def idle(self):
        self._idle.poll()
        return self._idle.idle


class X11(Polled):
    class Info(ctypes.Structure):
        _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int), ("since", ctypes.c_ulong),
                    ("idle", ctypes.c_ulong), ("mask", ctypes.c_ulong)]

    def __init__(self, idle_after):
        self.after = idle_after * 1000
        self.x = x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        self.ss = ss = ctypes.CDLL(ctypes.util.find_library("Xss") or "libXss.so.1")
        ul, vp = ctypes.c_ulong, ctypes.c_void_p
        x.XOpenDisplay.restype, x.XOpenDisplay.argtypes = vp, [ctypes.c_char_p]
        x.XDefaultRootWindow.restype, x.XDefaultRootWindow.argtypes = ul, [vp]
        x.XInternAtom.restype, x.XInternAtom.argtypes = ul, [vp, ctypes.c_char_p, ctypes.c_int]
        x.XGetWindowProperty.argtypes = [vp, ul, ul, ctypes.c_long, ctypes.c_long, ctypes.c_int, ul] + [vp] * 5
        x.XFree.argtypes = [vp]
        ss.XScreenSaverAllocInfo.restype = ctypes.POINTER(self.Info)
        ss.XScreenSaverQueryInfo.argtypes = [vp, ul, ctypes.POINTER(self.Info)]
        # A window can disappear between two questions; the default handler would end the program.
        self.handler = ctypes.CFUNCTYPE(ctypes.c_int, vp, vp)(lambda d, e: 0)
        x.XSetErrorHandler(self.handler)
        self.d = x.XOpenDisplay(None)
        if not self.d:
            raise RuntimeError("no X display")
        self.root, self.info = x.XDefaultRootWindow(self.d), ss.XScreenSaverAllocInfo()

    def _prop(self, win, name):
        kind, fmt, n, rest, data = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
        self.x.XGetWindowProperty(self.d, win, self.x.XInternAtom(self.d, name, 0), 0, 1024, 0, 0,
                                  *(ctypes.byref(v) for v in (kind, fmt, n, rest, data)))
        if not data.value:
            return b""
        try:
            return ctypes.string_at(data.value, n.value * (ctypes.sizeof(ctypes.c_long) if fmt.value == 32 else fmt.value // 8))
        finally:
            self.x.XFree(data)

    def window(self):
        raw = self._prop(self.root, b"_NET_ACTIVE_WINDOW")
        win = int.from_bytes(raw[:8], sys.byteorder) if raw else 0
        if not win:
            return None
        title = self._prop(win, b"_NET_WM_NAME") or self._prop(win, b"WM_NAME")
        cls = self._prop(win, b"WM_CLASS").rstrip(b"\0").split(b"\0")[-1]
        return cls.decode(errors="replace"), title.decode(errors="replace")

    def idle(self):
        self.ss.XScreenSaverQueryInfo(self.d, self.root, self.info)
        return self.info.contents.idle >= self.after


class Windows(Polled):
    path = ""

    def __init__(self, idle_after):
        from ctypes import wintypes as w
        self.after = idle_after * 1000
        self.u, self.k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
        self.u.GetForegroundWindow.restype = w.HWND
        self.u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        self.u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        self.k.OpenProcess.restype, self.k.OpenProcess.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]
        self.k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        self.k.CloseHandle.argtypes = [w.HANDLE]
        self.k.GetTickCount.restype = w.DWORD

        class Last(ctypes.Structure):
            _fields_ = [("size", w.UINT), ("time", w.DWORD)]
        self.last_input, self.w = Last(ctypes.sizeof(Last), 0), w

    def window(self):
        h = self.u.GetForegroundWindow()
        if not h:
            return None
        text = ctypes.create_unicode_buffer(512)
        self.u.GetWindowTextW(h, text, 512)
        pid = self.w.DWORD()
        self.u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        proc = self.k.OpenProcess(0x1000, False, pid.value)      # may only ask for the program's name
        name = ""
        if proc:
            path, size = ctypes.create_unicode_buffer(1024), self.w.DWORD(1024)
            if self.k.QueryFullProcessImageNameW(proc, 0, path, ctypes.byref(size)):
                self.path = path.value
                name = path.value.rsplit("\\", 1)[-1].rsplit(".", 1)[0]
            self.k.CloseHandle(proc)
        if name in ("LockApp", "LogonUI"):
            return None
        if name == "explorer" and text.value in ("", "Program Manager"):
            return None                                          # the empty desktop
        if name == APP_TITLES:
            name = text.value.split(" - ")[-1]
        return name, text.value

    def idle(self):
        self.u.GetLastInputInfo(ctypes.byref(self.last_input))
        return (self.k.GetTickCount() - self.last_input.time) & 0xFFFFFFFF >= self.after


def backend(idle_after):
    if WINDOWS:
        return Windows(idle_after)
    tried = []
    order = [(Hyprland, "HYPRLAND_INSTANCE_SIGNATURE" in os.environ or (Path(os.environ.get("XDG_RUNTIME_DIR", "/nowhere")) / "hypr").exists()),
             (Sway, "SWAYSOCK" in os.environ),
             (X11, "DISPLAY" in os.environ and os.environ.get("XDG_SESSION_TYPE") != "wayland" and "WAYLAND_DISPLAY" not in os.environ)]
    for cls, fits in order:
        if fits:
            try:
                return cls(idle_after)
            except Exception as e:
                tried.append(f"{cls.__name__}: {e}")
    raise RuntimeError("Drift can't see windows on this desktop. It works on Hyprland, Sway and any X11 session. " + "; ".join(tried))


# ---- what is playing ----

class LinuxMedia:
    def __init__(self):
        from gi.repository import Gio, GLib
        self.G, self.bus = GLib, Gio.bus_get_sync(Gio.BusType.SESSION)
        self.flags = Gio.DBusCallFlags.NO_AUTO_START

    def _call(self, dest, path, iface, method, args=None):
        return self.bus.call_sync(dest, path, iface, method, args, None, self.flags, 500, None).unpack()

    def playing(self):
        try:
            for name in self._call("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "ListNames")[0]:
                if not name.startswith("org.mpris.MediaPlayer2.") or "playerctld" in name:
                    continue
                p = self._call(name, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll",
                               self.G.Variant("(s)", ("org.mpris.MediaPlayer2.Player",)))[0]
                if p.get("PlaybackStatus") == "Playing":
                    return p.get("Metadata", {}).get("xesam:title") or name.split(".")[3].title()
        except self.G.Error:
            pass
        return None


class WindowsMedia:
    def __init__(self):
        import asyncio
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
        self.loop, self.M = asyncio.new_event_loop(), M

    async def _ask(self):
        for s in (await self.M.request_async()).get_sessions():
            if int(s.get_playback_info().playback_status) == 4:      # playing
                return (await s.try_get_media_properties_async()).title or None

    def playing(self):
        try:
            return self.loop.run_until_complete(self._ask())
        except OSError:
            return None


def media():
    try:
        return WindowsMedia() if WINDOWS else LinuxMedia()
    except Exception as e:
        print("Drift: can't see what is playing:", e, file=sys.stderr)
        return None


# ---- notifications ----

TOAST = """
$x = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime]::GetTemplateContent(1)
$t = $x.GetElementsByTagName('text')
[void]$t.Item(0).AppendChild($x.CreateTextNode($env:DRIFT_TITLE)); [void]$t.Item(1).AppendChild($x.CreateTextNode($env:DRIFT_TEXT))
$id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show([Windows.UI.Notifications.ToastNotification]::new($x))
"""


def notify(title, body, urgent=False):
    quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if WINDOWS:
        # The words travel as variables, so nothing in an app's name can run as a command.
        return subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", TOAST], env=dict(os.environ, DRIFT_TITLE=title, DRIFT_TEXT=body),
                                creationflags=0x08000000, **quiet)
    if shutil.which("notify-send"):
        return subprocess.Popen(["notify-send", "-a", "Drift", "-i", "appointment-soon", "-u", "critical" if urgent else "normal", "-t", "15000", "--", title, body],
                                start_new_session=True, **quiet)
