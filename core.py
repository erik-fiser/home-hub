"""
Sdílená logika Domácího Hubu bez UI – konfigurace, systémové akce,
HTTP API pro telefon a auto-update. Používá ji Qt verze (hub_qt.py).
"""

import copy
import ctypes
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler
from urllib.parse import unquote, urlparse

import web_ui
from palette import MATERIAL_FONT_PATH

# ────────────────────────────────────────────────────────────
#  VERZE  +  GITHUB
# ────────────────────────────────────────────────────────────
VERSION       = "2.6.0"
GITHUB_USER   = "erik-fiser"
GITHUB_REPO   = "home-hub"
GITHUB_BRANCH = "main"

RAW_URL     = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}"
VERSION_URL = f"{RAW_URL}/version.txt"
# Soubory, které auto-update stahuje – při přidání nového modulu ho přidej i sem
# (a když je nový modul potřeba už při startu, i do REQUIRED_FILES v hub.py).
UPDATE_FILES = ["hub.py", "hub_qt.py", "core.py", "hub_legacy.py", "theme.py", "tray.py", "palette.py",
                "autostart.py", "web_ui.py", "weather_service.py", "hub_tls.py",
                "requirements.txt", "spustit.vbs", "DomacíHub.ini",
                "fonts/MaterialIcons-Regular.ttf"]

# ────────────────────────────────────────────────────────────
#  CESTY A KONFIGURACE  (lokální hub_config.json – není na GitHubu)
# ────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                           else os.path.abspath(__file__))
CONFIG_FILE        = os.path.join(BASE_DIR, "hub_config.json")
WEATHER_CACHE_FILE = os.path.join(BASE_DIR, "weather_cache.json")
RAINMETER_SKIN_DIR = os.path.join(os.path.expanduser("~"), "Documents",
                                  "Rainmeter", "Skins", "DomacíHub")
RAINMETER_INI      = os.path.join(BASE_DIR, "DomacíHub.ini")
COVERS_DIR         = os.path.join(BASE_DIR, "covers")

DEFAULT_CONFIG = {
    "dimmer_path": "", "sleep_minutes": 90,
    "api_enabled": True, "api_port": 8765,
    "autostart": False, "minimize_to_tray": True,
    # Dambořice – ověřeno (mistopisy.cz, wikipedia.org)
    "weather_lat": 49.0383, "weather_lon": 16.9175, "weather_city": "Dambořice",
    "countdowns": [
        {"title": "Avengers: Doomsday", "venue": "Olympia",
         "when": "2026-12-17T21:00", "cover": ""},
    ],
}


def load_config() -> dict:
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("config není objekt")
            cfg.update(data)
        except Exception:
            # Poškozený soubor nepřepisuj výchozími hodnotami bez zálohy –
            # jinak by se při dalším uložení ztratily třeba odpočty.
            backup = f"{CONFIG_FILE}.broken-{datetime.now():%Y%m%d-%H%M%S}"
            try:
                shutil.copyfile(CONFIG_FILE, backup)
            except OSError:
                pass
    if not cfg.get("api_token"):
        cfg["api_token"] = secrets.token_urlsafe(18)
        save_config(cfg)
    return cfg


def import_cover(path: str) -> str:
    """Zkopíruje obrázek do složky covers/, aby přežil kopírování hubu na jiné PC."""
    os.makedirs(COVERS_DIR, exist_ok=True)
    base, ext = os.path.splitext(os.path.basename(path))
    name = f"{base}_{datetime.now():%Y%m%d%H%M%S}{ext.lower()}"
    shutil.copyfile(path, os.path.join(COVERS_DIR, name))
    return name


COVER_EXTS = {b"\x89PNG": ".png", b"\xff\xd8\xff": ".jpg", b"RIFF": ".webp",
              b"GIF8": ".gif", b"BM": ".bmp"}
COVER_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".webp": "image/webp", ".gif": "image/gif", ".bmp": "image/bmp"}


def download_cover(url: str, timeout: int = 15) -> str:
    """Stáhne obrázek z webu do covers/ a vrátí jeho název; jiný obsah než obrázek odmítne."""
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("Adresa musí začínat http:// nebo https://")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 DomaciHub"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024:
        raise ValueError("Obrázek je větší než 20 MB")
    ext = next((e for sig, e in COVER_EXTS.items() if data.startswith(sig)), None)
    if ext is None:
        raise ValueError("Na adrese není obrázek (png, jpg, webp, gif, bmp)")
    os.makedirs(COVERS_DIR, exist_ok=True)
    name = f"web_{datetime.now():%Y%m%d%H%M%S}{ext}"
    with open(os.path.join(COVERS_DIR, name), "wb") as f:
        f.write(data)
    return name


def cover_path(name: str) -> str:
    return os.path.join(COVERS_DIR, name) if name else ""


def save_config(cfg: dict) -> bool:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False


# ────────────────────────────────────────────────────────────
#  TEXTY
# ────────────────────────────────────────────────────────────
USER_NAME_VOCATIVE = "Eriku"
WEEKDAYS_CZ = ["PONDĚLÍ", "ÚTERÝ", "STŘEDA", "ČTVRTEK", "PÁTEK", "SOBOTA", "NEDĚLE"]
MONTHS_CZ_GEN = ["LEDNA", "ÚNORA", "BŘEZNA", "DUBNA", "KVĚTNA", "ČERVNA",
                 "ČERVENCE", "SRPNA", "ZÁŘÍ", "ŘÍJNA", "LISTOPADU", "PROSINCE"]

NAV_ITEMS = [
    ("overview",  "home",           "Přehled"),
    ("evening",   "moon",           "Večerní rutina"),
    ("weather",   "partly_cloudy",  "Počasí"),
    ("timers",    "timer",          "Odpočty"),
    ("rainmeter", "widgets",        "Rainmeter"),
    ("settings",  "settings",       "Nastavení"),
]


def czech_date_header(now: datetime) -> str:
    return f"{WEEKDAYS_CZ[now.weekday()]} {now.day}. {MONTHS_CZ_GEN[now.month - 1]}"


def czech_day_title(day: datetime) -> str:
    """Např. 'Úterý 17. listopadu'."""
    return (f"{WEEKDAYS_CZ[day.weekday()].capitalize()} {day.day}. "
            f"{MONTHS_CZ_GEN[day.month - 1].lower()}")


def greeting(now: datetime) -> str:
    h = now.hour
    if 5 <= h < 10:
        part = "Dobré ráno"
    elif 10 <= h < 18:
        part = "Dobrý den"
    else:
        part = "Dobrý večer"
    return f"{part}, {USER_NAME_VOCATIVE}"


def shutdown_time_text(minutes: int, now: datetime = None) -> str:
    return ((now or datetime.now()) + timedelta(minutes=minutes)).strftime("%H:%M")


# ────────────────────────────────────────────────────────────
#  SYSTÉMOVÉ AKCE (Windows)
# ────────────────────────────────────────────────────────────

def run_command(command: str) -> bool:
    return subprocess.run(command, shell=True, capture_output=True).returncode == 0


def schedule_shutdown(minutes: int) -> bool:
    ok = run_command(f"shutdown /s /t {minutes * 60}")
    if ok:
        publish_rainmeter_timer(datetime.now() + timedelta(minutes=minutes), minutes * 60)
    return ok


def cancel_shutdown() -> None:
    run_command("shutdown /a")
    run_command("taskkill /f /im Dimmer.exe")
    publish_rainmeter_timer(None, 0)


# ── Odpočet pro Rainmeter widget ────────────────────────────
RAINMETER_TIMER_INC = os.path.join(RAINMETER_SKIN_DIR, "@Resources", "Timer.inc")
RAINMETER_SKIN_NAME = "DomacíHub"
_RAINMETER_EXES = [os.path.join(os.environ.get(v, ""), "Rainmeter", "Rainmeter.exe")
                   for v in ("ProgramFiles", "ProgramFiles(x86)")]


def _rainmeter_timestamp(dt: datetime) -> int:
    """Rainmeter měří čas v sekundách od 1. 1. 1601 v místním čase."""
    return int((dt - datetime(1601, 1, 1)).total_seconds())


def publish_rainmeter_timer(deadline, total_seconds: int) -> None:
    """Zapíše čas vypnutí do @Resources\\Timer.inc skinu a pošle ho běžícímu Rainmeteru.
    Bez nainstalovaného skinu nedělá nic; chyby jen spolkne (je to doplněk)."""
    if not os.path.isdir(RAINMETER_SKIN_DIR):
        return
    end = _rainmeter_timestamp(deadline) if deadline else 0
    try:
        os.makedirs(os.path.dirname(RAINMETER_TIMER_INC), exist_ok=True)
        # UTF-16 – stejně jako skin, aby do něj Rainmeter mohl sám zapisovat
        with open(RAINMETER_TIMER_INC, "w", encoding="utf-16") as f:
            f.write(f"[Variables]\nEndTime={end}\nTimerTotal={max(total_seconds, 1)}\n")
    except OSError:
        return
    exe = next((p for p in _RAINMETER_EXES if os.path.exists(p)), None)
    if not exe:
        return
    try:
        subprocess.Popen([exe, "!SetVariable", "EndTime", str(end), RAINMETER_SKIN_NAME],
                         creationflags=subprocess.CREATE_NO_WINDOW)
        subprocess.Popen([exe, "!SetVariable", "TimerTotal", str(max(total_seconds, 1)),
                          RAINMETER_SKIN_NAME], creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError:
        pass


RAINMETER_EVENT_INC = os.path.join(RAINMETER_SKIN_DIR, "@Resources", "Event.inc")
_WEEKDAYS_SHORT = ["po", "út", "st", "čt", "pá", "so", "ne"]


def publish_rainmeter_event(countdowns: list) -> None:
    """Zapíše nejbližší budoucí odpočet (název, místo, čas, cover) do @Resources\\Event.inc
    a obnoví skin. Bez nainstalovaného skinu nedělá nic."""
    if not os.path.isdir(RAINMETER_SKIN_DIR):
        return
    now = datetime.now()
    upcoming = []
    for t in countdowns or []:
        try:
            when = datetime.fromisoformat(str(t.get("when", "")))
        except ValueError:
            continue
        if when > now:
            upcoming.append((when, t))
    if upcoming:
        when, t = min(upcoming, key=lambda x: x[0])
        cover = cover_path(os.path.basename(t.get("cover") or ""))
        values = {
            "EventTitle": t.get("title", ""),
            "EventVenue": t.get("venue", ""),
            "EventDate": f"{_WEEKDAYS_SHORT[when.weekday()]} {when.day}. {when.month}. · {when:%H:%M}",
            "EventTime": _rainmeter_timestamp(when),
            "EventCover": cover if cover and os.path.exists(cover) else "",
        }
    else:
        values = {"EventTitle": "Žádná událost", "EventVenue": "", "EventDate": "",
                  "EventTime": 0, "EventCover": ""}
    # Ozubené kolečko ve widgetu spouští hub (běžící instance jen ukáže okno)
    values["HubLauncher"] = os.path.join(BASE_DIR, "spustit.vbs")
    values["ApiToken"] = load_config().get("api_token", "")
    try:
        os.makedirs(os.path.dirname(RAINMETER_EVENT_INC), exist_ok=True)
        with open(RAINMETER_EVENT_INC, "w", encoding="utf-16") as f:
            f.write("[Variables]\n" + "".join(
                f"{k}={str(v).replace(chr(10), ' ')}\n" for k, v in values.items()))
    except OSError:
        return
    exe = next((p for p in _RAINMETER_EXES if os.path.exists(p)), None)
    if exe:
        try:
            subprocess.Popen([exe, "!Refresh", RAINMETER_SKIN_NAME],
                             creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            pass


def start_dimmer(path: str) -> str:
    """Spustí Dimmer, vrátí dovětek pro stavový řádek."""
    if path and os.path.exists(path):
        subprocess.Popen(path)
        return " + Dimmer ✓"
    if path:
        return " | Dimmer nenalezen"
    return ""


def suspend_pc() -> None:
    run_command("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")


def get_mute():
    """Skutečný stav ztlumení výchozího výstupu (True/False), None když nejde zjistit."""
    try:
        from pycaw.pycaw import AudioUtilities
        return bool(AudioUtilities.GetSpeakers().EndpointVolume.GetMute())
    except Exception:
        return None


def set_mute(muted: bool) -> bool:
    """Ztlumí/odtlumí výchozí výstup. Bez pycaw spadne na multimediální klávesu
    (ta jen přepíná, proto ji zmáčkne jen při rozdílu proti známému stavu)."""
    try:
        from pycaw.pycaw import AudioUtilities
        AudioUtilities.GetSpeakers().EndpointVolume.SetMute(int(muted), None)
        return True
    except Exception:
        pass
    try:
        press_mute_key()
        return True
    except Exception:
        return False


def press_mute_key() -> None:
    VK_VOLUME_MUTE = 0xAD
    KEYEVENTF_KEYUP = 0x0002
    ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
    ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, KEYEVENTF_KEYUP, 0)


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def local_api_url(port: int, scheme: str = "http") -> str:
    return f"{scheme}://{local_ip()}:{port}"


# ────────────────────────────────────────────────────────────
#  AUTO-UPDATE
# ────────────────────────────────────────────────────────────

def fetch_remote_version(timeout: int = 5) -> str:
    with urllib.request.urlopen(VERSION_URL, timeout=timeout) as r:
        return r.read().decode().strip()


def is_newer(remote: str, local: str) -> bool:
    """Jen skutečně novější verze – jinak by lokální verze, která ještě není
    na GitHubu, „aktualizovala“ na starší."""
    try:
        return tuple(int(p) for p in remote.split(".")) > tuple(int(p) for p in local.split("."))
    except ValueError:
        return False


def download_update_files() -> None:
    """Stáhne všechny UPDATE_FILES a teprve pak je najednou nahradí, aby výpadek
    sítě uprostřed nenechal napůl starou a napůl novou instalaci."""
    staged = []
    try:
        for name in UPDATE_FILES:
            dest = os.path.join(BASE_DIR, *name.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            tmp = dest + ".new"
            urllib.request.urlretrieve(f"{RAW_URL}/{urllib.request.quote(name)}", tmp)
            staged.append((tmp, dest))
    except Exception:
        for tmp, _ in staged:
            try:
                os.remove(tmp)
            except OSError:
                pass
        raise
    for tmp, dest in staged:
        os.replace(tmp, dest)


def restart_process() -> None:
    """Spustí hub znovu a ukončí tento proces. os.execv na Windows nekótuje
    argumenty (cesta s mezerou se rozpadne), proto nový proces + exit."""
    subprocess.Popen([sys.executable] + sys.argv, cwd=BASE_DIR)
    os._exit(0)


def restore_sleep_deadline(cfg: dict):
    """Čas vypnutí uložený při spuštění večerního režimu, pokud ještě neuplynul."""
    try:
        deadline = datetime.fromisoformat(cfg.get("sleep_deadline") or "")
    except ValueError:
        return None
    return deadline if deadline > datetime.now() else None


# ────────────────────────────────────────────────────────────
#  HTTP API PRO TELEFON
# ────────────────────────────────────────────────────────────

class HubApiHandler(BaseHTTPRequestHandler):
    """`app` musí poskytovat: render_api_page(), status_payload(), queue(callable),
    start_sleep(), cancel_sleep(), system_command(cmd, ok_msg, fail_msg), api_token().
    Volitelně toggle_nap(), toggle_mute(), web_icon_png(size) a ca_cert_pem(). Stejný handler obsluhuje HTTP i HTTPS.
    Handler běží ve vlákně serveru – akce posílá přes app.queue() do UI vlákna."""
    app = None

    def do_GET(self):
        if not self.app:
            self._send_text("API není připraveno", 503)
            return

        path = urlparse(self.path).path.lower()
        app = self.app

        if path in {"/", "/index.html"}:
            self._send_html(app.render_api_page())
        elif path == "/fonts/material-icons.ttf":
            self._send_font()
        elif path == "/hub-ca.crt":
            self._send_ca_cert()
        elif path == "/manifest.webmanifest":
            self._send(web_ui.render_manifest().encode("utf-8"),
                       "application/manifest+json; charset=utf-8")
        elif path == "/sw.js":
            self._send(web_ui.render_service_worker(VERSION).encode("utf-8"),
                       "text/javascript; charset=utf-8")
        elif path in web_ui.ICON_PATHS:
            self._send_icon(web_ui.ICON_PATHS[path])
        elif path.startswith("/covers/"):
            self._send_cover(unquote(urlparse(self.path).path[len("/covers/"):]))
        elif path == "/api/status":
            self._send_json(app.status_payload())
        elif path in self._actions():
            # Akce mění stav PC – jen POST s tokenem (viz do_POST), ať je nespustí
            # obrázek nebo odkaz na cizí stránce otevřené v domácí síti.
            self._send_json({"ok": False, "error": "Použij POST"}, 405)
        else:
            self._send_text("Not found", 404)

    def _actions(self) -> dict:
        app = self.app
        return {
            "/api/sleep/start":  ("sleep_start", app.start_sleep),
            "/api/sleep/cancel": ("sleep_cancel", app.cancel_sleep),
            "/api/nap":          ("nap", getattr(app, "toggle_nap", None)),
            "/api/mute":         ("mute", getattr(app, "toggle_mute", None)),
            "/api/system/shutdown": ("shutdown", lambda: app.system_command(
                "shutdown /s /t 0", "PC vypínám.", "Vypnutí selhalo.")),
            "/api/system/restart":  ("restart", lambda: app.system_command(
                "shutdown /r /t 0", "PC restartuji.", "Restart selhal.")),
        }

    def do_POST(self):
        if not self.app:
            self._send_text("API není připraveno", 503)
            return
        action = self._actions().get(urlparse(self.path).path.lower())
        if action is None or action[1] is None:
            self._send_text("Not found", 404)
            return
        token = getattr(self.app, "api_token", lambda: "")()
        # Vlastní hlavičku cizí stránka bez CORS povolení poslat nemůže.
        if not token or not secrets.compare_digest(self.headers.get("X-Hub-Token", ""), token):
            self._send_json({"ok": False, "error": "Neplatný token"}, 403)
            return
        self.app.queue(action[1])
        self._send_json({"ok": True, "action": action[0]})

    def _send_json(self, payload, status=200):
        self._send(json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8", status)

    def _send_html(self, body):
        self._send(body.encode("utf-8"), "text/html; charset=utf-8")

    def _send_text(self, body, status=200):
        self._send(body.encode("utf-8"), "text/plain; charset=utf-8", status)

    def _send_font(self):
        try:
            with open(MATERIAL_FONT_PATH, "rb") as f:
                data = f.read()
        except OSError:
            self._send_text("Font nenalezen", 404)
            return
        self._send(data, "font/ttf", cache=True)

    def _send_ca_cert(self):
        """Certifikát místní CA (veřejná část) – telefon si ho nainstaluje jako důvěryhodný."""
        read = getattr(self.app, "ca_cert_pem", None)
        data = read() if read else None
        if not data:
            self._send_text("Not found", 404)
            return
        self._send(data, "application/x-x509-ca-cert",
                   headers={"Content-Disposition": 'attachment; filename="domaci-hub-ca.crt"'})

    def _send_icon(self, size):
        """Ikona aplikace pro plochu telefonu – PNG předkreslené aplikací (web_icon_png)."""
        render = getattr(self.app, "web_icon_png", None)
        data = render(size) if render else None
        if not data:
            self._send_text("Not found", 404)
            return
        self._send(data, "image/png", cache=True)

    def _send_cover(self, name):
        """Obrázek odpočtu ze složky covers/ – jen holý název souboru s příponou obrázku."""
        ctype = COVER_TYPES.get(os.path.splitext(name)[1].lower())
        if not ctype or name != os.path.basename(name):
            self._send_text("Not found", 404)
            return
        try:
            with open(os.path.join(COVERS_DIR, name), "rb") as f:
                data = f.read()
        except OSError:
            self._send_text("Not found", 404)
            return
        self._send(data, ctype, cache=True)

    def _send(self, data: bytes, content_type: str, status=200, cache=False, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        if cache:
            self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        return
