"""Phone file in, laptop file out, and a summary for Claude in the cloud."""
import json, subprocess, time
from . import config, db, icons, report

DAYS = 30


def export(c, days=DAYS, now=None):
    """The laptop's side in the shared format (the phone writes the same one). Small: texts are stored once."""
    now = now or time.time()
    names, titles, out, media = {}, {}, [], []
    detail = db.day_start(-2, now)
    for _, s, e, kind, name, cat, app, title in report.rows(c, db.day_start(1 - days, now), now + 1, "laptop"):
        n = names.setdefault((name, cat, kind, app), len(names))
        t = titles.setdefault(title, len(titles)) if title and s >= detail else -1
        if out and out[-1][2] == n and out[-1][3] == t and s - out[-1][0] - out[-1][1] < (5 if s >= detail else 60):
            out[-1][1] = round(e) - out[-1][0]
        elif e - s >= 1:
            out.append([round(s), round(e) - round(s), n, t])
    for _, s, e, _, name, *_ , title in report.rows(c, detail, now + 1, "laptop", ("media",)):
        media.append([round(s), round(e - s), titles.setdefault(title, len(titles))])
    r, pics = config.rules(), icons.known()
    return {"v": 1, "device": "laptop", "icons": {k[0]: pics[k[0]] for k in names if pics.get(k[0])}, "name": "Laptop", "updated": round(now), "names": [list(k) for k in names],
            "titles": list(titles), "spans": out, "media": media, "goals": r["goals"], "categories": r["names"]}


def load_phone():
    try:
        d = json.loads((config.SYNC / "phone.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and d.get("v") == 1 else None
    except (OSError, ValueError):
        return None


def import_phone(c):
    d = load_phone()
    if not d or db.get(c, "phone_updated") == str(d["updated"]):
        return False
    mine = config.rules()["names"]
    names, spans = d["names"], d["spans"]
    c.execute("BEGIN IMMEDIATE")
    try:
        if spans:
            c.execute("DELETE FROM spans WHERE device='phone' AND start>=?", (min(s[0] for s in spans),))
        c.executemany("INSERT OR REPLACE INTO spans VALUES('phone',?,?,?,?,?,'','')",
                      [(s, s + dur, "app", str(names[n][0]), mine.get(names[n][0], names[n][1] if names[n][1] in config.CATS else "other"))
                       for s, dur, n, *_ in spans if 0 < dur < 86400])
        c.executemany("INSERT OR REPLACE INTO calls VALUES(?,?,?,?)", [tuple(x[:4]) for x in d.get("calls", [])])
        c.executemany("INSERT OR IGNORE INTO unlocks VALUES(?)", [(t,) for t in d.get("unlocks", [])])
        db.put(c, "phone_updated", d["updated"])
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK")
        raise
    return True


# ---- cloud summary: only what Claude needs, and nothing private ----

def cloud_day(c, a, now):
    s = report.summary(c, a, min(report.next_day(a), now), limit=40)
    videos = [p for p in s.pop("pages") if p["on"].startswith("YouTube")][:15]
    top, other = [], defaultdict_dev()
    for n in s["top"]:
        # An unknown website is counted, never named. Phone apps and laptop programs are fine.
        if n["in"] and not config.known_site(n["name"]):
            other[n["device"]] += n["seconds"]
        else:
            top.append(n)
    top += [{"name": "Other websites", "device": d, "category": "other", "seconds": v} for d, v in other.items()]
    s["top"], s["videos_watched"] = sorted(top, key=lambda n: -n["seconds"])[:25], videos
    s["calls"].pop("list")       # who called stays on the user's own devices
    return s


def defaultdict_dev():
    from collections import defaultdict
    return defaultdict(int)


def markdown(day, s, goals, now, phone_at):
    cat = s["by_category_seconds"]
    lines = [f"# Screen time, {day}", "", f"Updated {time.strftime('%Y-%m-%d %H:%M %Z', time.localtime(now))}. "
             + (f"Phone data up to {time.strftime('%Y-%m-%d %H:%M', time.localtime(phone_at))}." if phone_at else "No phone data yet."), "",
             f"- Screen time: **{report.hm(s['screen_time_seconds'])}** ("
             + ", ".join(f"{k} {report.hm(v)}" for k, v in s["by_device_seconds"].items()) + ")",
             f"- Focus {report.hm(cat['focus'])}, chat {report.hm(cat['chat'])}, distracting {report.hm(cat['drift'])}, other {report.hm(cat['other'])}",
             f"- Distracting limit: {goals['drift_minutes']} min a day" + (" (**over**)" if cat["drift"] > goals["drift_minutes"] * 60 else ""),
             f"- Longest focus: {report.hm(s['longest_focus_seconds'])}", f"- Phone unlocks: {s['phone_unlocks']}",
             f"- Calls: {report.hm(s['calls']['total_seconds'])} ({s['calls']['incoming']} in, {s['calls']['outgoing']} out, {s['calls']['missed']} missed)",
             "", "| App or site | Device | Kind | Time |", "| --- | --- | --- | --- |"]
    kinds = {"drift": "distracting"}
    lines += [f"| {n['name'].replace('|', '/')} | {n['device']} | {kinds.get(n['category'], n['category'])} | {report.hm(n['seconds'])} |" for n in s["top"]]
    if s["videos_watched"]:
        lines += ["", "## YouTube videos on the laptop", ""] + [f"- {p['title']} ({report.hm(p['seconds'])})" for p in s["videos_watched"]]
    return "\n".join(lines) + "\n"


def git(*args, check=True):
    return subprocess.run(["git", "-C", str(config.CLOUD), *args], check=check, capture_output=True, text=True, timeout=60)


def push_cloud(c, now=None):
    """Writes today and yesterday into the private repo. Does nothing if that isn't set up."""
    if not (config.CLOUD / ".git").exists():
        return False
    now = now or time.time()
    goals, phone_at = config.rules()["goals"], int(db.get(c, "phone_updated", 0))
    for off in (-1, 0):
        a = db.day_start(off, now)
        day = time.strftime("%Y-%m-%d", time.localtime(a))
        s = cloud_day(c, a, now)
        if off and not s["screen_time_seconds"]:
            continue
        config.write_json(config.CLOUD / "days" / f"{day}.json", dict(s, date=day, goals=goals))
        (config.CLOUD / "days" / f"{day}.md").write_text(markdown(day, s, goals, now, phone_at), encoding="utf-8")
    (config.CLOUD / "TODAY.md").write_text(markdown(day, s, goals, now, phone_at), encoding="utf-8")
    git("add", "-A")
    if git("diff", "--cached", "--quiet", check=False).returncode:
        # Not the user's own address, so these don't fill up the GitHub contribution graph.
        git("-c", "user.name=Drift", "-c", "user.email=drift@localhost", "commit", "-qm", f"Screen time {time.strftime('%d %b %H:%M', time.localtime(now))}")
    git("push", "-q", "origin", "HEAD:main")
    return True
