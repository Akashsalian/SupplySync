"""Explicit-search geocoding with a local Karnataka cache; never GPS tracking."""
import json
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

_last_request = 0.0
_cache = {
    "bengaluru": (12.9716, 77.5946, "Bengaluru"), "bangalore": (12.9716, 77.5946, "Bengaluru"),
    "mysuru": (12.2958, 76.6394, "Mysuru"), "mysore": (12.2958, 76.6394, "Mysuru"),
    "ramanagara": (12.7211, 77.2811, "Ramanagara"), "ramanagaram": (12.7211, 77.2811, "Ramanagara"),
    "mandya": (12.5239, 76.8950, "Mandya"), "hassan": (13.0072, 76.0962, "Hassan"),
    "mangaluru": (12.9141, 74.8560, "Mangaluru"), "mangalore": (12.9141, 74.8560, "Mangaluru"),
    "puttur": (12.7640, 75.2010, "Puttur"), "sullia": (12.5610, 75.3860, "Sullia"),
    "tumakuru": (13.3409, 77.1010, "Tumakuru"), "tumkur": (13.3409, 77.1010, "Tumakuru"),
    "nelamangala": (13.1007, 77.3936, "Nelamangala"), "dabaspet": (13.2302, 77.2526, "Dabaspet"),
    "sira": (13.7448, 76.8990, "Sira"), "gubbi": (13.3122, 76.9410, "Gubbi"),
    "channarayapatna": (12.9060, 76.3910, "Channarayapatna"), "sakleshpur": (12.8931, 75.7250, "Sakleshpur"),
    "hubballi": (15.3647, 75.1240, "Hubballi"), "hubli": (15.3647, 75.1240, "Hubballi"),
    "bidadi": (12.7966, 77.3860, "Bidadi"),
}

def _key(value: str) -> str: return " ".join(value.lower().split())

def search_locations(query: str) -> list[dict]:
    global _last_request
    normalized = _key(query)
    matches = [{"display_name": name, "latitude": lat, "longitude": lon, "source": "local_cache"} for alias, (lat, lon, name) in _cache.items() if normalized in alias or alias in normalized]
    unique = {row["display_name"]: row for row in matches}
    if unique:
        return list(unique.values())
    # Nominatim is only used for an explicit user-submitted search, never autocomplete.
    if time.monotonic() - _last_request < 1:
        return []
    _last_request = time.monotonic()
    try:
        params = urlencode({"q": query, "format": "jsonv2", "limit": 5, "addressdetails": 1})
        request = Request(f"https://nominatim.openstreetmap.org/search?{params}", headers={"User-Agent": "SupplySync-Hackathon/1.0 (local demonstration)"})
        with urlopen(request, timeout=5) as response:
            data = json.loads(response.read().decode())
        return [{"display_name": row["display_name"], "latitude": float(row["lat"]), "longitude": float(row["lon"]), "source": "nominatim"} for row in data]
    except Exception:
        return []

def resolve_location(query: str) -> dict | None:
    results = search_locations(query)
    return results[0] if len(results) == 1 else None
