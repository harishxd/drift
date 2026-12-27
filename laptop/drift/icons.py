"""Small pictures for apps and sites, from files already on this computer. Nothing is downloaded."""
import base64, json, os, re, sqlite3, subprocess, sys
from pathlib import Path
from . import browser, config

FILE = config.DATA / "icons.json"
_known = None
exe_paths = {}      # Windows: shown name -> program file, filled in by the tracker


def _uri(data, kind):
    return f"data:image/{kind};base64," + base64.b64encode(data).decode()


def _domain(name):
    base = re.sub(r" \(.*\)$", "", name)
    for key, (shown, _) in config.rules()["sites"].items():
        if shown == base:
            return key.split("/")[0]
    return base if "." in base else None


def _site(name):
    host = _domain(name)
    if not host:
        return None
    files = [f.with_name("Favicons") for fam in browser.CHROMIUM for f in browser._files(fam)]
    for f in filter(Path.exists, files):
        try:
            c = sqlite3.connect(f.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
            try:
                row = c.execute("""SELECT b.image_data FROM icon_mapping m JOIN favicon_bitmaps b ON b.icon_id=m.icon_id
                                   WHERE (m.page_url LIKE ? OR m.page_url LIKE ?) AND length(b.image_data) BETWEEN 60 AND 12000
                                   ORDER BY abs(b.width-32), m.id DESC LIMIT 1""", (f"https://{host}/%", f"https://www.{host}/%")).fetchone()
            finally:
                c.close()
            if row and row[0][:4] == b"\x89PNG":
                return _uri(row[0], "png")
        except sqlite3.Error:
            continue
    return None


def _linux_app(name):
    classes = [k for k, v in config.rules()["apps"].items() if v[0] == name] + [name.lower(), name.lower().replace(" ", "-")]
    roots = [Path.home() / ".local/share", Path("/usr/share"), Path("/usr/local/share"), Path("/var/lib/flatpak/exports/share")]
    icon = None
    for f in (f for r in roots for f in (r / "applications").glob("*.desktop")):
        try:
            text = f.read_text(errors="replace")
        except OSError:
            continue
        wm = re.search(r"^StartupWMClass=(.+)$", text, re.M)
        if f.stem.lower() in classes or (wm and wm.group(1).strip().lower() in classes) or re.search(rf"^Name={re.escape(name)}$", text, re.M):
            m = re.search(r"^Icon=(.+)$", text, re.M)
            if m:
                icon = m.group(1).strip()
                break
    for i in [icon] if icon else classes:
        if i.startswith("/"):
            tries = [Path(i)]
        else:
            tries = [r / "icons/hicolor" / size / "apps" / f"{i}.{ext}" for r in roots for size, ext in
                     (("48x48", "png"), ("64x64", "png"), ("scalable", "svg"), ("128x128", "png"), ("256x256", "png"), ("512x512", "png"))]
            tries += [Path("/usr/share/pixmaps") / f"{i}.{e}" for e in ("png", "svg")]
        for p in tries:
            if p.is_file() and p.stat().st_size < 40000 and p.suffix in (".png", ".svg"):
                return _uri(p.read_bytes(), "svg+xml" if p.suffix == ".svg" else "png")
    return None


def _windows_app(name):
    if name not in exe_paths:
        return None
    script = ("Add-Type -AssemblyName System.Drawing; $m=New-Object IO.MemoryStream; "
              "[Drawing.Icon]::ExtractAssociatedIcon($env:DRIFT_EXE).ToBitmap().Save($m,[Drawing.Imaging.ImageFormat]::Png); [Convert]::ToBase64String($m.ToArray())")
    out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env=dict(os.environ, DRIFT_EXE=exe_paths[name]),
                         stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, creationflags=0x08000000).stdout.strip()
    return "data:image/png;base64," + out if re.fullmatch(r"[A-Za-z0-9+/=]{80,}", out) else None


def known():
    global _known
    if _known is None:
        try:
            _known = json.loads(FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _known = {}
    return _known


def learn(c, limit=4):
    """Looks up a few missing pictures at a time. Called from the background thread."""
    have, new = known(), 0
    for name, kind in c.execute("""SELECT name,kind FROM spans WHERE device='laptop' AND kind!='media' GROUP BY name,kind
                                   HAVING sum(end-start)>60 ORDER BY sum(end-start) DESC LIMIT 60""").fetchall():
        if name in have or name in ("Private window", "Hidden site", "Unlisted page", "New tab"):
            continue
        if new >= limit:
            break
        try:
            pic = _site(name) if kind == "site" else (_windows_app if sys.platform == "win32" else _linux_app)(name)
        except Exception:
            pic = None
        # Nothing found: remember that for this run only, so a later start tries again.
        have[name], new = pic, new + 1
    if new:
        config.write_json(FILE, {k: v for k, v in have.items() if v})
    return new
