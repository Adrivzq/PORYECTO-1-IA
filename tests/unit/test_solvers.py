import numpy as np
import pytest

from src.evaluation import summarize, validate_routes
from src.solvers import solve
from src.solvers.builder import N_FEATURES, Builder
from src.solvers.neural import NumpyMLP, neural_available, nearest_scorer, objective


@pytest.mark.unit
def test_builder_features_include_the_depot_candidate(sample_instance):
    builder = Builder(sample_instance)
    builder.add(builder.farthest_unrouted())
    cand = builder.feasible_candidates()
    feats = builder.features(cand)
    assert feats.shape == (len(cand) + 1, N_FEATURES)
    assert feats[-1, -1] == 1.0 and feats[:-1, -1].sum() == 0
    assert np.isfinite(feats).all()


@pytest.mark.unit
def test_candidates_respect_capacity(sample_instance):
    builder = Builder(sample_instance)
    builder.add(1)
    builder.load = sample_instance.capacity.copy()
    assert len(builder.feasible_candidates()) == 0


@pytest.mark.unit
@pytest.mark.parametrize("engine", ["single", "nearest", "ortools"])
def test_every_engine_serves_each_order_exactly_once(sample_instance, engine):
    routes, seconds = solve(sample_instance, engine, time_limit_s=3)
    assert not validate_routes(sample_instance, routes)
    assert seconds >= 0


@pytest.mark.unit
@pytest.mark.skipif(not neural_available(), reason="neural weights not trained")
def test_neural_engine_is_valid_and_close_to_baseline(sample_instance):
    routes, _ = solve(sample_instance, "neural", samples=8)
    nearest, _ = solve(sample_instance, "nearest")
    assert not validate_routes(sample_instance, routes)
    assert objective(sample_instance, routes) <= objective(sample_instance, nearest) * 1.05


@pytest.mark.unit
def test_consolidating_beats_one_truck_per_order(sample_instance):
    single = summarize(sample_instance, solve(sample_instance, "single")[0])
    nearest = summarize(sample_instance, solve(sample_instance, "nearest")[0])
    assert nearest["cost"] < single["cost"] and nearest["trips"] < single["trips"]


@pytest.mark.unit
def test_numpy_mlp_roundtrip(tmp_path):
    rng = np.random.default_rng(0)
    net = NumpyMLP([rng.normal(size=(N_FEATURES, 4)), rng.normal(size=(4, 1))], [np.zeros(4), np.zeros(1)])
    path = tmp_path / "mlp.npz"
    net.save(path)
    x = rng.normal(size=(5, N_FEATURES))
    assert np.allclose(net(x), NumpyMLP.load(path)(x))


@pytest.mark.unit
def test_nearest_scorer_never_prefers_the_depot(sample_instance):
    builder = Builder(sample_instance)
    builder.add(1)
    feats = builder.features(builder.feasible_candidates())
    assert np.argmax(nearest_scorer(feats)) != len(feats) - 1
