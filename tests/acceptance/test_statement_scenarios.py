import pytest

from src.config import FleetParams
from src.evaluation import summarize, validate_routes
from src.instance import build_instance
from src.repository import select_orders
from src.solvers import solve


def plan(n, engine, **params):
    inst = build_instance(select_orders(n, 11), FleetParams(**params))
    routes, seconds = solve(inst, engine, time_limit_s=8)
    return inst, routes, seconds


@pytest.mark.acceptance
def test_every_order_goes_in_a_single_vehicle_before_expiring():
    inst, routes, _ = plan(120, "ortools")
    assert not validate_routes(inst, routes)
    assert summarize(inst, routes)["on_time_pct"] == 100


@pytest.mark.acceptance
def test_strict_freshness_still_delivers_on_time_with_more_resources():
    relaxed_inst, relaxed, _ = plan(80, "nearest", freshness=1.0)
    strict_inst, strict, _ = plan(80, "nearest", freshness=0.2)
    strict_stats = summarize(strict_inst, strict)
    assert not validate_routes(strict_inst, strict)
    assert strict_stats["on_time_pct"] == 100
    assert strict_stats["cost"] >= summarize(relaxed_inst, relaxed)["cost"] * 0.99


@pytest.mark.acceptance
def test_refrigerated_compartments_are_never_exceeded():
    inst, routes, _ = plan(100, "nearest", refrigerated=True)
    for route in routes:
        load = inst.demand[route].sum(axis=0)
        assert (load <= inst.capacity + 1e-6).all()


@pytest.mark.acceptance
def test_full_scale_scenario_of_500_orders_with_the_neural_engine():
    from src.solvers.neural import neural_available
    if not neural_available():
        pytest.skip("neural weights not trained")
    inst, routes, seconds = plan(500, "neural")
    assert not validate_routes(inst, routes)
    assert seconds < 30


@pytest.mark.acceptance
def test_literal_statement_formula_exposes_infeasible_orders():
    inst = build_instance(select_orders(100, 1), FleetParams(expiry_mode="literal"))
    assert len(inst.rejected) > 0.9 * 100
