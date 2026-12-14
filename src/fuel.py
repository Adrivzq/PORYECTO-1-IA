from __future__ import annotations

import json
import statistics
import threading
import time
import urllib.request
from datetime import datetime

from .config import CACHE_DIR, FUEL_L_PER_KM, FUEL_REFERENCE_PRICE, NON_FUEL_COST_PER_KM

FUEL_URL = "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/"
FUEL_CACHE_PATH = CACHE_DIR / "fuel_cache.json"
SOURCE = "Ministerio para la Transición Ecológica (precios de carburantes)"
REFRESH_AFTER_S = 6 * 3600
RETRY_AFTER_S = 600
TIMEOUT_S = 20

_lock = threading.Lock()
_state = {"price": None, "date": None, "fetched": 0.0, "failed": 0.0, "running": False}


def parse_price(payload: dict) -> float:
    # Median diesel (gasoleo A) price over every service station in Spain
    prices = []
    for station in payload.get("ListaEESSPrecio", []):
        raw = station.get("Precio Gasoleo A", "").replace(",", ".").strip()
        if raw:
            prices.append(float(raw))
    if not prices:
        raise ValueError("no diesel prices in the response")
    return statistics.median(prices)


def _load_cache() -> None:
    if _state["price"] is None and FUEL_CACHE_PATH.exists():
        try:
            data = json.loads(FUEL_CACHE_PATH.read_text(encoding="utf-8"))
            _state.update(price=data["price"], date=data["date"], fetched=data["fetched"])
        except (ValueError, KeyError, OSError):
            pass


def _download() -> None:
    try:
        request = urllib.request.Request(FUEL_URL, headers={"User-Agent": "school-route-planner/1.0", "Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            payload = json.load(response)
        price = parse_price(payload)
        date = str(payload.get("Fecha", ""))[:10] or datetime.now().strftime("%d/%m/%Y")
        with _lock:
            _state.update(price=price, date=date, fetched=time.time(), failed=0.0)
        FUEL_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FUEL_CACHE_PATH.write_text(json.dumps({"price": price, "date": date, "fetched": time.time()}), encoding="utf-8")
    except Exception:  # the public service is sometimes unavailable: keep the last known price
        with _lock:
            _state["failed"] = time.time()
    finally:
        _state["running"] = False


def refresh(background: bool = True) -> None:
    now = time.time()
    with _lock:
        if _state["running"] or now - _state["failed"] < RETRY_AFTER_S or now - _state["fetched"] < REFRESH_AFTER_S:
            return
        _state["running"] = True
    if background:
        threading.Thread(target=_download, daemon=True).start()
    else:
        _download()


def diesel_info() -> dict:
    with _lock:
        _load_cache()
    refresh()
    with _lock:
        price, date, fetched = _state["price"], _state["date"], _state["fetched"]
    fresh = price is not None and time.time() - fetched < 2 * REFRESH_AFTER_S
    return {
        "price": round(price if price is not None else FUEL_REFERENCE_PRICE, 3), "date": date, "live": bool(fresh),
        "source": SOURCE if price is not None else "Valor de referencia (sin conexión con el Ministerio)",
    }


def cost_per_km_auto() -> float:
    return round(NON_FUEL_COST_PER_KM + FUEL_L_PER_KM * diesel_info()["price"], 3)
