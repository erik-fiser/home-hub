"""
╔══════════════════════════════════════════════════════════╗
║              Domácí Hub  –  hub.py                       ║
╠══════════════════════════════════════════════════════════╣
║  Požadavky:  pip install customtkinter                   ║
║  Spuštění:   python hub.py                               ║
║  Repo:       github.com/erik-fiser/home-hub           ║
╚══════════════════════════════════════════════════════════╝
"""

import customtkinter as ctk
import subprocess, os, sys, json, threading, urllib.request
from tkinter import filedialog, messagebox, font as tkFont
from theme import ICONS, COLORS_DARK, COLORS_LIGHT, get_colors, get_color, icon_font, C_ACCENT, C_HEADER, C_OK, C_WARN, C_ERR, C_MUTED

# ────────────────────────────────────────────────────────────
#  VERZE  +  GITHUB – nastav před nahráním na GitHub
# ────────────────────────────────────────────────────────────
VERSION       = "1.0.0"
GITHUB_USER   = "erik-fiser"   # ← GitHub username
GITHUB_REPO   = "home-hub"    # ← název repozitáře
GITHUB_BRANCH = "main"

_RAW        = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}"
VERSION_URL = f"{_RAW}/version.txt"
DOWNLOAD_URL= f"{_RAW}/hub.py"


def _check_updates(app: "HubApp") -> None:
    """Porovná verzi s GitHubem – běží na pozadí, neblokuje UI."""
    try:
        with urllib.request.urlopen(VERSION_URL, timeout=5) as r:
            remote = r.read().decode().strip()
        if remote != VERSION:
            app.after(0, lambda: app._do_update(remote))
    except Exception:
        pass  # Offline nebo GitHub nedostupný – tiše pokračuj


# ────────────────────────────────────────────────────────────
#  KONFIGURACE  (lokální hub_config.json – není na GitHubu)
# ────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                              else os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "hub_config.json")


def load_config() -> dict:
    d = {"dimmer_path": "", "sleep_minutes": 90,
         "mmtool_path": "", "disable_display": "DISPLAY1"}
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


# ────────────────────────────────────────────────────────────
#  APLIKACE
# ────────────────────────────────────────────────────────────


class HubApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("Domácí Hub")
        self.geometry("430x640")
        self.resizable(False, False)
        self._cfg = load_config()
        # Načíst theme preference
        theme = self._cfg.get("theme", "Dark")
        ctk.set_appearance_mode(theme)
        self._build_ui()
        # Kontrola aktualizací 1 s po startu (UI musí být připravené)
        self.after(1000, lambda: threading.Thread(
            target=_check_updates, args=(self,), daemon=True).start())

    # ── UI ───────────────────────────────────────────────────

    def _build_ui(self):
        # Záhlaví
        hdr = ctk.CTkFrame(self, fg_color=get_color("header"), corner_radius=0)
        hdr.pack(fill="x")
        title_row = ctk.CTkFrame(hdr, fg_color="transparent")
        title_row.pack(pady=(16, 2))
        ctk.CTkLabel(title_row, text=ICONS["home"], font=icon_font(22),
                     text_color=get_colors()["text_main"]).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(title_row, text="Domácí Hub",
                     font=ctk.CTkFont(size=22, weight="bold"),
                     text_color=get_colors()["text_main"]).pack(side="left")
        ctk.CTkLabel(hdr, text="Rodinný automatizační panel",
                     font=ctk.CTkFont(size=11), text_color=get_colors()["text_sub"]).pack(pady=(0, 14))

        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True, padx=16, pady=12)

        # ── VEČERNÍ RUTINA ────────────────────────────────────
        self._h(sc, "moon", "Večerní rutina")

        card = ctk.CTkFrame(sc)
        card.pack(fill="x", pady=(0, 8))
        self._lbl_timer = ctk.CTkLabel(
            card, text=f"Vypnout PC za: {self._cfg['sleep_minutes']} min",
            font=ctk.CTkFont(size=13))
        self._lbl_timer.pack(anchor="w", padx=14, pady=(12, 2))
        self._slider = ctk.CTkSlider(card, from_=15, to=180, number_of_steps=33,
                                     command=self._on_slider)
        self._slider.set(self._cfg["sleep_minutes"])
        self._slider.pack(fill="x", padx=14, pady=(2, 12))

        row = ctk.CTkFrame(sc, fg_color="transparent")
        row.pack(fill="x", pady=(0, 10))
        row.columnconfigure(0, weight=1)
        self._btn_sleep = ctk.CTkButton(
            row, text="Spustit večerní režim", command=self._start_sleep,
            height=50, font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#7ba3b3" if ctk.get_appearance_mode() == "Dark" else "#ffffff",
            text_color="#ffffff" if ctk.get_appearance_mode() == "Dark" else "#1a1a1a",
            hover_color="#6b8a99" if ctk.get_appearance_mode() == "Dark" else "#e0e0e0")
        self._btn_sleep.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self._btn_cancel = ctk.CTkButton(
            row, text=ICONS["block"], width=52, command=self._cancel_timer,
            height=50, font=icon_font(20),
            fg_color="#7ba3b3", hover_color="#6b8a99", state="disabled")
        self._btn_cancel.grid(row=0, column=1)

        # ── DALŠÍ FUNKCE ────────────────────────────────────
        self._div(sc)
        self._h(sc, "settings", "Další funkce")

        # ═══════════════════════════════════════════════════════
        # SEM PŘIDÁVEJ VLASTNÍ TLAČÍTKA pomocí self._btn(sc, ...)
        #
        # Příklad – spustit aplikaci:
        #   self._btn(sc, "🔊 Zapnout Spotify",
        #       lambda: subprocess.Popen(r"C:\...\Spotify.exe"))
        #
        # Příklad – otevřít stránku:
        #   self._btn(sc, "📺 Netflix",
        #       lambda: subprocess.Popen("start https://netflix.com", shell=True))
        # ═══════════════════════════════════════════════════════
        # Placeholder button – pro vlastní tlačítka
        btn_colors = get_colors()
        hint_bg = "#2a2a2a" if ctk.get_appearance_mode() == "Dark" else "#f0f0f0"
        hint_text = btn_colors["text_sub"]
        ctk.CTkButton(sc, text="➕  Sem přidej vlastní tlačítka (viz komentáře v kódu)",
                      height=42, font=ctk.CTkFont(size=12),
                      fg_color=hint_bg, hover_color=hint_bg,
                      text_color=hint_text,
                      border_width=1, border_color=btn_colors["divider"],
                      state="disabled").pack(fill="x", pady=(0, 4))

        # ── NASTAVENÍ ────────────────────────────────────────
        self._div(sc)
        self._h(sc, "settings", "Nastavení")

        cfg_card = ctk.CTkFrame(sc)
        cfg_card.pack(fill="x", pady=(0, 8))

        self._entry_dimmer  = self._path_row(cfg_card, "Cesta k Dimmer.exe:",
                                             self._cfg.get("dimmer_path", ""),
                                             "Vybrat Dimmer.exe…",
                                             self._browse("dimmer"))
        self._entry_mmtool  = self._path_row(cfg_card, "Cesta k MultiMonitorTool.exe:",
                                             self._cfg.get("mmtool_path", ""),
                                             "Vybrat MultiMonitorTool.exe…",
                                             self._browse("mmtool"))
        self._entry_display = self._path_row(cfg_card, "Které DISPLAY vypnout:",
                                             self._cfg.get("disable_display", "DISPLAY1"),
                                             "např. DISPLAY1",
                                             self._show_monitors,
                                             btn_icon=ICONS['search'],
                                             btn_color="#2d3a4a")

        # Theme toggle
        theme_frame = ctk.CTkFrame(cfg_card, fg_color="transparent")
        theme_frame.pack(fill="x", padx=14, pady=(10, 8))
        ctk.CTkLabel(theme_frame, text="Vzhled:",
                     font=ctk.CTkFont(size=12)).pack(anchor="w", pady=(0, 4))
        self._theme_toggle = ctk.CTkSegmentedButton(
            theme_frame, values=["Dark", "Light"],
            command=self._toggle_theme,
            font=ctk.CTkFont(size=11))
        current_mode = "Dark" if ctk.get_appearance_mode() == "Dark" else "Light"
        self._theme_toggle.set(current_mode)
        self._theme_toggle.pack(fill="x")

        save_row = ctk.CTkFrame(cfg_card, fg_color="transparent")
        save_row.pack(fill="x", padx=14, pady=(4, 14))
        save_row.columnconfigure(1, weight=1)
        ctk.CTkLabel(save_row, text=ICONS["save"], font=icon_font(16),
                     width=24).grid(row=0, column=0, padx=(0, 6))
        ctk.CTkButton(save_row, text="Uložit nastavení",
                      command=self._save_settings, height=34,
                      font=ctk.CTkFont(size=12)).grid(row=0, column=1, sticky="ew")
        # Stavový řádek
        status_bar = ctk.CTkFrame(self, fg_color="transparent")
        status_bar.pack(side="bottom", pady=8)
        self._icon_status = ctk.CTkLabel(
            status_bar, text=ICONS["done"], font=icon_font(13),
            text_color=get_color("text_mute"))
        self._icon_status.pack(side="left", padx=(0, 4))
        self._lbl_status = ctk.CTkLabel(
            status_bar, text=f"Připraveno  (v{VERSION})",
            font=ctk.CTkFont(size=11), text_color=get_color("text_mute"))
        self._lbl_status.pack(side="left")

    # ── Pomocné UI metody ────────────────────────────────────

    def _h(self, p, icon_key, text):
        row = ctk.CTkFrame(p, fg_color="transparent")
        row.pack(anchor="w", pady=(4, 6))
        ctk.CTkLabel(row, text=ICONS[icon_key], font=icon_font(15),
                     text_color=get_colors()["text_main"]).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(row, text=text, font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=get_colors()["text_main"]).pack(side="left")

    def _div(self, p):
        divider_color = COLORS_DARK["divider"] if ctk.get_appearance_mode() == "Dark" else COLORS_LIGHT["divider"]
        ctk.CTkFrame(p, height=2, fg_color=divider_color).pack(fill="x", pady=12)

    def _btn(self, p, text, cmd):
        """Přidá standardní tlačítko – používej v sekci Další funkce."""
        ctk.CTkButton(p, text=text, command=cmd,
                      height=42, font=ctk.CTkFont(size=13)).pack(fill="x", pady=(0, 6))

    def _path_row(self, parent, label, value, placeholder, btn_cmd,
                  btn_icon=None, btn_color=None) -> ctk.CTkEntry:
        if btn_icon is None:
            btn_icon = ICONS['folder']
        ctk.CTkLabel(parent, text=label,
                     font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14, pady=(10, 2))
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 2))
        row.columnconfigure(0, weight=1)
        entry = ctk.CTkEntry(row, placeholder_text=placeholder,
                             font=ctk.CTkFont(size=11))
        entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        if value:
            entry.insert(0, value)
        kw = {"fg_color": btn_color, "hover_color": btn_color} if btn_color else {}
        ctk.CTkButton(row, text=btn_icon, width=40, font=icon_font(16),
                      command=btn_cmd, **kw).grid(row=0, column=1)
        return entry

    # ── Logika: slider ───────────────────────────────────────

    def _on_slider(self, v):
        m = round(v / 5) * 5
        self._lbl_timer.configure(text=f"Vypnout PC za: {m} min")

    def _mins(self) -> int:
        return round(self._slider.get() / 5) * 5

    def _status(self, msg, color=C_MUTED, icon_key="done"):
        self._icon_status.configure(text=ICONS[icon_key], text_color=color)
        self._lbl_status.configure(text=msg, text_color=color)

    # ── Logika: večerní režim ────────────────────────────────

    def _start_sleep(self):
        mins = self._mins()
        r = subprocess.run(f"shutdown /s /t {mins * 60}",
                           shell=True, capture_output=True)
        if r.returncode != 0:
            messagebox.showerror("Chyba",
                "Nepodařilo se spustit časovač.\n"
                "Zkus spustit hub.py jako správce (pravé tlačítko → Spustit jako správce).")
            return

        # Dimmer
        dp = self._entry_dimmer.get().strip()
        if dp and os.path.exists(dp):
            subprocess.Popen(dp)
            dm = " + Dimmer ✓"
        elif dp:
            dm = " | Dimmer nenalezen"
        else:
            dm = ""

        # Monitor off (s 800ms zpožděním, aby Dimmer stihl nastartovat)
        mmt  = self._entry_mmtool.get().strip()
        disp = self._entry_display.get().strip() or "DISPLAY1"
        if mmt and os.path.exists(mmt):
            self.after(800, lambda: subprocess.Popen(
                f'"{mmt}" /disable \\\\.\\{disp}', shell=True))
            mm = f" + {disp} off ✓"
        elif mmt:
            mm = " | MMTool nenalezen"
        else:
            mm = ""

        self._btn_sleep.configure(state="disabled",
                                  text=f"Aktivní – vypnutí za {mins} min")
        self._btn_cancel.configure(state="normal")
        self._status(f"Spuštěno: {mins} min{dm}{mm}", C_OK, "schedule")
        self._cfg["sleep_minutes"] = mins
        save_config(self._cfg)

    def _cancel_timer(self):
        subprocess.run("shutdown /a", shell=True, capture_output=True)
        mmt  = self._entry_mmtool.get().strip()
        disp = self._entry_display.get().strip() or "DISPLAY1"
        if mmt and os.path.exists(mmt):
            subprocess.Popen(f'"{mmt}" /enable \\\\.\\{disp}', shell=True)
        subprocess.run("taskkill /f /im Dimmer.exe", shell=True, capture_output=True)
        self._btn_sleep.configure(state="normal", text="Spustit večerní režim")
        self._btn_cancel.configure(state="disabled")
        self._status("Časovač zrušen – monitor probuzen.", C_WARN, "warning")

    # ── Logika: auto-update ──────────────────────────────────

    def _do_update(self, new_ver: str):
        """Voláno z hlavního vlákna – stáhne nový hub.py a restartuje."""
        self._status(f"⬇  Aktualizuji na verzi {new_ver}…", C_ACCENT)
        self._btn_sleep.configure(state="disabled")

        def _run():
            try:
                path = os.path.abspath(__file__)
                tmp  = path + ".new"
                urllib.request.urlretrieve(DOWNLOAD_URL, tmp)
                os.replace(tmp, path)
                os.execv(sys.executable, [sys.executable] + sys.argv)
            except Exception as e:
                self.after(0, lambda: self._status(f"Update selhal: {e}", C_ERR, "warning"))
                self.after(0, lambda: self._btn_sleep.configure(state="normal"))

        threading.Thread(target=_run, daemon=True).start()

    # ── Logika: nastavení ────────────────────────────────────

    def _browse(self, target):
        """Vrátí callback pro tlačítko 📂 pro daný entry."""
        titles = {"dimmer": "Vyber Dimmer.exe",
                  "mmtool": "Vyber MultiMonitorTool.exe"}
        entries = {"dimmer": lambda: self._entry_dimmer,
                   "mmtool": lambda: self._entry_mmtool}
        def _cb():
            path = filedialog.askopenfilename(
                title=titles[target],
                filetypes=[("Spustitelné soubory", "*.exe"), ("Vše", "*.*")])
            if path:
                e = entries[target]()
                e.delete(0, "end")
                e.insert(0, path)
        return _cb

    def _show_monitors(self):
        mmt = self._entry_mmtool.get().strip()
        if not mmt:
            messagebox.showinfo("MultiMonitorTool",
                                "Nejdřív nastav cestu k MultiMonitorTool.exe.")
            return
        if not os.path.exists(mmt):
            messagebox.showerror("Chyba", f"Soubor nenalezen:\n{mmt}")
            return
        subprocess.Popen(mmt)
        self._status("MultiMonitorTool otevřen – zjisti číslo MSI monitoru.", C_ACCENT)

    def _toggle_theme(self, value):
        mode = "Dark" if "Dark" in value else "Light"
        ctk.set_appearance_mode(mode)
        self._cfg["theme"] = mode
        save_config(self._cfg)
        for w in self.winfo_children():
            w.destroy()
        self._build_ui()


    def _save_settings(self):
        self._cfg["dimmer_path"]     = self._entry_dimmer.get().strip()
        self._cfg["mmtool_path"]     = self._entry_mmtool.get().strip()
        self._cfg["disable_display"] = self._entry_display.get().strip() or "DISPLAY1"
        ok = save_config(self._cfg)
        self._status("Nastavení uloženo." if ok else "Nepodařilo se uložit.",
                     C_OK if ok else C_ERR,
                     "done" if ok else "warning")


# ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = HubApp()
    app.mainloop()
