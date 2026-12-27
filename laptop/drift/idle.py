"""Tiny Wayland client for ext-idle-notify-v1: tells when keyboard and mouse have been still."""
import os, socket, struct


def _s(text):
    b = text.encode() + b"\0"
    return struct.pack("<I", len(b)) + b + b"\0" * (-len(b) % 4)


class Idle:
    def __init__(self, seconds):
        self.idle, self.seconds, self.buf = False, seconds, b""
        name = os.environ.get("WAYLAND_DISPLAY", "wayland-1")
        path = name if name.startswith("/") else os.path.join(os.environ["XDG_RUNTIME_DIR"], name)
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(5)
        self.sock.connect(path)
        self._send(1, 1, struct.pack("<I", 2))            # wl_display.get_registry -> 2
        self._send(1, 0, struct.pack("<I", 3))            # wl_display.sync -> 3
        found, done = {}, False
        while not done:
            for obj, op, body in self._recv():
                if obj == 2 and op == 0:
                    num, n = struct.unpack_from("<II", body)
                    iface = body[8:8 + n - 1].decode()
                    ver = struct.unpack_from("<I", body, 8 + n + (-n % 4))[0]
                    found.setdefault(iface, (num, ver))
                elif obj == 3:
                    done = True
        if "ext_idle_notifier_v1" not in found:
            raise RuntimeError("this compositor has no ext-idle-notify-v1")
        for iface, new, ver in (("wl_seat", 4, 1), ("ext_idle_notifier_v1", 5, min(2, found["ext_idle_notifier_v1"][1]))):
            self._send(2, 0, struct.pack("<I", found[iface][0]) + _s(iface) + struct.pack("<II", ver, new))
        # Version 2 can ignore "keep awake" requests, so a paused video tab can't fake activity.
        op = 2 if found["ext_idle_notifier_v1"][1] >= 2 else 1
        self._send(5, op, struct.pack("<III", 6, int(seconds * 1000), 4))
        self.sock.setblocking(False)

    def fileno(self):
        return self.sock.fileno()

    def _send(self, obj, op, body):
        self.sock.sendall(struct.pack("<II", obj, (len(body) + 8) << 16 | op) + body)

    def _recv(self):
        data = self.sock.recv(65536)
        if not data:
            raise ConnectionError("Wayland closed")
        self.buf += data
        out = []
        while len(self.buf) >= 8:
            obj, w = struct.unpack_from("<II", self.buf)
            size = w >> 16
            if len(self.buf) < size:
                break
            out.append((obj, w & 0xffff, self.buf[8:size]))
            self.buf = self.buf[size:]
        return out

    def poll(self):
        """Call when readable. Returns True if the state changed."""
        before = self.idle
        try:
            for obj, op, body in self._recv():
                if obj == 6:
                    self.idle = op == 0
                elif obj == 1 and op == 0:
                    raise ConnectionError("Wayland error: " + repr(body))
        except BlockingIOError:
            pass
        return before != self.idle
