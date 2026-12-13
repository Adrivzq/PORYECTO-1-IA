from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from ..config import DB_PATH, FleetParams
from ..evaluation import trip_schedule
from ..instance import Instance, build_instance
from ..repository import _load_all_orders, load_destinations, load_orders
from ..solvers.builder import Builder
from ..solvers.ortools_solver import solve_ortools

CAPACITIES = (16000, 24000, 32000)
FRESHNESS = (1.0, 0.5, 0.3, 0.2)
TRAIN_SIZE = (30, 120)
EXTRA_POOL_PATH = DB_PATH.parent / "prueba.db"


@lru_cache(maxsize=1)
def order_pools() -> tuple:
    # Cold-chain pool (the delivery database) and ambient-only pool (the half-cold test database, if present)
    base = load_orders()
    cold = [base]
    ambient = [base[(base["chilled"] + base["frozen"]) == 0]]
    if EXTRA_POOL_PATH.exists():
        extra = _load_all_orders(str(EXTRA_POOL_PATH), EXTRA_POOL_PATH.stat().st_mtime)
        only_ambient = (extra["chilled"] + extra["frozen"]) == 0
        cold.append(extra[~only_ambient])
        ambient.append(extra[only_ambient])
    return pd.concat(cold, ignore_index=True), pd.concat(ambient, ignore_index=True)


def sample_orders(rng: np.random.Generator, n: int) -> pd.DataFrame:
    # Random order mix: 40% of the scenarios keep the original mix, the rest add 10-70% ambient-only orders
    cold, ambient = order_pools()
    share = 0.0 if rng.random() < 0.4 or len(ambient) < n else float(rng.uniform(0.1, 0.7))
    n_amb = int(round(share * n))
    parts = [cold.iloc[rng.choice(len(cold), size=n - n_amb, replace=n - n_amb > len(cold))]]
    if n_amb:
        parts.append(ambient.iloc[rng.choice(len(ambient), size=n_amb, replace=False)])
    return pd.concat(parts, ignore_index=True)


def sample_instance(seed: int, n_range: tuple = TRAIN_SIZE) -> Instance:
    # Random training scenario: real order sizes, random order mix, random destinations and fleet settings
    rng = np.random.default_rng(seed)
    destinations = load_destinations()
    n = int(rng.integers(n_range[0], n_range[1] + 1))
    orders = sample_orders(rng, n)
    dest = destinations.iloc[rng.choice(len(destinations), size=n, replace=True)].reset_index(drop=True)
    for column in ("dest_id", "dest_name", "lat", "lon", "province", "is_capital"):
        orders[column] = dest[column].to_numpy()
    params = FleetParams(
        capacity_units=int(rng.choice(CAPACITIES)),
        refrigerated=bool(rng.random() < 0.75),
        freshness=float(rng.choice(FRESHNESS)),
    )
    return build_instance(orders, params)


def canonical_routes(inst: Instance, routes: list) -> list:
    # Orient every route farthest-stop-first, which is how the constructive builder works
    oriented = []
    for route in routes:
        if inst.dist[0, route[0]] < inst.dist[0, route[-1]]:
            flipped = route[::-1]
            if trip_schedule(inst, flipped).feasible:
                route = flipped
        oriented.append(route)
    return sorted(oriented, key=lambda r: -inst.dist[0, r[0]])


def label_decisions(inst: Instance, routes: list) -> list:
    # Replays the reference routes and records (features, chosen index) for every decision
    builder = Builder(inst)
    decisions = []
    for route in canonical_routes(inst, routes):
        builder.add(route[0])
        for target in route[1:] + [0]:
            cand = builder.feasible_candidates()
            feats = builder.features(cand)
            if target == 0:
                decisions.append((feats, len(cand)))
                break
            hit = np.flatnonzero(cand == target)
            if len(hit) == 0:
                break
            decisions.append((feats, int(hit[0])))
            builder.add(target)
        builder.close()
    return decisions


def make_example(seed: int) -> dict:
    inst = sample_instance(seed)
    limit = 2.0 + 0.06 * inst.n
    routes = solve_ortools(inst, limit)
    if not routes:
        return {"seed": seed, "decisions": [], "ortools_routes": 0}
    return {"seed": seed, "decisions": label_decisions(inst, routes), "ortools_routes": len(routes)}
