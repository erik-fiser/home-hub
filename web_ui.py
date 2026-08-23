"""
Webové rozhraní pro Domácí Hub – stránka servírovaná přes API.

Vzhled vychází z desktopové aplikace: barvy se přebírají z theme.py
(COLORS_DARK / COLORS_LIGHT), takže změna barev v theme.py se projeví
i tady. Stránka se automaticky přepíná mezi tmavým a světlým režimem
podle nastavení telefonu (prefers-color-scheme).

Úpravy vzhledu: CSS je v bloku <style> níže, obsah stránky v <body>.
Tlačítka volají API přes fetch(), takže stránka zůstává otevřená
a výsledek se zobrazí jako oznámení dole (toast).

Ikony: Material Icons – hub servíruje fonts/MaterialIcons-Regular.ttf
na /fonts/material-icons.ttf, funguje tedy i bez internetu. Ikona se
vkládá jako <span class="mi">&#xE88A;</span> (kód glyfu). Názvy a kódy
ikon najdeš na https://fonts.google.com/icons
"""

from theme import COLORS_DARK, COLORS_LIGHT


def _css_vars(colors: dict) -> str:
    """Převede slovník barev na CSS proměnné: {'text_main': '#fff'} → '--text-main:#fff;'"""
    return "".join(f"--{k.replace('_', '-')}:{v};" for k, v in colors.items())


_TEMPLATE = """<!DOCTYPE html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#14151a">
<title>Domácí Hub</title>
<style>
:root { %%DARK_VARS%% }
@media (prefers-color-scheme: light) {
  :root { %%LIGHT_VARS%% }
}
@font-face {
  font-family: "Material Icons";
  src: url("/fonts/material-icons.ttf") format("truetype");
  font-display: block;
}
.mi {
  font-family: "Material Icons";
  font-style: normal;
  font-weight: normal;
  font-size: 1.25em;
  line-height: 1;
  display: inline-block;
  vertical-align: -0.22em;
}
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--text-main);
  max-width: 440px;
  margin: 0 auto;
  padding: 0 16px 32px;
  line-height: 1.5;
}
header {
  background: var(--bg);
  margin: 0 -16px;
  padding: 26px 16px 18px;
  text-align: center;
  border-bottom: 1px solid var(--divider);
}
header .chip {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--accent);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  vertical-align: middle;
  margin-right: 4px;
}
header .chip .mi { color: #fff; font-size: 1.05em; }
header h1 { font-size: 20px; font-weight: 700; display: inline-flex; align-items: center; gap: 8px; justify-content: center; }
header p  { font-size: 12px; color: var(--text-sub); margin-top: 6px; }

h2 {
  font-size: 12px;
  font-weight: 700;
  margin: 26px 0 10px;
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--text-main);
}
h2 .mi { color: var(--accent); font-size: 1.15em; }
.card {
  background: var(--surface);
  border-radius: 16px;
  padding: 16px;
}
@media (prefers-color-scheme: light) {
  .card { box-shadow: 0 1px 2px rgba(15,23,42,.06), 0 1px 8px rgba(15,23,42,.05); }
}
button {
  display: block;
  width: 100%;
  padding: 14px;
  margin-bottom: 8px;
  font-size: 14px;
  font-weight: 600;
  font-family: inherit;
  color: #ffffff;
  background: var(--accent);
  border: none;
  border-radius: 12px;
  cursor: pointer;
  transition: background .15s, transform .05s;
}
button:hover  { background: var(--accent-hover); }
button:active { transform: scale(.98); }
button.secondary {
  background: var(--surface-alt);
  color: var(--text-main);
}
button.secondary:hover { background: var(--divider); }
button.danger { background: var(--err); }
button:last-child { margin-bottom: 0; }

.status-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  padding: 4px 0;
}
.status-row .label { color: var(--text-sub); }
.badge {
  font-size: 12px;
  font-weight: 600;
  padding: 1px 10px;
  border-radius: 99px;
  background: var(--surface-alt);
  color: var(--text-sub);
}
.badge.on { background: var(--ok); color: #fff; }
#last-action {
  font-size: 12px;
  color: var(--text-sub);
  border-top: 1px solid var(--divider);
  margin-top: 6px;
  padding-top: 8px;
}
footer {
  margin-top: 24px;
  text-align: center;
  font-size: 11px;
  color: var(--text-mute);
}
#toast {
  position: fixed;
  left: 50%;
  bottom: 24px;
  transform: translateX(-50%) translateY(80px);
  background: var(--surface);
  color: var(--text-main);
  border: 1px solid var(--divider);
  border-radius: 12px;
  padding: 10px 18px;
  font-size: 13px;
  box-shadow: 0 4px 16px rgba(0,0,0,.35);
  opacity: 0;
  transition: opacity .2s, transform .2s;
  pointer-events: none;
  white-space: nowrap;
}
#toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
</style>
</head>
<body>

<header>
  <h1><span class="chip"><span class="mi">&#xE88A;</span></span> Domácí Hub</h1><!-- home -->
  <p>Rodinný automatizační panel</p>
</header>

<h2><span class="mi">&#xE876;</span> Stav</h2><!-- done -->
<div class="card">
  <div class="status-row">
    <span class="label">Večerní režim</span>
    <span class="badge" id="sleep-badge">–</span>
  </div>
  <div id="last-action">Načítám stav…</div>
</div>

<h2><span class="mi">&#xEF44;</span> Večerní rutina</h2><!-- bedtime -->
<div class="card">
  <button onclick="call('/api/sleep/start', 'Večerní režim spuštěn')"><span class="mi">&#xEF44;</span> Spustit večerní režim</button><!-- bedtime -->
  <button class="secondary" onclick="call('/api/sleep/cancel', 'Večerní režim zrušen')"><span class="mi">&#xE14B;</span> Zrušit večerní režim</button><!-- block -->
</div>

<h2><span class="mi">&#xE8B8;</span> Systém</h2><!-- settings -->
<div class="card">
  <button class="danger" onclick="confirmCall('/api/system/shutdown', 'PC se vypíná', 'Opravdu vypnout PC?')"><span class="mi">&#xE8AC;</span> Vypnout PC</button><!-- power_settings_new -->
  <button class="danger" onclick="confirmCall('/api/system/restart', 'PC se restartuje', 'Opravdu restartovat PC?')"><span class="mi">&#xF053;</span> Restartovat PC</button><!-- restart_alt -->
</div>

<footer id="footer">%%API_URL%% · v%%VERSION%%</footer>
<div id="toast"></div>

<script>
let toastTimer;
function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 2500);
}

async function call(path, okMsg) {
  try {
    const r = await fetch(path);
    const j = await r.json();
    toast(j.ok ? okMsg : 'Chyba: ' + (j.error || 'neznámá'));
  } catch (e) {
    toast('Nelze se připojit k hubu');
  }
  setTimeout(refresh, 500);
}

function confirmCall(path, okMsg, question) {
  if (confirm(question)) call(path, okMsg);
}

async function refresh() {
  try {
    const r = await fetch('/api/status');
    const s = await r.json();
    const badge = document.getElementById('sleep-badge');
    badge.textContent = s.sleep_active ? 'Aktivní' : 'Vypnuto';
    badge.className = 'badge' + (s.sleep_active ? ' on' : '');
    document.getElementById('last-action').textContent = s.last_action;
    document.getElementById('footer').textContent = s.api_url + ' · v' + s.version;
  } catch (e) { /* hub offline – ponech poslední stav */ }
}

refresh();
setInterval(refresh, 5000);
</script>

</body>
</html>
"""


def render_page(api_url: str, version: str) -> str:
    """Vrátí kompletní HTML stránku webového rozhraní."""
    return (_TEMPLATE
            .replace("%%DARK_VARS%%", _css_vars(COLORS_DARK))
            .replace("%%LIGHT_VARS%%", _css_vars(COLORS_LIGHT))
            .replace("%%API_URL%%", api_url)
            .replace("%%VERSION%%", version))
