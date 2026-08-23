"""
Theme & Styling pro Domácí Hub
"""

import os, sys, ctypes
import customtkinter as ctk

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
    "home":     "",  # home
    "moon":     "",  # bedtime
    "settings": "",  # settings
    "save":     "",  # save
    "done":     "",  # done
    "block":    "",  # block
    "search":   "",  # search
    "folder":   "",  # folder
    "schedule": "",  # schedule
    "warning":  "",  # warning
    "api":      "",  # api
    "add":      "",  # add
}

def icon_font(size: int = 16) -> ctk.CTkFont:
    """Vrátí CTkFont pro Material Icons."""
    return ctk.CTkFont(family="Material Icons", size=size)

# ────────────────────────────────────────────────────────────
#  BAREVNÁ SCHÉMATA
# ────────────────────────────────────────────────────────────

COLORS_DARK = {
    "accent":       "#4f6ef2",
    "accent_hover": "#3d59d9",
    "bg":           "#14151a",
    "surface":      "#1c1e25",
    "surface_alt":  "#262933",
    "header":       "#14151a",
    "text_main":    "#f3f4f6",
    "text_sub":     "#9aa0ac",
    "text_mute":    "#6b7280",
    "ok":           "#22c55e",
    "warn":         "#f59e0b",
    "err":          "#ef4444",
    "divider":      "#2c2f38",
}

COLORS_LIGHT = {
    "accent":       "#4f6ef2",
    "accent_hover": "#3d59d9",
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
#  SJEDNOCENÉ STYLY WIDGETŮ (aby všechny CTk prvky používaly
#  stejnou accent barvu místo výchozí modré z customtkinter)
# ────────────────────────────────────────────────────────────

def primary_button_colors() -> dict:
    """Hlavní akce (CTA) – plná accent barva, bílý text."""
    c = get_colors()
    return {"fg_color": c["accent"], "hover_color": c["accent_hover"], "text_color": "#ffffff"}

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
