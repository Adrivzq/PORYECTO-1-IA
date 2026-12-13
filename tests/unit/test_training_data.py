import numpy as np

from src.ml.data import order_pools, sample_instance, sample_orders
from src.ml.training import BUCKET_WIDTHS, pad_groups, train_policy
from src.solvers.builder import N_FEATURES


def test_pools_split_ambient_only_orders_from_cold_ones():
    cold, ambient = order_pools()
    assert ((ambient["chilled"] + ambient["frozen"]) == 0).all()
    assert len(cold) > 0


def test_sample_orders_has_requested_size_and_varies_the_mix():
    shares = []
    for seed in range(12):
        orders = sample_orders(np.random.default_rng(seed), 60)
        assert len(orders) == 60
        shares.append(float(((orders["chilled"] + orders["frozen"]) == 0).mean()))
    assert max(shares) > min(shares)


def test_sample_instance_is_reproducible_and_inside_the_size_range():
    a, b = sample_instance(5, (30, 40)), sample_instance(5, (30, 40))
    assert 30 <= a.n <= 40
    assert np.allclose(a.demand, b.demand) and a.params.capacity_units == b.params.capacity_units


def test_pad_groups_buckets_by_candidate_count():
    rng = np.random.default_rng(0)
    groups = [rng.random((n, N_FEATURES)) for n in (2, 5, 9, 20, 70)]
    buckets = pad_groups(groups, [0, 1, 0, 3, 2])
    assert sum(len(y) for _, _, y in buckets) == 5
    assert all(x.shape[1] <= max(BUCKET_WIDTHS) for x, _, _ in buckets)


def test_training_reduces_the_loss_on_a_learnable_toy_problem():
    rng = np.random.default_rng(1)
    groups = [rng.random((6, N_FEATURES)) for _ in range(300)]
    labels = [int(np.argmin(g[:, 0])) for g in groups]  # the best candidate is always the one with the smallest first feature
    data = pad_groups(groups, labels)
    result = train_policy(data, data, hidden=(16,), epochs=25)
    assert result["history"]["train_loss"][-1] < result["history"]["train_loss"][0]
    assert max(result["history"]["val_top1"]) > 0.3  # chance level is 1/6
