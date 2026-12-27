"""Made-up data for the desktop tab: python tests/demo_glance.py [icon folder] > glance.json"""
import base64, json, os, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "laptop"))
ICONS = {"Google": "google-chrome", "Chrome": "google-chrome", "YouTube Shorts": "youtube", "Terminal": "utilities-terminal", "ONLYOFFICE": "onlyoffice-desktopeditors", "Kindle": "calibre-ebook-viewer"}


def picture(folder, name):
    f = folder / f"{ICONS.get(name, name.lower())}.svg"
    return "data:image/svg+xml;base64," + base64.b64encode(f.read_bytes()).decode() if f.is_file() else None


with tempfile.TemporaryDirectory() as tmp:
    os.environ["DRIFT_DATA"] = tmp      # never the real records
    from drift import db, report
    demo = json.loads(subprocess.check_output([sys.executable, str(HERE / "demo.py")]))
    c = db.connect()
    for dev in ("laptop", "phone"):
        names = demo[dev]["names"]
        c.executemany("INSERT OR IGNORE INTO spans VALUES(?,?,?,?,?,?,?,'')",
                      [(dev, s, s + t, names[n][2], names[n][0], names[n][1], names[n][3]) for s, t, n, _ in demo[dev]["spans"]])
    c.executemany("INSERT OR IGNORE INTO unlocks VALUES(?)", [(t,) for t in demo["phone"]["unlocks"]])
    db.put(c, "phone_updated", demo["phone"]["updated"])
    g = report.glance(c)
    c.close()
shown = {a["name"] for v in (g, *g["by_device"].values()) for d in v["days"] for a in d["apps"]}
pics = {n: picture(Path(sys.argv[1]), n) for n in shown} if len(sys.argv) > 1 else {}
print(json.dumps({**g, "icons": {n: p for n, p in pics.items() if p}, "recording": True}))
