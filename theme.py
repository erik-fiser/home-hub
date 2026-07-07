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

# Codepoints z Material Icons (Unicode)
# Fallback na ASCII znaky pokud font není dostupný
if MATERIAL_ICONS_AVAILABLE:
    ICONS = {
        "home":     "",
        "moon":     "",
        "settings": "",
        "save":     "",
        "done":     "",
        "block":    "",
        "search":   "",
        "folder":   "",
        "schedule": "",
        "warning":  "",
    }
else:
    ICONS = {
        "home":     "🏠",
        "moon":     "🌙",
        "settings": "⚙️",
        "save":     "💾",
        "done":     "✓",
        "block":    "⛔",
        "search":   "🔍",
        "folder":   "📂",
        "schedule": "⏱",
        "warning":  "⚠",
    }

def icon_font(size: int = 16) -> ctk.CTkFont:
    """Vrátí CTkFont pro Material Icons (nebo fallback)."""
    if MATERIAL_ICONS_AVAILABLE:
        return ctk.CTkFont(family="Material Icons", size=size)
    return ctk.CTkFont(size=size)

# ────────────────────────────────────────────────────────────
#  BAREVNÁ SCHÉMATA
# ────────────────────────────────────────────────────────────

COLORS_DARK = {
    "accent":    "#7ba3b3",
    "header":    "#1a1a1a",
    "text_main": "#ffffff",
    "text_sub":  "#b0b0b0",
    "text_mute": "#808080",
    "ok":        "#66bb6a",
    "warn":      "#ffa726",
    "err":       "#ef5350",
    "divider":   "#333333",
}

COLORS_LIGHT = {
    "accent":    "#7ba3b3",
    "header":    "#f5f5f5",
    "text_main": "#1a1a1a",
    "text_sub":  "#666666",
    "text_mute": "#999999",
    "ok":        "#66bb6a",
    "warn":      "#ffa726",
    "err":       "#ef5350",
    "divider":   "#e0e0e0",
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
