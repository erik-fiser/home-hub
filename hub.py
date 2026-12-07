"""
╔══════════════════════════════════════════════════════════╗
║              Domácí Hub  –  hub.py  (spouštěč)           ║
╠══════════════════════════════════════════════════════════╣
║  Požadavky:  pip install -r requirements.txt              ║
║  Spuštění:   python hub.py                               ║
║  Repo:       github.com/erik-fiser/home-hub              ║
╚══════════════════════════════════════════════════════════╝

hub.py zůstává vstupním bodem – spouští ho autostart, spustit.vbs i restart
po aktualizaci (i u starších instalací). Samotná aplikace je v hub_qt.py.

Při startu:
  1. doplní soubory, které starší verze při auto-updatu nestahovaly,
  2. když chybí Qt knihovny, jednorázově je doinstaluje (s informačním oknem),
  3. spustí Qt verzi; když to nejde, spustí záložní Tk verzi (hub_legacy.py).

Používá jen standardní knihovnu – musí fungovat i bez nainstalovaného Qt.
"""

import importlib
import os
import subprocess
import sys
import threading
import urllib.request

RAW_URL = "https://raw.githubusercontent.com/erik-fiser/home-hub/main"
BASE_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                           else os.path.abspath(__file__))
# Soubory, které instalace do verze 2.3.0 při auto-updatu nestáhnou.
REQUIRED_FILES = ["core.py", "hub_qt.py", "hub_legacy.py", "hub_tls.py", "palette.py",
                  "fonts/MaterialIcons-Regular.ttf"]
QT_MODULES = ("PySide6", "qframelesswindow", "win32gui")
# Instalují se přímo podle jména – starší instalace mají requirements.txt bez Qt.
# Stačí PySide6-Essentials; plné PySide6 (WebEngine apod.) má stovky MB navíc.
QT_PACKAGES = ("PySide6-Essentials", "PySideSix-Frameless-Window")
_RESTARTED_ENV = "DOMACI_HUB_AFTER_INSTALL"


def _download_missing_files() -> None:
    for name in REQUIRED_FILES:
        dest = os.path.join(BASE_DIR, *name.split("/"))
        if os.path.exists(dest):
            continue
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            tmp = dest + ".new"
            urllib.request.urlretrieve(f"{RAW_URL}/{name}", tmp)
            os.replace(tmp, dest)
        except Exception:
            pass  # offline – zkusí se příště, zatím pojede, co je k dispozici


def _qt_available() -> bool:
    importlib.invalidate_caches()
    try:
        for module in QT_MODULES:
            importlib.import_module(module)
        return True
    except ImportError:
        return False


def _console_python() -> str:
    """pip pod pythonw.exe nemá kam psát výstup – použij python.exe ze stejné instalace."""
    exe = sys.executable
    if os.path.basename(exe).lower() == "pythonw.exe":
        console = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.exists(console):
            return console
    return exe


def _install_qt_packages() -> bool:
    try:
        result = subprocess.run(
            [_console_python(), "-m", "pip", "install", *QT_PACKAGES],
            capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.returncode == 0
    except OSError:
        return False


def _install_with_progress_window() -> bool:
    """Instalace trvá i pár minut – ať uživatel ví, že se něco děje."""
    import tkinter as tk

    outcome = {"ok": False}
    root = tk.Tk()
    root.title("Domácí Hub")
    root.configure(bg="#14151A")
    root.resizable(False, False)
    w, h = 460, 150
    root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 2}")
    tk.Label(root, text="Instaluji nové rozhraní Domácího Hubu…", fg="#E8EBF0", bg="#14151A",
             font=("Segoe UI", 13, "bold")).pack(pady=(34, 8))
    tk.Label(root, text="Jen jednou, může to trvat pár minut. Hub se pak spustí sám.",
             fg="#A9B1BF", bg="#14151A", font=("Segoe UI", 10)).pack()

    def work():
        outcome["ok"] = _install_qt_packages()
        root.after(0, root.destroy)

    threading.Thread(target=work, daemon=True).start()
    root.mainloop()
    return outcome["ok"]


def _show_error(message: str) -> None:
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Domácí Hub", message)
    root.destroy()


def main() -> None:
    _download_missing_files()

    if not _qt_available() and not os.environ.get(_RESTARTED_ENV):
        if _install_with_progress_window():
            # Nově nainstalovaný pywin32 se zapíná přes .pth soubor jen při startu
            # Pythonu – proto restart; proměnná prostředí brání nekonečné smyčce.
            os.environ[_RESTARTED_ENV] = "1"
            subprocess.Popen([sys.executable] + sys.argv)
            sys.exit(0)

    if _qt_available():
        try:
            import hub_qt
        except ImportError:
            hub_qt = None
        if hub_qt is not None:
            hub_qt.main()
            return

    try:
        import hub_legacy
    except ImportError:
        _show_error("Domácí Hub se nepodařilo spustit – chybí součásti aplikace.\n\n"
                    "Připoj se k internetu a spusť hub znovu, nebo ve složce s hubem "
                    "spusť: pip install -r requirements.txt")
        return
    hub_legacy.main()


if __name__ == "__main__":
    main()
