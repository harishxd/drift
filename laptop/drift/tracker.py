"""The background program: watches the active window, writes spans, warns, syncs."""
import re, signal, subprocess, sys, threading, time
from . import browser, config, db, icons, pair, report, sync, system

TICK, SAVE, IDLE_AFTER, WATCH_MAX = 5, 15, 180, 90 * 60
EXPORT, CLOUD = 300, 1800
SPINNER = re.compile(r"^[^\w\s\"'(\[#<@/~.$]+\s+")      # animated symbols that terminals put before a title


def log(*a):
    print(*a, file=sys.stderr, flush=True)


class Nudger:
    """Warns about a distracting run, and again sooner each time the warning is ignored."""
    def __init__(self, send=system.notify):
        self.send, self.count, self.due, self.budget_due = send, 0, 0.0, 0
        self.day = None

    @staticmethod
    def gap(first, n):
        return max(120, first * 60 * 0.6 ** n)

    def check(self, c, now):
        goals = config.rules()["goals"]
        first = goals["warn_streak"]
        run, name = report.streak(c, now)
        if run < 60:
            self.count, self.due = 0, first * 60
        elif run >= (self.due or first * 60):
            total, _ = report.drift_today(c, now)
            words = ["Time to get back?", "Still here. Close it and pick one small task.", "This is the third reminder. Close the tab now."]
            self.send(f"{report.hm(run)} on {name}", f"{words[min(self.count, 2)]} Distracting time today: {report.hm(total)}.", self.count >= 2)
            self.count += 1
            self.due = run + self.gap(first, self.count)
        day = db.day_start(0, now)
        if day != self.day:
            self.day, self.budget_due = day, goals["drift_minutes"]
        total, phone = report.drift_today(c, now)
        self.budget_due = max(self.budget_due, goals["drift_minutes"])
        if run and total >= self.budget_due * 60:
            self.send("Daily limit reached", f"{report.hm(total)} of distracting apps today ({report.hm(phone)} on the phone). Your limit is {report.hm(goals['drift_minutes'] * 60)}.", True)
            self.budget_due = total / 60 + 15


class Tracker:
    def __init__(self, conn, media=None):
        self.c, self.media = conn, media
        self.cur = self.start = None       # what is in front: (kind, name, cat, app, title)
        self.window, self.saved, self.unresolved = None, 0.0, 0.0
        self.play = self.play_start = None
        self.last_input = self.last_tick = time.time()

    def describe(self, cls, title):
        app, cat = config.app_info(cls)
        host = browser.pwa_host(cls)
        if not host and not browser.family(cls):
            return ("app", app, cat, "", SPINNER.sub("", title)[:300]), True
        app = browser.NAMES.get(browser.family(cls), app)
        title, private = browser.clean(title)
        if private:
            return ("site", "Private window", "other", app, ""), True
        hit = (host, "") if host else browser.lookup(cls, title)
        if hit and hit[0]:
            if config.ignored(hit[0]):
                return ("site", "Hidden site", "other", app, ""), True
            name, cat = config.site_info(hit[0], hit[1], title)
            return ("site", name, cat, app, title[:300]), True
        guess = browser.guess(title)
        if guess:
            name, cat = config.site_info(guess, "", title)
            return ("site", name, cat, app, ""), False       # title is kept only once the history confirms the page
        return ("site", "New tab" if title in ("New tab", "New Tab", "Untitled", "") else "Unlisted page", "other", app, ""), title in ("New tab", "New Tab", "")

    def save(self, now, close=False):
        if self.cur and now - self.start >= 1:
            k, name, cat, app, title = self.cur
            self.c.execute("INSERT OR REPLACE INTO spans VALUES('laptop',?,?,?,?,?,?,?)", (self.start, now, k, name, cat, app, title))
        if self.play and now - self.play_start >= 5:
            self.c.execute("INSERT OR REPLACE INTO spans VALUES('laptop',?,?,'media','Playing','other','',?)", (self.play_start, now, self.play[:300]))
        self.saved = now
        if close:
            self.cur = None

    def switch(self, window, now):
        """window: (class, title) or None"""
        if window == self.window and self.cur:
            return
        self.window = window
        if not window:
            self.save(now, close=True)
            return
        new, sure = self.describe(*window)
        self.unresolved = 0 if sure else now
        if new == self.cur:
            return
        self.save(now, close=True)
        self.cur, self.start = new, now

    def resolve(self, now):
        """Browsers write a page to their history some seconds after it opens, so ask again for a while."""
        if not self.unresolved or not self.cur:
            return
        new, sure = self.describe(*self.window)
        if sure:
            self.c.execute("DELETE FROM spans WHERE device='laptop' AND start=? AND kind=?", (self.start, self.cur[0]))
            self.cur, self.unresolved = new, 0
        elif now - self.unresolved > 60:
            self.unresolved = 0

    def tick(self, now, idle, window):
        if now - self.last_tick > 30 or now < self.last_tick:      # the laptop slept, or the clock was changed
            self.save(max(self.last_tick, self.start or 0), close=True)
            self.window = self.play = None
            self.last_input = now
        self.last_tick = now
        playing = self.media.playing() if self.media else None
        if playing != self.play:
            self.save(now)
            self.play, self.play_start = playing, now
        if not idle:
            self.last_input = now
        watching = bool(idle and playing and window and playing[:25].lower() in window[1].lower() and now - self.last_input < WATCH_MAX)
        if idle and not watching:
            if self.cur:
                # The person left when the keyboard went quiet, not when it was noticed.
                away = now if now - self.last_input > IDLE_AFTER + 30 else now - IDLE_AFTER
                if away - self.start < 1:
                    self.c.execute("DELETE FROM spans WHERE device='laptop' AND start=? AND kind=?", (self.start, self.cur[0]))
                    self.cur = None
                self.save(away, close=True)
            self.window = None
            return
        self.switch(window, now)
        self.resolve(now)
        if now - self.saved >= SAVE:
            self.save(now)


def background(stop):
    """Slow jobs (files, network) in their own thread with their own connection."""
    c, last_out, last_cloud = db.connect(), 0.0, time.time() - CLOUD + 120
    while not stop.wait(20):
        now = time.time()
        try:
            sync.import_phone(c)
            icons.learn(c)
            if now - last_out >= EXPORT:
                config.write_json(config.SYNC / "laptop.json", sync.export(c))
                last_out = now
            if now - last_cloud >= CLOUD:
                last_cloud = now
                sync.push_cloud(c)
        except subprocess.CalledProcessError as e:
            log("cloud:", e.stderr.strip()[-300:])
        except Exception as e:
            log("background:", type(e).__name__, e)


def run():
    from . import server
    c = db.connect()
    config.SYNC.mkdir(parents=True, exist_ok=True)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        server.start()
    except OSError:
        sys.exit("Drift is already running (or its port is taken).")
    try:
        pair.start()
    except OSError as e:
        log("phone sync:", e)
    threading.Thread(target=background, args=(stop,), daemon=True).start()
    try:
        screen = system.backend(IDLE_AFTER)
    except RuntimeError as e:
        # The dashboard still shows the phone, and says what is wrong here.
        log(e)
        server.problem = str(e)
        while not stop.wait(1):
            pass
        return
    t, nudge, nudged, next_tick = Tracker(c, system.media()), Nudger(), 0.0, 0.0
    log("Drift is watching")
    while not stop.is_set():
        changed = screen.wait(max(0.0, min(TICK, next_tick - time.time())))
        now = time.time()
        if changed or now >= next_tick or next_tick - now > TICK:
            window = screen.window()
            t.tick(now, screen.idle(), window)
            if window and system.WINDOWS and t.cur and t.cur[0] == "app" and screen.path:
                icons.exe_paths.setdefault(t.cur[1], screen.path)
            next_tick = now + TICK
        if now - nudged >= 20:
            nudged = now
            nudge.check(c, now)
    t.save(time.time(), close=True)
