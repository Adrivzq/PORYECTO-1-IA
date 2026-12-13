from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .instance import Instance


@dataclass
class TripSchedule:
    route: list
    earliest_departure: float
    latest_departure: float
    km: float
    duration: float
    load: np.ndarray
    offsets: list = field(default_factory=list)
    feasible: bool = True
    kind: str = "refrigerated"


def trip_schedule(inst: Instance, route: list) -> TripSchedule:
    # Departure is the earliest moment when every order of the trip is manufactured
    earliest = max(inst.ready[n] for n in route)
    clock, previous, km = 0.0, 0, 0.0
    offsets, latest = [], np.inf
    for node in route:
        clock += inst.travel[previous, node]
        offsets.append(clock)
        latest = min(latest, inst.deadline[node] - clock)
        clock += inst.params.service_hours
        km += inst.dist[previous, node]
        previous = node
    clock += inst.travel[previous, 0]
    km += inst.dist[previous, 0]
    load = inst.demand[route].sum(axis=0)
    feasible = bool(inst.fits(load) and latest >= earliest - 0.05)
    return TripSchedule(route, earliest, latest, km, clock, load, offsets, feasible, inst.trip_kind(load))


def validate_routes(inst: Instance, routes: list) -> list:
    served = [n for r in routes for n in r]
    problems = []
    if sorted(served) != list(range(1, inst.n + 1)):
        problems.append("Every order must be served exactly once")
    for route in routes:
        if not trip_schedule(inst, route).feasible:
            problems.append(f"Route {route} violates capacity or expiry")
    return problems


def assign_fleet(inst: Instance, trips: list, max_delay_h: float = 0.0) -> tuple:
    # Greedy interval scheduling per truck type: reuse a truck as soon as it is back at the plant
    truck_of = [0] * len(trips)
    start_of = [0.0] * len(trips)
    next_id = 0
    for kind in ("refrigerated", "conventional"):
        members = sorted((i for i, t in enumerate(trips) if t.kind == kind), key=lambda i: trips[i].earliest_departure)
        free_at: list[float] = []
        for i in members:
            trip = trips[i]
            window_end = min(trip.latest_departure, trip.earliest_departure + max_delay_h)
            best, best_start = None, None
            for truck, free in enumerate(free_at):
                start = max(trip.earliest_departure, free)
                if start <= window_end + 1e-9 and (best is None or start < best_start - 1e-9
                                                    or (abs(start - best_start) < 1e-9 and free > free_at[best])):
                    best, best_start = truck, start
            if best is None:
                free_at.append(0.0)
                best, best_start = len(free_at) - 1, trip.earliest_departure
            truck_of[i] = next_id + best
            start_of[i] = best_start
            free_at[best] = best_start + trip.duration + inst.params.turnaround_hours
        next_id += len(free_at)
    return truck_of, start_of, next_id


DELAY_STEPS_H = (0.0, 6.0, 12.0, 24.0, 48.0, 72.0, 96.0)


def fleet_cost(inst: Instance, trips: list, truck_of: list) -> float:
    owned = {k: len({truck_of[i] for i, t in enumerate(trips) if t.kind == k}) for k in ("refrigerated", "conventional")}
    return owned["refrigerated"] * inst.params.refrigerated_price_factor + owned["conventional"]


def choose_delay(inst: Instance, trips: list) -> float:
    # Smallest waiting time that reaches the cheapest fleet; trucks never wait past an expiry deadline
    best_delay, best_cost = 0.0, np.inf
    for delay in DELAY_STEPS_H:
        cost = fleet_cost(inst, trips, assign_fleet(inst, trips, delay)[0])
        if cost < best_cost - 1e-9:
            best_delay, best_cost = delay, cost
    return best_delay


def peak_concurrency(starts: list, trips: list) -> int:
    events = []
    for start, trip in zip(starts, trips):
        events.append((start, 1))
        events.append((start + trip.duration, -1))
    events.sort(key=lambda e: (e[0], e[1]))
    current = peak = 0
    for _, delta in events:
        current += delta
        peak = max(peak, current)
    return peak


def summarize(inst: Instance, routes: list, max_delay_h: float | None = 0.0) -> dict:
    # max_delay_h None: the model chooses how long trucks may wait to be reused
    trips = [trip_schedule(inst, r) for r in routes]
    if max_delay_h is None:
        max_delay_h = choose_delay(inst, trips)
    truck_of, start_of, fleet = assign_fleet(inst, trips, max_delay_h)
    total_km = float(sum(t.km for t in trips))
    units = float(inst.demand.sum())
    capacity_total = float(inst.capacity.sum())
    on_time = fresh_used = count = 0
    for trip, start in zip(trips, start_of):
        for node, offset in zip(trip.route, trip.offsets):
            arrival = start + offset
            on_time += arrival <= inst.deadline[node] + 0.05
            window = inst.expiry[node] - inst.ready[node]
            fresh_used += (arrival - inst.ready[node]) / window if window > 0 else 1.0
            count += 1
    fleet_by_kind = {kind: len({truck_of[i] for i, t in enumerate(trips) if t.kind == kind})
                     for kind in ("refrigerated", "conventional")}
    investment = inst.params.truck_price * (fleet_by_kind["refrigerated"] * inst.params.refrigerated_price_factor
                                            + fleet_by_kind["conventional"])
    return {
        "trips": len(trips),
        "fleet": fleet,
        "delay_h": float(max_delay_h),
        "peak_fleet": peak_concurrency([t.earliest_departure for t in trips], trips),
        "km": total_km,
        "cost": float(sum(t.km * inst.km_cost(t.kind) for t in trips)),
        "fleet_refrigerated": fleet_by_kind["refrigerated"],
        "fleet_conventional": fleet_by_kind["conventional"],
        "investment": investment,
        "orders": inst.n,
        "units": units,
        "goods_value": float(inst.value.sum()),
        "avg_load_pct": 100.0 * units / (capacity_total * len(trips)) if trips else 0.0,
        "on_time_pct": 100.0 * on_time / count if count else 100.0,
        "avg_shelf_used_pct": 100.0 * fresh_used / count if count else 0.0,
        "truck_of": truck_of,
        "start_of": start_of,
        "trips_detail": trips,
    }
