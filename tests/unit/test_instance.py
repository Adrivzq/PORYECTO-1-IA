import numpy as np
import pandas as pd
import pytest

from src.config import FleetParams
from src.instance import build_instance, haversine_matrix
from tests.conftest import order_row


@pytest.mark.unit
def test_haversine_mataro_madrid():
    coords = np.array([[41.5381, 2.4445], [40.4168, -3.7038]])
    assert haversine_matrix(coords)[0, 1] == pytest.approx(531, abs=6)


@pytest.mark.unit
def test_distance_matrix_is_symmetric_with_zero_diagonal(tiny_instance):
    assert np.allclose(tiny_instance.dist, tiny_instance.dist.T)
    assert np.allclose(np.diag(tiny_instance.dist), 0)


@pytest.mark.unit
def test_just_in_time_deadline_counts_shelf_life_from_dispatch(tiny_instance):
    # order date 25 Nov, 3 days of manufacturing: ready on day 4 at 06:00, shelf life of 7 days
    assert tiny_instance.ready[1] == pytest.approx(24 * 4 + 6)
    assert tiny_instance.expiry[1] == pytest.approx(24 * (4 + 7 + 1))
    assert tiny_instance.deadline[1] == pytest.approx(tiny_instance.expiry[1])


@pytest.mark.unit
def test_freshness_ratio_shrinks_the_deadline(tiny_orders):
    strict = build_instance(tiny_orders, FleetParams(freshness=0.25))
    window = strict.expiry[1] - strict.ready[1]
    assert strict.deadline[1] == pytest.approx(strict.ready[1] + 0.25 * window)


@pytest.mark.unit
def test_literal_formula_rejects_orders_that_expire_before_manufacturing_ends():
    orders = pd.DataFrame([order_row(1, 40.4, -3.7, fab=15, shelf=7, literal=8)])
    instance = build_instance(orders, FleetParams(expiry_mode="literal"))
    assert instance.n == 0
    assert "caduca" in instance.rejected[0]["reason"].lower()


@pytest.mark.unit
def test_order_larger_than_truck_is_rejected():
    orders = pd.DataFrame([order_row(1, 40.4, -3.7, units=90000)])
    instance = build_instance(orders, FleetParams(capacity_units=24000, refrigerated=False))
    assert instance.n == 0 and "capacidad" in instance.rejected[0]["reason"].lower()


@pytest.mark.unit
def test_refrigerated_fleet_uses_three_compartments(tiny_orders):
    cold = build_instance(tiny_orders, FleetParams(refrigerated=True))
    plain = build_instance(tiny_orders, FleetParams(refrigerated=False))
    assert cold.demand.shape[1] == 3 and plain.demand.shape[1] == 1
    assert cold.capacity.sum() == pytest.approx(24000)
    assert cold.cost_per_km > plain.cost_per_km
