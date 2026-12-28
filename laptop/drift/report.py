"""Everything that turns raw spans into answers. Used by the dashboard, the Claude connector and the cloud summary."""
import time
from collections import defaultdict
from . import config, db

BREAK = 120      # a break shorter than this doesn't end a distraction streak


def hm(sec):
    m = round(sec / 60)
    return f"{m // 60}h {m % 60:02d}m" if m >= 60 else f"{m}m"


def parse_day(text, now=None):
    """'today', 'yesterday', '-3' or '2026-12-27' -> start of that day"""
    text = (text or "today").strip().lower()
    if text == "today":
        return db.day_start(0, now)
    if text == "yesterday":
        return db.day_start(-1, now)
    if text.startswith("-") and text[1:].isdigit():
        return db.day_start(-int(text[1:]), now)
    t = time.strptime(text, "%Y-%m-%d")
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))


def next_day(start):
    return db.day_start(1, start + 1)


def rows(c, a, b, device=None, kinds=("app", "site")):
    q = f"SELECT device,max(start,?),min(end,?),kind,name,cat,app,title FROM spans WHERE end>? AND start<? AND kind IN ({','.join('?' * len(kinds))})"
    args = [a, b, a, b, *kinds]
    if device in ("laptop", "phone"):
        q += " AND device=?"
        args.append(device)
    return c.execute(q + " ORDER BY start", args).fetchall()


def union(intervals):
    """Seconds covered at least once: laptop and phone in use together count once."""
    total, last = 0.0, float("-inf")
    for a, b in sorted(intervals):
        if b > last:
            total += b - max(a, last)
            last = b
    return total


def summary(c, a, b, device=None, titles=True, limit=15):
    data = rows(c, a, b, device)
    by_dev, by_cat = defaultdict(float), defaultdict(float)
    names, pages, hours = {}, {}, defaultdict(lambda: defaultdict(float))
    longest, run, prev_end = 0.0, 0.0, 0.0
    for dev, s, e, kind, name, cat, app, title in data:
        sec = e - s
        by_dev[dev] += sec
        by_cat[cat] += sec
        n = names.setdefault((dev, name), {"name": name, "device": dev, "category": cat, "in": app or None, "seconds": 0, "opens": 0})
        n["seconds"] += sec
        n["opens"] += 1
        if title:
            p = pages.setdefault((name, title), {"title": title, "on": name, "category": cat, "seconds": 0})
            p["seconds"] += sec
        t = s
        while t < e:
            lt = time.localtime(t)
            stop = min(e, t - lt.tm_min * 60 - lt.tm_sec - t % 1 + 3600)
            if stop <= t:
                stop = e
            hours[lt.tm_hour][cat] += stop - t
            t = stop
        if cat == "focus":
            run = run + sec if s - prev_end <= BREAK else sec
            prev_end = e
            longest = max(longest, run)
    scored = by_cat["focus"] + by_cat["drift"]
    out = {
        "screen_time_seconds": round(union((r[1], r[2]) for r in data)),
        "by_device_seconds": {k: round(v) for k, v in by_dev.items()},
        "by_category_seconds": {k: round(by_cat[k]) for k in config.CATS},
        "focus_share_percent": round(100 * by_cat["focus"] / scored) if scored else None,
        "longest_focus_seconds": round(longest),
        "top": [dict(n, seconds=round(n["seconds"])) for n in sorted(names.values(), key=lambda n: -n["seconds"])[:limit]],
        "by_hour_minutes": {h: {k: round(v / 60, 1) for k, v in hours[h].items()} for h in sorted(hours)},
    }
    if titles:
        out["pages"] = [dict(p, seconds=round(p["seconds"])) for p in sorted(pages.values(), key=lambda p: -p["seconds"])[:limit]]
    if device != "laptop":
        out["phone_unlocks"] = c.execute("SELECT count(*) FROM unlocks WHERE t>=? AND t<?", (a, b)).fetchone()[0]
        out["calls"] = calls(c, a, b)
    return out


def by_hour(s, e):
    """(hour of the day, seconds) for each hour a span touches"""
    while s < e:
        lt = time.localtime(s)
        stop = min(e, s - lt.tm_min * 60 - lt.tm_sec - s % 1 + 3600)
        stop = stop if stop > s else e
        yield lt.tm_hour, stop - s
        s = stop


def glance(c, now=None, days=7, top=6):
    """The last days in one small answer, for desktop widgets: laptop and phone together, and each of them alone."""
    now = now or time.time()
    first = dict(c.execute("SELECT device,min(start) FROM spans WHERE kind!='media' GROUP BY device"))
    load = {}
    for i in range(-2 * days + 1, 1):
        a = db.day_start(i, now)
        load[i] = a, min(next_day(a), now), rows(c, a, min(next_day(a), now))

    def view(*devices):
        # A day is only a fair comparison if every device was already being recorded when it began.
        fair = max((first[d] for d in devices if d in first), default=now)
        out = []
        for i in range(1 - days, 1):
            a, b, data = load[i]
            data = [r for r in data if r[0] in devices]
            apps, hours, last = {}, [0.0] * 24, a
            for d, s, e, _, name, *_ in data:
                n = apps.setdefault(name, {"name": name, "device": d, "seconds": 0.0, "hours": [0.0] * 24})
                n["seconds"] += e - s
                if n["device"] != d:
                    n["device"] = "both"
                for h, sec in by_hour(s, e):
                    n["hours"][h] += sec
                for h, sec in by_hour(max(s, last), e):      # laptop and phone in use together count once
                    hours[h] += sec
                last = max(e, last)
            # "Usual" stops at the same time of day, so a morning is never compared with whole days.
            past = [union((s, min(e, p + b - a)) for d, s, e, *_ in r if d in devices and s < p + b - a)
                    for p, _, r in (load[j] for j in range(i - days, i)) if p >= fair]
            recorded = len(devices) > 1 or first.get(devices[0], b) < b
            out.append({"start": round(a), "total": round(union((r[1], r[2]) for r in data)) if recorded else None,      # None: not recorded yet
                        "drift": round(union((r[1], r[2]) for r in data if r[5] == "drift")),      # distracting
                        "usual": round(sum(past) / len(past)) if past else None, "usual_days": len(past), "hours": [round(h) for h in hours],
                        "apps": [dict(n, seconds=round(n["seconds"]), hours=[round(h) for h in n["hours"]]) for n in sorted(apps.values(), key=lambda n: -n["seconds"])]})
        # Every app that is near the top on one of the days, on all of them: enough to show one app's week.
        keep = {n["name"] for d in out for n in d["apps"][:top]}
        for d in out:
            d["apps"] = [n for n in d["apps"] if n["name"] in keep]
        # Today is not over, so it only counts while there is nothing else.
        used = [d["total"] for d in out[:-1] if (d["total"] or 0) > 300] or [out[-1]["total"] or 0]
        return {"average": round(sum(used) / len(used)), "days": out}

    both, alone = view("laptop", "phone"), {d: view(d) for d in ("phone", "laptop")}
    for i, day in enumerate(both["days"]):
        a, b, _ = load[i + 1 - days]
        day.update({d: alone[d]["days"][i]["total"] for d in alone})
        day["unlocks"] = alone["phone"]["days"][i]["unlocks"] = c.execute("SELECT count(*) FROM unlocks WHERE t>=? AND t<?", (a, b)).fetchone()[0]
    return {"v": 1, "now": round(now), "phone_at": int(db.get(c, "phone_updated", 0)),
            "drift_limit": config.rules()["goals"]["drift_minutes"] * 60, **both, "by_device": alone}


def calls(c, a, b):
    out = {"total_seconds": 0, "incoming": 0, "outgoing": 0, "missed": 0, "list": []}
    for t, dur, kind, who in c.execute("SELECT start,dur,type,who FROM calls WHERE start>=? AND start<? ORDER BY start", (a, b)):
        out["total_seconds"] += round(dur)
        out[kind if kind in ("incoming", "outgoing") else "missed"] += 1
        out["list"].append({"at": time.strftime("%Y-%m-%d %H:%M", time.localtime(t)), "seconds": round(dur), "type": kind, "who": who})
    return out


def timeline(c, a, b, device=None, shortest=60):
    """Spans joined into readable blocks."""
    out = []
    for dev, s, e, kind, name, cat, app, title in rows(c, a, b, device):
        last = next((x for x in reversed(out[-3:]) if x["device"] == dev), None)
        if last and last["name"] == name and s - last["_e"] < 60:
            last["_e"] = e
            last["_sec"] += e - s
        else:
            out.append({"device": dev, "name": name, "category": cat, "_s": s, "_e": e, "_sec": e - s})
    f = lambda t: time.strftime("%H:%M", time.localtime(t))
    return [{"from": f(x["_s"]), "to": f(x["_e"]), "minutes": round(x["_sec"] / 60, 1), "device": x["device"], "name": x["name"],
             "category": x["category"]} for x in out if x["_sec"] >= shortest]


def search(c, text, a, b, limit=30):
    like = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    q = """SELECT device,name,title,kind,sum(min(end,?)-max(start,?)) AS s,max(end) FROM spans
           WHERE end>? AND start<? AND (name LIKE ? ESCAPE '\\' OR title LIKE ? ESCAPE '\\' OR app LIKE ? ESCAPE '\\')
           GROUP BY device,name,title,kind ORDER BY s DESC LIMIT ?"""
    return [{"device": d, "name": n, "title": t or None, "playing_in_background": k == "media", "seconds": round(s),
             "last_seen": time.strftime("%Y-%m-%d %H:%M", time.localtime(e))}
            for d, n, t, k, s, e in c.execute(q, (b, a, a, b, like, like, like, limit))]


def streak(c, now, device="laptop"):
    """How long the current run of distracting use has lasted, and what it was mostly on."""
    total, names, edge = 0.0, defaultdict(float), now
    for _, s, e, _, name, cat, *_ in reversed(rows(c, now - 6 * 3600, now, device)):
        if cat != "drift":
            continue
        if edge - e > BREAK:
            break
        total += e - s
        names[name] += e - s
        edge = s
    return total, max(names, key=names.get, default="")


def drift_today(c, now):
    a = db.day_start(0, now)
    r = [x for x in rows(c, a, now) if x[5] == "drift"]
    return union((x[1], x[2]) for x in r), sum(x[2] - x[1] for x in r if x[0] == "phone")
