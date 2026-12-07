"""
Barvy, ikony a cesta k fontu Domácího Hubu – bez závislosti na Tk/customtkinter,
aby je mohly používat core.py, Qt rozhraní i web. theme.py je jen re-exportuje.
"""

import os
import sys

_BASE_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                            else os.path.abspath(__file__))
MATERIAL_FONT_PATH = os.path.join(_BASE_DIR, "fonts", "MaterialIcons-Regular.ttf")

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
