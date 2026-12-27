"""Phone sync over the home network. The phone scans a code once; after that both sides find each other.

Only a phone that knows the code gets an answer. Messages are encrypted and signed with keys made from the code:
HMAC-SHA256 as a counter-mode keystream, then HMAC-SHA256 over the result (encrypt-then-MAC), with a random nonce each time.
Message: nonce (16) + ciphertext + tag (32). On the wire each message has its length in front (4 bytes).
"""
import base64, gzip, hashlib, hmac, json, os, secrets, socket, socketserver, struct, threading, time
from . import config

PORT = int(os.environ.get("DRIFT_LAN_PORT", 8378))
LIMIT = 8 << 20
KEY = config.DATA / "pair.key"
_servers = []


def _mac(key, *parts):
    return hmac.new(key, b"".join(parts), hashlib.sha256).digest()


def code(create=False):
    """26 letters and digits = 128 random bits"""
    try:
        return KEY.read_text().strip()
    except OSError:
        if not create:
            return None
    config.DATA.mkdir(parents=True, exist_ok=True)
    text = base64.b32encode(secrets.token_bytes(16)).decode().rstrip("=")
    fd = os.open(KEY, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    return text


def ident(c):
    return _mac(c.encode(), b"id").hex()[:16]


def _stream(key, way, nonce, data):
    pad = b"".join(_mac(key, way, nonce, struct.pack(">Q", i)) for i in range((len(data) + 31) // 32))[:len(data)]
    return (int.from_bytes(data, "big") ^ int.from_bytes(pad, "big")).to_bytes(len(data), "big") if data else b""


def seal(c, way, data, about=b""):
    nonce, k = secrets.token_bytes(16), c.encode()
    body = _stream(_mac(k, b"enc"), way, nonce, data)
    return nonce + body + _mac(_mac(k, b"mac"), way, about, nonce, body)


def unseal(c, way, msg, about=b""):
    nonce, body, tag, k = msg[:16], msg[16:-32], msg[-32:], c.encode()
    if len(msg) < 48 or not hmac.compare_digest(tag, _mac(_mac(k, b"mac"), way, about, nonce, body)):
        raise ValueError("wrong code")
    return _stream(_mac(k, b"enc"), way, nonce, body)


def _exactly(s, n):
    out = b""
    while len(out) < n:
        chunk = s.recv(min(65536, n - len(out)))
        if not chunk:
            raise ConnectionError("closed early")
        out += chunk
    return out


def receive(s):
    n = struct.unpack(">I", _exactly(s, 4))[0]
    if n > LIMIT:
        raise ValueError("too big")
    return _exactly(s, n)


def send(s, msg):
    s.sendall(struct.pack(">I", len(msg)) + msg)


def accept(text):
    """Saves what the phone sent, if it is newer than what is here."""
    d = json.loads(text)
    if d.get("v") != 1 or d.get("device") != "phone" or not isinstance(d["updated"], int) or d["updated"] > time.time() + 86400:
        raise ValueError("not a phone file")
    for s in d["spans"]:
        d["names"][s[2]]
    try:
        old = json.loads((config.SYNC / "phone.json").read_text())["updated"]
    except (OSError, ValueError, KeyError):
        old = 0
    if d["updated"] > old:
        config.write_json(config.SYNC / "phone.json", d)


class Sync(socketserver.BaseRequestHandler):
    def handle(self):
        c = code()
        self.request.settimeout(10)
        try:
            msg = receive(self.request)
            accept(gzip.decompress(unseal(c, b"phone", msg)))
            mine = (config.SYNC / "laptop.json").read_bytes()
            send(self.request, seal(c, b"laptop", gzip.compress(mine, 6), msg[:16]))      # tied to this question, so an old answer can't be replayed
        except (OSError, ValueError, KeyError, IndexError, TypeError, EOFError):
            pass


class Hello(socketserver.BaseRequestHandler):
    def handle(self):
        data, sock = self.request
        c = code()
        if c and data == b"DRIFT? " + ident(c).encode():
            sock.sendto(b"DRIFT! " + ident(c).encode(), self.client_address)


class TCP(socketserver.ThreadingTCPServer):
    allow_reuse_address, daemon_threads = os.name != "nt", True
    slots = threading.BoundedSemaphore(8)

    def process_request(self, request, address):
        if self.slots.acquire(blocking=False):
            super().process_request(request, address)
        else:
            self.shutdown_request(request)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def start(create=False):
    """Listens on the network, but only once a phone was asked for."""
    if _servers or not code(create):
        return bool(_servers)
    _servers.extend([TCP(("0.0.0.0", PORT), Sync), socketserver.UDPServer(("0.0.0.0", PORT), Hello)])
    for s in _servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return True


def addresses():
    found = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))      # sends nothing; only asks which address would be used
            found.add(s.getsockname()[0])
        except OSError:
            pass
    try:
        found |= set(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return sorted(a for a in found if not a.startswith("127."))


def offer():
    start(create=True)
    c = code()
    return {"code": c, "qr": f"DRIFT:{c}:{','.join(addresses())}"}
