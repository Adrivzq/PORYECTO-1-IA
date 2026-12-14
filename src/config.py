from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path) -> None:
    # Minimal .env reader (KEY=VALUE lines); variables already set in the environment win
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv(BASE_DIR / ".env")
DATA_DIR = BASE_DIR / "data"
CLEAN_DIR = DATA_DIR / "clean"
RAW_SQL_PATH = DATA_DIR / "raw" / "BDIADelivery_MySQL.sql"
DB_PATH = Path(os.getenv("DB_PATH", CLEAN_DIR / "ia_delivery.db"))
# Writable folder for the road and fuel-price caches (set CACHE_DIR to a mounted volume when deploying)
CACHE_DIR = Path(os.getenv("CACHE_DIR", CLEAN_DIR))
MODELS_DIR = BASE_DIR / "models"
NEURAL_WEIGHTS_PATH = MODELS_DIR / "neural_policy.npz"
TRAINING_REPORT_PATH = MODELS_DIR / "training_report.json"
WEB_DIR = BASE_DIR / "web"

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

# Central plant: Mataro (Barcelona)
DEPOT_NAME = "IA DELIVERY SL - Mataro"
DEPOT_LAT = 41.5381
DEPOT_LON = 2.4445

# Straight-line to road distance correction (typical value for Spain)
ROAD_FACTOR = 1.25

# Thermal class of each product family (derived from the product name prefix)
THERMAL_CLASSES = ("ambient", "chilled", "frozen")
PRODUCT_FAMILY_CLASS = {
    "Yogur Natural": "chilled",
    "Leche Entera": "chilled",
    "Queso Semicurado": "chilled",
    "Fuet Extra": "ambient",
    "Jamon Cocido": "chilled",
    "Croquetas Congeladas": "frozen",
    "Tomate Triturado": "ambient",
    "Pizza Refrigerada": "chilled",
    "Gazpacho Fresco": "chilled",
    "Ensalada Preparada": "chilled",
}

# Running cost model: cost per km = non-fuel costs + fuel use x diesel price (typical orders of magnitude, adjustable)
FUEL_L_PER_KM = 0.32
NON_FUEL_COST_PER_KM = 0.67
FUEL_REFERENCE_PRICE = 1.50

# Share of the truck capacity assigned to each compartment (ambient, chilled, frozen)
COMPARTMENT_SHARES = (0.20, 0.70, 0.10)


@dataclass
class FleetParams:
    capacity_units: int = 24000
    cost_per_km: float = 1.15
    refrigerated_cost_factor: float = 1.25
    speed_kmh: float = 60.0
    service_hours: float = 0.75
    turnaround_hours: float = 2.0
    dispatch_hour: float = 6.0
    truck_price: float = 95000.0
    refrigerated_price_factor: float = 1.25
    refrigerated: bool = True
    freshness: float = 1.0
    expiry_mode: str = "jit"
    trip_fixed_km: float = 80.0
    compartment_shares: tuple | None = None  # None: derive the layout from the demand mix
