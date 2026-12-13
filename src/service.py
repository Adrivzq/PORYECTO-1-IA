from __future__ import annotations

from dataclasses import asdict

import numpy as np
from pydantic import BaseModel, Field

from .config import COMPARTMENT_SHARES, FleetParams, THERMAL_CLASSES
from .evaluation import summarize, validate_routes
from .fuel import cost_per_km_auto, diesel_info
from .instance import Instance, build_instance
from .orders_import import CustomOrder, orders_frame
from .repository import load_depot, select_orders
from .solvers import solve, solve_auto


class PlanRequest(BaseModel):
    engine: str = "ortools"
    n_orders: int = Field(100, ge=1, le=500)
    seed: int = 1
    time_limit_s: float = Field(10.0, ge=1, le=120)
    samples: int = Field(16, ge=1, le=64)
    capacity_units: int = Field(24000, ge=2000, le=100000)
    cost_per_km: float | None = Field(None, gt=0)
    speed_kmh: float = Field(60.0, ge=20, le=90)
    refrigerated: bool = True
    freshness: float = Field(1.0, ge=0.05, le=1.0)
    expiry_mode: str = Field("jit", pattern="^(jit|literal)$")
    max_delay_h: float | None = Field(None, ge=0, le=96)  # None: decided by the model
    truck_price: float = Field(95000.0, ge=0)
    orders: list[CustomOrder] | None = Field(None, max_length=500)

    def fleet_params(self) -> FleetParams:
        return FleetParams(
            capacity_units=self.capacity_units,
            cost_per_km=self.cost_per_km if self.cost_per_km is not None else cost_per_km_auto(), speed_kmh=self.speed_kmh,
            refrigerated=self.refrigerated, freshness=self.freshness, expiry_mode=self.expiry_mode,
            truck_price=self.truck_price,
        )


class CompareRequest(PlanRequest):
    engines: list = Field(default_factory=lambda: ["ortools", "neural", "nearest", "single"])


def make_instance(req: PlanRequest) -> Instance:
    frame = orders_frame(req.orders) if req.orders else select_orders(req.n_orders, req.seed)
    return build_instance(frame, req.fleet_params())


def stop_payload(inst: Instance, node: int, arrival_h: float) -> dict:
    row = inst.orders.iloc[node - 1]
    window = inst.expiry[node] - inst.ready[node]
    return {
        "order_id": int(row["order_id"]), "order_label": str(row.get("order_label") or row["order_id"]), "dest_id": int(row["dest_id"]), "name": row["dest_name"],
        "province": row["province"], "lat": float(row["lat"]), "lon": float(row["lon"]),
        "arrival": inst.clock(arrival_h).isoformat(timespec="minutes"), "arrival_h": float(arrival_h),
        "deadline": inst.clock(inst.deadline[node]).isoformat(timespec="minutes"),
        "margin_h": float(inst.deadline[node] - arrival_h),
        "shelf_used_pct": float(100 * (arrival_h - inst.ready[node]) / window) if window > 0 else 100.0,
        "units": int(row["units"]), "lines": int(row["n_lines"]), "value": float(row["value"]),
        "ambient": int(row["ambient"]), "chilled": int(row["chilled"]), "frozen": int(row["frozen"]),
    }


def layout_of(inst: Instance) -> dict:
    total = float(inst.capacity.sum())
    return {name: float(c / total) for name, c in zip(inst.compartments, inst.capacity)}


def serialize_plan(inst: Instance, routes: list, seconds: float, engine: str, max_delay_h: float, chosen: str = "") -> dict:
    stats = summarize(inst, routes, max_delay_h)
    trips, truck_of, start_of = stats["trips_detail"], stats["truck_of"], stats["start_of"]
    payload_routes = []
    for k in sorted(range(len(trips)), key=lambda i: start_of[i]):
        trip, start = trips[k], start_of[k]
        stops = [stop_payload(inst, node, start + off) for node, off in zip(trip.route, trip.offsets)]
        capacity = {name: float(c) for name, c in zip(inst.compartments, inst.capacity)}
        load = {name: float(v) for name, v in zip(inst.compartments, trip.load)}
        payload_routes.append({
            "id": len(payload_routes) + 1, "truck": truck_of[k] + 1, "km": float(trip.km),
            "truck_type": trip.kind, "cost": float(trip.km * inst.km_cost(trip.kind)), "duration_h": float(trip.duration),
            "depart": inst.clock(start).isoformat(timespec="minutes"), "depart_h": float(start),
            "return": inst.clock(start + trip.duration).isoformat(timespec="minutes"),
            "load": load, "capacity": capacity,
            "load_pct": 100 * float(trip.load.sum() / inst.capacity.sum()),
            "units": int(sum(s["units"] for s in stops)), "value": float(sum(s["value"] for s in stops)),
            "stops": stops,
        })
    direct_cost = float(sum(2 * inst.dist[0, node] * inst.km_cost(inst.trip_kind(inst.demand[node]))
                            for node in range(1, inst.n + 1)))
    kpis = {key: stats[key] for key in ("trips", "fleet", "delay_h", "fleet_refrigerated", "fleet_conventional", "peak_fleet", "km", "cost", "investment", "orders",
                                        "units", "goods_value", "avg_load_pct", "on_time_pct",
                                        "avg_shelf_used_pct")}
    kpis.update({
        "seconds": seconds, "engine": engine, "engine_chosen": chosen or engine,
        "valid": not validate_routes(inst, routes),
        "saving_vs_single_pct": 100 * (1 - stats["cost"] / direct_cost) if direct_cost else 0.0,
        "logistics_pct_of_value": 100 * stats["cost"] / stats["goods_value"] if stats["goods_value"] else 0.0,
        "cost_per_unit": stats["cost"] / stats["units"] if stats["units"] else 0.0,
    })
    return {
        "kpis": kpis, "routes": payload_routes, "rejected": inst.rejected, "t0": inst.t0.isoformat(),
        "compartments": list(inst.compartments), "layout": layout_of(inst),
        "depot": load_depot(),
    }


def run_plan(req: PlanRequest) -> dict:
    inst = make_instance(req)
    chosen = ""
    if req.engine == "auto":
        routes, seconds, chosen = solve_auto(inst, req.time_limit_s, req.samples, req.seed)
    else:
        routes, seconds = solve(inst, req.engine, req.time_limit_s, req.samples, req.seed)
    return serialize_plan(inst, routes, seconds, req.engine, req.max_delay_h, chosen)


def run_compare(req: CompareRequest) -> dict:
    inst = make_instance(req)
    rows = []
    for engine in req.engines:
        routes, seconds = solve(inst, engine, req.time_limit_s, req.samples, req.seed)
        stats = summarize(inst, routes, req.max_delay_h)
        rows.append({
            "engine": engine, "trips": stats["trips"], "fleet": stats["fleet"], "km": stats["km"],
            "cost": stats["cost"], "investment": stats["investment"], "avg_load_pct": stats["avg_load_pct"],
            "on_time_pct": stats["on_time_pct"], "seconds": seconds, "valid": not validate_routes(inst, routes),
        })
    best = min(r["cost"] for r in rows if r["valid"]) if any(r["valid"] for r in rows) else None
    for r in rows:
        r["gap_pct"] = 100 * (r["cost"] / best - 1) if best else None
    return {"orders": inst.n, "rejected": len(inst.rejected), "rows": rows}


def scenario_preview(req: PlanRequest) -> dict:
    inst = make_instance(req)
    orders = []
    for node in range(1, inst.n + 1):
        row = inst.orders.iloc[node - 1]
        orders.append({
            "order_id": int(row["order_id"]), "order_label": str(row.get("order_label") or row["order_id"]),
            "name": row["dest_name"], "province": row["province"],
            "lat": float(row["lat"]), "lon": float(row["lon"]), "units": int(row["units"]),
            "value": float(row["value"]), "ready": inst.clock(inst.ready[node]).isoformat(timespec="minutes"),
            "deadline": inst.clock(inst.deadline[node]).isoformat(timespec="minutes"),
            "ambient": int(row["ambient"]), "chilled": int(row["chilled"]), "frozen": int(row["frozen"]),
        })
    return {
        "orders": orders, "rejected": inst.rejected, "depot": load_depot(),
        "totals": {"units": float(inst.demand.sum()), "value": float(inst.value.sum())}, "layout": layout_of(inst),
    }


def defaults_payload() -> dict:
    return {
        "fleet": {**asdict(FleetParams()), "cost_per_km": cost_per_km_auto()},
        "fuel": diesel_info(),
        "compartments": dict(zip(THERMAL_CLASSES, COMPARTMENT_SHARES)),
    }
