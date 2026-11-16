"""
Theme & Styling pro Domácí Hub
"""

import os, sys, ctypes
import customtkinter as ctk
from tkinter import font as tkFont

# ────────────────────────────────────────────────────────────
#  MATERIAL ICONS FONT
# ────────────────────────────────────────────────────────────

_BASE_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                            else os.path.abspath(__file__))
MATERIAL_FONT_PATH = os.path.join(_BASE_DIR, "fonts", "MaterialIcons-Regular.ttf")

def _load_material_font():
    """Zaregistruje TTF do Windows GDI, aby ji Tk vidělo."""
    if not os.path.exists(MATERIAL_FONT_PATH):
        return False
    try:
        res = ctypes.windll.gdi32.AddFontResourceExW(MATERIAL_FONT_PATH, 0x10, 0)
        if res:
            ctypes.windll.user32.PostMessageW(0xFFFF, 0x001D, 0, 0)
            return True
    except Exception:
        pass
    return False

MATERIAL_ICONS_AVAILABLE = _load_material_font()

# Codepointy z Material Icons – názvy a kódy viz https://fonts.google.com/icons
# Používají se vždy (font je součástí projektu ve složce fonts/).
ICONS = {
    "home":           "",  # home
    "moon":           "",  # bedtime
    "settings":       "",  # settings
    "save":           "",  # save
    "done":           "",  # done
    "block":          "",  # block
    "search":         "",  # search
    "folder":         "",  # folder
    "schedule":       "",  # schedule
    "warning":        "",  # warning
    "api":            "",  # api
    "add":            "",  # add
    # Počasí
    "sun":            "",  # wb_sunny
    "partly_cloudy":  "",  # wb_cloudy
    "cloud":          "",  # cloud
    "fog":            "",  # blur_on
    "rain":           "",  # grain
    "snow":           "",  # ac_unit
    "storm":          "",  # flash_on
    "wind":           "",  # air
    "sunrise":        "",  # wb_twilight
    # Navigace a akce
    "refresh":        "",  # refresh
    "calendar":       "",  # calendar_today
    "widgets":        "",  # widgets (Rainmeter)
    "timer":          "",  # timer
    "movie":          "",  # movie
    "edit":           "",  # edit
    "delete":         "",  # delete
    "image":          "",  # image
    "chevron_left":   "",  # chevron_left
    "chevron_right":  "",  # chevron_right
    "volume_off":     "",  # volume_off
}

def icon_font(size: int = 16) -> ctk.CTkFont:
    """Vrátí CTkFont pro Material Icons."""
    return ctk.CTkFont(family="Material Icons", size=size)

# ────────────────────────────────────────────────────────────
#  PÍSMA (systémová, na Win10 bez Bahnschriftu/Segoe UI Variable
#  Tk tiše spadne na výchozí písmo – žádná chyba, jen jiný vzhled)
# ────────────────────────────────────────────────────────────

_CLOCK_FONT_CANDIDATES = ["Bahnschrift SemiLight", "Bahnschrift Light", "Bahnschrift"]
_BODY_FONT_CANDIDATES = ["Segoe UI Variable", "Segoe UI"]

_resolved_clock_family = None
_resolved_body_family = None


def resolve_fonts() -> None:
    """Zjistí dostupná písma – musí se volat až PO vytvoření Tk okna."""
    global _resolved_clock_family, _resolved_body_family
    try:
        available = set(tkFont.families())
    except Exception:
        available = set()
    _resolved_clock_family = next((f for f in _CLOCK_FONT_CANDIDATES if f in available),
                                   "Segoe UI")
    _resolved_body_family = next((f for f in _BODY_FONT_CANDIDATES if f in available),
                                  "Segoe UI")


def body_font(size: int = 12, weight: str = "normal") -> ctk.CTkFont:
    family = _resolved_body_family or "Segoe UI"
    return ctk.CTkFont(family=family, size=size, weight=weight)


def clock_font(size: int = 46) -> ctk.CTkFont:
    family = _resolved_clock_family or "Segoe UI"
    return ctk.CTkFont(family=family, size=size, weight="normal")


def body_family() -> str:
    """Rodina písma pro ruční kreslení (CTkCanvas), kde nejde použít CTkFont."""
    return _resolved_body_family or "Segoe UI"

# ────────────────────────────────────────────────────────────
#  BAREVNÁ SCHÉMATA
# ────────────────────────────────────────────────────────────


def mix(base_hex: str, overlay_hex: str, pct: float) -> str:
    """Namíchá overlay_hex do base_hex v poměru pct (0-1) jako plnou barvu
    (simulace průhlednosti bez skutečné alpha – Tk plné barvy nepodporuje)."""
    b = tuple(int(base_hex[i:i + 2], 16) for i in (1, 3, 5))
    o = tuple(int(overlay_hex[i:i + 2], 16) for i in (1, 3, 5))
    r = tuple(round(bb * (1 - pct) + oo * pct) for bb, oo in zip(b, o))
    return "#%02X%02X%02X" % r


_BG_DARK = "#14151A"

COLORS_DARK = {
    "accent":       "#F2A541",
    "accent_hover": mix("#F2A541", "#000000", 0.15),
    "frost":        "#7FB2FF",
    "bg":           _BG_DARK,
    # S acrylicem DWM barvy Tk widgetů přičítá k rozmazanému pozadí (GDI nemá
    # alfa kanál) – světlejší barva = přesvícená plocha, proto jen jemný posun.
    "surface":      mix(_BG_DARK, "#FFFFFF", 0.10),
    "surface_alt":  mix(_BG_DARK, "#FFFFFF", 0.15),
    "header":       _BG_DARK,
    "text_main":    "#E8EBF0",
    "text_sub":     "#A9B1BF",
    "text_mute":    "#737984",
    "ok":           "#22c55e",
    "warn":         "#f59e0b",
    "err":          "#ef4444",
    "divider":      mix(_BG_DARK, "#FFFFFF", 0.13),
    "card_border":  mix(_BG_DARK, "#FFFFFF", 0.13),
    "bar_cold":     "#7FB2FF",
    "bar_normal":   mix(_BG_DARK, "#FFFFFF", 0.18),
}

COLORS_LIGHT = {
    "accent":       "#4f6ef2",
    "accent_hover": "#3d59d9",
    "frost":        "#2563eb",
    "bg":           "#f4f5f7",
    "surface":      "#ffffff",
    "surface_alt":  "#eceef2",
    "header":       "#f4f5f7",
    "text_main":    "#16181d",
    "text_sub":     "#5b6370",
    "text_mute":    "#94989f",
    "ok":           "#16a34a",
    "warn":         "#d97706",
    "err":          "#dc2626",
    "divider":      "#e4e6ea",
    "card_border":  "#e4e6ea",
    "bar_cold":     "#2563eb",
    "bar_normal":   "#dfe2e7",
}

# ────────────────────────────────────────────────────────────
#  POMOCNÉ FUNKCE
# ────────────────────────────────────────────────────────────

def get_colors():
    """Vrátit barvy dle aktuálního módu."""
    mode = ctk.get_appearance_mode()
    return COLORS_DARK if mode == "Dark" else COLORS_LIGHT

def get_color(key):
    """Vrátit konkrétní barvu."""
    return get_colors()[key]

# ────────────────────────────────────────────────────────────
#  AKRYLOVÉ OKNO (Windows 11) – na Win10 nebo při chybě potichu
#  pokračuj s plným pozadím, bez pádu aplikace.
# ────────────────────────────────────────────────────────────

def apply_dark_titlebar(window) -> bool:
    """Ztmaví title bar přes DWM API – bez průhlednosti widgetů."""
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        value = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(value), ctypes.sizeof(value))
        return True
    except Exception:
        return False


def apply_acrylic(window) -> bool:
    """Aplikuje Windows acrylic blur efekt.
    CTk _canvas přepisuje pozadí z fg_color, proto ho po pywinstyles nastavíme
    na černou – černé plochy DWM nechá průhledné (prosvítá acrylic)."""
    try:
        import pywinstyles
        pywinstyles.apply_style(window, "acrylic")
        window._canvas.configure(bg="black")
        return True
    except Exception:
        return False

# ────────────────────────────────────────────────────────────
#  SJEDNOCENÉ STYLY WIDGETŮ (aby všechny CTk prvky používaly
#  stejnou accent barvu místo výchozí modré z customtkinter)
# ────────────────────────────────────────────────────────────

def primary_button_colors() -> dict:
    """Hlavní akce (CTA) – plná accent barva, tmavý text (lepší kontrast na orange)."""
    c = get_colors()
    return {"fg_color": c["accent"], "hover_color": c["accent_hover"], "text_color": "#1A1A1A"}

def secondary_button_colors() -> dict:
    """Vedlejší / ikonová tlačítka – neutrální plocha, žádný barevný akcent."""
    c = get_colors()
    return {"fg_color": c["surface_alt"], "hover_color": c["divider"], "text_color": c["text_main"]}

def switch_colors() -> dict:
    c = get_colors()
    return {"progress_color": c["accent"], "button_color": "#ffffff",
            "button_hover_color": "#ffffff", "fg_color": c["surface_alt"]}

def slider_colors() -> dict:
    c = get_colors()
    return {"progress_color": c["accent"], "button_color": c["accent"],
            "button_hover_color": c["accent_hover"], "fg_color": c["surface_alt"]}

def segmented_colors() -> dict:
    c = get_colors()
    return {"selected_color": c["accent"], "selected_hover_color": c["accent_hover"],
            "unselected_color": c["surface_alt"], "unselected_hover_color": c["divider"],
            "text_color": c["text_main"]}

def entry_colors() -> dict:
    c = get_colors()
    return {"fg_color": c["surface_alt"], "border_color": c["divider"], "text_color": c["text_main"]}

def card_colors() -> dict:
    """'Sklo' karty – o něco světlejší než pozadí, s tenkým světlým okrajem."""
    c = get_colors()
    return {"fg_color": c["surface"], "border_width": 1, "border_color": c["card_border"]}

def nav_item_colors(active: bool) -> dict:
    c = get_colors()
    if active:
        return {"fg_color": c["surface_alt"], "hover_color": c["surface_alt"], "text_color": c["accent"]}
    return {"fg_color": "transparent", "hover_color": c["surface_alt"], "text_color": c["text_sub"]}

# ────────────────────────────────────────────────────────────
#  INICIALIZACE
# ────────────────────────────────────────────────────────────

ctk.set_appearance_mode("dark")

# Globální barvy (pro zpětnou kompatibilitu)
_INITIAL_COLORS = get_colors()
C_ACCENT = _INITIAL_COLORS["accent"]
C_HEADER = _INITIAL_COLORS["header"]
C_OK = _INITIAL_COLORS["ok"]
C_WARN = _INITIAL_COLORS["warn"]
C_ERR = _INITIAL_COLORS["err"]
C_MUTED = _INITIAL_COLORS["text_mute"]
