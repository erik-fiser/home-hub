# 🏠 Domácí Hub – Instalační průvodce

---

## Co budeš potřebovat

- ✅ Python (už máš)
- GitHub účet (zdarma na github.com)
- Rainmeter (zdarma na rainmeter.net) – pokud chceš widget na ploše
- Dimmer (tvoje stávající aplikace)

---

## Krok 1 – Nainstaluj Python knihovny

Otevři příkazový řádek (Win + R → napsat `cmd` → Enter), přejdi do složky
s projektem a napiš:

```
pip install -r requirements.txt
```

Nainstaluje to hlavně PySide6-Essentials + PySideSix-Frameless-Window (nové skleněné
rozhraní s akrylovým efektem) a requests (počasí). Zbytek – customtkinter,
pystray, pillow, pywinstyles – potřebuje jen záložní starší rozhraní.

> Když na to zapomeneš, nevadí: `hub.py` při prvním spuštění chybějící
> knihovny doinstaluje sám (ukáže okénko „Instaluji nové rozhraní…“).

---

## Krok 2 – Vytvoř GitHub repozitář

1. Jdi na **github.com**, přihlas se (nebo si vytvoř účet – zdarma)
2. Klikni na **New repository** (zelené tlačítko vpravo nahoře)
3. Název: `domaci-hub`
4. Nastav na **Public**
5. Klikni **Create repository**

---

## Krok 3 – Nastav adresu repozitáře

Adresa GitHubu, ze které se stahují aktualizace, je na dvou místech:

- `core.py` – řádky `GITHUB_USER` a `GITHUB_REPO`
- `hub.py` – řádek `RAW_URL` (spouštěč potřebuje adresu ještě před tím,
  než má k dispozici `core.py`)

```python
GITHUB_USER   = "tvoje-jmeno"   # ← tvoje GitHub uživatelské jméno
GITHUB_REPO   = "domaci-hub"    # ← název repozitáře (pokud jsi ho nepřejmenoval)
```

Uložit a zavřít.

---

## Krok 4 – Nahraj soubory na GitHub

1. Otevři svůj nový repozitář na GitHubu
2. Klikni **uploading an existing file**
3. Přetáhni všechny soubory projektu (viz **Struktura souborů** na konci),
   včetně složky `fonts`
4. Klikni **Commit changes**

---

## Krok 5 – Spusť hub poprvé

1. Ulož celou složku projektu někam trvalého – např. `C:\Tools\`
2. Otevři příkazový řádek, přejdi do složky:
   ```
   cd C:\Tools
   python hub.py
   ```
3. Případně dvakrát klikni na `spustit.vbs` (spustí hub bez černého okna)

**Při prvním spuštění:**
- Jdi do sekce **Večerní rutina**
- Nastav cestu k **Dimmer.exe** (📂) a klikni **Uložit cestu**

---

## Přehled rozhraní

Hub má pět stránek – ikony v úzkém postranním panelu vlevo (název se
ukáže po najetí myší):

- **Přehled** – zítřejší počasí (ráno / poledne / odpoledne / večer),
  náhled zítřka v kalendáři, křivka teploty přes noc, rychlé akce
  (spánek za 30 min, ztlumení zvuku)
- **Večerní rutina** – časovač vypnutí PC + cesta k Dimmer.exe
- **Počasí** – zítřejší předpověď s ruční aktualizací a graf
- **Rainmeter** – stav a odkaz na složku se skinem
- **Nastavení** – API pro telefon, autostart, skrytí do lišty, aktualizace

Počasí (Open-Meteo, bez API klíče) je přednastavené na Prahu – vlastní město nastavíš v Nastavení → Počasí. Oslovení v pozdravu nastavíš v `hub_config.json` klíčem `"user_name"` (např. `"Jano"`).
Změnit souřadnice jde přímo v `hub_config.json` (klíče `weather_lat`,
`weather_lon`, `weather_city`).

Kdyby se nové rozhraní nepodařilo spustit (např. bez internetu při
prvním startu), spustí se automaticky starší rozhraní (`hub_legacy.py`).

---

## Krok 6 – Rainmeter widget (volitelné)

1. Stáhni a nainstaluj **Rainmeter** z rainmeter.net (pokud ho ještě nemáš)
2. Vytvoř složku: `Dokumenty\Rainmeter\Skins\DomacíHub\`
3. Zkopíruj `DomacíHub.ini` do té složky a `fonts\MaterialIcons-Regular.ttf`
   do podsložky `@Resources\Fonts\`
4. Pozadí kreslí plugin **FrostedGlass** – nainstaluje ho skin SystemFetch.
5. Widget ukazuje nejbližší událost z Odpočtů a odpočet do vypnutí – obojí
   mu zapisuje hub (do `@Resources\Event.inc` a `Timer.inc`). Tlačítka
   ovládají hub přes API, takže hub musí běžet se zapnutým API (port 8765).
6. Při úpravě `DomacíHub.ini` ho ukládej v kódování **UTF-16 LE**,
   jinak Rainmeter rozbije diakritiku.
7. Rainmeter → pravé kliknutí na ikonu v systray → Manage → Skins → DomacíHub → **Load**
8. Widget přetáhni na místo kde ho chceš mít

---

## Krok 7 – Pravé kliknutí na ploše

1. Otevři `hub_context_menu.reg` v **Notepad**
2. Nahraď `C:\\Tools\\home-hub` skutečnou složkou s hubem
   > ⚠️ Lomítka musí být **zdvojená**: `C:\\Users\\Jan\\home-hub`
   > Položka spouští `spustit.vbs` (bez konzole). Když hub už běží, jen ukáže okno.
3. Ulož soubor
4. Dvakrát klikni → **Ano** → **OK**
5. Pravé kliknutí na ploše → **Domácí Hub** ✓

**Odinstalace:** dvakrát klikni na `hub_context_menu_uninstall.reg`

---

## Krok 8 – Druhé (a další) zařízení

Na každém dalším PC stačí:

1. Stáhni celý repozitář z GitHubu (zelené tlačítko **Code → Download ZIP**)
   a rozbal ho např. do `C:\Tools\`
2. `pip install -r requirements.txt` (nebo to nech na `hub.py`, viz krok 1)
3. Spusť `hub.py` – při startu se **samo zkontroluje a případně aktualizuje**
4. Nastav lokální cestu k Dimmer.exe v Nastavení
5. Volitelně: Rainmeter widget + pravé kliknutí (kroky 6–7)

> `hub_config.json` a `weather_cache.json` se **nikdy
> nesdílí přes GitHub** – každé zařízení má vlastní nastavení a lokální data
> (různé cesty, souřadnice počasí, rozpracovaný checklist atd.)

---

## Jak funguje automatická aktualizace

Při každém spuštění hub udělá toto:

```
1. Stáhne version.txt z GitHubu (za max. 5 sekund)
2. Porovná s aktuální verzí (VERSION v core.py)
3a. Stejná nebo starší verze na GitHubu → nic se neděje
3b. Novější verze → stáhne všechny soubory (seznam UPDATE_FILES v core.py),
    teprve pak je najednou nahradí → restartuje se
4. Po restartu hub.py doplní chybějící soubory a knihovny
```

Starší instalace (do verze 2.3.0) se aktualizují stejně: stáhnou nový
`hub.py`, ten si při dalším startu dotáhne zbytek nové verze a nainstaluje
PySide6.

Žena nemusí nic dělat. Pokud není internet, spustí se normálně bez chyby.

---

## Jak vydat novou verzi (pro tebe)

Když přidáš nové tlačítko nebo opravíš chybu:

1. Uprav aplikaci – rozhraní je v `hub_qt.py`, logika v `core.py`
2. Zvyš číslo verze v `core.py`:
   ```python
   VERSION = "2.4.1"   # nebo 2.5.0 pro větší změnu
   ```
3. Totéž číslo dej do `version.txt`:
   ```
   2.4.1
   ```
4. Nahraj změněné soubory na GitHub (Commit changes). Když přidáš nový
   soubor, připiš ho do `UPDATE_FILES` v `core.py`, jinak ho ostatní
   zařízení nestáhnou.
5. Při příštím spuštění na jakémkoli zařízení se hub sám aktualizuje

---

## Struktura souborů

```
C:\Tools\
├── hub.py                     ← spouštěč (spouštěj tenhle)
├── hub_qt.py                  ← aplikace (skleněné rozhraní)
├── core.py                    ← logika bez UI (nastavení, akce, API, update)
├── hub_legacy.py              ← záložní starší rozhraní
├── theme.py, autostart.py, web_ui.py, weather_service.py
├── tray.py                    ← jen pro záložní rozhraní
├── fonts\MaterialIcons-Regular.ttf
├── spustit.vbs                ← spuštění bez černého okna
├── hub_config.json            ← lokální nastavení (vytvoří se automaticky)
└── weather_cache.json         ← poslední stažené počasí (automaticky)

Dokumenty\Rainmeter\Skins\DomacíHub\
└── DomacíHub.ini         ← Rainmeter widget

GitHub repozitář (home-hub):
├── hub.py, hub_qt.py, core.py, hub_legacy.py
├── theme.py, tray.py, autostart.py, web_ui.py
├── weather_service.py, palette.py, spustit.vbs
├── fonts\MaterialIcons-Regular.ttf
├── version.txt, requirements.txt
├── .gitignore
├── DomacíHub.ini
├── hub_context_menu.reg
├── hub_context_menu_uninstall.reg
└── INSTALACE.md
```

---

*Verze průvodce: 1.0.0*
