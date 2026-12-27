"""Checks a running Drift on a real desktop: opens a window, waits, and asks Drift what it saw.
python tests/live.py <word expected in the results> <command to open a window...>"""
import json, subprocess, sys, time, urllib.request


def nudge_mouse():
    if sys.platform == "win32":      # build machines have no one at the mouse
        import ctypes
        ctypes.windll.user32.mouse_event(1, 3, 3, 0, 0)


word, command = sys.argv[1].lower(), sys.argv[2:]
nudge_mouse()
p = subprocess.Popen(command)
seen = ""
try:
    for _ in range(45):
        time.sleep(1)
        nudge_mouse()
        try:
            seen = urllib.request.urlopen("http://127.0.0.1:8377/api/data", timeout=5).read().decode()
        except OSError as e:
            seen = str(e)
            continue
        d = json.loads(seen)
        if d["problem"] or word in json.dumps(d["laptop"]["names"]).lower():
            break
finally:
    p.terminate()
d = json.loads(seen)
print("problem:", d["problem"], "| names:", d["laptop"]["names"], "| spans:", d["laptop"]["spans"])
sys.exit(0 if word in json.dumps(d["laptop"]["names"]).lower() else 1)
