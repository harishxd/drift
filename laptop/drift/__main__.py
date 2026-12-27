import json, sys, time
from drift import db, report


def main():
    frozen = getattr(sys, "frozen", False)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "install" if frozen else "today"
    if frozen and sys.stdout is None:      # a Windows program without a console
        from drift import config
        config.DATA.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(config.DATA / f"{'log' if cmd == 'watch' else 'other'}.txt", "w", encoding="utf-8", buffering=1)
    if cmd in ("install", "uninstall") and sys.platform == "win32":
        from drift import windows
        getattr(windows, cmd)()
    elif cmd == "watch":
        from drift import tracker
        tracker.run()
    elif cmd == "mcp":
        from drift import mcp
        mcp.run()
    elif cmd == "push":
        from drift import sync
        c = db.connect()
        sync.import_phone(c)
        print("sent" if sync.push_cloud(c) else "the cloud summary is not set up")
    elif cmd == "glance":      # the last 7 days as JSON, for desktop widgets
        import socket
        from drift import config, icons, sync
        g = report.glance(db.connect())
        pics = {**(sync.load_phone() or {}).get("icons", {}), **icons.known()}
        g["icons"] = {a["name"]: pics[a["name"]] for v in (g, *g["by_device"].values()) for d in v["days"] for a in d["apps"] if pics.get(a["name"])}
        with socket.socket() as s:
            s.settimeout(0.5)
            g["recording"] = s.connect_ex(("127.0.0.1", config.PORT)) == 0
        print(json.dumps(g))
    elif cmd == "today":
        s = report.summary(db.connect(), db.day_start(), time.time())
        print("Screen time today:", report.hm(s["screen_time_seconds"]))
        for n in s["top"]:
            print(f"  {report.hm(n['seconds']):>7}  {n['name']} ({n['device']}, {'distracting' if n['category'] == 'drift' else n['category']})")
    else:
        sys.exit("use: drift today | watch | push | mcp | glance")


main()
