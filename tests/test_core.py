"""Testy sdílené logiky (core.py) – spouštění:  .venv\\Scripts\\python.exe -m unittest
Nic nevypíná ani nespouští: systémové akce jsou nahrazené atrapou aplikace."""

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402


class VersionTests(unittest.TestCase):
    def test_is_newer(self):
        self.assertTrue(core.is_newer("2.6.1", "2.6.0"))
        self.assertTrue(core.is_newer("2.10.0", "2.9.9"))
        self.assertFalse(core.is_newer("2.6.0", "2.6.0"))
        self.assertFalse(core.is_newer("2.5.0", "2.6.0"))
        self.assertFalse(core.is_newer("garbage", "2.6.0"))

    def test_version_txt_matches(self):
        with open(os.path.join(core.BASE_DIR, "version.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), core.VERSION)

    def test_update_files_exist(self):
        for name in core.UPDATE_FILES:
            self.assertTrue(os.path.exists(os.path.join(core.BASE_DIR, name)), name)


class ConfigTests(unittest.TestCase):
    def test_broken_config_is_backed_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "hub_config.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write("{rozbité")
            with mock.patch.object(core, "CONFIG_FILE", path):
                cfg = core.load_config()
            self.assertEqual(cfg["countdowns"], core.DEFAULT_CONFIG["countdowns"])
            self.assertTrue(cfg["api_token"])
            backups = [n for n in os.listdir(tmp) if ".broken-" in n]
            self.assertEqual(len(backups), 1)
            with open(os.path.join(tmp, backups[0]), encoding="utf-8") as f:
                self.assertEqual(f.read(), "{rozbité")


class SleepRestoreTests(unittest.TestCase):
    def test_restore(self):
        future = (datetime.now() + timedelta(minutes=10)).isoformat(timespec="seconds")
        past = (datetime.now() - timedelta(minutes=10)).isoformat(timespec="seconds")
        self.assertIsNotNone(core.restore_sleep_deadline({"sleep_deadline": future}))
        self.assertIsNone(core.restore_sleep_deadline({"sleep_deadline": past}))
        self.assertIsNone(core.restore_sleep_deadline({"sleep_deadline": "nesmysl"}))
        self.assertIsNone(core.restore_sleep_deadline({}))


class TextTests(unittest.TestCase):
    def test_greeting(self):
        self.assertTrue(core.greeting(datetime(2026, 1, 1, 7)).startswith("Dobré ráno"))
        self.assertTrue(core.greeting(datetime(2026, 1, 1, 12)).startswith("Dobrý den"))
        self.assertTrue(core.greeting(datetime(2026, 1, 1, 22)).startswith("Dobrý večer"))

    def test_czech_date_header(self):
        self.assertEqual(core.czech_date_header(datetime(2026, 12, 7)), "PONDĚLÍ 7. PROSINCE")


class RainmeterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        skin = self.tmp.name
        self.patches = [
            mock.patch.object(core, "RAINMETER_SKIN_DIR", skin),
            mock.patch.object(core, "RAINMETER_TIMER_INC", os.path.join(skin, "@Resources", "Timer.inc")),
            mock.patch.object(core, "RAINMETER_EVENT_INC", os.path.join(skin, "@Resources", "Event.inc")),
            mock.patch.object(core, "_RAINMETER_EXES", []),  # nevolat skutečný Rainmeter
            mock.patch.object(core, "load_config", lambda: {"api_token": "t"}),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    @staticmethod
    def _read_vars(path):
        with open(path, encoding="utf-16") as f:
            return dict(line.split("=", 1) for line in f.read().splitlines()[1:])

    def test_rainmeter_timestamp_epoch(self):
        self.assertEqual(core._rainmeter_timestamp(datetime(1601, 1, 1, 0, 1)), 60)

    def test_timer_written_and_cleared(self):
        deadline = datetime.now() + timedelta(minutes=30)
        core.publish_rainmeter_timer(deadline, 1800)
        v = self._read_vars(core.RAINMETER_TIMER_INC)
        self.assertEqual(int(v["EndTime"]), core._rainmeter_timestamp(deadline))
        self.assertEqual(v["TimerTotal"], "1800")
        core.publish_rainmeter_timer(None, 0)
        self.assertEqual(self._read_vars(core.RAINMETER_TIMER_INC)["EndTime"], "0")

    def test_event_picks_nearest_future(self):
        now = datetime.now()
        events = [
            {"title": "Minulá", "when": (now - timedelta(days=1)).isoformat()},
            {"title": "Pozdější", "when": (now + timedelta(days=9)).isoformat()},
            {"title": "Nejbližší", "venue": "Kino", "when": (now + timedelta(days=2)).isoformat()},
            {"title": "Rozbitá", "when": "neplatné"},
        ]
        core.publish_rainmeter_event(events)
        v = self._read_vars(core.RAINMETER_EVENT_INC)
        self.assertEqual(v["EventTitle"], "Nejbližší")
        self.assertEqual(v["EventVenue"], "Kino")
        self.assertEqual(v["EventCover"], "")

    def test_event_none(self):
        core.publish_rainmeter_event([])
        self.assertEqual(self._read_vars(core.RAINMETER_EVENT_INC)["EventTime"], "0")

    def test_skin_missing_is_noop(self):
        with mock.patch.object(core, "RAINMETER_SKIN_DIR", os.path.join(self.tmp.name, "nic")):
            core.publish_rainmeter_event([])
            core.publish_rainmeter_timer(None, 0)
        self.assertFalse(os.path.exists(core.RAINMETER_EVENT_INC))


class FakeApp:
    """Atrapa Qt aplikace pro HubApiHandler – jen zaznamenává volání."""

    def __init__(self):
        self.calls = []

    def render_api_page(self):
        return "<html>ok</html>"

    def status_payload(self):
        return {"version": core.VERSION}

    def queue(self, fn):
        fn()

    def start_sleep(self):
        self.calls.append("start")

    def cancel_sleep(self):
        self.calls.append("cancel")

    def system_command(self, cmd, ok, fail):
        self.calls.append(cmd)

    def toggle_mute(self):
        self.calls.append("mute")

    def api_token(self):
        return "tajne"


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = FakeApp()
        core.HubApiHandler.app = cls.app
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), core.HubApiHandler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        core.HubApiHandler.app = None

    def get(self, path, method="GET", token=None):
        req = urllib.request.Request(self.base + path, method=method,
                                     data=b"" if method == "POST" else None)
        if token is not None:
            req.add_header("X-Hub-Token", token)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.headers.get("Content-Type"), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type"), e.read()

    def test_pages(self):
        self.assertEqual(self.get("/")[0], 200)
        self.assertEqual(self.get("/manifest.webmanifest")[0], 200)
        self.assertEqual(self.get("/sw.js")[0], 200)
        self.assertEqual(self.get("/fonts/material-icons.ttf")[0], 200)
        self.assertEqual(self.get("/neexistuje")[0], 404)

    def test_status(self):
        status, ctype, body = self.get("/api/status")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["version"], core.VERSION)

    def test_actions(self):
        self.app.calls.clear()
        for path in ("/api/sleep/start", "/api/sleep/cancel", "/api/mute", "/api/system/restart"):
            self.assertEqual(self.get(path, "POST", "tajne")[0], 200, path)
        self.assertEqual(self.app.calls, ["start", "cancel", "mute", "shutdown /r /t 0"])

    def test_actions_need_post_and_token(self):
        self.app.calls.clear()
        self.assertEqual(self.get("/api/system/shutdown")[0], 405)              # GET (např. <img>)
        self.assertEqual(self.get("/api/system/shutdown", "POST")[0], 403)      # bez tokenu
        self.assertEqual(self.get("/api/system/shutdown", "POST", "spatne")[0], 403)
        self.assertEqual(self.get("/api/nap", "POST", "tajne")[0], 404)         # atrapa nap neumí
        self.assertEqual(self.app.calls, [])

    def test_cover_path_traversal_blocked(self):
        self.assertEqual(self.get("/covers/..%5Chub_config.json")[0], 404)
        self.assertEqual(self.get("/covers/..%2F..%2Fx.png")[0], 404)

    def test_optional_endpoints_without_support(self):
        # atrapa nemá ca_cert_pem ani web_icon_png → 404, ne pád
        self.assertEqual(self.get("/hub-ca.crt")[0], 404)


if __name__ == "__main__":
    unittest.main()
