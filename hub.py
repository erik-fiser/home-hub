"""
╔══════════════════════════════════════════════════════════╗
║              Domácí Hub  –  hub.py                       ║
╠══════════════════════════════════════════════════════════╣
║  Požadavky:  pip install -r requirements.txt              ║
║  Spuštění:   python hub.py                               ║
║  Repo:       github.com/erik-fiser/home-hub           ║
╚══════════════════════════════════════════════════════════╝
"""

import customtkinter as ctk
import subprocess, os, sys, json, threading, urllib.request, socket, ctypes
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from tkinter import filedialog

import theme
from theme import (ICONS, get_color, icon_font,
                    C_ACCENT, C_OK, C_WARN, C_ERR, MATERIAL_FONT_PATH,
                    primary_button_colors, secondary_button_colors, switch_colors,
                    slider_colors, entry_colors, card_colors, nav_item_colors)
from web_ui import render_page
import autostart
import weather_service
import briefing
from tray import TrayIcon, TRAY_AVAILABLE, apply_window_icon

# ────────────────────────────────────────────────────────────
#  VERZE  +  GITHUB – nastav před nahráním na GitHub
# ────────────────────────────────────────────────────────────
VERSION       = "2.3.0"
GITHUB_USER   = "erik-fiser"   # ← GitHub username
GITHUB_REPO   = "home-hub"    # ← název repozitáře
GITHUB_BRANCH = "main"

_RAW        = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}"
VERSION_URL = f"{_RAW}/version.txt"
DOWNLOAD_URL= f"{_RAW}/hub.py"
# Moduly projektu, které auto-update stahuje společně s hub.py – jinak by po
# aktualizaci mohl nový hub.py importovat modul, který na daném PC ještě
# neexistuje (nebo je starý). Při přidání nového modulu ho přidej i sem.
UPDATE_FILES = ["hub.py", "theme.py", "tray.py", "autostart.py", "web_ui.py",
                "weather_service.py", "briefing.py"]


def _check_updates(app: "HubApp", manual: bool = False) -> None:
    """Porovná verzi s GitHubem – běží na pozadí, neblokuje UI.
    Při manual=True (ruční kliknutí) ohlásí i to, že update není potřeba."""
    try:
        with urllib.request.urlopen(VERSION_URL, timeout=5) as r:
            remote = r.read().decode().strip()
        if remote != VERSION:
            app.after(0, lambda: app._do_update(remote))
        elif manual:
            app.after(0, lambda: app._status("Máš nejnovější verzi.", C_OK, "done"))
    except Exception:
        if manual:
            app.after(0, lambda: app._status(
                "Nepodařilo se zkontrolovat aktualizace (offline?).", C_WARN, "warning"))


# ────────────────────────────────────────────────────────────
#  KONFIGURACE  (lokální hub_config.json – není na GitHubu)
# ────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                              else os.path.abspath(__file__))
CONFIG_FILE        = os.path.join(BASE_DIR, "hub_config.json")
WEATHER_CACHE_FILE = os.path.join(BASE_DIR, "weather_cache.json")
BRIEFING_FILE      = os.path.join(BASE_DIR, "briefing_state.json")

DEFAULT_BRIEFING_ITEMS = ["Svačina pro školu", "Nabít telefon", "Klíče a karty"]

USER_NAME_VOCATIVE = "Eriku"
_WEEKDAYS_CZ = ["PONDĚLÍ", "ÚTERÝ", "STŘEDA", "ČTVRTEK", "PÁTEK", "SOBOTA", "NEDĚLE"]
_MONTHS_CZ_GEN = ["LEDNA", "ÚNORA", "BŘEZNA", "DUBNA", "KVĚTNA", "ČERVNA",
                  "ČERVENCE", "SRPNA", "ZÁŘÍ", "ŘÍJNA", "LISTOPADU", "PROSINCE"]


def _czech_date_header(now: datetime) -> str:
    return f"{_WEEKDAYS_CZ[now.weekday()]} {now.day}. {_MONTHS_CZ_GEN[now.month - 1]}"


def _greeting(now: datetime) -> str:
    h = now.hour
    if 5 <= h < 10:
        part = "Dobré ráno"
    elif 10 <= h < 18:
        part = "Dobrý den"
    else:
        part = "Dobrý večer"
    return f"{part}, {USER_NAME_VOCATIVE}"


def load_config() -> dict:
    d = {"dimmer_path": "", "sleep_minutes": 90,
         "api_enabled": True, "api_port": 8765,
         "autostart": False, "minimize_to_tray": True,
         # Dambořice – ověřeno (mistopisy.cz, wikipedia.org)
         "weather_lat": 49.0383, "weather_lon": 16.9175,
         "weather_city": "Dambořice",
         "briefing_checklist_items": DEFAULT_BRIEFING_ITEMS}
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                d.update(json.load(f))
    except Exception:
        pass
    return d


def save_config(cfg: dict) -> bool:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False


class HubApiHandler(BaseHTTPRequestHandler):
    app = None

    def do_GET(self):
        if not self.app:
            self._send_text("API není připraveno", 503)
            return

        parsed = urlparse(self.path)
        path = parsed.path.lower()

        if path in {"/", "/index.html"}:
            self._send_html(self.app._render_api_page())
            return

        if path == "/fonts/material-icons.ttf":
            self._send_font()
            return

        if path == "/api/status":
            self._send_json(self.app._get_status_payload())
            return

        if path == "/api/sleep/start":
            self.app._queue_action(self.app._start_sleep)
            self._send_json({"ok": True, "action": "sleep_start"})
            return

        if path == "/api/sleep/cancel":
            self.app._queue_action(self.app._cancel_timer)
            self._send_json({"ok": True, "action": "sleep_cancel"})
            return

        if path == "/api/system/shutdown":
            self.app._queue_action(lambda: self.app._run_system_command("shutdown /s /t 0", "PC vypínám.", "Vypnutí selhalo."))
            self._send_json({"ok": True, "action": "shutdown"})
            return

        if path == "/api/system/restart":
            self.app._queue_action(lambda: self.app._run_system_command("shutdown /r /t 0", "PC restartuji.", "Restart selhal."))
            self._send_json({"ok": True, "action": "restart"})
            return

        self._send_text("Not found", 404)

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, body):
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_font(self):
        try:
            with open(MATERIAL_FONT_PATH, "rb") as f:
                data = f.read()
        except OSError:
            self._send_text("Font nenalezen", 404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "font/ttf")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(data)

    def _send_text(self, body, status=200):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        return


# ────────────────────────────────────────────────────────────
#  NAVIGACE
# ────────────────────────────────────────────────────────────
NAV_ITEMS = [
    ("overview",  "home",           "Přehled"),
    ("evening",   "moon",           "Večerní rutina"),
    ("weather",   "partly_cloudy",  "Počasí"),
    ("rainmeter", "widgets",        "Rainmeter"),
    ("settings",  "settings",       "Nastavení"),
]


# ────────────────────────────────────────────────────────────
#  APLIKACE
# ────────────────────────────────────────────────────────────


class HubApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("Domácí Hub")
        self.geometry("1040x700")
        self.minsize(960, 640)
        theme.resolve_fonts()
        apply_window_icon(self)
        self._cfg = load_config()
        self._api_server = None
        self._api_thread = None
        self._api_port = int(self._cfg.get("api_port", 8765))
        self._api_running = False
        self._last_action = "Žádná akce ještě nebyla spuštěna"
        self._tray = TrayIcon(self) if TRAY_AVAILABLE else None
        # Zavření okna (×) i minimalizace → skrytí do tray (pokud je zapnuto a dostupné)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Unmap>", self._on_minimize)
        # Spuštěno autostartem (--minimized) → schovat okno hned, bez bliknutí na obrazovce
        self._start_minimized = ("--minimized" in sys.argv[1:]
                                  and self._cfg.get("minimize_to_tray", True)
                                  and self._tray is not None)
        if self._start_minimized:
            self.withdraw()
        ctk.set_appearance_mode("Dark")
        self.configure(fg_color=get_color("bg"))
        theme.apply_acrylic(self)

        # Počasí + briefing
        self._weather_lat = float(self._cfg.get("weather_lat", 49.0383))
        self._weather_lon = float(self._cfg.get("weather_lon", 16.9175))
        self._weather_data = weather_service.load_cache(WEATHER_CACHE_FILE)
        self._briefing_state = briefing.load_state(BRIEFING_FILE)
        self._refresh_briefing_cycle()

        # Rychlé akce
        self._sleep_countdown_remaining = None
        self._sleep_countdown_job = None
        self._muted = False

        self._build_ui()
        if self._start_minimized:
            self._tray.start()
        if self._cfg.get("api_enabled", True):
            self.after(500, self._start_api_server)
        # Kontrola aktualizací 1 s po startu (UI musí být připravené)
        self.after(1000, lambda: threading.Thread(
            target=_check_updates, args=(self,), daemon=True).start())
        self.after(1500, self._refresh_weather)

    # ── Briefing / počasí – orchestrace ─────────────────────

    def _refresh_briefing_cycle(self):
        now = datetime.now()
        items = self._cfg.get("briefing_checklist_items", DEFAULT_BRIEFING_ITEMS)
        self._briefing_state = briefing.ensure_fresh(self._briefing_state, items, now)
        overnight_min = weather_service.overnight_min_temp(self._weather_data)
        briefing.apply_frost_item(self._briefing_state, overnight_min)
        briefing.save_state(BRIEFING_FILE, self._briefing_state)

    def _schedule_weather_refresh(self):
        self.after(30 * 60 * 1000, self._refresh_weather)

    def _refresh_weather(self):
        threading.Thread(target=self._fetch_weather_thread, daemon=True).start()
        self._schedule_weather_refresh()

    def _fetch_weather_thread(self):
        try:
            data = weather_service.fetch_weather(self._weather_lat, self._weather_lon)
            weather_service.save_cache(WEATHER_CACHE_FILE, data)
            self.after(0, lambda: self._on_weather_result(data))
        except Exception:
            self.after(0, lambda: self._on_weather_result(None))

    def _on_weather_result(self, data):
        if data is not None:
            self._weather_data = data
        self._refresh_briefing_cycle()
        self._refresh_dashboard_widgets()

    # ── UI – kostra (sidebar, hlavička, stránky) ─────────────

    def _build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._active_page = "overview"

        self._weather_widgets = []
        self._chart_canvases = []
        self._chart_updated_labels = []
        self._checklist_frames = []
        self._nav_rows = {}
        self._nav_labels = {}

        self._build_sidebar(self)

        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)

        self._build_header(main)

        content = ctk.CTkFrame(main, fg_color="transparent")
        content.grid(row=1, column=0, sticky="nsew", padx=28, pady=(8, 0))
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)

        self._pages = {
            "overview":  self._build_page_overview(content),
            "evening":   self._build_page_evening(content),
            "weather":   self._build_page_weather(content),
            "rainmeter": self._build_page_rainmeter(content),
            "settings":  self._build_page_settings(content),
        }

        self._build_status_bar(main)

        self._tick_header()
        self._show_page("overview")
        self._refresh_dashboard_widgets()

    def _build_sidebar(self, parent):
        bar = ctk.CTkFrame(parent, width=220, fg_color=get_color("bg"), corner_radius=0)
        bar.grid(row=0, column=0, sticky="ns")
        bar.grid_propagate(False)

        top = ctk.CTkFrame(bar, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(24, 24))
        chip = ctk.CTkFrame(top, width=34, height=34, corner_radius=10,
                             fg_color=get_color("accent"))
        chip.pack(side="left", padx=(0, 10))
        chip.pack_propagate(False)
        ctk.CTkLabel(chip, text=ICONS["home"], font=icon_font(18),
                     text_color="#ffffff").pack(expand=True)
        ctk.CTkLabel(top, text="Domácí Hub", font=theme.body_font(15, "bold"),
                     text_color=get_color("text_main")).pack(side="left")

        nav_wrap = ctk.CTkFrame(bar, fg_color="transparent")
        nav_wrap.pack(fill="x", padx=12)
        for key, icon_key, label in NAV_ITEMS:
            self._build_nav_item(nav_wrap, key, icon_key, label)

        foot = ctk.CTkFrame(bar, corner_radius=14, **card_colors())
        foot.pack(side="bottom", fill="x", padx=16, pady=20)
        ctk.CTkLabel(foot, text=f"Domácí Hub v{VERSION}", font=theme.body_font(11),
                     text_color=get_color("text_sub")).pack(anchor="w", padx=14, pady=(12, 2))
        ctk.CTkButton(foot, text="Zkontrolovat aktualizace",
                      command=self._manual_check_updates,
                      height=30, corner_radius=8, font=theme.body_font(11),
                      **secondary_button_colors()).pack(fill="x", padx=14, pady=(0, 12))

    def _build_nav_item(self, parent, key, icon_key, label):
        active = key == self._active_page
        colors = nav_item_colors(active)
        row = ctk.CTkFrame(parent, corner_radius=10, height=40, fg_color=colors["fg_color"])
        row.pack(fill="x", pady=3)
        row.pack_propagate(False)
        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(side="left", padx=14)
        icon_lbl = ctk.CTkLabel(inner, text=ICONS[icon_key], font=icon_font(16),
                                 text_color=colors["text_color"])
        icon_lbl.pack(side="left", padx=(0, 10))
        text_lbl = ctk.CTkLabel(inner, text=label, font=theme.body_font(13),
                                 text_color=colors["text_color"])
        text_lbl.pack(side="left")

        widgets = (row, inner, icon_lbl, text_lbl)

        def _enter(_e=None):
            if self._active_page != key:
                row.configure(fg_color=get_color("surface_alt"))

        def _leave(_e=None):
            if self._active_page != key:
                row.configure(fg_color="transparent")

        for w in widgets:
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda _e, k=key: self._show_page(k))
            w.bind("<Enter>", _enter)
            w.bind("<Leave>", _leave)

        self._nav_rows[key] = row
        self._nav_labels[key] = (icon_lbl, text_lbl)

    def _show_page(self, key):
        self._active_page = key
        for k, row in self._nav_rows.items():
            colors = nav_item_colors(k == key)
            row.configure(fg_color=colors["fg_color"])
            for lbl in self._nav_labels[k]:
                lbl.configure(text_color=colors["text_color"])
        # CTkScrollableFrame nepodporuje spolehlivě tkraise() (tkraise() by
        # zvedl jen vnitřní plátno, ne viditelný rámeček) – přepínáme proto
        # stránky přes grid()/grid_remove().
        for k, page in self._pages.items():
            if k == key:
                page.grid(row=0, column=0, sticky="nsew")
            else:
                page.grid_remove()

    def _build_header(self, parent):
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=28, pady=(24, 8))
        header.grid_columnconfigure(0, weight=1)

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.grid(row=0, column=0, sticky="w")
        self._lbl_date = ctk.CTkLabel(left, text="", font=theme.body_font(13),
                                      text_color=get_color("text_sub"))
        self._lbl_date.pack(anchor="w")
        self._lbl_greeting = ctk.CTkLabel(left, text="", font=theme.body_font(22, "bold"),
                                          text_color=get_color("text_main"))
        self._lbl_greeting.pack(anchor="w", pady=(2, 0))

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.grid(row=0, column=1, sticky="e")
        self._lbl_clock = ctk.CTkLabel(right, text="--:--", font=theme.clock_font(46),
                                       text_color=get_color("text_main"))
        self._lbl_clock.pack(anchor="e")
        ctk.CTkButton(right, text="▶  Spustit večerní rutinu", command=self._start_sleep,
                      height=42, corner_radius=12, font=theme.body_font(13, "bold"),
                      **primary_button_colors()).pack(anchor="e", pady=(10, 0))

    def _tick_header(self):
        now = datetime.now()
        self._lbl_clock.configure(text=now.strftime("%H:%M"))
        self._lbl_date.configure(text=_czech_date_header(now))
        self._lbl_greeting.configure(text=_greeting(now))
        self.after(1000, self._tick_header)

    def _build_status_bar(self, parent):
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", padx=28, pady=(10, 14))
        self._icon_status = ctk.CTkLabel(bar, text=ICONS["done"], font=icon_font(13),
                                         text_color=get_color("text_mute"))
        self._icon_status.pack(side="left", padx=(0, 6))
        self._lbl_status = ctk.CTkLabel(bar, text=f"Připraveno  (v{VERSION})",
                                        font=theme.body_font(11), text_color=get_color("text_mute"))
        self._lbl_status.pack(side="left")

    # ── Pomocné UI metody ────────────────────────────────────

    def _section_title(self, parent, text, pad_top=16, pad_x=22):
        ctk.CTkLabel(parent, text=text.upper(), font=theme.body_font(15),
                     text_color=get_color("text_sub")).pack(
                     anchor="w", padx=pad_x, pady=(pad_top, 10))

    def _divider(self, parent, pad_x=22, pad_y=(0, 14)):
        ctk.CTkFrame(parent, height=1, fg_color=get_color("divider")).pack(
            fill="x", padx=pad_x, pady=pad_y)

    def _path_row(self, parent, label, value, placeholder, btn_cmd) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, font=theme.body_font(12),
                     text_color=get_color("text_sub")).pack(anchor="w", padx=22, pady=(0, 2))
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(0, 2))
        row.columnconfigure(0, weight=1)
        entry = ctk.CTkEntry(row, placeholder_text=placeholder,
                             font=theme.body_font(11), **entry_colors())
        entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        if value:
            entry.insert(0, value)
        ctk.CTkButton(row, text=ICONS["folder"], width=40, corner_radius=10, font=icon_font(16),
                      command=btn_cmd, **secondary_button_colors()).grid(row=0, column=1)
        return entry

    def _status(self, msg, color=None, icon_key="done"):
        color = color or get_color("text_mute")
        self._icon_status.configure(text=ICONS[icon_key], text_color=color)
        self._lbl_status.configure(text=msg, text_color=color)
        self._last_action = msg

    # ── Stránka: Přehled ─────────────────────────────────────

    def _build_page_overview(self, parent):
        page = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        page.grid(row=0, column=0, sticky="nsew")

        card = ctk.CTkFrame(page, corner_radius=16, **card_colors())
        card.pack(fill="x", pady=(0, 16))
        self._section_title(card, "Briefing na zítra")
        refs = self._build_briefing_weather_block(card)
        self._weather_widgets.append(refs)

        self._divider(card)
        self._section_title(card, "Ráno připravit", pad_top=0)
        checklist_frame = ctk.CTkFrame(card, fg_color="transparent")
        checklist_frame.pack(fill="x", padx=22, pady=(0, 16))
        self._checklist_frames.append(checklist_frame)

        self._divider(card)
        self._section_title(card, "Kalendář", pad_top=0)
        ctk.CTkLabel(card, text="Kalendář zatím není připojený.", font=theme.body_font(12),
                     text_color=get_color("text_sub")).pack(anchor="w", padx=22, pady=(0, 8))
        ctk.CTkButton(card, text="Připojit Google / Outlook", state="disabled",
                      height=36, corner_radius=10, font=theme.body_font(12),
                      **secondary_button_colors()).pack(anchor="w", padx=22, pady=(0, 22))

        canvas, updated_lbl = self._build_overnight_chart_card(page)
        self._chart_canvases.append(canvas)
        self._chart_updated_labels.append(updated_lbl)

        self._build_quick_actions(page)
        return page

    def _build_briefing_weather_block(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(0, 6))

        left = ctk.CTkFrame(row, fg_color="transparent")
        left.pack(side="left")
        icon_lbl = ctk.CTkLabel(left, text=ICONS["cloud"], font=icon_font(40),
                                 text_color=get_color("accent"))
        icon_lbl.pack(side="left", padx=(0, 14))
        info = ctk.CTkFrame(left, fg_color="transparent")
        info.pack(side="left")
        temp_lbl = ctk.CTkLabel(info, text="--° / --°", font=theme.body_font(22, "bold"),
                                text_color=get_color("text_main"))
        temp_lbl.pack(anchor="w")
        desc_lbl = ctk.CTkLabel(info, text="Načítám předpověď…", font=theme.body_font(12),
                                text_color=get_color("text_sub"))
        desc_lbl.pack(anchor="w")

        right = ctk.CTkFrame(row, fg_color="transparent")
        right.pack(side="right")
        precip_lbl = self._detail_row(right, ICONS["rain"], "--")
        wind_lbl = self._detail_row(right, ICONS["wind"], "--")
        sunrise_lbl = self._detail_row(right, ICONS["sunrise"], "--")

        return {"icon": icon_lbl, "temp": temp_lbl, "desc": desc_lbl,
                "precip": precip_lbl, "wind": wind_lbl, "sunrise": sunrise_lbl}

    def _detail_row(self, parent, icon_glyph, text):
        r = ctk.CTkFrame(parent, fg_color="transparent")
        r.pack(anchor="e", pady=1)
        ctk.CTkLabel(r, text=icon_glyph, font=icon_font(13),
                     text_color=get_color("text_sub")).pack(side="left", padx=(0, 6))
        lbl = ctk.CTkLabel(r, text=text, font=theme.body_font(12), text_color=get_color("text_sub"))
        lbl.pack(side="left")
        return lbl

    def _build_overnight_chart_card(self, parent):
        card = ctk.CTkFrame(parent, corner_radius=16, **card_colors())
        card.pack(fill="x", pady=(0, 16))

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(16, 4))
        ctk.CTkLabel(head, text="TEPLOTA PŘES NOC", font=theme.body_font(15),
                     text_color=get_color("text_sub")).pack(side="left")
        legend = ctk.CTkFrame(head, fg_color="transparent")
        legend.pack(side="right")
        self._legend_swatch(legend, get_color("bar_normal"), "Nad 0 °C")
        self._legend_swatch(legend, get_color("bar_cold"), "Mráz")

        canvas = ctk.CTkCanvas(card, height=160, bg=get_color("surface"), highlightthickness=0)
        canvas.pack(fill="x", padx=22, pady=(8, 4))

        updated_lbl = ctk.CTkLabel(card, text="Zdroj: Open-Meteo · zatím bez dat",
                                   font=theme.body_font(11), text_color=get_color("text_mute"))
        updated_lbl.pack(anchor="e", padx=22, pady=(0, 16))

        canvas.bind("<Configure>", lambda _e, c=canvas: self._redraw_one_chart(c))
        return canvas, updated_lbl

    def _legend_swatch(self, parent, color, text):
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(side="left", padx=(12, 0))
        ctk.CTkFrame(wrap, width=10, height=10, corner_radius=3,
                     fg_color=color).pack(side="left", padx=(0, 5))
        ctk.CTkLabel(wrap, text=text, font=theme.body_font(11),
                     text_color=get_color("text_sub")).pack(side="left")

    def _build_quick_actions(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure((0, 1, 2), weight=1, uniform="tiles")

        self._tile_sleep = self._quick_tile(row, "moon", "Spánek za 30 min",
                                            self._on_sleep_tile_click)
        self._tile_sleep.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self._tile_mute = self._quick_tile(row, "volume_off", "Ztlumit zvuk",
                                           self._toggle_mute)
        self._tile_mute.grid(row=0, column=1, sticky="nsew", padx=8)

        self._build_add_tile(row).grid(row=0, column=2, sticky="nsew", padx=(8, 0))

    def _quick_tile(self, parent, icon_key, text, command):
        tile = ctk.CTkFrame(parent, corner_radius=16, **card_colors())
        inner = ctk.CTkFrame(tile, fg_color="transparent")
        inner.pack(expand=True, pady=18)
        icon_lbl = ctk.CTkLabel(inner, text=ICONS[icon_key], font=icon_font(26),
                                 text_color=get_color("accent"))
        icon_lbl.pack()
        text_lbl = ctk.CTkLabel(inner, text=text, font=theme.body_font(12),
                                text_color=get_color("text_main"), wraplength=140, justify="center")
        text_lbl.pack(pady=(8, 0))
        tile.label = text_lbl
        for w in (tile, inner, icon_lbl, text_lbl):
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda _e: command())
        return tile

    def _build_add_tile(self, parent):
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        canvas = ctk.CTkCanvas(wrap, height=96, bg=get_color("bg"), highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        def _draw(_e=None):
            canvas.delete("all")
            w = canvas.winfo_width() or 160
            h = canvas.winfo_height() or 96
            canvas.create_rectangle(2, 2, w - 2, h - 2, outline=get_color("divider"),
                                    width=1, dash=(4, 3))
            canvas.create_text(w / 2, h / 2 - 10, text=ICONS["add"],
                               font=(icon_font(20).cget("family"), 20),
                               fill=get_color("text_mute"))
            canvas.create_text(w / 2, h / 2 + 16, text="Přidat akci",
                               font=(theme.body_family(), 11), fill=get_color("text_mute"))

        canvas.bind("<Configure>", _draw)
        return wrap

    # ── Stránka: Večerní rutina ──────────────────────────────

    def _build_page_evening(self, parent):
        page = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        page.grid(row=0, column=0, sticky="nsew")

        card = ctk.CTkFrame(page, corner_radius=16, **card_colors())
        card.pack(fill="x", pady=(0, 16))
        self._section_title(card, "Večerní rutina")

        self._lbl_timer = ctk.CTkLabel(
            card, text=f"Vypnout PC za: {self._cfg['sleep_minutes']} min",
            font=theme.body_font(13), text_color=get_color("text_main"))
        self._lbl_timer.pack(anchor="w", padx=22, pady=(0, 4))
        self._slider = ctk.CTkSlider(card, from_=15, to=180, number_of_steps=33,
                                     command=self._on_slider, **slider_colors())
        self._slider.set(self._cfg["sleep_minutes"])
        self._slider.pack(fill="x", padx=22, pady=(2, 18))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(0, 22))
        row.columnconfigure(0, weight=1)
        self._btn_sleep = ctk.CTkButton(
            row, text="Spustit večerní režim", command=self._start_sleep,
            height=46, corner_radius=12, font=theme.body_font(14, "bold"),
            **primary_button_colors())
        self._btn_sleep.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self._btn_cancel = ctk.CTkButton(
            row, text=ICONS["block"], width=48, command=self._cancel_timer,
            height=46, corner_radius=12, font=icon_font(18),
            state="disabled", **secondary_button_colors())
        self._btn_cancel.grid(row=0, column=1)

        card2 = ctk.CTkFrame(page, corner_radius=16, **card_colors())
        card2.pack(fill="x")
        self._section_title(card2, "Dimmer")
        self._entry_dimmer = self._path_row(
            card2, "Cesta k Dimmer.exe:", self._cfg.get("dimmer_path", ""),
            "Vybrat Dimmer.exe…", self._browse("dimmer"))
        ctk.CTkButton(card2, text="Uložit cestu", command=self._save_dimmer_path,
                      height=36, corner_radius=10, font=theme.body_font(12),
                      **primary_button_colors()).pack(fill="x", padx=22, pady=(10, 22))
        return page

    # ── Stránka: Počasí ──────────────────────────────────────

    def _build_page_weather(self, parent):
        page = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        page.grid(row=0, column=0, sticky="nsew")

        city = self._cfg.get("weather_city", "Dambořice")
        card = ctk.CTkFrame(page, corner_radius=16, **card_colors())
        card.pack(fill="x", pady=(0, 16))
        self._section_title(card, f"Zítřejší předpověď – {city}")
        refs = self._build_briefing_weather_block(card)
        self._weather_widgets.append(refs)
        ctk.CTkLabel(card, text="", height=6).pack()

        canvas, updated_lbl = self._build_overnight_chart_card(page)
        self._chart_canvases.append(canvas)
        self._chart_updated_labels.append(updated_lbl)
        return page

    # ── Stránka: Rainmeter ───────────────────────────────────

    def _build_page_rainmeter(self, parent):
        page = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        page.grid(row=0, column=0, sticky="nsew")

        card = ctk.CTkFrame(page, corner_radius=16, **card_colors())
        card.pack(fill="x")
        self._section_title(card, "Rainmeter widget")

        skins_dir = os.path.join(os.path.expanduser("~"), "Documents",
                                  "Rainmeter", "Skins", "DomacíHub")
        found = os.path.isdir(skins_dir)
        status_text = (f"Widget nalezen: {skins_dir}" if found else
                       "Widget zatím není nainstalovaný v této instalaci Rainmeteru.")
        ctk.CTkLabel(card, text=status_text, font=theme.body_font(12),
                     text_color=get_color("text_sub"), wraplength=560,
                     justify="left").pack(anchor="w", padx=22, pady=(0, 14))

        if found:
            ctk.CTkButton(card, text="Otevřít složku se skinem",
                          command=lambda: os.startfile(skins_dir),
                          height=38, corner_radius=10, font=theme.body_font(12),
                          **secondary_button_colors()).pack(anchor="w", padx=22, pady=(0, 22))
        else:
            ctk.CTkLabel(
                card,
                text="Instalace: zkopíruj DomacíHub.ini do složky "
                     "Dokumenty\\Rainmeter\\Skins\\DomacíHub\\ a v Rainmeteru "
                     "dej Manage → Skins → Load (podrobně v INSTALACE.md).",
                font=theme.body_font(12), text_color=get_color("text_sub"),
                wraplength=560, justify="left").pack(anchor="w", padx=22, pady=(0, 14))
            ini_path = os.path.join(BASE_DIR, "DomacíHub.ini")
            if os.path.exists(ini_path):
                ctk.CTkButton(card, text="Otevřít DomacíHub.ini",
                              command=lambda: os.startfile(ini_path),
                              height=38, corner_radius=10, font=theme.body_font(12),
                              **secondary_button_colors()).pack(anchor="w", padx=22, pady=(0, 22))
        return page

    # ── Stránka: Nastavení ───────────────────────────────────

    def _build_page_settings(self, parent):
        page = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        page.grid(row=0, column=0, sticky="nsew")

        api_card = ctk.CTkFrame(page, corner_radius=16, **card_colors())
        api_card.pack(fill="x", pady=(0, 16))
        self._section_title(api_card, "API pro telefon")
        ctk.CTkLabel(api_card, text="Ovládej hub z telefonu přes lokální síť.",
                     font=theme.body_font(12), text_color=get_color("text_sub")).pack(
                     anchor="w", padx=22, pady=(0, 10))
        self._api_switch = ctk.CTkSwitch(api_card, text="Povolit API na startu",
                                         font=theme.body_font(12),
                                         command=self._toggle_api_setting, **switch_colors())
        self._api_switch.pack(anchor="w", padx=22, pady=(0, 10))
        self._api_switch.select() if self._cfg.get("api_enabled", True) else self._api_switch.deselect()
        port_row = ctk.CTkFrame(api_card, fg_color="transparent")
        port_row.pack(fill="x", padx=22, pady=(0, 12))
        ctk.CTkLabel(port_row, text="Port:", font=theme.body_font(12),
                     text_color=get_color("text_sub")).pack(side="left")
        self._entry_api_port = ctk.CTkEntry(port_row, width=90, font=theme.body_font(11),
                                            **entry_colors())
        self._entry_api_port.pack(side="left", padx=(10, 0))
        self._entry_api_port.insert(0, str(self._cfg.get("api_port", 8765)))
        self._lbl_api = ctk.CTkLabel(api_card, text="API: vypnuto", font=theme.body_font(12),
                                     text_color=get_color("text_sub"))
        self._lbl_api.pack(anchor="w", padx=22, pady=(0, 10))
        self._btn_api = ctk.CTkButton(api_card, text="Spustit API", command=self._toggle_api_server,
                                      height=36, font=theme.body_font(12),
                                      **secondary_button_colors())
        self._btn_api.pack(fill="x", padx=22, pady=(0, 22))
        if self._api_running:
            self._btn_api.configure(text="Zastavit API")

        behavior_card = ctk.CTkFrame(page, corner_radius=16, **card_colors())
        behavior_card.pack(fill="x", pady=(0, 16))
        self._section_title(behavior_card, "Chování aplikace")
        self._switch_autostart = ctk.CTkSwitch(
            behavior_card, text="Spustit automaticky při startu Windows",
            font=theme.body_font(12), command=self._toggle_autostart, **switch_colors())
        self._switch_autostart.pack(anchor="w", padx=22, pady=(0, 10))
        self._switch_autostart.select() if autostart.is_enabled() else self._switch_autostart.deselect()
        if not autostart.WINREG_AVAILABLE:
            self._switch_autostart.configure(state="disabled")

        self._switch_tray = ctk.CTkSwitch(
            behavior_card, text="Zavřít okno = skrýt do tray (neukončit)",
            font=theme.body_font(12), command=self._toggle_minimize_to_tray, **switch_colors())
        self._switch_tray.pack(anchor="w", padx=22, pady=(0, 22))
        if TRAY_AVAILABLE:
            self._switch_tray.select() if self._cfg.get("minimize_to_tray", True) else self._switch_tray.deselect()
        else:
            self._switch_tray.deselect()
            self._switch_tray.configure(
                state="disabled", text="Skrytí do tray – chybí knihovny pystray/pillow")

        ctk.CTkButton(page, text="Uložit nastavení", command=self._save_settings,
                      height=38, corner_radius=10, font=theme.body_font(12),
                      **primary_button_colors()).pack(fill="x")
        return page

    # ── Grafy a widgety s daty o počasí ──────────────────────

    def _refresh_dashboard_widgets(self):
        tomorrow = (self._weather_data or {}).get("tomorrow")
        for refs in self._weather_widgets:
            if tomorrow:
                refs["icon"].configure(text=ICONS.get(tomorrow["icon"], ICONS["cloud"]))
                refs["temp"].configure(
                    text=f"{round(tomorrow['temp_max'])}° / {round(tomorrow['temp_min'])}°")
                refs["desc"].configure(text=tomorrow["description"])
                refs["precip"].configure(text=f"{round(tomorrow['precip_prob_max'])} % srážky")
                refs["wind"].configure(text=f"{round(tomorrow['wind_max'])} km/h vítr")
                refs["sunrise"].configure(text=f"Východ slunce {tomorrow['sunrise']}")
            else:
                refs["desc"].configure(text="Data nejsou k dispozici.")

        updated_text = (f"Zdroj: Open-Meteo · aktualizováno {self._weather_data['updated']}"
                        if self._weather_data else "Zdroj: Open-Meteo · zatím bez dat")
        for lbl in self._chart_updated_labels:
            lbl.configure(text=updated_text)

        for canvas in self._chart_canvases:
            self._redraw_one_chart(canvas)

        for frame in self._checklist_frames:
            self._render_checklist_into(frame)

    def _redraw_one_chart(self, canvas):
        canvas.delete("all")
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 10 or h < 10:
            return
        colors_text_mute = get_color("text_mute")
        data = (self._weather_data or {}).get("overnight") or []
        if not data:
            canvas.create_text(w / 2, h / 2, text="Data nejsou k dispozici.",
                               fill=colors_text_mute, font=(theme.body_family(), 12))
            return

        n = len(data)
        margin_x = 10
        bar_gap = 6
        bar_w = max(6.0, (w - 2 * margin_x - bar_gap * (n - 1)) / n)
        temps = [p["temp"] for p in data]
        tmax, tmin = max(temps), min(temps)
        span = max(tmax - tmin, 1.0)
        top_pad = 22
        bottom_pad = 20
        chart_h = max(10, h - top_pad - bottom_pad)
        baseline_y = top_pad + chart_h

        for i, p in enumerate(data):
            x0 = margin_x + i * (bar_w + bar_gap)
            x1 = x0 + bar_w
            t = p["temp"]
            frac = (t - tmin) / span
            bar_h = chart_h * (0.15 + 0.75 * frac)
            y0 = baseline_y - bar_h
            color = get_color("bar_cold") if t < 0 else get_color("bar_normal")
            canvas.create_rectangle(x0, y0, x1, baseline_y, fill=color, outline="")
            canvas.create_text((x0 + x1) / 2, y0 - 9, text=f"{round(t)}°",
                               fill=get_color("text_sub"), font=(theme.body_family(), 10))
            canvas.create_text((x0 + x1) / 2, baseline_y + 10, text=p["hour"],
                               fill=colors_text_mute, font=(theme.body_family(), 9))

    def _render_checklist_into(self, parent):
        for w in parent.winfo_children():
            w.destroy()
        items = self._briefing_state.get("items", [])
        if not items:
            ctk.CTkLabel(parent, text="Žádné položky – přidej je do hub_config.json "
                                      "(briefing_checklist_items).",
                        font=theme.body_font(12), text_color=get_color("text_mute")).pack(anchor="w")
            return
        for item in items:
            cb = ctk.CTkCheckBox(
                parent, text=item["text"], font=theme.body_font(12),
                checkbox_width=18, checkbox_height=18,
                command=lambda iid=item["id"]: self._toggle_briefing_item(iid),
                fg_color=get_color("accent"), hover_color=get_color("accent_hover"),
                border_color=get_color("divider"), text_color=get_color("text_main"))
            cb.pack(anchor="w", pady=3)
            if item["checked"]:
                cb.select()

    def _toggle_briefing_item(self, item_id):
        briefing.toggle_item(self._briefing_state, item_id)
        briefing.save_state(BRIEFING_FILE, self._briefing_state)

    # ── Rychlé akce: spánek za 30 min / ztlumení ─────────────

    def _on_sleep_tile_click(self):
        if self._sleep_countdown_remaining is None:
            self._sleep_countdown_remaining = 30 * 60
            self._tick_sleep_countdown()
        else:
            self._cancel_sleep_countdown()

    def _tick_sleep_countdown(self):
        if self._sleep_countdown_remaining is None:
            return
        if self._sleep_countdown_remaining <= 0:
            self._sleep_countdown_remaining = None
            self._sleep_countdown_job = None
            self._tile_sleep.label.configure(text="Spánek za 30 min")
            self._suspend_pc()
            return
        m, s = divmod(self._sleep_countdown_remaining, 60)
        self._tile_sleep.label.configure(text=f"Uspání za {m:02d}:{s:02d}\n(klik = zrušit)")
        self._sleep_countdown_remaining -= 1
        self._sleep_countdown_job = self.after(1000, self._tick_sleep_countdown)

    def _cancel_sleep_countdown(self):
        if self._sleep_countdown_job is not None:
            self.after_cancel(self._sleep_countdown_job)
            self._sleep_countdown_job = None
        self._sleep_countdown_remaining = None
        self._tile_sleep.label.configure(text="Spánek za 30 min")
        self._status("Uspání zrušeno.", C_WARN, "warning")

    def _suspend_pc(self):
        subprocess.run("rundll32.exe powrprof.dll,SetSuspendState 0,1,0",
                       shell=True, capture_output=True)
        self._status("PC uspán.", C_OK, "done")

    def _toggle_mute(self):
        try:
            VK_VOLUME_MUTE = 0xAD
            KEYEVENTF_KEYUP = 0x0002
            ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, KEYEVENTF_KEYUP, 0)
            self._muted = not self._muted
            self._tile_mute.label.configure(
                text="Zvuk ztlumen" if self._muted else "Ztlumit zvuk")
            self._tile_mute.configure(fg_color=get_color("accent") if self._muted
                                      else get_color("surface"))
        except Exception:
            self._status("Nepodařilo se přepnout zvuk.", C_ERR, "warning")

    # ── Logika: slider ───────────────────────────────────────

    def _on_slider(self, v):
        m = round(v / 5) * 5
        self._lbl_timer.configure(text=f"Vypnout PC za: {m} min")

    def _mins(self) -> int:
        return round(self._slider.get() / 5) * 5

    def _get_api_url(self):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                host = s.getsockname()[0]
        except Exception:
            host = "127.0.0.1"
        return f"http://{host}:{self._api_port}"

    def _get_status_payload(self):
        return {
            "status": "ok",
            "sleep_active": self._btn_sleep.cget("state") == "disabled",
            "api_running": self._api_running,
            "api_url": self._get_api_url(),
            "last_action": self._last_action,
            "version": VERSION,
        }

    def _render_api_page(self):
        return render_page(self._get_api_url(), VERSION)

    def _queue_action(self, callback):
        self.after(0, callback)

    def _run_system_command(self, command, success_msg, fail_msg):
        result = subprocess.run(command, shell=True, capture_output=True)
        if result.returncode != 0:
            self._status(fail_msg, C_ERR, "warning")
        else:
            self._status(success_msg, C_OK, "done")

    # ── Logika: večerní režim ────────────────────────────────

    def _start_sleep(self):
        mins = self._mins()
        r = subprocess.run(f"shutdown /s /t {mins * 60}",
                           shell=True, capture_output=True)
        if r.returncode != 0:
            self._status("Nepodařilo se spustit časovač (spusť jako správce).", C_ERR, "warning")
            return

        dp = self._entry_dimmer.get().strip()
        if dp and os.path.exists(dp):
            subprocess.Popen(dp)
            dm = " + Dimmer ✓"
        elif dp:
            dm = " | Dimmer nenalezen"
        else:
            dm = ""

        self._btn_sleep.configure(state="disabled",
                                  text=f"Aktivní – vypnutí za {mins} min")
        self._btn_cancel.configure(state="normal")
        self._status(f"Spuštěno: {mins} min{dm}", C_OK, "schedule")
        self._cfg["sleep_minutes"] = mins
        save_config(self._cfg)

    def _cancel_timer(self):
        subprocess.run("shutdown /a", shell=True, capture_output=True)
        subprocess.run("taskkill /f /im Dimmer.exe", shell=True, capture_output=True)
        self._btn_sleep.configure(state="normal", text="Spustit večerní režim")
        self._btn_cancel.configure(state="disabled")
        self._status("Časovač zrušen – monitor probuzen.", C_WARN, "warning")

    # ── Logika: tray a minimalizace ──────────────────────────

    def _on_close(self):
        """Zavření okna (×) – skrytí do tray, nebo úplný konec, podle nastavení."""
        if self._cfg.get("minimize_to_tray", True) and self._tray is not None:
            self._minimize_to_tray()
        else:
            self._quit_app()

    def _on_minimize(self, event):
        """Kliknutí na minimalizaci (_) – schová okno do tray místo na hlavní panel."""
        if self.state() != "iconic":
            return
        if self._cfg.get("minimize_to_tray", True) and self._tray is not None:
            self.after(0, self._minimize_to_tray)

    def _minimize_to_tray(self):
        self.withdraw()
        if not self._tray.running:
            self._tray.start()
        self._status("Hub běží na pozadí – ikona v systémové liště.", None, "done")

    def _restore_from_tray(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def _quit_app(self):
        if self._tray is not None:
            self._tray.stop()
        self._stop_api_server()
        self.destroy()
        sys.exit(0)

    # ── Logika: auto-update ──────────────────────────────────

    def _manual_check_updates(self):
        self._status("Kontroluji aktualizace…", C_ACCENT, "schedule")
        threading.Thread(target=_check_updates, args=(self,), kwargs={"manual": True},
                         daemon=True).start()

    def _do_update(self, new_ver: str):
        """Voláno z hlavního vlákna – stáhne nové moduly a restartuje."""
        self._status(f"⬇  Aktualizuji na verzi {new_ver}…", C_ACCENT)
        self._btn_sleep.configure(state="disabled")

        def _run():
            try:
                for name in UPDATE_FILES:
                    dest = os.path.join(BASE_DIR, name)
                    tmp = dest + ".new"
                    urllib.request.urlretrieve(f"{_RAW}/{name}", tmp)
                    os.replace(tmp, dest)
                os.execv(sys.executable, [sys.executable] + sys.argv)
            except Exception as e:
                self.after(0, lambda: self._status(f"Update selhal: {e}", C_ERR, "warning"))
                self.after(0, lambda: self._btn_sleep.configure(state="normal"))

        threading.Thread(target=_run, daemon=True).start()

    # ── Logika: nastavení ────────────────────────────────────

    def _browse(self, target):
        """Vrátí callback pro tlačítko 📂 pro daný entry."""
        titles = {"dimmer": "Vyber Dimmer.exe"}
        entries = {"dimmer": lambda: self._entry_dimmer}
        def _cb():
            path = filedialog.askopenfilename(
                title=titles[target],
                filetypes=[("Spustitelné soubory", "*.exe"), ("Vše", "*.*")])
            if path:
                e = entries[target]()
                e.delete(0, "end")
                e.insert(0, path)
        return _cb

    def _save_dimmer_path(self):
        self._cfg["dimmer_path"] = self._entry_dimmer.get().strip()
        ok = save_config(self._cfg)
        self._status("Cesta uložena." if ok else "Nepodařilo se uložit.",
                     C_OK if ok else C_ERR, "done" if ok else "warning")

    def _start_api_server(self):
        if self._api_server is not None:
            return
        try:
            port = int(self._entry_api_port.get().strip() or self._cfg.get("api_port", 8765))
        except ValueError:
            port = int(self._cfg.get("api_port", 8765))
        self._api_port = port
        HubApiHandler.app = self
        self._api_server = ThreadingHTTPServer(("0.0.0.0", port), HubApiHandler)
        self._api_thread = threading.Thread(target=self._api_server.serve_forever, daemon=True)
        self._api_thread.start()
        self._api_running = True
        self._cfg["api_port"] = port
        self._cfg["api_enabled"] = True
        self._btn_api.configure(text="Zastavit API")
        self._lbl_api.configure(text=f"API: {self._get_api_url()}")
        self._status(f"API spuštěno na {self._get_api_url()}", C_OK, "done")

    def _stop_api_server(self):
        if self._api_server is None:
            self._api_running = False
            if hasattr(self, "_btn_api"):
                self._btn_api.configure(text="Spustit API")
                self._lbl_api.configure(text="API: vypnuto")
            return
        try:
            self._api_server.shutdown()
            self._api_server.server_close()
        except Exception:
            pass
        self._api_server = None
        self._api_thread = None
        self._api_running = False
        self._cfg["api_enabled"] = False
        self._btn_api.configure(text="Spustit API")
        self._lbl_api.configure(text="API: vypnuto")
        self._status("API zastaveno.", C_WARN, "warning")

    def _toggle_api_server(self):
        if self._api_running:
            self._stop_api_server()
        else:
            self._start_api_server()

    def _toggle_api_setting(self):
        self._cfg["api_enabled"] = bool(self._api_switch.get())
        save_config(self._cfg)
        if self._cfg["api_enabled"] and not self._api_running:
            self._start_api_server()
        elif not self._cfg["api_enabled"] and self._api_running:
            self._stop_api_server()

    def _toggle_autostart(self):
        enabled = bool(self._switch_autostart.get())
        ok = autostart.set_enabled(enabled)
        if ok:
            self._cfg["autostart"] = enabled
            save_config(self._cfg)
            self._status("Autostart zapnut." if enabled else "Autostart vypnut.", C_OK, "done")
        else:
            self._switch_autostart.deselect() if enabled else self._switch_autostart.select()
            self._status("Nepodařilo se změnit autostart.", C_ERR, "warning")

    def _toggle_minimize_to_tray(self):
        self._cfg["minimize_to_tray"] = bool(self._switch_tray.get())
        save_config(self._cfg)

    def _save_settings(self):
        self._cfg["api_enabled"] = bool(self._api_switch.get())
        try:
            self._cfg["api_port"] = int(self._entry_api_port.get().strip() or 8765)
        except ValueError:
            self._cfg["api_port"] = 8765
        ok = save_config(self._cfg)
        if ok and self._cfg["api_enabled"] and not self._api_running:
            self._start_api_server()
        elif ok and not self._cfg["api_enabled"] and self._api_running:
            self._stop_api_server()
        self._status("Nastavení uloženo." if ok else "Nepodařilo se uložit.",
                     C_OK if ok else C_ERR, "done" if ok else "warning")


# ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = HubApp()
    app.mainloop()
