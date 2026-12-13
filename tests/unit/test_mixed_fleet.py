import numpy as np
import pandas as pd
import pytest

from tests.conftest import order_row
from src.config import FleetParams
from src.evaluation import summarize, validate_routes
from src.instance import auto_shares, build_instance
from src.solvers import solve


def plain(order_id, lat, lon, units=10000):
    return order_row(order_id, lat, lon, units=units, ambient=units, chilled=0, frozen=0)


def cold(order_id, lat, lon, units=6000):
    return order_row(order_id, lat, lon, units=units)


FIXED = FleetParams(compartment_shares=(0.2, 0.7, 0.1))


@pytest.fixture
def mixed_orders():
    return pd.DataFrame([plain(1, 40.4, -3.7), plain(2, 41.6, -0.9), cold(3, 37.4, -6.0), cold(4, 39.5, -0.4)])


@pytest.mark.unit
def test_layout_follows_the_demand_mix():
    assert auto_shares(np.array([197.0, 706.0, 97.0])).tolist() == [0.2, 0.7, 0.1]
    assert auto_shares(np.array([800.0, 150.0, 50.0])).tolist() == [0.8, 0.1, 0.1]
    assert auto_shares(np.array([500.0, 500.0, 0.0])).tolist() == [0.5, 0.5, 0.0]


@pytest.mark.unit
def test_layout_is_sized_for_the_orders_that_need_cold(mixed_orders):
    default = build_instance(mixed_orders, FleetParams())
    assert default.capacity.tolist() == pytest.approx([4800, 16800, 2400])  # ambient-only orders do not distort it
    heavy = pd.DataFrame([order_row(1, 40.4, -3.7, units=6000, ambient=3000, chilled=3000, frozen=0)])
    assert build_instance(heavy, FleetParams()).capacity.tolist() == pytest.approx([12000, 12000, 0])


@pytest.mark.unit
def test_large_ambient_order_is_served_by_a_conventional_truck(mixed_orders):
    inst = build_instance(mixed_orders, FIXED)
    assert inst.mixed and not inst.rejected  # 10,000 ambient units do not fit a refrigerated ambient compartment
    assert inst.fits(np.array([10000.0, 0.0, 0.0])) and not inst.fits(np.array([10000.0, 1.0, 0.0]))


@pytest.mark.unit
def test_trip_kinds_drive_cost_and_fleet(mixed_orders):
    inst = build_instance(mixed_orders, FIXED)
    stats = summarize(inst, [[1, 2], [3], [4]])
    kinds = [t.kind for t in stats["trips_detail"]]
    assert kinds == ["conventional", "refrigerated", "refrigerated"]
    assert stats["fleet_conventional"] == 1 and stats["fleet_refrigerated"] >= 1
    km = [t.km for t in stats["trips_detail"]]
    expected = km[0] * inst.params.cost_per_km + (km[1] + km[2]) * inst.params.cost_per_km * inst.params.refrigerated_cost_factor
    assert stats["cost"] == pytest.approx(expected)


@pytest.mark.unit
def test_every_engine_returns_valid_mixed_plans(mixed_orders):
    inst = build_instance(mixed_orders, FIXED)
    for engine in ("ortools", "nearest", "single"):
        routes, _ = solve(inst, engine, time_limit_s=2)
        assert validate_routes(inst, routes) == []


@pytest.mark.unit
def test_ortools_groups_plain_orders_to_save_refrigeration(mixed_orders):
    inst = build_instance(mixed_orders, FIXED)
    routes, _ = solve(inst, "ortools", time_limit_s=3)
    stats = summarize(inst, routes)
    baseline = summarize(inst, solve(inst, "single")[0])
    assert stats["fleet_conventional"] >= 1
    assert stats["cost"] <= baseline["cost"]
