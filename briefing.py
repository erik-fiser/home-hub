"""
Checklist "Ráno připravit" pro kartu Briefing na zítra.

Checklist se vztahuje vždy k nejbližšímu ránu a v poledne se posune na
další den (nezaškrtnutý, čerstvě vygenerovaný z výchozích položek).
Při nočních mrazech se automaticky přidá položka škrabky na okna.
"""

import json
import os
from datetime import date, datetime, time as dtime, timedelta

FROST_ITEM_ID = "auto-frost"
FROST_TEXT = "Škrabka na okna – ráno mráz"


def _target_morning(now: datetime) -> date:
    """Ráno, ke kterému se checklist aktuálně vztahuje – dnešek do poledne, pak zítřek."""
    today = now.date()
    return today if now.time() < dtime(12, 0) else today + timedelta(days=1)


def load_state(path: str) -> dict:
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def save_state(path: str, state: dict) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def ensure_fresh(state: dict, default_items, now: datetime) -> dict:
    """Pokud se cyklus (ráno, ke kterému se checklist vztahuje) změnil,
    vrátí nový nezaškrtnutý seznam z výchozích položek; jinak stav beze změny."""
    target = _target_morning(now).isoformat()
    if state.get("target_morning") == target and state.get("items"):
        return state
    items = [
        {"id": f"item-{i}", "text": text, "checked": False, "auto": False}
        for i, text in enumerate(default_items)
    ]
    return {"target_morning": target, "items": items}


def apply_frost_item(state: dict, overnight_min_c) -> dict:
    """Přidá/odebere automatickou položku škrabky podle nočního minima,
    beze změny zaškrtnutí ostatních (ani jí samotné, pokud už existuje)."""
    items = state.get("items", [])
    existing = next((it for it in items if it["id"] == FROST_ITEM_ID), None)
    frost_needed = overnight_min_c is not None and overnight_min_c < 0
    if frost_needed and existing is None:
        items.insert(0, {"id": FROST_ITEM_ID, "text": FROST_TEXT, "checked": False, "auto": True})
    elif not frost_needed and existing is not None:
        items.remove(existing)
    state["items"] = items
    return state


def toggle_item(state: dict, item_id: str) -> dict:
    for it in state.get("items", []):
        if it["id"] == item_id:
            it["checked"] = not it["checked"]
            break
    return state
