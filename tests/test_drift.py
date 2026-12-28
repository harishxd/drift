import json, os, sqlite3, sys, tempfile, time, unittest
from pathlib import Path
TMP = tempfile.mkdtemp()
os.environ.update(DRIFT_DATA=TMP, DRIFT_SYNC=TMP + "/sync", DRIFT_PORT="18377")
sys.path.insert(0, str(Path(__file__).parents[1] / "laptop"))
from drift import browser, config, db, mcp, pair, report, server, sync, tracker  # noqa: E402

NOON = db.day_start(-1) + 12 * 3600
FOOT = ("foot", "◐ Fix the bug")


class FakeMedia:
    title = None
    def playing(self): return self.title


class Base(unittest.TestCase):
    def setUp(self):
        self.c = db.connect()
        for t in ("spans", "calls", "unlocks", "meta"):
            self.c.execute(f"DELETE FROM {t}")
        config.USER_RULES.unlink(missing_ok=True)
        (config.SYNC / "phone.json").unlink(missing_ok=True)
        self.t = tracker.Tracker(self.c, FakeMedia())
        self.t.last_tick = self.t.last_input = NOON
        self.old = browser.lookup
        browser.lookup = lambda cls, title: self.history.get(title)
        self.history = {}

    def tearDown(self):
        browser.lookup = self.old
        self.c.close()

    def play(self, seconds, window, start, idle=False):
        for s in range(0, seconds + 1, 5):
            self.t.tick(start + s, idle, window)
        return start + seconds

    def spans(self):
        return self.c.execute("SELECT name,cat,title,round(end-start) FROM spans WHERE kind!='media' ORDER BY start").fetchall()

    def add(self, dev, start, minutes, name, cat):
        self.c.execute("INSERT INTO spans VALUES(?,?,?,'app',?,?,'','')", (dev, start, start + minutes * 60, name, cat))


class Tracking(Base):
    def test_switching_windows(self):
        t = self.play(60, FOOT, NOON)
        self.t.tick(t, False, ("obsidian", "Notes"))
        self.t.save(t + 30, close=True)
        self.assertEqual(self.spans(), [("Terminal", "focus", "Fix the bug", 60), ("Obsidian", "focus", "Notes", 30)])

    def test_spinner_does_not_split(self):
        for i, ch in enumerate("◐◓◑◒✳⠂"):
            self.t.tick(NOON + i, False, ("foot", f"{ch} Fix the bug"))
        self.t.save(NOON + 6, close=True)
        self.assertEqual(len(self.spans()), 1)

    def test_idle_time_is_taken_back(self):
        t = self.play(600, FOOT, NOON)
        self.t.tick(t + 5, True, FOOT)
        self.assertEqual(self.spans()[0][3], 605 - tracker.IDLE_AFTER)
        self.play(300, FOOT, t + 10, idle=True)
        self.assertEqual(len(self.spans()), 1)

    def test_short_look_then_idle_leaves_nothing_wrong(self):
        self.t.tick(NOON, False, FOOT)
        self.t.tick(NOON + 5, True, FOOT)
        self.assertEqual(self.spans(), [])

    def test_sleep_is_not_counted(self):
        t = self.play(60, FOOT, NOON)
        self.play(60, FOOT, t + 8 * 3600)
        self.assertEqual([s[3] for s in self.spans()], [60, 60])

    def test_watching_a_video_without_touching_anything(self):
        self.history["Cat video - YouTube"] = ("youtube.com", "/watch")
        self.t.media.title = "Cat video"
        w = ("brave-browser", "Cat video - YouTube - Brave")
        t = self.play(20, w, NOON)
        self.play(1200, w, t, idle=True)
        self.assertEqual(self.spans()[0][:2], ("YouTube", "drift"))
        self.assertAlmostEqual(self.spans()[0][3], 1220, delta=tracker.SAVE)

    def test_background_music_does_not_count_as_watching(self):
        self.t.media.title = "Some song"
        t = self.play(200, FOOT, NOON)
        self.play(1200, FOOT, t, idle=True)
        self.assertLess(self.spans()[0][3], 200)

    def test_autoplay_overnight_stops(self):
        self.t.media.title = "Loop"
        w = ("mpv", "Loop")
        self.play(5 * 3600, w, NOON, idle=True)
        self.assertLessEqual(sum(s[3] for s in self.spans()), tracker.WATCH_MAX + 60)

    def test_address_found_later(self):
        w = ("brave-browser", "(2) Two Sum - LeetCode - Brave")
        self.t.tick(NOON, False, w)
        self.history["Two Sum - LeetCode"] = ("leetcode.com", "/problems/two-sum")
        self.play(20, w, NOON + 5)
        self.t.save(NOON + 30, close=True)
        self.assertEqual(self.spans(), [("LeetCode", "focus", "Two Sum - LeetCode", 30)])

    def test_private_and_unlisted_pages_keep_no_title(self):
        self.play(30, ("firefox", "Secret thing — Mozilla Firefox Private Browsing"), NOON)
        self.play(30, ("brave-browser", "Another secret - Brave"), NOON + 35)
        self.t.save(NOON + 70, close=True)
        self.assertEqual([(s[0], s[2]) for s in self.spans()], [("Private window", ""), ("Unlisted page", "")])


class Rules(Base):
    def test_sites(self):
        for host, path, title, want in [
            ("youtube.com", "/shorts/x", "", ("YouTube Shorts", "drift")),
            ("youtube.com", "/watch", "Data Structures Lecture 4", ("YouTube (learning)", "focus")),
            ("youtube.com", "/watch", "Sailor Song (Lyrics)", ("YouTube (music)", "other")),
            ("youtube.com", "/watch", "Goku fights", ("YouTube", "drift")),
            ("en.wikipedia.org", "/wiki/X", "", ("Wikipedia", "focus")),
            ("notyoutube.com", "/", "", ("notyoutube.com", "other")),
            ("instagram.com", "/direct/inbox", "", ("Instagram DMs", "chat"))]:
            self.assertEqual(config.site_info(host, path, title), want)

    def test_window_titles(self):
        for title, want in [("A - B - Brave", ("A - B", False)), ("(3) X - YouTube - Google Chrome", ("X - YouTube", False)),
                            ("Page and 4 more pages - Personal - Microsoft\u200b Edge", ("Page", False)),
                            ("Bank - [InPrivate] - Microsoft\u200b Edge", ("Bank - [InPrivate]", True)), ("P — Mozilla Firefox Private Browsing", ("P", True))]:
            self.assertEqual(browser.clean(title), want)

    def test_change_applies_to_the_past(self):
        self.add("laptop", NOON, 10, "Steam", "drift")
        server.change(category=("Steam", "other"))
        self.assertEqual(self.spans()[0][1], "other")
        self.assertEqual(config.app_info("steam"), ("Steam", "other"))
        with self.assertRaises(ValueError):
            server.change(goals={"drift_minutes": 0})

    def test_history_lookup(self):
        d = Path(tempfile.mkdtemp())
        f = d / "History"
        c = sqlite3.connect(f)
        c.execute("CREATE TABLE urls(url,title,last_visit_time)")
        c.executemany("INSERT INTO urls VALUES(?,?,?)", [("https://a.com/x", "Page [1]", 1), ("https://www.b.com/y?q=1", "(3) Page [1]", 2)])
        c.commit()
        old, browser._files, browser.lookup = browser._files, (lambda fam: [f]), self.old
        try:
            self.assertEqual(browser.lookup("brave-browser", "Page [1]"), ("b.com", "/y"))
            self.assertIsNone(browser.lookup("brave-browser", "' OR 1=1"))
        finally:
            browser._files = old


class Reports(Base):
    def test_both_devices_at_once_count_once(self):
        self.add("laptop", NOON, 60, "Terminal", "focus")
        self.add("phone", NOON + 1800, 60, "Instagram", "drift")
        s = report.summary(self.c, db.day_start(-1), db.day_start(0))
        self.assertEqual(s["screen_time_seconds"], 90 * 60)
        self.assertEqual(s["by_device_seconds"], {"laptop": 3600, "phone": 3600})
        self.assertEqual(s["focus_share_percent"], 50)

    def test_midnight_is_split(self):
        mid = db.day_start(-1)
        self.add("laptop", mid - 1800, 60, "Terminal", "focus")
        for a, b in ((-2, -1), (-1, 0)):
            self.assertEqual(report.summary(self.c, db.day_start(a), db.day_start(b))["screen_time_seconds"], 1800)

    def test_hours_add_up(self):
        self.add("laptop", NOON + 1234.5, 150, "Terminal", "focus")
        s = report.summary(self.c, db.day_start(-1), db.day_start(0))
        self.assertAlmostEqual(sum(h["focus"] for h in s["by_hour_minutes"].values()), 150, delta=0.3)

    def test_glance_for_widgets(self):
        self.add("laptop", NOON + 1800, 60, "WhatsApp", "chat")
        self.add("phone", NOON + 3600, 60, "WhatsApp", "chat")
        self.add("phone", NOON + 7200, 10, "Instagram", "drift")
        g = report.glance(self.c, NOON + 86400)
        self.assertEqual(len(g["days"]), 7)
        d = g["days"][-2]
        self.assertEqual((d["total"], d["phone"], d["laptop"]), (100 * 60, 70 * 60, 60 * 60))
        self.assertEqual((d["drift"], g["days"][-1]["drift"], g["drift_limit"] % 60), (600, 0, 0))
        self.assertEqual([(a["name"], a["device"], a["seconds"]) for a in d["apps"]], [("WhatsApp", "both", 7200), ("Instagram", "phone", 600)])
        self.assertEqual((sum(d["hours"]), d["hours"][12:15]), (6000, [1800, 3600, 600]))
        self.assertEqual(d["apps"][1]["hours"][13:16], [0, 600, 0])
        self.assertEqual((g["days"][-1]["total"], g["average"]), (0, 6000))
        self.assertEqual((g["days"][-1]["laptop"], g["days"][0]["laptop"]), (0, None))      # unused, and not recorded yet

    def test_glance_at_one_device(self):
        self.add("laptop", NOON + 1800, 60, "WhatsApp", "chat")
        self.add("phone", NOON + 3600, 60, "WhatsApp", "chat")
        self.add("phone", NOON + 7200, 10, "Instagram", "drift")
        g = report.glance(self.c, NOON + 86400)
        phone, laptop = (g["by_device"][d]["days"] for d in ("phone", "laptop"))
        self.assertEqual([(a["name"], a["device"], a["seconds"]) for a in phone[-2]["apps"]], [("WhatsApp", "phone", 3600), ("Instagram", "phone", 600)])
        self.assertEqual([(a["name"], a["device"], a["seconds"]) for a in laptop[-2]["apps"]], [("WhatsApp", "laptop", 3600)])
        self.assertEqual((phone[-2]["total"], phone[-2]["hours"][12:15]), (4200, [0, 3600, 600]))
        self.assertEqual((laptop[-2]["total"], laptop[-2]["hours"][12:15]), (3600, [1800, 1800, 0]))
        self.assertEqual([g["by_device"][d]["average"] for d in ("phone", "laptop")], [4200, 3600])
        self.assertEqual((laptop[-1]["total"], laptop[0]["total"]), (0, None))      # unused, and not recorded yet
        for d in ("phone", "laptop"):
            self.assertEqual([x[d] for x in g["days"]], [x["total"] for x in g["by_device"][d]["days"]])
        self.assertNotIn("unlocks", laptop[-2])

    def test_average_leaves_today_out(self):
        self.add("phone", db.day_start(0), 10, "Instagram", "drift")
        now = db.day_start(0) + 3600
        self.assertEqual(report.glance(self.c, now)["average"], 600)      # nothing else to go by
        self.add("phone", NOON, 60, "Instagram", "drift")
        self.assertEqual(report.glance(self.c, now)["average"], 3600)

    def test_only_a_laptop(self):
        for i in (-3, -2, -1):
            self.add("laptop", db.day_start(i) + 3600, 30, "Terminal", "focus")
        g = report.glance(self.c, db.day_start(0) + 7200)
        self.assertEqual(g["days"], [dict(d, phone=None, laptop=d["total"], unlocks=0, total=d["total"] or 0) for d in g["by_device"]["laptop"]["days"]])
        self.assertEqual({d["total"] for d in g["by_device"]["phone"]["days"]}, {None})
        self.assertEqual(g["days"][-1]["usual_days"], 2)

    def test_usual_is_the_same_part_of_earlier_days(self):
        for i, minutes in ((-4, 30), (-3, 60), (-2, 120), (0, 10)):
            self.add("phone", db.day_start(i) + 3600, minutes, "Instagram", "drift")
        self.add("laptop", db.day_start(-4) + 3600, 1, "Terminal", "focus")
        now = db.day_start(0) + 2 * 3600                    # two in the morning: the third day had an hour by then, not two
        d = report.glance(self.c, now)["days"][-1]
        self.assertEqual((d["usual"], d["usual_days"]), (2400, 3))      # 1 h, 1 h and an unused day. The first day began before the recording did
        self.assertIsNone(report.glance(self.c, now)["days"][0]["usual"])

    def test_streak_and_warnings_come_faster(self):
        sent, n = [], tracker.Nudger(send=lambda *a: sent.append((now, a)))
        for s in range(0, 45 * 60, 20):
            now = NOON + s
            self.c.execute("INSERT OR REPLACE INTO spans VALUES('laptop',?,?,'app','Steam','drift','','')", (NOON, now))
            n.check(self.c, now)
        gaps = [b[0] - a[0] for a, b in zip(sent, sent[1:])]
        self.assertAlmostEqual(sent[0][0] - NOON, 600, delta=20)
        self.assertGreater(len(sent), 4)
        self.assertTrue(all(b <= a + 20 for a, b in zip(gaps, gaps[1:])), gaps)
        self.add("laptop", now + 1, 5, "Terminal", "focus")
        self.assertEqual(report.streak(self.c, now + 301)[0], 0)

    def test_daily_limit_warns_once_then_every_quarter_hour(self):
        sent, n = [], tracker.Nudger(send=lambda *a: sent.append(a[0]))
        config.change_rules(goals={"warn_streak": 1000})
        for s in range(0, 80 * 60, 20):
            self.c.execute("INSERT OR REPLACE INTO spans VALUES('laptop',?,?,'app','Steam','drift','','')", (NOON, NOON + s))
            n.check(self.c, NOON + s)
        self.assertEqual(sent, ["Daily limit reached"] * 2)


class Sync(Base):
    phone = {"v": 1, "device": "phone", "updated": 111, "names": [["Instagram", "drift", "app", ""], ["WhatsApp", "chat", "app", ""]],
             "spans": [[int(NOON), 600, 0], [int(NOON) + 700, 60, 1]], "calls": [[int(NOON), 125, "incoming", "Amma"]], "unlocks": [int(NOON)]}

    def test_phone_import_twice(self):
        config.write_json(config.SYNC / "phone.json", self.phone)
        self.assertTrue(sync.import_phone(self.c))
        self.assertFalse(sync.import_phone(self.c))
        config.write_json(config.SYNC / "phone.json", dict(self.phone, updated=222))
        self.assertTrue(sync.import_phone(self.c))
        s = report.summary(self.c, db.day_start(-1), db.day_start(0))
        self.assertEqual((s["screen_time_seconds"], s["phone_unlocks"], s["calls"]["total_seconds"]), (660, 1, 125))

    def test_broken_phone_file_changes_nothing(self):
        self.test_phone_import_twice()
        (config.SYNC / "phone.json").write_text('{"v":1,"upd')
        self.assertFalse(sync.import_phone(self.c))
        config.write_json(config.SYNC / "phone.json", dict(self.phone, updated=3, spans=[[1, 5, 99]]))
        with self.assertRaises(IndexError):
            sync.import_phone(self.c)
        self.assertEqual(self.c.execute("SELECT count(*) FROM spans").fetchone()[0], 2)

    def test_export_keeps_the_total(self):
        for i in range(50):
            self.add("laptop", NOON + i * 60, 0.5, "Terminal" if i % 2 else "Obsidian", "focus")
        self.assertEqual(sum(s[1] for s in sync.export(self.c)["spans"]), 1500)

    def test_cloud_leaves_out_names_and_unknown_sites(self):
        self.test_phone_import_twice()
        self.c.execute("INSERT INTO spans VALUES('laptop',?,?,'site','odd-site.example','other','Brave','Odd title')", (NOON, NOON + 60))
        self.c.execute("INSERT INTO spans VALUES('laptop',?,?,'site','ChatGPT','focus','Brave','My private chat')", (NOON + 60, NOON + 120))
        s = sync.cloud_day(self.c, db.day_start(-1), time.time())
        text = json.dumps(s) + sync.markdown("d", s, config.rules()["goals"], time.time(), 1)
        for secret in ("Amma", "odd-site", "Odd title", "My private chat"):
            self.assertNotIn(secret, text)
        self.assertIn("Other websites", text)


class Pairing(Base):
    def test_sync_over_the_network(self):
        import gzip, socket
        pair.PORT = 18378
        c = pair.offer()["code"]
        self.assertEqual(len(c), 26)
        config.write_json(config.SYNC / "laptop.json", {"v": 1, "hello": "phone"})
        def ask(code, payload):
            with socket.create_connection(("127.0.0.1", 18378), 5) as s:
                msg = pair.seal(code, b"phone", gzip.compress(json.dumps(payload).encode()))
                pair.send(s, msg)
                try:
                    return json.loads(gzip.decompress(pair.unseal(code, b"laptop", pair.receive(s), msg[:16])))
                except ConnectionError:
                    return None
        self.assertIsNone(ask("A" * 26, Sync.phone))
        self.assertFalse((config.SYNC / "phone.json").exists())
        self.assertEqual(ask(c, Sync.phone)["hello"], "phone")
        self.assertTrue(sync.import_phone(self.c))
        self.assertIsNone(ask(c, {"v": 1, "device": "phone", "updated": 5, "names": [], "spans": [[1, 1, 7]]}))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.settimeout(2)
            u.sendto(b"DRIFT? " + pair.ident(c).encode(), ("127.0.0.1", 18378))
            self.assertEqual(u.recv(99), b"DRIFT! " + pair.ident(c).encode())

    def test_changed_message_is_refused(self):
        m = bytearray(pair.seal("K" * 26, b"phone", b"hello there"))
        self.assertEqual(pair.unseal("K" * 26, b"phone", bytes(m)), b"hello there")
        with self.assertRaises(ValueError):
            pair.unseal("K" * 26, b"laptop", bytes(m))
        m[20] ^= 1
        with self.assertRaises(ValueError):
            pair.unseal("K" * 26, b"phone", bytes(m))

    def test_same_words_as_the_phone_app(self):
        # The Android app has the same fixed example in its own self-check.
        self.assertEqual(pair.ident("ABCDEFGHIJKLMNOPQRSTUVWXYZ"), "9edc7c787d2a2a17")


class Web(Base):
    def test_only_our_own_page_may_ask(self):
        import http.client
        s = server.start()
        def ask(method, path, headers, body=None):
            h = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=5)
            h.putrequest(method, path, skip_host=True)
            for k, v in {"Host": f"127.0.0.1:{s.server_port}", **headers}.items():
                h.putheader(k, v)
            h.putheader("Content-Length", str(len(body or "")))
            h.endheaders((body or "").encode())
            r = h.getresponse()
            return r.status, r.read()
        rpc = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        try:
            self.assertEqual(ask("GET", "/api/data", {})[0], 200)
            self.assertEqual(ask("GET", "/", {})[0], 200)
            self.assertEqual(ask("GET", "/api/data", {"Host": "evil.example"})[0], 403)
            self.assertEqual(ask("GET", "/../laptop/drift/db.py", {})[0], 404)
            self.assertEqual(ask("POST", "/api/mcp", {}, rpc)[0], 403)
            self.assertEqual(len(json.loads(ask("POST", "/api/mcp", {"X-Drift": "1"}, rpc)[1])["result"]["tools"]), len(mcp.TOOLS))
            self.assertEqual(ask("POST", "/api/rules", {"X-Drift": "1"}, '{"goals":{"drift_minutes":-4}}')[0], 400)
        finally:
            s.shutdown()
            s.server_close()


class Connector(Base):
    def test_every_tool_answers(self):
        self.add("laptop", NOON, 30, "Steam", "drift")
        args = {"screen_time": {"day": "yesterday"}, "compare_days": {"days": 3}, "timeline": {"day": "-1"}, "search_activity": {"text": "stea%"},
                "set_category": {"name": "Steam", "category": "other"}, "set_limits": {"drift_minutes": 45}, "hide_site": {"domain": "x.com"}}
        self.assertTrue(mcp.handle(self.c, {"method": "initialize"})["capabilities"])
        for t in mcp.TOOLS:
            r = mcp.handle(self.c, {"method": "tools/call", "params": {"name": t["name"], "arguments": args.get(t["name"], {})}})
            self.assertFalse(r["isError"], r)
        self.assertEqual(config.rules()["goals"]["drift_minutes"], 45)
        bad = mcp.handle(self.c, {"method": "tools/call", "params": {"name": "screen_time", "arguments": {"day": "soon"}}})
        self.assertTrue(bad["isError"])


if __name__ == "__main__":
    unittest.main()
