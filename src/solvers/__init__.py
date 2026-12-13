from __future__ import annotations

import time

from ..instance import Instance
from .neural import neural_available, objective, solve_nearest, solve_neural, solve_single
from .ortools_solver import solve_ortools

ENGINES = {
    "auto": {"label": "Automatico", "kind": "Elige el plan mas barato"},
    "ortools": {"label": "Google OR-Tools", "kind": "Optimizador exacto-heuristico"},
    "neural": {"label": "Red neuronal propia", "kind": "Politica aprendida (MLP)"},
    "nearest": {"label": "Vecino mas proximo", "kind": "Heuristica clasica"},
    "single": {"label": "Un camion por pedido", "kind": "Referencia sin consolidar"},
}


def available_engines() -> list:
    return [
        {"id": key, **meta, "available": key != "neural" or neural_available()} for key, meta in ENGINES.items()
    ]


def solve_auto(inst: Instance, time_limit_s: float, samples: int, seed: int) -> tuple:
    # Run every available engine and keep the cheapest plan
    started = time.perf_counter()
    candidates = {"ortools": solve_ortools(inst, time_limit_s), "nearest": solve_nearest(inst)}
    if neural_available():
        candidates["neural"] = solve_neural(inst, samples=max(samples, 32), seed=seed)
    candidates = {name: routes for name, routes in candidates.items() if routes or not inst.n}
    chosen = min(candidates, key=lambda name: objective(inst, candidates[name]))
    return candidates[chosen], time.perf_counter() - started, chosen


def solve(inst: Instance, engine: str, time_limit_s: float = 10.0, samples: int = 16, seed: int = 0) -> tuple:
    started = time.perf_counter()
    if engine == "auto":
        return solve_auto(inst, time_limit_s, samples, seed)[:2]
    if engine == "ortools":
        routes = solve_ortools(inst, time_limit_s)
        if not routes and inst.n:
            routes = solve_nearest(inst)
    elif engine == "neural":
        routes = solve_neural(inst, samples=samples, seed=seed)
    elif engine == "nearest":
        routes = solve_nearest(inst)
    elif engine == "single":
        routes = solve_single(inst)
    else:
        raise ValueError(f"Unknown engine: {engine}")
    return routes, time.perf_counter() - started
