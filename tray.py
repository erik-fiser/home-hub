"""
Systémová lišta (tray) pro Domácí Hub.

Vyžaduje:  pip install pystray pillow
Pokud chybí, TRAY_AVAILABLE je False a aplikace se chová jako dřív
(zavření okna = konec aplikace) – žádná chyba, jen tichý fallback,
stejně jako u volitelného psutilu v hub.py.
"""

import threading

try:
    import pystray
    from PIL import Image, ImageDraw, ImageTk
    TRAY_AVAILABLE = True
except Exception:
    pystray = None
    Image = None
    ImageDraw = None
    ImageTk = None
    TRAY_AVAILABLE = False

from theme import COLORS_DARK


def _build_icon_image(size=64):
    """Vykreslí jednoduchou ikonku (domek v kolečku) v barvě accentu."""
    if not TRAY_AVAILABLE:
        return None
    accent = COLORS_DARK["accent"]
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, size - 2, size - 2), radius=size * 0.28, fill=accent)
    d.polygon(
        [(size * 0.5, size * 0.20), (size * 0.78, size * 0.46), (size * 0.22, size * 0.46)],
        fill="#ffffff",
    )
    d.rectangle((size * 0.33, size * 0.46, size * 0.67, size * 0.80), fill="#ffffff")
    return img


def apply_window_icon(app):
    """Nastaví ikonu okna (taskbar) – volitelné, jen pokud je Pillow k dispozici."""
    if not TRAY_AVAILABLE:
        return
    try:
        image = _build_icon_image(128)
        photo = ImageTk.PhotoImage(image)
        app.iconphoto(True, photo)
        app._tray_icon_photo_ref = photo  # udrž referenci, jinak by GC obrázek smazal
    except Exception:
        pass


class TrayIcon:
    """Obálka nad pystray.Icon – běží ve vlastním vlákně, ovládá hlavní okno přes app.after()."""

    def __init__(self, app):
        self.app = app
        self._icon = None

    @property
    def running(self) -> bool:
        return self._icon is not None

    def start(self):
        if not TRAY_AVAILABLE or self._icon is not None:
            return
        image = _build_icon_image()
        menu = pystray.Menu(
            pystray.MenuItem("Zobrazit Domácí Hub", self._on_show, default=True),
            pystray.MenuItem("Spustit večerní režim", self._on_sleep),
            pystray.MenuItem("Konec", self._on_quit),
        )
        self._icon = pystray.Icon("domaci_hub", image, "Domácí Hub", menu)
        threading.Thread(target=self._icon.run, daemon=True).start()

    def stop(self):
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None

    # ── Callbacky z tray menu (běží ve vlákně pystray → přehodit do Tk hlavního vlákna) ──

    def _on_show(self, icon=None, item=None):
        self.app.after(0, self.app._restore_from_tray)

    def _on_sleep(self, icon=None, item=None):
        self.app.after(0, self.app._start_sleep)

    def _on_quit(self, icon=None, item=None):
        self.app.after(0, self.app._quit_app)
