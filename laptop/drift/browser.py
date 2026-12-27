"""Finds the web address behind a browser window title, using the browser's own history file.

No extension is needed. Pages that never reach the history (private windows) keep no title.
"""
import os, re, sqlite3
from pathlib import Path
from urllib.parse import urlsplit

HOME = Path.home()
CHROMIUM = {"brave": ".config/BraveSoftware/Brave-Browser", "google-chrome": ".config/google-chrome", "chromium": ".config/chromium"}
SUFFIX = re.compile(r"\s+[-—–]\s+(Brave|Google Chrome|Chromium|Mozilla Firefox|Firefox)(\s.*)?$")
COUNT = re.compile(r"^\(\d+\+?\)\s*")
# Only used when the address can't be found: the end of the title still names a well-known site.
TAILS = {"YouTube": "youtube.com", "WhatsApp": "web.whatsapp.com", "Claude": "claude.ai", "ChatGPT": "chatgpt.com",
         "Instagram": "instagram.com", "GitHub": "github.com", "Gmail": "mail.google.com", "Google Search": "google.com",
         "Wikipedia": "wikipedia.org", "LeetCode": "leetcode.com", "Reddit": "reddit.com", "Netflix": "netflix.com"}


def family(cls):
    c = cls.lower()
    if "firefox" in c or "zen" == c:
        return "firefox"
    return next((k for k in CHROMIUM if c.startswith(k)), None)


def clean(title):
    m = SUFFIX.search(title)
    private = bool(m and "private" in (m.group(2) or "").lower()) or "(incognito)" in title.lower()
    return COUNT.sub("", SUFFIX.sub("", title)).strip(), private


def _files(fam):
    if fam == "firefox":
        for base in (".mozilla/firefox", ".config/mozilla/firefox"):
            yield from (HOME / base).glob("*/places.sqlite")
    else:
        base = HOME / CHROMIUM[fam]
        yield from [*base.glob("Default/History"), *base.glob("Profile */History")]


def _query(path, fam, title):
    sql = ("SELECT url,last_visit_date FROM moz_places" if fam == "firefox" else "SELECT url,last_visit_time FROM urls")
    order = "last_visit_date" if fam == "firefox" else "last_visit_time"
    # immutable: read only, takes no lock, so the browser is never disturbed
    c = sqlite3.connect(f"file:{str(path).replace('?', '%3f').replace('#', '%23')}?mode=ro&immutable=1", uri=True)
    try:
        return c.execute(f"{sql} WHERE title=? OR title GLOB '([0-9]*) ' || ? ORDER BY {order} DESC LIMIT 1",
                         (title, re.sub(r"([\[\]*?])", r"[\1]", title))).fetchone()
    finally:
        c.close()


def lookup(cls, title):
    """-> (host, path) or None"""
    fam = family(cls)
    if not fam or not title:
        return None
    best = None
    for f in _files(fam):
        try:
            row = _query(f, fam, title)
        except sqlite3.Error:
            continue        # being written right now; the tracker asks again
        if row and (best is None or (row[1] or 0) > best[1]):
            best = (row[0], row[1] or 0)
    if not best:
        return None
    u = urlsplit(best[0])
    return (u.hostname or u.scheme or "").removeprefix("www."), u.path


def guess(title):
    tail = re.split(r"\s[-–—•/|]\s", title)[-1].strip()
    return TAILS.get(tail)


def pwa_host(cls):
    """Installed web apps have classes like brave-web.whatsapp.com__-Default."""
    m = re.match(r"(?:brave|chrome|chromium)-([a-z0-9.-]+\.[a-z]+)__", cls.lower())
    return m and m.group(1)
