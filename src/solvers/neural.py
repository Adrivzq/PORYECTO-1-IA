from __future__ import annotations

from pathlib import Path

import numpy as np

from ..config import NEURAL_WEIGHTS_PATH
from ..instance import Instance
from .builder import build_routes


class NumpyMLP:
    # Inference-only copy of the trained network, so the app does not need PyTorch at runtime
    def __init__(self, weights: list, biases: list):
        self.weights = weights
        self.biases = biases

    @classmethod
    def load(cls, path: Path = NEURAL_WEIGHTS_PATH) -> "NumpyMLP":
        data = np.load(path)
        layers = int(data["n_layers"])
        return cls([data[f"W{i}"] for i in range(layers)], [data[f"b{i}"] for i in range(layers)])

    def save(self, path: Path = NEURAL_WEIGHTS_PATH):
        payload = {"n_layers": len(self.weights)}
        for i, (w, b) in enumerate(zip(self.weights, self.biases)):
            payload[f"W{i}"], payload[f"b{i}"] = w, b
        np.savez(path, **payload)

    def __call__(self, features: np.ndarray) -> np.ndarray:
        x = features
        for i, (w, b) in enumerate(zip(self.weights, self.biases)):
            x = x @ w + b
            if i < len(self.weights) - 1:
                x = np.maximum(x, 0.0)
        return x[:, 0]


def neural_available() -> bool:
    return NEURAL_WEIGHTS_PATH.exists()


def objective(inst: Instance, routes: list) -> float:
    km = 0.0
    for route in routes:
        path = [0] + route + [0]
        km += float(sum(inst.dist[a, b] for a, b in zip(path[:-1], path[1:])))
    return km + inst.params.trip_fixed_km * len(routes)


def nearest_scorer(features: np.ndarray) -> np.ndarray:
    scores = -features[:, 0]
    scores[features[:, -1] > 0.5] = -1e9
    return scores


def solve_with_policy(inst: Instance, scorer, samples: int = 1, temperature: float = 0.15, seed: int = 0) -> list:
    if inst.n == 0:
        return []
    best = build_routes(inst, scorer)
    best_cost = objective(inst, best)
    rng = np.random.default_rng(seed)
    for _ in range(max(samples - 1, 0)):
        candidate = build_routes(inst, scorer, rng, temperature)
        cost = objective(inst, candidate)
        if cost < best_cost:
            best, best_cost = candidate, cost
    return best


def solve_neural(inst: Instance, samples: int = 16, seed: int = 0, policy: NumpyMLP | None = None) -> list:
    return solve_with_policy(inst, policy or NumpyMLP.load(), samples=samples, seed=seed)


def solve_nearest(inst: Instance) -> list:
    return solve_with_policy(inst, nearest_scorer, samples=1)


def solve_single(inst: Instance) -> list:
    return [[node] for node in range(1, inst.n + 1)]
