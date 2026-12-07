"""
Počasí pro Domácí Hub – Open-Meteo (bez API klíče).

Poskytuje předpověď na zítřek (pro kartu "Briefing na zítra") a hodinové
teploty přes noc 18:00-07:00 (pro graf "Teplota přes noc"). Síťové volání
běží v hub.py na pozadí ve vlákně – tenhle modul je čistě datový, žádné
vlákno ani UI tu není.
"""

import json
import os
from datetime import date, datetime, timedelta

import requests

API_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"

# Hodiny zítřka pro přehled ráno / poledne / odpoledne / večer.
TOMORROW_HOURS = (7, 12, 17, 21)

# WMO weather_code -> (český popis, klíč do theme.ICONS)
WEATHER_CODES = {
    0:  ("Jasno", "sun"),
    1:  ("Skoro jasno", "sun"),
    2:  ("Polojasno", "partly_cloudy"),
    3:  ("Zataženo", "cloud"),
    45: ("Mlha", "fog"),
    48: ("Namrzající mlha", "fog"),
    51: ("Slabé mrholení", "rain"),
    53: ("Mrholení", "rain"),
    55: ("Vydatné mrholení", "rain"),
    56: ("Mrznoucí mrholení", "rain"),
    57: ("Vydatné mrznoucí mrholení", "rain"),
    61: ("Slabý déšť", "rain"),
    63: ("Déšť", "rain"),
    65: ("Vydatný déšť", "rain"),
    66: ("Mrznoucí déšť", "rain"),
    67: ("Vydatný mrznoucí déšť", "rain"),
    71: ("Slabé sněžení", "snow"),
    73: ("Sněžení", "snow"),
    75: ("Vydatné sněžení", "snow"),
    77: ("Sněhové zrno", "snow"),
    80: ("Přeháňky", "rain"),
    81: ("Přeháňky", "rain"),
    82: ("Silné přeháňky", "rain"),
    85: ("Sněhové přeháňky", "snow"),
    86: ("Silné sněhové přeháňky", "snow"),
    95: ("Bouřka", "storm"),
    96: ("Bouřka s kroupami", "storm"),
    99: ("Bouřka se silnými kroupami", "storm"),
}


def describe_weather_code(code):
    return WEATHER_CODES.get(code, ("Počasí neznámé", "cloud"))


def geocode(name: str, timeout: int = 10):
    """Najde město přes Open-Meteo geocoding. Vrátí {name, label, lat, lon} nebo None."""
    r = requests.get(GEOCODE_URL, params={"name": name, "count": 1, "language": "cs",
                                          "format": "json"}, timeout=timeout)
    r.raise_for_status()
    results = r.json().get("results") or []
    if not results:
        return None
    p = results[0]
    parts = [p.get("name"), p.get("admin1"), p.get("country")]
    return {"name": p["name"], "label": ", ".join(x for x in parts if x),
            "lat": float(p["latitude"]), "lon": float(p["longitude"])}


def fetch_weather(lat: float, lon: float, timeout: int = 10) -> dict:
    """Stáhne předpověď z Open-Meteo. Vyhodí výjimku při chybě sítě –
    volající si při chybě ponechá poslední cache."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "timezone": "Europe/Prague",
        "forecast_days": 2,
        "hourly": "temperature_2m,precipitation_probability,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                 "wind_speed_10m_max,sunrise,weather_code",
    }
    r = requests.get(API_URL, params=params, timeout=timeout)
    r.raise_for_status()
    return _parse(r.json())


def _parse(raw: dict) -> dict:
    daily = raw["daily"]
    hourly = raw["hourly"]
    today = date.today()
    tomorrow = today + timedelta(days=1)

    daily_dates = [date.fromisoformat(d) for d in daily["time"]]
    idx = daily_dates.index(tomorrow) if tomorrow in daily_dates else min(1, len(daily_dates) - 1)

    code = daily["weather_code"][idx]
    desc, icon = describe_weather_code(code)
    sunrise = datetime.fromisoformat(daily["sunrise"][idx]).strftime("%H:%M")

    tomorrow_info = {
        "date": daily["time"][idx],
        "temp_max": daily["temperature_2m_max"][idx],
        "temp_min": daily["temperature_2m_min"][idx],
        "precip_prob_max": daily["precipitation_probability_max"][idx],
        "wind_max": daily["wind_speed_10m_max"][idx],
        "sunrise": sunrise,
        "weather_code": code,
        "description": desc,
        "icon": icon,
    }

    start = datetime.combine(today, datetime.min.time()).replace(hour=18)
    end = datetime.combine(tomorrow, datetime.min.time()).replace(hour=7)
    overnight = []
    for t_raw, temp in zip(hourly["time"], hourly["temperature_2m"]):
        t = datetime.fromisoformat(t_raw)
        if start <= t <= end:
            overnight.append({"time": t.strftime("%H:%M"), "hour": t.strftime("%H"), "temp": temp})

    tomorrow_hours = []
    for t_raw, temp, precip, code in zip(hourly["time"], hourly["temperature_2m"],
                                         hourly["precipitation_probability"],
                                         hourly["weather_code"]):
        t = datetime.fromisoformat(t_raw)
        if t.date() == tomorrow and t.hour in TOMORROW_HOURS:
            tomorrow_hours.append({"hour": t.strftime("%H"), "temp": temp, "precip": precip,
                                   "icon": describe_weather_code(code)[1]})

    return {
        "updated": datetime.now().strftime("%H:%M"),
        "tomorrow": tomorrow_info,
        "overnight": overnight,
        "tomorrow_hours": tomorrow_hours,
    }


def load_cache(path: str):
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return None


def save_cache(path: str, data: dict) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass
