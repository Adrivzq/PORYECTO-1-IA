import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import FleetParams  # noqa: E402
from src.instance import build_instance  # noqa: E402
from src.repository import select_orders  # noqa: E402


def order_row(order_id, lat, lon, units=3000, day=0, fab=3, shelf=7, literal=10, **extra):
    row = {
        "order_id": order_id, "order_date": pd.Timestamp("2026-11-25") + pd.Timedelta(days=day), "client_id": 1,
        "dest_id": order_id, "dest_name": f"Destino {order_id}", "lat": lat, "lon": lon, "province": "Test",
        "is_capital": 0, "units": units, "n_lines": 100, "value": units * 10.0, "ambient": units * 0.2,
        "chilled": units * 0.7, "frozen": units * 0.1, "max_fab": fab, "min_shelf": shelf,
        "min_expiry_literal": literal,
    }
    row.update(extra)
    return row


@pytest.fixture
def tiny_orders():
    return pd.DataFrame([
        order_row(1, 40.4168, -3.7038),
        order_row(2, 41.6488, -0.8891),
        order_row(3, 37.3891, -5.9845),
        order_row(4, 37.1773, -3.5986),
    ])


@pytest.fixture
def tiny_instance(tiny_orders):
    return build_instance(tiny_orders, FleetParams())


@pytest.fixture(scope="session")
def sample_instance():
    return build_instance(select_orders(40, 3), FleetParams())
