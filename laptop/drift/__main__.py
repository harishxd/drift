import sys, time
from . import db, report


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "today"
    if cmd == "watch":
        from . import tracker
        tracker.run()
    elif cmd == "mcp":
        from . import mcp
        mcp.run()
    elif cmd == "push":
        from . import sync
        c = db.connect()
        sync.import_phone(c)
        print("sent" if sync.push_cloud(c) else "the cloud summary is not set up")
    elif cmd == "today":
        s = report.summary(db.connect(), db.day_start(), time.time())
        print("Screen time today:", report.hm(s["screen_time_seconds"]))
        for n in s["top"]:
            print(f"  {report.hm(n['seconds']):>7}  {n['name']} ({n['device']}, {'distracting' if n['category'] == 'drift' else n['category']})")
    else:
        sys.exit("use: drift today | watch | push | mcp")


main()
