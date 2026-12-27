"""Paths, rules and category lookup."""
import json, os, re, functools, sys
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", None) or Path(__file__).resolve().parents[2])
HOME = Path(os.environ["LOCALAPPDATA"]) / "Drift" if sys.platform == "win32" else Path.home() / ".local/share/drift"
DATA = Path(os.environ.get("DRIFT_DATA", HOME))
SYNC = Path(os.environ.get("DRIFT_SYNC", DATA / "sync"))      # shared with the phone by Syncthing
CLOUD = DATA / "cloud"                                        # clone of the private summary repo
DB = DATA / "drift.db"
USER_RULES = DATA / "rules.json"                              # the user's own changes
PORT = int(os.environ.get("DRIFT_PORT", 8377))
CATS = ("focus", "chat", "drift", "other")


def write_json(path, obj):
    """Never leaves a half-written file for Syncthing to pick up."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def user_rules():
    try:
        return json.loads(USER_RULES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _stamp():
    try:
        return USER_RULES.stat().st_mtime_ns
    except OSError:
        return 0


@functools.lru_cache(maxsize=2)
def _load(_):
    base = json.loads((ROOT / "web/rules.json").read_text(encoding="utf-8"))
    mine = user_rules()
    base["goals"].update(mine.get("goals", {}))
    base["names"] = mine.get("names", {})      # shown name -> category, wins over everything
    base["ignore"] = mine.get("ignore", [])    # sites that are never recorded
    base["learning_re"] = re.compile(base["learning"], re.I)
    base["music_re"] = re.compile(base["music"], re.I)
    return base


def rules():
    return _load(_stamp())


def change_rules(category=None, goals=None, ignore=None):
    mine = user_rules()
    if category:
        name, cat = category
        if cat not in CATS:
            raise ValueError(f"category must be one of {', '.join(CATS)}")
        mine.setdefault("names", {})[name] = cat
    for key, value in (goals or {}).items():
        if key not in ("drift_minutes", "warn_streak"):
            raise ValueError(f"unknown goal {key}")
        value = int(value)
        if not 1 <= value <= 1440:
            raise ValueError("minutes must be between 1 and 1440")
        mine.setdefault("goals", {})[key] = value
    if ignore:
        mine["ignore"] = sorted(set(mine.get("ignore", [])) | {ignore.lower().strip()})
    write_json(USER_RULES, mine)
    return rules()


def app_info(cls):
    """Window class -> (shown name, category)."""
    r, low = rules(), cls.lower()
    hit = r["apps"].get(low) or next((v for k, v in r["apps"].items() if k.endswith("-") and low.startswith(k)), None)
    name, cat = hit or (cls.split(".")[-1].replace("-", " ").strip().title() or "Unknown", "other")
    return name, r["names"].get(name, cat)


def site_info(host, path="", title=""):
    """Web address -> (shown name, category). Longest matching rule wins."""
    r = rules()
    host = host.lower().removeprefix("www.").split(":")[0]
    full = host + path
    best = None
    for key, val in r["sites"].items():
        domain, _, prefix = key.partition("/")
        if (host == domain or host.endswith("." + domain)) and (not prefix or path.startswith("/" + prefix)):
            if best is None or len(key) > len(best[0]):
                best = (key, val)
    name, cat = best[1] if best else (host, "other")
    if name == "YouTube" and title:
        # A lecture is not a distraction, and neither is music while working.
        if r["learning_re"].search(title):
            name, cat = "YouTube (learning)", "focus"
        elif r["music_re"].search(title):
            name, cat = "YouTube (music)", "other"
    return name, r["names"].get(name, cat)


def known_site(name):
    return name.startswith("YouTube") or any(v[0] == name for v in rules()["sites"].values())


def ignored(host):
    return any(host == d or host.endswith("." + d) for d in rules()["ignore"])
