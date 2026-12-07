"""
Webové rozhraní pro Domácí Hub – stránka servírovaná přes API.

Vzhled vychází z desktopové (Qt) aplikace: skleněné panely "Liquid Glass",
tlačítka ve tvaru kapsle, jantarový accent, pozdrav s datem a hodinami.
Základní barvy se přebírají z theme.py (COLORS_DARK / COLORS_LIGHT), takže
změna barev v theme.py se projeví i tady; barvy skla jsou v CSS níže.

Světlý / tmavý režim: výchozí je "Auto" (podle zařízení, prefers-color-scheme).
V kartě Vzhled jde režim přepnout ručně – volba se ukládá v prohlížeči
(localStorage) a nastavuje atribut data-theme na <html>.

Rozložení: na telefonu jeden sloupec, na širší obrazovce mřížka karet.

Úpravy vzhledu: CSS je v bloku <style> níže, obsah stránky v <body>.
Tlačítka volají API přes fetch(), takže stránka zůstává otevřená
a výsledek se zobrazí jako oznámení dole (toast).

Ikony: Material Icons – hub servíruje fonts/MaterialIcons-Regular.ttf
na /fonts/material-icons.ttf, funguje tedy i bez internetu. Ikona se
vkládá jako <span class="mi">&#xE88A;</span> (kód glyfu). Názvy a kódy
ikon najdeš na https://fonts.google.com/icons

PWA: stránka má manifest (/manifest.webmanifest), ikony (ICON_PATHS) a service
worker (/sw.js), takže jde přidat na plochu telefonu a otevírá se bez lišty
prohlížeče. Service worker prohlížeče povolují jen přes HTTPS nebo na localhostu –
na adrese http://192.168… se proto neregistruje (stránka funguje dál normálně).
Hub proto běží i přes HTTPS (port o 1 vyšší, viz hub_tls.py) a karta
"Aplikace v telefonu" dole na stránce provede instalací certifikátu.
"""

import json

from palette import COLORS_DARK, COLORS_LIGHT

# Světlý režim webu drží jantarový accent aplikace (COLORS_LIGHT má modrý
# z původního rozhraní).
_WEB_LIGHT = {**COLORS_LIGHT,
              "accent": COLORS_DARK["accent"],
              "accent_hover": COLORS_DARK["accent_hover"]}

# Barvy skla a pozadí – tmavé hodnoty odpovídají paint_glass() v hub_qt.py.
_GLASS_DARK = (
    "--page:#101218;"
    "--glow-a:rgba(242,165,65,.15);--glow-b:rgba(127,178,255,.10);"
    "--glass-base:rgba(14,16,21,.43);"
    "--glass-top:rgba(255,255,255,.055);--glass-bottom:rgba(255,255,255,.02);"
    "--glass-top-hover:rgba(255,255,255,.085);--glass-bottom-hover:rgba(255,255,255,.035);"
    "--rim:rgba(255,255,255,.12);--rim-hi:rgba(255,255,255,.30);"
    "--shadow:0 10px 30px rgba(0,0,0,.28);"
    "--accent-ink:#F2A541;--on-accent:#1A1A1A;"
    "--scrim:rgba(0,0,0,.55);"
)
_GLASS_LIGHT = (
    "--page:#eef0f4;"
    "--glow-a:rgba(242,165,65,.22);--glow-b:rgba(79,110,242,.12);"
    "--glass-base:rgba(255,255,255,.50);"
    "--glass-top:rgba(255,255,255,.75);--glass-bottom:rgba(255,255,255,.35);"
    "--glass-top-hover:rgba(255,255,255,.95);--glass-bottom-hover:rgba(255,255,255,.60);"
    "--rim:rgba(15,23,42,.08);--rim-hi:rgba(255,255,255,.95);"
    "--shadow:0 8px 24px rgba(15,23,42,.08);"
    "--accent-ink:#A65F00;--on-accent:#1A1A1A;"
    "--scrim:rgba(15,23,42,.30);"
)


# Cesta → velikost PNG ikony v px (kreslí je aplikace, viz web_icon_png v hub_qt.py).
ICON_PATHS = {"/icon-192.png": 192, "/icon-512.png": 512, "/apple-touch-icon.png": 180}


def render_manifest() -> str:
    """Manifest webové aplikace – podle něj telefon vytvoří ikonu na ploše."""
    return json.dumps({
        "name": "Domácí Hub",
        "short_name": "Hub",
        "description": "Rodinný automatizační panel",
        "lang": "cs",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#101218",
        "theme_color": "#101218",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }, ensure_ascii=False)


_SERVICE_WORKER = """// Service worker Domácího Hubu – drží kopii stránky pro případ, že hub neběží.
const CACHE = 'hub-%%VERSION%%';
const SHELL = ['/', '/fonts/material-icons.ttf', '/icon-192.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  // API se nikdy neukládá – stav a akce musí vždy jít na hub.
  if (e.request.method !== 'GET' || url.origin !== location.origin
      || url.pathname.startsWith('/api/')) return;
  // Ostatní: nejdřív síť (ať je vidět aktuální verze), při výpadku uložená kopie.
  e.respondWith(
    fetch(e.request).then(r => {
      if (r.ok) {
        const copy = r.clone();
        caches.open(CACHE).then(c => c.put(e.request, copy));
      }
      return r;
    }).catch(() => caches.match(e.request, { ignoreSearch: true })
      .then(r => r || Response.error()))
  );
});
"""


def render_service_worker(version: str) -> str:
    return _SERVICE_WORKER.replace("%%VERSION%%", version)


def _css_vars(colors: dict) -> str:
    """Převede slovník barev na CSS proměnné: {'text_main': '#fff'} → '--text-main:#fff;'"""
    return "".join(f"--{k.replace('_', '-')}:{v};" for k, v in colors.items())


_TEMPLATE = """<!DOCTYPE html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#101218">
<meta name="color-scheme" content="dark light">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Hub">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<title>Domácí Hub</title>
<script>
// Uložený režim nastav ještě před vykreslením, ať stránka neproblikne.
(function () {
  try {
    var t = localStorage.getItem('hub-theme');
    if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t;
  } catch (e) {}
})();
</script>
<style>
:root { color-scheme: dark; %%DARK_VARS%% }
@media (prefers-color-scheme: light) {
  :root:not([data-theme="dark"]) { color-scheme: light; %%LIGHT_VARS%% }
}
:root[data-theme="light"] { color-scheme: light; %%LIGHT_VARS%% }

@font-face {
  font-family: "Material Icons";
  src: url("/fonts/material-icons.ttf") format("truetype");
  font-display: block;
}
.mi {
  font-family: "Material Icons";
  font-style: normal;
  font-weight: normal;
  font-size: 20px;
  line-height: 1;
  display: inline-block;
  flex: none;
}
* { margin: 0; padding: 0; box-sizing: border-box; }
html { background: var(--page); }
body {
  font-family: "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, Roboto, sans-serif;
  color: var(--text-main);
  min-height: 100vh;
  min-height: 100dvh;
  line-height: 1.45;
  -webkit-tap-highlight-color: transparent;
  /* Náhrada acrylicu: jemné barevné záře za sklem. */
  background:
    radial-gradient(60vmax 45vmax at 85% -5%, var(--glow-a), transparent 70%),
    radial-gradient(55vmax 45vmax at -10% 105%, var(--glow-b), transparent 70%),
    var(--page);
  background-attachment: fixed;
}
.app {
  max-width: 980px;
  margin: 0 auto;
  padding: calc(22px + env(safe-area-inset-top)) calc(16px + env(safe-area-inset-right))
           calc(28px + env(safe-area-inset-bottom)) calc(16px + env(safe-area-inset-left));
}

/* ── Sklo ─────────────────────────────────────────────── */
.glass {
  background:
    linear-gradient(180deg, var(--glass-top), var(--glass-bottom)),
    var(--glass-base);
  border: 1px solid var(--rim);
  box-shadow: inset 0 1px 0 var(--rim-hi), var(--shadow);
  -webkit-backdrop-filter: blur(22px) saturate(1.3);
  backdrop-filter: blur(22px) saturate(1.3);
}

/* ── Hlavička ─────────────────────────────────────────── */
header {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 20px;
}
.logo {
  width: 46px;
  height: 46px;
  border-radius: 50%;
  background: linear-gradient(180deg, #F7B45A, #E2952F);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.45), 0 4px 14px rgba(242,165,65,.30);
  color: #1A1A1A;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.greet { flex: 1; min-width: 0; }
.date {
  font-size: 11px;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: var(--text-sub);
}
h1 {
  font-family: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif;
  font-size: 24px;
  font-weight: 700;
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.clock {
  font-family: "Bahnschrift", "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif;
  font-size: 40px;
  font-weight: 300;
  line-height: 1;
  font-variant-numeric: tabular-nums;
  flex: none;
}

/* ── Karty ────────────────────────────────────────────── */
.grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 14px;
}
.card {
  border-radius: 26px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}
.card-head {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: var(--text-main);
}
.card-head .mi { color: var(--accent-ink); font-size: 18px; }
.card-head .note { margin-left: auto; font-size: 11px; color: var(--text-mute); }

.state { display: flex; align-items: center; gap: 14px; }
.state-icon {
  width: 52px;
  height: 52px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-sub);
  transition: color .2s;
}
.state-icon .mi { font-size: 26px; }
.state.on .state-icon { color: var(--accent-ink); }
.state-title {
  font-family: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif;
  font-size: 22px;
  font-weight: 700;
  line-height: 1.2;
}
.state-sub { font-size: 12px; color: var(--text-sub); }

/* ── Odpočet ──────────────────────────────────────────── */
.card.cd { padding: 0; gap: 0; overflow: hidden; }
.card.cd[hidden] { display: none; }
.cd-cover {
  position: relative;
  flex: 1;
  min-height: 190px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  padding: 16px 20px;
  color: #fff;
  /* Bez obrázku stejný tmavě červený přechod jako v aplikaci. */
  background: linear-gradient(135deg, #100818, #460c12 50%, #14060a);
  background-size: cover;
  background-position: 50% 50%;
}
.cd-cover::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(0,0,0,.05) 35%, rgba(0,0,0,.78));
}
.cd-cover > * { position: relative; z-index: 1; }
.cd-title {
  font-family: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif;
  font-size: 22px;
  font-weight: 700;
  line-height: 1.2;
  text-shadow: 0 1px 8px rgba(0,0,0,.5);
}
.cd-meta { font-size: 12px; color: rgba(255,255,255,.8); margin-top: 2px; }
.cd-body { padding: 14px 20px 18px; display: flex; flex-direction: column; gap: 10px; }
.cd-body .card-head { color: var(--text-sub); min-height: 32px; }
.cd-nav { margin-left: auto; display: flex; align-items: center; gap: 8px; font-size: 11px; color: var(--text-mute); }
.cd-nav[hidden] { display: none; }
.cd-nav button {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: inset 0 1px 0 var(--rim-hi);
  color: var(--text-main);
}
.cd-nav button .mi { font-size: 18px; color: inherit; }
.cd-nums { display: flex; align-items: flex-start; }
.cd-nums .cell { flex: 1; text-align: center; min-width: 0; }
.cd-nums .num {
  font-family: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif;
  font-size: 34px;
  font-weight: 600;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}
.cd-nums .unit { font-size: 11px; color: var(--text-mute); }
.cd-nums .sep { font-size: 30px; line-height: 1.25; color: var(--text-mute); }

/* ── Tlačítka (kapsle) ────────────────────────────────── */
button { font-family: inherit; color: inherit; cursor: pointer; }
.btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  min-height: 46px;
  padding: 0 22px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
  transition: transform .08s, filter .15s, background .15s;
}
.btn:hover {
  background: linear-gradient(180deg, var(--glass-top-hover), var(--glass-bottom-hover)), var(--glass-base);
}
.btn:active { transform: scale(.98); }
.btn.tint {
  background: linear-gradient(180deg, #F5B052, #E79A31);
  border-color: rgba(255,255,255,.25);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.45), 0 6px 18px rgba(242,165,65,.28);
  color: var(--on-accent);
}
.btn.tint:hover { filter: brightness(1.06); }
.btn.danger {
  background: linear-gradient(180deg, #f25c5c, #dc3b3b);
  border-color: rgba(255,255,255,.2);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.35), 0 6px 18px rgba(239,68,68,.28);
  color: #fff;
}
:focus-visible { outline: 2px solid var(--accent-ink); outline-offset: 2px; }

/* ── Dlaždice akcí ────────────────────────────────────── */
.tiles { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.tile {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 64px;
  padding: 10px 14px;
  border-radius: 22px;
  font-size: 13px;
  font-weight: 500;
  text-align: left;
  box-shadow: inset 0 1px 0 var(--rim-hi);
  transition: transform .08s, background .15s;
}
.tile:hover {
  background: linear-gradient(180deg, var(--glass-top-hover), var(--glass-bottom-hover)), var(--glass-base);
}
.tile:active { transform: scale(.98); }
.tile.on .ico { background: var(--accent); color: #1A1A1A; border-color: transparent; }
.tile .ico {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  background: var(--glass-top-hover);
  border: 1px solid var(--rim);
  color: var(--err);
}

/* ── Přepínač vzhledu ─────────────────────────────────── */
.seg {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 4px;
  padding: 4px;
  border-radius: 999px;
  box-shadow: inset 0 1px 0 var(--rim-hi);
}
.seg button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 38px;
  border: none;
  border-radius: 999px;
  background: transparent;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-sub);
  transition: background .15s, color .15s;
}
.seg button .mi { font-size: 17px; }
.seg button[aria-pressed="true"] {
  background: linear-gradient(180deg, #F5B052, #E79A31);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.45);
  color: var(--on-accent);
  font-weight: 600;
}
.hint { font-size: 12px; color: var(--text-sub); }

/* ── Instalace do telefonu ────────────────────────────── */
.install { margin-top: 14px; }
.install[hidden], .install [hidden] { display: none; }
.install ol { padding-left: 20px; display: flex; flex-direction: column; gap: 10px; }
.install li, .install p { font-size: 13px; color: var(--text-sub); }
.install li b, .install p b { color: var(--text-main); font-weight: 600; }
.install .actions { display: flex; flex-wrap: wrap; gap: 10px; }
a.btn { text-decoration: none; }

/* ── Stavový řádek ────────────────────────────────────── */
footer {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 8px;
  margin-top: 18px;
  padding: 0 6px;
  font-size: 11px;
  color: var(--text-mute);
}
footer .mi { font-size: 14px; }
footer #last-action { flex: 1; min-width: 180px; }
footer.offline, footer.offline .mi { color: var(--warn); }

/* ── Toast a potvrzení ────────────────────────────────── */
#toast {
  position: fixed;
  left: 50%;
  bottom: calc(22px + env(safe-area-inset-bottom));
  transform: translateX(-50%) translateY(90px);
  max-width: calc(100vw - 32px);
  border-radius: 999px;
  padding: 11px 20px;
  font-size: 13px;
  opacity: 0;
  transition: opacity .2s, transform .2s;
  pointer-events: none;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  z-index: 20;
}
#toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }

dialog {
  margin: auto;
  width: min(360px, calc(100vw - 32px));
  border-radius: 26px;
  padding: 22px;
  color: var(--text-main);
}
dialog::backdrop {
  background: var(--scrim);
  -webkit-backdrop-filter: blur(6px);
  backdrop-filter: blur(6px);
}
dialog h2 {
  font-family: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif;
  font-size: 18px;
  font-weight: 700;
  margin-bottom: 6px;
}
dialog p { font-size: 13px; color: var(--text-sub); margin-bottom: 18px; }
dialog .row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }

/* ── Telefon ──────────────────────────────────────────── */
@media (max-width: 420px) {
  .logo { width: 40px; height: 40px; }
  h1 { font-size: 20px; }
  .clock { font-size: 32px; }
  .card { padding: 18px; border-radius: 24px; }
  .cd-nums .num { font-size: 30px; }
  .cd-nums .sep { font-size: 26px; }
}
@media (max-width: 340px) {
  .tiles { grid-template-columns: 1fr; }
  .seg button .mi { display: none; }
}
/* Na telefonu na výšku dialog přisedne ke spodní hraně (na dosah palce). */
@media (max-width: 560px) {
  dialog { margin-bottom: calc(16px + env(safe-area-inset-bottom)); }
}

/* ── Širší obrazovka ──────────────────────────────────── */
@media (min-width: 720px) {
  .app { padding-top: 34px; padding-left: 28px; padding-right: 28px; }
  header { margin-bottom: 26px; }
  h1 { font-size: 28px; }
  .clock { font-size: 46px; }
  .grid { grid-template-columns: 1.25fr 1fr; gap: 18px; }
  .card.main { grid-row: span 2; justify-content: space-between; }
  .card { padding: 24px; }
  /* S odpočtem: odpočet vlevo přes celou výšku, ostatní karty vpravo. */
  .grid.has-cd { grid-template-columns: 1.15fr 1fr; }
  .grid.has-cd .card { grid-column: 2; }
  .grid.has-cd .card.main { grid-row: auto; }
  .grid.has-cd .card.cd { grid-column: 1; grid-row: 1 / span 3; }
  .btn { width: auto; align-self: flex-start; }
  .install { margin-top: 18px; }
  dialog .btn { width: 100%; }
}

@media (prefers-reduced-motion: reduce) {
  * { transition: none !important; }
}
</style>
</head>
<body>
<div class="app">

<header>
  <div class="logo"><span class="mi">&#xE88A;</span></div><!-- home -->
  <div class="greet">
    <div class="date" id="date">&nbsp;</div>
    <h1 id="greeting">Domácí Hub</h1>
  </div>
  <div class="clock" id="clock">--:--</div>
</header>

<main class="grid">

  <section class="card glass main">
    <div class="card-head">
      <span class="mi">&#xEF44;</span> Večerní rutina<!-- bedtime -->
    </div>
    <div class="state" id="sleep-state">
      <div class="state-icon glass"><span class="mi">&#xEF44;</span></div>
      <div>
        <div class="state-title" id="sleep-title">Načítám…</div>
        <div class="state-sub" id="sleep-sub">Zjišťuji stav hubu</div>
      </div>
    </div>
    <button class="btn glass tint" id="sleep-btn" onclick="toggleSleep()">Spustit večerní rutinu</button>
  </section>

  <section class="card glass cd" id="cd" hidden>
    <div class="cd-cover" id="cd-cover">
      <div class="cd-title" id="cd-title"></div>
      <div class="cd-meta" id="cd-meta"></div>
    </div>
    <div class="cd-body">
      <div class="card-head">
        <span class="mi">&#xE425;</span> Odpočet<!-- timer -->
        <div class="cd-nav" id="cd-nav" hidden>
          <button class="glass" onclick="cdStep(-1)" aria-label="Předchozí odpočet"><span class="mi">&#xE5CB;</span></button><!-- chevron_left -->
          <span id="cd-pos"></span>
          <button class="glass" onclick="cdStep(1)" aria-label="Další odpočet"><span class="mi">&#xE5CC;</span></button><!-- chevron_right -->
        </div>
      </div>
      <div class="cd-nums">
        <div class="cell"><div class="num" id="cd-days">--</div><div class="unit" id="cd-days-u">dní</div></div>
        <div class="sep">:</div>
        <div class="cell"><div class="num" id="cd-hours">--</div><div class="unit" id="cd-hours-u">hodin</div></div>
        <div class="sep">:</div>
        <div class="cell"><div class="num" id="cd-mins">--</div><div class="unit" id="cd-mins-u">minut</div></div>
        <div class="sep">:</div>
        <div class="cell"><div class="num" id="cd-secs">--</div><div class="unit" id="cd-secs-u">sekund</div></div>
      </div>
    </div>
  </section>

  <section class="card glass">
    <div class="card-head">
      <span class="mi">&#xE8B8;</span> Systém<!-- settings -->
    </div>
    <div class="tiles">
      <button class="tile glass" id="nap-tile" onclick="call('/api/nap', 'Hotovo')">
        <span class="ico"><span class="mi">&#xEF44;</span></span> <span id="nap-label">Spánek za 30 min</span><!-- bedtime -->
      </button>
      <button class="tile glass" id="mute-tile" onclick="call('/api/mute', 'Hotovo')">
        <span class="ico"><span class="mi">&#xE04F;</span></span> <span id="mute-label">Ztlumit zvuk</span><!-- volume_off -->
      </button>
      <button class="tile glass" onclick="confirmCall('/api/system/shutdown', 'PC se vypíná', 'Vypnout PC?', 'Počítač se okamžitě vypne.', 'Vypnout')">
        <span class="ico"><span class="mi">&#xE8AC;</span></span> Vypnout PC<!-- power_settings_new -->
      </button>
      <button class="tile glass" onclick="confirmCall('/api/system/restart', 'PC se restartuje', 'Restartovat PC?', 'Počítač se okamžitě restartuje.', 'Restartovat')">
        <span class="ico"><span class="mi">&#xF053;</span></span> Restartovat<!-- restart_alt -->
      </button>
    </div>
  </section>

  <section class="card glass">
    <div class="card-head">
      <span class="mi">&#xE3AB;</span> Vzhled<!-- brightness_6 -->
      <span class="note" id="theme-note"></span>
    </div>
    <div class="seg glass" role="group" aria-label="Barevný režim">
      <button data-theme-set="auto"><span class="mi">&#xE1AB;</span> Auto</button><!-- brightness_auto -->
      <button data-theme-set="light"><span class="mi">&#xE518;</span> Světlý</button><!-- light_mode -->
      <button data-theme-set="dark"><span class="mi">&#xE51C;</span> Tmavý</button><!-- dark_mode -->
    </div>
  </section>

</main>

<!-- Zobrazí se jen v prohlížeči (ne v nainstalované aplikaci) a jen když hub nabízí HTTPS. -->
<section class="card glass install" id="install" hidden>
  <div class="card-head">
    <span class="mi">&#xE1B1;</span> Aplikace v telefonu<!-- devices -->
  </div>

  <div id="install-http" hidden>
    <ol>
      <li><b>Stáhni certifikát hubu</b> a nainstaluj ho jako důvěryhodný.<br>
        Android: Nastavení → Zabezpečení → Další nastavení → Instalovat z úložiště → Certifikát CA.<br>
        iPhone: Nastavení → Profil stažen → Instalovat, potom Obecné → Informace →
        Nastavení důvěryhodnosti certifikátů a certifikát zapni.</li>
      <li><b>Otevři zabezpečenou verzi</b> a v nabídce prohlížeče zvol „Přidat na plochu“
        nebo „Nainstalovat aplikaci“.</li>
    </ol>
  </div>
  <p id="install-error" hidden></p>
  <p id="install-https" hidden>Zabezpečené připojení funguje. V nabídce prohlížeče zvol
    <b>„Přidat na plochu“</b> nebo <b>„Nainstalovat aplikaci“</b>.</p>

  <div class="actions">
    <a class="btn glass" id="install-cert" href="/hub-ca.crt" hidden>Stáhnout certifikát</a>
    <a class="btn glass tint" id="install-open" href="#" hidden>Otevřít zabezpečenou verzi</a>
    <button class="btn glass tint" id="install-now" hidden>Nainstalovat aplikaci</button>
  </div>
</section>

<footer id="footer">
  <span class="mi" id="status-icon">&#xE876;</span><!-- done -->
  <span id="last-action">Načítám stav…</span>
  <span id="api-info">%%API_URL%% · v%%VERSION%%</span>
</footer>

</div>

<div id="toast" class="glass" role="status"></div>

<dialog id="confirm" class="glass">
  <h2 id="confirm-title"></h2>
  <p id="confirm-text"></p>
  <div class="row">
    <button class="btn glass" id="confirm-no">Zrušit</button>
    <button class="btn glass danger" id="confirm-yes"></button>
  </div>
</dialog>

<script>
const $ = id => document.getElementById(id);

/* ── Barevný režim ────────────────────────────────────── */
const sysLight = window.matchMedia('(prefers-color-scheme: light)');

function savedTheme() {
  try {
    const t = localStorage.getItem('hub-theme');
    return (t === 'light' || t === 'dark') ? t : 'auto';
  } catch (e) { return 'auto'; }
}

function applyTheme(mode) {
  if (mode === 'auto') delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = mode;
  try {
    if (mode === 'auto') localStorage.removeItem('hub-theme');
    else localStorage.setItem('hub-theme', mode);
  } catch (e) {}
  syncTheme();
}

function syncTheme() {
  const mode = savedTheme();
  document.querySelectorAll('[data-theme-set]').forEach(b =>
    b.setAttribute('aria-pressed', b.dataset.themeSet === mode));
  const light = mode === 'light' || (mode === 'auto' && sysLight.matches);
  $('theme-note').textContent = mode === 'auto' ? 'podle zařízení · ' + (light ? 'světlý' : 'tmavý') : '';
  // Barva lišty prohlížeče na telefonu.
  document.querySelector('meta[name="theme-color"]').content =
    getComputedStyle(document.documentElement).getPropertyValue('--page').trim();
}

document.querySelectorAll('[data-theme-set]').forEach(b =>
  b.addEventListener('click', () => applyTheme(b.dataset.themeSet)));
sysLight.addEventListener('change', syncTheme);
syncTheme();

/* ── Hodiny a pozdrav ─────────────────────────────────── */
function tick() {
  const d = new Date();
  $('clock').textContent = d.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' });
  $('date').textContent = d.toLocaleDateString('cs-CZ', { weekday: 'long', day: 'numeric', month: 'long' });
  const h = d.getHours();
  $('greeting').textContent = h < 5 ? 'Dobrou noc' : h < 10 ? 'Dobré ráno'
    : h < 18 ? 'Dobrý den' : 'Dobrý večer';
}
tick();
setInterval(tick, 5000);

/* ── Toast ────────────────────────────────────────────── */
let toastTimer;
function toast(msg) {
  const t = $('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 2500);
}

/* ── API ──────────────────────────────────────────────── */
// Akce jdou jen přes POST s tokenem – cizí stránka je nespustí.
const HUB_TOKEN = '%%API_TOKEN%%';
async function call(path, okMsg) {
  try {
    const r = await fetch(path, {method: 'POST', headers: {'X-Hub-Token': HUB_TOKEN}});
    const j = await r.json();
    toast(j.ok ? okMsg : 'Chyba: ' + (j.error || 'neznámá'));
  } catch (e) {
    toast('Nelze se připojit k hubu');
  }
  setTimeout(refresh, 500);
}

function confirmCall(path, okMsg, title, text, yesLabel) {
  const dlg = $('confirm');
  if (!dlg.showModal) {           // starší prohlížeč bez <dialog>
    if (confirm(title)) call(path, okMsg);
    return;
  }
  $('confirm-title').textContent = title;
  $('confirm-text').textContent = text;
  $('confirm-yes').textContent = yesLabel;
  $('confirm-yes').onclick = () => { dlg.close(); call(path, okMsg); };
  $('confirm-no').onclick = () => dlg.close();
  dlg.showModal();
  $('confirm-no').focus();
}
// Klepnutí mimo dialog ho zavře.
$('confirm').addEventListener('click', e => { if (e.target === $('confirm')) $('confirm').close(); });

let sleepActive = false;
function toggleSleep() {
  if (sleepActive) call('/api/sleep/cancel', 'Večerní režim zrušen');
  else call('/api/sleep/start', 'Večerní režim spuštěn');
}

function showQuick(s) {
  const nap = s.nap_remaining;
  $('nap-tile').classList.toggle('on', nap != null);
  $('nap-label').textContent = nap == null ? 'Spánek za 30 min'
    : 'Uspání za ' + Math.floor(nap / 60) + ':' + String(nap % 60).padStart(2, '0');
  $('mute-tile').classList.toggle('on', !!s.muted);
  $('mute-label').textContent = s.muted ? 'Zvuk ztlumen' : 'Ztlumit zvuk';
}

function showSleep(active) {
  sleepActive = active;
  $('sleep-state').classList.toggle('on', active);
  $('sleep-title').textContent = active ? 'Aktivní' : 'Vypnuto';
  $('sleep-sub').textContent = active ? 'Večerní režim právě běží' : 'Večerní režim není spuštěný';
  const btn = $('sleep-btn');
  btn.textContent = active ? 'Zrušit večerní režim' : 'Spustit večerní rutinu';
  btn.classList.toggle('tint', !active);
}

/* ── Odpočet (správa je v aplikaci, web jen zobrazuje) ── */
const CD_UNITS = [['days', ['den', 'dny', 'dní'], 86400], ['hours', ['hodina', 'hodiny', 'hodin'], 3600],
                  ['mins', ['minuta', 'minuty', 'minut'], 60], ['secs', ['sekunda', 'sekundy', 'sekund'], 1]];
let cdList = [], cdIdx = 0, cdKey = '';

function setCountdowns(list) {
  const key = JSON.stringify(list);
  if (key === cdKey) return;
  cdKey = key;
  cdList = list;
  // Stejně jako na přehledu: nejbližší budoucí, jinak poslední.
  const next = cdList.findIndex(t => new Date(t.when) > new Date());
  cdIdx = next >= 0 ? next : Math.max(0, cdList.length - 1);
  cdShow();
}

function cdStep(delta) {
  if (!cdList.length) return;
  cdIdx = (cdIdx + delta + cdList.length) % cdList.length;
  cdShow();
}

function cdShow() {
  const t = cdList[cdIdx];
  $('cd').hidden = !t;
  document.querySelector('.grid').classList.toggle('has-cd', !!t);
  if (!t) return;
  const d = new Date(t.when);
  let meta = d.getDate() + '. ' + (d.getMonth() + 1) + '. ' + d.getFullYear() + ' · '
    + d.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' });
  if (t.venue) meta += ' · ' + t.venue;
  $('cd-title').textContent = t.title;
  $('cd-meta').textContent = meta;
  const cover = $('cd-cover');
  cover.style.backgroundImage = t.cover ? 'url("/covers/' + encodeURIComponent(t.cover) + '")' : '';
  const f = t.focus || [0.5, 0.5];
  cover.style.backgroundPosition = (f[0] * 100) + '% ' + (f[1] * 100) + '%';
  $('cd-nav').hidden = cdList.length < 2;
  $('cd-pos').textContent = (cdIdx + 1) + ' / ' + cdList.length;
  cdTick();
}

function cdTick() {
  const t = cdList[cdIdx];
  if (!t) return;
  let left = Math.max(0, Math.floor((new Date(t.when) - Date.now()) / 1000));
  for (const [key, forms, size] of CD_UNITS) {
    const v = Math.floor(left / size);
    left -= v * size;
    $('cd-' + key).textContent = key === 'days' ? v : String(v).padStart(2, '0');
    $('cd-' + key + '-u').textContent = v === 1 ? forms[0] : (v >= 2 && v <= 4) ? forms[1] : forms[2];
  }
}
setInterval(cdTick, 1000);

function showOnline(online) {
  $('footer').classList.toggle('offline', !online);
  $('status-icon').innerHTML = online ? '&#xE876;' : '&#xE002;';   // done / warning
}

async function refresh() {
  try {
    const r = await fetch('/api/status');
    const s = await r.json();
    showSleep(!!s.sleep_active);
    showQuick(s);
    showOnline(true);
    setCountdowns(s.countdowns || []);
    showInstall(s.https_url || '', s.https_error || '');
    $('last-action').textContent = s.last_action;
    $('api-info').textContent = s.api_url + ' · v' + s.version;
  } catch (e) {
    // Hub offline – ponech poslední stav, jen to dej najevo.
    showOnline(false);
    $('last-action').textContent = 'Hub neodpovídá';
    if ($('sleep-title').textContent === 'Načítám…') {
      $('sleep-title').textContent = 'Nedostupné';
      $('sleep-sub').textContent = 'Nelze se připojit k hubu';
    }
  }
}

refresh();
setInterval(refresh, 5000);

/* ── Instalace do telefonu ────────────────────────────── */
const standalone = window.matchMedia('(display-mode: standalone)').matches
  || navigator.standalone === true;
const secure = location.protocol === 'https:';
let installPrompt = null;

function showInstall(httpsUrl, httpsError) {
  // V nainstalované aplikaci není co nabízet; přes HTTP jen když hub HTTPS má,
  // nebo když se ho nepodařilo spustit (ať je vidět proč).
  const broken = !secure && !httpsUrl && !!httpsError;
  const show = !standalone && (secure || !!httpsUrl || broken);
  $('install').hidden = !show;
  if (!show) return;
  $('install-error').hidden = !broken;
  $('install-error').textContent = broken
    ? 'Instalace jako aplikace teď nejde – hub nespustil HTTPS: ' + httpsError : '';
  $('install-http').hidden = secure || broken;
  $('install-cert').hidden = secure || broken;
  $('install-open').hidden = secure || broken;
  $('install-https').hidden = !secure || !!installPrompt;
  $('install-now').hidden = !installPrompt;
  if (httpsUrl) $('install-open').href = httpsUrl;
}

// Chrome/Edge: nabídka instalace jedním tlačítkem (jen přes důvěryhodné HTTPS).
window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault();
  installPrompt = e;
  showInstall('');
});
$('install-now').addEventListener('click', async () => {
  if (!installPrompt) return;
  installPrompt.prompt();
  await installPrompt.userChoice;
  installPrompt = null;
  showInstall('');
});
window.addEventListener('appinstalled', () => { $('install').hidden = true; });

/* ── PWA ──────────────────────────────────────────────── */
// Service worker jde zaregistrovat jen přes HTTPS nebo na localhostu.
if ('serviceWorker' in navigator && window.isSecureContext) {
  navigator.serviceWorker.register('/sw.js').catch(() => {});
}
</script>

</body>
</html>
"""


def render_page(api_url: str, version: str, api_token: str = "") -> str:
    """Vrátí kompletní HTML stránku webového rozhraní."""
    return (_TEMPLATE
            .replace("%%DARK_VARS%%", _css_vars(COLORS_DARK) + _GLASS_DARK)
            .replace("%%LIGHT_VARS%%", _css_vars(_WEB_LIGHT) + _GLASS_LIGHT)
            .replace("%%API_URL%%", api_url)
            .replace("%%API_TOKEN%%", api_token)
            .replace("%%VERSION%%", version))
