"""Dashboard on this computer only (127.0.0.1)."""
import json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import config, db, sync

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png"}


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "Drift", ""

    def log_message(self, *a):
        pass

    def reply(self, code, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", len(body)), ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"),
                     ("X-Content-Type-Options", "nosniff")):
            self.send_header(k, str(v))
        self.end_headers()
        self.wfile.write(body)

    def ours(self):
        # Other websites can point a name at 127.0.0.1; only our own address may ask.
        return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")

    def do_GET(self):
        if not self.ours():
            return self.reply(403, {"error": "forbidden"})
        path = self.path.split("?")[0]
        if path == "/api/data":
            c = db.connect()
            try:
                phone = sync.load_phone()
                if phone:
                    mine = config.rules()["names"]
                    phone["names"] = [[n[0], mine.get(n[0], n[1]), *n[2:]] for n in phone["names"]]
                return self.reply(200, {"laptop": sync.export(c), "phone": phone, "host": "laptop"})
            finally:
                c.close()
        f = (config.ROOT / "web" / (path.lstrip("/") or "index.html")).resolve()
        if f.is_relative_to(config.ROOT / "web") and f.is_file() and f.suffix in TYPES:
            return self.reply(200, f.read_bytes(), TYPES[f.suffix])
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        # The custom header can't be sent by another site without permission from this server.
        if not self.ours() or self.headers.get("X-Drift") != "1" or self.path != "/api/rules":
            return self.reply(403, {"error": "forbidden"})
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10000)))
            change(category=body.get("category"), goals=body.get("goals"))
            self.reply(200, {"ok": True})
        except (ValueError, TypeError, AttributeError) as e:
            self.reply(400, {"error": str(e)})


def change(category=None, goals=None, ignore=None):
    """Saves a rule and applies it to the past too."""
    config.change_rules(category, goals, ignore)
    c = db.connect()
    try:
        if category:
            c.execute("UPDATE spans SET cat=? WHERE name=? AND kind!='media'", (category[1], category[0]))
        if ignore:
            name = config.site_info(ignore)[0]
            c.execute("UPDATE OR REPLACE spans SET name='Hidden site',title='',cat='other' WHERE name=? AND kind='site'", (name,))
        config.write_json(config.SYNC / "laptop.json", sync.export(c))
    finally:
        c.close()


def start():
    s = ThreadingHTTPServer(("127.0.0.1", config.PORT), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
