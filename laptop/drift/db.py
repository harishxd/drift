import sqlite3, time
from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS spans(
  device TEXT NOT NULL, start REAL NOT NULL, end REAL NOT NULL,
  kind TEXT NOT NULL,            -- app | site | media (something playing, also in the background)
  name TEXT NOT NULL, cat TEXT NOT NULL, app TEXT NOT NULL DEFAULT '', title TEXT NOT NULL DEFAULT '',
  PRIMARY KEY(device, kind, start, name)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS spans_time ON spans(start, end);
CREATE TABLE IF NOT EXISTS calls(start REAL PRIMARY KEY, dur REAL, type TEXT, who TEXT);
CREATE TABLE IF NOT EXISTS unlocks(t REAL PRIMARY KEY);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""


def connect():
    config.DATA.mkdir(parents=True, exist_ok=True)
    config.DATA.chmod(0o700)
    c = sqlite3.connect(config.DB, timeout=10, isolation_level=None)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    c.executescript(SCHEMA)
    config.DB.chmod(0o600)
    return c


def get(c, k, default=None):
    row = c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return row[0] if row else default


def put(c, k, v):
    c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, str(v)))


def day_start(offset=0, now=None):
    t = time.localtime(now or time.time())
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday + offset, 0, 0, 0, 0, 0, -1))
