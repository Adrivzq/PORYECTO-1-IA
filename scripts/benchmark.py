from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import FleetParams  # noqa: E402
from src.evaluation import summarize, validate_routes  # noqa: E402
from src.instance import build_instance  # noqa: E402
from src.repository import select_orders  # noqa: E402
from src.solvers import solve  # noqa: E402

OUTPUT = Path(__file__).resolve().parent.parent / "docs" / "benchmark.json"
SIZES = (25, 50, 100, 250, 500)


def run(n: int, engine: str, params: FleetParams, seed: int = 1, limit: float = 10.0, delay: float | None = None) -> dict:  # delay None: chosen by the model
    inst = build_instance(select_orders(n, seed), params)
    routes, seconds = solve(inst, engine, time_limit_s=limit, samples=16, seed=seed)
    stats = summarize(inst, routes, delay)
    return {
        "orders": inst.n, "rejected": len(inst.rejected), "engine": engine, "seconds": seconds,
        "valid": not validate_routes(inst, routes),
        **{k: stats[k] for k in ("trips", "fleet", "delay_h", "fleet_refrigerated", "fleet_conventional", "peak_fleet", "km", "cost", "investment", "avg_load_pct",
                                 "on_time_pct", "avg_shelf_used_pct")},
    }


def main() -> None:
    results = {"scalability": [], "refrigeration": [], "freshness": [], "delay": [], "capacity": [], "literal": {}}
    base = FleetParams()

    for n in SIZES:
        limit = 10.0 if n <= 100 else 30.0
        for engine in ("single", "nearest", "neural", "ortools"):
            row = run(n, engine, base, limit=limit)
            results["scalability"].append(row)
            print("scale", n, engine, round(row["cost"]), row["fleet"], round(row["seconds"], 2), flush=True)

    for refrigerated in (True, False):
        row = run(100, "ortools", FleetParams(refrigerated=refrigerated), limit=10)
        results["refrigeration"].append({"refrigerated": refrigerated, **row})
        print("fridge", refrigerated, round(row["cost"]), row["fleet"], flush=True)

    for fresh in (1.0, 0.5, 0.3, 0.2, 0.15):
        for engine in ("ortools", "neural"):
            row = run(100, engine, FleetParams(freshness=fresh), limit=10)
            results["freshness"].append({"freshness": fresh, **row})
            print("fresh", fresh, engine, round(row["cost"]), row["fleet"], row["rejected"], flush=True)

    for delay in (0, 12, 24, 48, 72, 96):
        row = run(250, "neural", base, delay=delay)
        results["delay"].append({"delay_h": delay, **row})
        print("delay", delay, row["fleet"], flush=True)

    for capacity in (12000, 18000, 24000, 32000, 40000):
        row = run(100, "neural", FleetParams(capacity_units=capacity))
        results["capacity"].append({"capacity": capacity, **row})
        print("capacity", capacity, row["trips"], round(row["cost"]), flush=True)

    literal = build_instance(select_orders(100, 1), FleetParams(expiry_mode="literal"))
    results["literal"] = {"total": 100, "rejected": len(literal.rejected)}
    print("literal", results["literal"], flush=True)

    OUTPUT.write_text(json.dumps({"created": time.strftime("%Y-%m-%d %H:%M"), **results}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
