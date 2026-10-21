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

Nainstaluje to customtkinter (UI), psutil, pystray + pillow (tray ikona),
requests (počasí) a pywinstyles (akrylový efekt okna na Windows 11 –
na Windows 10 se bez něj hub spustí normálně, jen bez efektu).

---

## Krok 2 – Vytvoř GitHub repozitář

1. Jdi na **github.com**, přihlas se (nebo si vytvoř účet – zdarma)
2. Klikni na **New repository** (zelené tlačítko vpravo nahoře)
3. Název: `domaci-hub`
4. Nastav na **Public**
5. Klikni **Create repository**

---

## Krok 3 – Nastav hub.py

Otevři `hub.py` v Notepad a na řádcích 16–17 vyplň:

```python
GITHUB_USER   = "tvoje-jmeno"   # ← tvoje GitHub uživatelské jméno
GITHUB_REPO   = "domaci-hub"    # ← název repozitáře (pokud jsi ho nepřejmenoval)
```

Uložit a zavřít.

---

## Krok 4 – Nahraj soubory na GitHub

1. Otevři svůj nový repozitář na GitHubu
2. Klikni **uploading an existing file**
3. Přetáhni tyto soubory:
   - `hub.py`
   - `version.txt`
   - `.gitignore`
   - `DomacíHub.ini`
   - `hub_context_menu.reg`
   - `hub_context_menu_uninstall.reg`
4. Klikni **Commit changes**

---

## Krok 5 – Spusť hub poprvé

1. Ulož `hub.py` někam trvalého – např. `C:\Tools\hub.py`
2. Otevři příkazový řádek, přejdi do složky:
   ```
   cd C:\Tools
   python hub.py
   ```
3. Případně dvakrát klikni na `hub.py` přímo

**Při prvním spuštění:**
- Jdi do sekce **Večerní rutina**
- Nastav cestu k **Dimmer.exe** (📂) a klikni **Uložit cestu**

---

## Přehled rozhraní

Hub je teď rozdělený do pěti stránek (postranní panel vlevo):

- **Přehled** – briefing na zítra (počasí, checklist na ráno), graf
  teploty přes noc, rychlé akce (spánek za 30 min, ztlumení zvuku)
- **Večerní rutina** – časovač vypnutí PC + cesta k Dimmer.exe
- **Počasí** – podrobnější výhled pro nastavené město
- **Rainmeter** – stav a odkaz na složku se skinem
- **Nastavení** – API pro telefon, autostart, skrytí do tray

Počasí (Open-Meteo, bez API klíče) je přednastavené na Dambořice.
Změnit souřadnice nebo položky ranního checklistu jde přímo v
`hub_config.json` (klíče `weather_lat`, `weather_lon`, `weather_city`,
`briefing_checklist_items`).

---

## Krok 6 – Rainmeter widget (volitelné)

1. Stáhni a nainstaluj **Rainmeter** z rainmeter.net (pokud ho ještě nemáš)
2. Vytvoř složku: `Dokumenty\Rainmeter\Skins\DomacíHub\`
3. Zkopíruj `DomacíHub.ini` do té složky
4. Otevři `DomacíHub.ini` v Notepad a nastav cesty:
   ```ini
   DimmerPath=C:\...cesta k Dimmer.exe...
   HubExePath=C:\Tools\hub.py
   SleepSeconds=5400             ← 90 minut = 5400 sekund
   ```
5. Rainmeter → pravé kliknutí na ikonu v systray → Manage → Skins → DomacíHub → **Load**
6. Widget přetáhni na místo kde ho chceš mít

---

## Krok 7 – Pravé kliknutí na ploše

1. Otevři `hub_context_menu.reg` v **Notepad**
2. Na dvou místech nahraď `C:\\Tools\\hub.exe` skutečnou cestou
   > ⚠️ Lomítka musí být **zdvojená**: `C:\\Users\\Erik\\hub.py`
   > Pro spuštění .py souboru jako příkaz použij:
   > `"pythonw.exe" "C:\\Tools\\hub.py"` (pythonw = spustí bez konzole)
3. Ulož soubor
4. Dvakrát klikni → **Ano** → **OK**
5. Pravé kliknutí na ploše → **Domácí Hub** ✓

**Odinstalace:** dvakrát klikni na `hub_context_menu_uninstall.reg`

---

## Krok 8 – Druhé (a další) zařízení

Na každém dalším PC stačí:

1. `pip install customtkinter`
2. Stáhni `hub.py` ze svého GitHubu (nebo přímý odkaz):
   ```
   https://raw.githubusercontent.com/TVOJE-JMENO/domaci-hub/main/hub.py
   ```
3. Spusť `hub.py` – při startu se **samo zkontroluje a případně aktualizuje**
4. Nastav lokální cestu k Dimmer.exe v Nastavení
5. Volitelně: Rainmeter widget + pravé kliknutí (kroky 6–7)

> `hub_config.json`, `weather_cache.json` a `briefing_state.json` se **nikdy
> nesdílí přes GitHub** – každé zařízení má vlastní nastavení a lokální data
> (různé cesty, souřadnice počasí, rozpracovaný checklist atd.)

---

## Jak funguje automatická aktualizace

Při každém spuštění hub.py udělá toto:

```
1. Stáhne version.txt z GitHubu (za max. 5 sekund)
2. Porovná s aktuální verzí (VERSION v hub.py)
3a. Stejná verze → spustí se normálně, nic se neděje
3b. Nová verze → stáhne nový hub.py → nahradí starý → restartuje se
```

Žena nemusí nic dělat. Pokud není internet, spustí se normálně bez chyby.

---

## Jak vydat novou verzi (pro tebe)

Když přidáš nové tlačítko nebo opravíš chybu:

1. Uprav `hub.py` (přidej tlačítko, oprav co potřebuješ)
2. Zvyš číslo verze v `hub.py`:
   ```python
   VERSION = "1.0.1"   # nebo 1.1.0 pro větší změnu
   ```
3. Totéž číslo dej do `version.txt`:
   ```
   1.0.1
   ```
4. Nahraj oba soubory na GitHub (Commit changes)
5. Při příštím spuštění na jakémkoli zařízení se hub sám aktualizuje

---

## Struktura souborů

```
C:\Tools\
├── hub.py                     ← hlavní aplikace
├── theme.py, tray.py, autostart.py, web_ui.py
├── weather_service.py, briefing.py
├── hub_config.json            ← lokální nastavení (vytvoří se automaticky)
├── weather_cache.json         ← poslední stažené počasí (automaticky)
└── briefing_state.json        ← stav ranního checklistu (automaticky)

Dokumenty\Rainmeter\Skins\DomacíHub\
└── DomacíHub.ini         ← Rainmeter widget

GitHub repozitář (home-hub):
├── hub.py, theme.py, tray.py, autostart.py, web_ui.py
├── weather_service.py, briefing.py
├── version.txt, requirements.txt
├── .gitignore
├── DomacíHub.ini
├── hub_context_menu.reg
├── hub_context_menu_uninstall.reg
└── INSTALACE.md
```

---

*Verze průvodce: 1.0.0*
