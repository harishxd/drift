"""Made-up data for looking at the dashboard: python tests/demo.py > web/demo.json (not committed)"""
import json, random, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "laptop"))
from drift import db  # noqa: E402
random.seed(4)
L = [["Terminal", "focus", "app", ""], ["Claude", "focus", "site", "Brave"], ["YouTube", "drift", "site", "Brave"], ["ONLYOFFICE", "focus", "app", ""], ["WhatsApp", "chat", "site", "Brave"], ["YouTube Shorts", "drift", "site", "Brave"], ["Google", "other", "site", "Brave"], ["LeetCode", "focus", "site", "Brave"]]
P = [["Instagram", "drift", "app", ""], ["WhatsApp", "chat", "app", ""], ["YouTube", "drift", "app", ""], ["Chrome", "other", "app", ""], ["Kindle", "focus", "app", ""]]
PAGES = {"Claude": ["Explain recursion with an example", "Plan my week"], "YouTube": ["Binary search in 10 minutes", "I built a tiny house in 30 days, and it went differently than I had planned"],
         "WhatsApp": ["WhatsApp"], "YouTube Shorts": ["YouTube Shorts"], "Google": ["python sort by key - Google Search", "weather tomorrow - Google Search"], "LeetCode": ["Two Sum", "Merge Intervals"]}
T = [t for v in PAGES.values() for t in v]
if "odd" in sys.argv: T = ["<img src=x onerror=alert(1)>"] * len(T)      # titles are never run as code
def fill(names, a, b, on, weights):
    out, t = [], a
    while t < b:
        d = random.choice([40, 120, 300, 700, 1500]); n = random.choices(range(len(names)), weights)[0]
        if random.random() < on: out.append([int(t), min(d, int(b - t)), n, random.choice([T.index(t) if "odd" not in sys.argv else 0 for t in PAGES[names[n][0]]]) if names[n][2] == "site" else -1])
        t += d + random.choice([0, 0, 60, 900])
    return out
now, ls, ps, un, ca = time.time(), [], [], [], []
for i in range(-29, 1):
    s = db.day_start(i); cap = lambda h: min(now, s + h * 3600)
    ls += fill(L, s + 9 * 3600, cap(13), .7, [5, 3, 2, 3, 1, 1, 1, 2]) + fill(L, s + 16 * 3600, cap(22), .7, [5, 3, 2, 3, 1, 1, 1, 2])
    ps += fill(P, s + 7 * 3600, cap(23.5), .35, [5, 4, 2, 1, 1])
    un += [int(s + random.uniform(7, 23) * 3600) for _ in range(60)]
    ca += [[int(s + h * 3600), random.choice([0, 95, 640]), random.choice(["incoming", "outgoing"]), w] for h, w in ((11, "Demo person"), (18, "Unknown number"))]
ca = [c if c[1] else [c[0], 0, "missed", c[3]] for c in ca if c[0] < now]
base = {"v": 1, "updated": int(now), "goals": {"drift_minutes": 60, "warn_streak": 10}, "categories": {}}
print(json.dumps({"host": "phone" if "phone" in sys.argv else "laptop", "laptop": dict(base, device="laptop", names=L, titles=T, spans=ls, media=[]), "phone": dict(base, device="phone", names=P, titles=[], spans=ps, unlocks=[u for u in un if u < now], calls=ca)}))
