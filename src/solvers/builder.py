from __future__ import annotations

import numpy as np

from ..instance import Instance

TOL_H = 0.05
DIST_NORM = 1000.0
TIME_NORM = 72.0

FEATURE_NAMES = [
    "dist_current_cand", "dist_cand_depot", "dist_current_depot", "detour", "direction_cos",
    "nearest_ratio", "distance_rank", "fill_after", "remaining_after", "max_demand_share",
    "cand_slack", "route_slack", "local_density", "knn_mean_dist", "stops_in_route",
    "unrouted_share", "is_depot",
]
N_FEATURES = len(FEATURE_NAMES)


class Builder:
    # Incrementally builds one route at a time and exposes the decision features of every candidate
    def __init__(self, inst: Instance):
        self.inst = inst
        self.unrouted = np.ones(inst.n + 1, dtype=bool)
        self.unrouted[0] = False
        offset = inst.coords - inst.coords[0]
        xy = np.column_stack([offset[:, 1] * np.cos(np.radians(inst.coords[0, 0])), offset[:, 0]])
        norm = np.linalg.norm(xy, axis=1, keepdims=True)
        self.unit = np.divide(xy, norm, out=np.zeros_like(xy), where=norm > 0)
        self.cap = np.where(inst.capacity > 0, inst.capacity, 1.0)
        self.routes: list = []
        self.start_route_state()

    def start_route_state(self):
        self.route: list = []
        self.current = 0
        self.load = np.zeros(self.inst.capacity.shape)
        self.dep = 0.0
        self.latest = np.inf
        self.clock = 0.0

    def farthest_unrouted(self) -> int:
        idx = np.flatnonzero(self.unrouted)
        return int(idx[np.argmax(self.inst.dist[0, idx])])

    def feasible_candidates(self) -> np.ndarray:
        inst = self.inst
        cand = np.flatnonzero(self.unrouted)
        if len(cand) == 0:
            return cand
        arrival = self.clock + inst.travel[self.current, cand]
        ok_cap = inst.fits_rows(self.load + inst.demand[cand])
        latest = np.minimum(self.latest, inst.deadline[cand] - arrival)
        dep = np.maximum(self.dep, inst.ready[cand])
        return cand[ok_cap & (dep <= latest + TOL_H)]

    def features(self, cand: np.ndarray) -> np.ndarray:
        inst, c = self.inst, self.current
        cap = self.cap
        m = len(cand)
        d_cj = inst.dist[c, cand]
        d_j0 = inst.dist[cand, 0]
        d_c0 = inst.dist[c, 0]
        cos = self.unit[cand] @ self.unit[c] if c != 0 else np.ones(m)
        arrival = self.clock + inst.travel[c, cand]
        slack = np.clip((inst.deadline[cand] - arrival) / TIME_NORM, -1, 3)
        dep_new = np.maximum(self.dep, inst.ready[cand])
        latest_new = np.minimum(self.latest, inst.deadline[cand] - arrival)
        route_slack = np.clip((latest_new - dep_new) / TIME_NORM, -1, 3)
        after = self.load + inst.demand[cand]
        fill_after = np.minimum(np.max(after / cap, axis=1), 1.5)
        remaining = np.maximum(np.min((cap - after) / cap, axis=1), -0.5)
        max_dem = np.minimum(np.max(inst.demand[cand] / cap, axis=1), 1.5)

        others = np.flatnonzero(self.unrouted)
        block = inst.dist[np.ix_(cand, others)]
        density = np.clip((block < 100.0).sum(axis=1) - 1, 0, 20) / 20.0
        k = min(4, block.shape[1])
        knn = np.sort(block, axis=1)[:, :k]
        knn_mean = (knn[:, 1:].mean(axis=1) if k > 1 else np.zeros(m)) / DIST_NORM

        rows = np.column_stack([
            d_cj / DIST_NORM, d_j0 / DIST_NORM, np.full(m, d_c0 / DIST_NORM),
            (d_cj + d_j0 - d_c0) / DIST_NORM, cos, np.zeros(m), np.zeros(m), fill_after, remaining,
            max_dem, slack, route_slack, density, knn_mean, np.full(m, len(self.route) / 10.0),
            np.full(m, self.unrouted.sum() / max(inst.n, 1)), np.zeros(m),
        ])

        if self.route:
            fill_now = min(float(np.max(self.load / cap)), 1.5)
            depot_row = np.array([
                d_c0 / DIST_NORM, 0.0, d_c0 / DIST_NORM, 0.0, 1.0, 0.0, 0.0, fill_now,
                max(float(np.min((cap - self.load) / cap)), -0.5), 0.0, 3.0,
                float(np.clip((self.latest - self.dep) / TIME_NORM, -1, 3)), 0.0, 0.0,
                len(self.route) / 10.0, self.unrouted.sum() / max(inst.n, 1), 1.0,
            ])
            rows = np.vstack([rows, depot_row])
        d_all = rows[:, 0] * DIST_NORM
        nearest = d_all[:m].min() if m else d_c0
        rows[:, 5] = np.clip(d_all / (nearest + 10.0), 0, 10) / 10.0
        rows[:, 6] = np.argsort(np.argsort(d_all)) / max(len(d_all) - 1, 1)
        return rows

    def add(self, node: int):
        inst = self.inst
        self.clock += inst.travel[self.current, node]
        self.latest = min(self.latest, inst.deadline[node] - self.clock)
        self.dep = max(self.dep, inst.ready[node])
        self.clock += inst.params.service_hours
        self.load = self.load + inst.demand[node]
        self.unrouted[node] = False
        self.route.append(node)
        self.current = node

    def close(self):
        if self.route:
            self.routes.append(self.route)
        self.start_route_state()

    def done(self) -> bool:
        return not self.unrouted.any()


def build_routes(inst: Instance, scorer, rng: np.random.Generator | None = None, temperature: float = 0.0) -> list:
    builder = Builder(inst)
    while not builder.done():
        builder.add(builder.farthest_unrouted())
        while True:
            cand = builder.feasible_candidates()
            if len(cand) == 0:
                break
            feats = builder.features(cand)
            scores = np.asarray(scorer(feats), dtype=float)
            if temperature > 0 and rng is not None:
                z = (scores - scores.max()) / temperature
                p = np.exp(z)
                choice = int(rng.choice(len(scores), p=p / p.sum()))
            else:
                choice = int(np.argmax(scores))
            if choice >= len(cand):
                break
            builder.add(int(cand[choice]))
        builder.close()
    return builder.routes
