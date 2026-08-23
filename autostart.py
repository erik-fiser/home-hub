"""
Automatický start Domácího Hubu při přihlášení do Windows.

Používá registr HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run –
nevyžaduje práva správce, platí jen pro aktuálně přihlášeného uživatele.
"""

import os
import sys

try:
    import winreg
    WINREG_AVAILABLE = True
except Exception:
    winreg = None
    WINREG_AVAILABLE = False

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "DomaciHub"


def _command() -> str:
    """Sestaví příkaz pro spuštění – zkompilovaný .exe přímo,
    .py skript přes pythonw.exe (spustí se bez černého okna konzole).
    Přidává --minimized, aby aplikace po startu při přihlášení
    hned skočila do tray a neotravovala oknem na obrazovce."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable
    script = os.path.abspath(sys.argv[0])
    return f'"{pythonw}" "{script}" --minimized'


def is_enabled() -> bool:
    """Zjistí, zda je autostart aktuálně zapsaný v registru (a odpovídá téhle instalaci)."""
    if not WINREG_AVAILABLE:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_READ) as k:
            value, _ = winreg.QueryValueEx(k, _RUN_NAME)
            return value == _command()
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_enabled(enabled: bool) -> bool:
    """Zapíše/odstraní klíč v registru. Vrací True při úspěchu."""
    if not WINREG_AVAILABLE:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_WRITE) as k:
            if enabled:
                winreg.SetValueEx(k, _RUN_NAME, 0, winreg.REG_SZ, _command())
            else:
                try:
                    winreg.DeleteValue(k, _RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
