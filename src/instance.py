from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from .config import COMPARTMENT_SHARES, DEPOT_LAT, DEPOT_LON, ROAD_FACTOR, THERMAL_CLASSES, FleetParams

EARTH_RADIUS_KM = 6371.0088


@dataclass
class Instance:
    # Node 0 is the depot; nodes 1..n are the deliverable orders (arrays are padded with a depot row)
    orders: pd.DataFrame
    coords: np.ndarray
    dist: np.ndarray
    travel: np.ndarray
    demand: np.ndarray
    capacity: np.ndarray
    ready: np.ndarray
    deadline: np.ndarray
    expiry: np.ndarray
    value: np.ndarray
    params: FleetParams
    t0: datetime
    compartments: tuple
    rejected: list = field(default_factory=list)
    mixed: bool = False  # refrigerated mode: trips without cold goods may use conventional trucks

    @property
    def n(self) -> int:
        return len(self.coords) - 1

    @property
    def conv_capacity(self) -> float:
        return float(self.capacity.sum())

    def fits_rows(self, loads: np.ndarray) -> np.ndarray:
        # A load fits the refrigerated layout, or a conventional truck when it carries no cold goods
        ok = np.all(loads <= self.capacity + 1e-9, axis=1)
        if self.mixed:
            ok |= (loads[:, 1:].sum(axis=1) <= 1e-9) & (loads.sum(axis=1) <= self.conv_capacity + 1e-9)
        return ok

    def fits(self, load: np.ndarray) -> bool:
        return bool(self.fits_rows(np.asarray(load, dtype=float)[None, :])[0])

    def trip_kind(self, load: np.ndarray) -> str:
        if not self.params.refrigerated:
            return "conventional"
        return "refrigerated" if float(np.sum(load[1:])) > 1e-9 else "conventional"

    def km_cost(self, kind: str) -> float:
        factor = self.params.refrigerated_cost_factor if kind == "refrigerated" else 1.0
        return self.params.cost_per_km * factor

    @property
    def cost_per_km(self) -> float:
        return self.km_cost("refrigerated" if self.params.refrigerated else "conventional")

    def clock(self, hours: float) -> datetime:
        return self.t0 + timedelta(hours=float(hours))


def haversine_matrix(coords: np.ndarray) -> np.ndarray:
    lat = np.radians(coords[:, 0])[:, None]
    lon = np.radians(coords[:, 1])[:, None]
    dlat = lat - lat.T
    dlon = lon - lon.T
    a = np.sin(dlat / 2) ** 2 + np.cos(lat) * np.cos(lat.T) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def auto_shares(totals: np.ndarray) -> np.ndarray:
    # Truck layout from the demand mix, rounded to 10 % steps (every class with demand keeps at least 10 %)
    total = float(totals.sum())
    if total <= 0:
        return np.array(COMPARTMENT_SHARES)
    raw = totals / total * 10
    base = np.floor(raw).astype(int)
    base[(totals > 0) & (base == 0)] = 1
    frac = raw - np.floor(raw)
    while base.sum() > 10:
        base[np.argmax(base)] -= 1
    while base.sum() < 10:
        pick = int(np.argmax(np.where(totals > 0, frac, -1.0)))
        base[pick] += 1
        frac[pick] = -1.0
    return base / 10.0


def compute_time_windows(orders: pd.DataFrame, params: FleetParams, t0: datetime):
    day0 = pd.Timestamp(t0).normalize()
    offset = (orders["order_date"].dt.normalize() - day0).dt.days.to_numpy()
    ready_day = offset + 1 + orders["max_fab"].to_numpy()
    ready = 24.0 * ready_day + params.dispatch_hour
    if params.expiry_mode == "literal":
        expiry = 24.0 * (offset + orders["min_expiry_literal"].to_numpy() + 1)
    else:
        expiry = 24.0 * (ready_day + orders["min_shelf"].to_numpy() + 1)
    window = expiry - ready
    deadline = np.where(window > 0, ready + params.freshness * window, expiry)
    return ready, deadline, expiry


def build_instance(orders: pd.DataFrame, params: FleetParams | None = None) -> Instance:
    params = params or FleetParams()
    orders = orders.reset_index(drop=True)
    t0 = pd.Timestamp(orders["order_date"].min()).normalize().to_pydatetime()
    ready, deadline, expiry = compute_time_windows(orders, params, t0)

    if params.refrigerated:
        compartments = THERMAL_CLASSES
        demand = orders[list(THERMAL_CLASSES)].to_numpy(dtype=float)
        # The layout is sized for the orders that really need cold; the rest can use conventional trucks
        needs_cold = demand[:, 1:].sum(axis=1) > 0
        mix = demand[needs_cold].sum(axis=0) if needs_cold.any() else demand.sum(axis=0)
        shares = np.array(params.compartment_shares) if params.compartment_shares else auto_shares(mix)
        capacity = shares * params.capacity_units
    else:
        compartments = ("all",)
        capacity = np.array([float(params.capacity_units)])
        demand = orders[["units"]].to_numpy(dtype=float)

    coords = np.vstack([[DEPOT_LAT, DEPOT_LON], orders[["lat", "lon"]].to_numpy()])
    dist = haversine_matrix(coords) * ROAD_FACTOR
    travel = dist / params.speed_kmh

    keep, rejected = [], []
    for i, row in orders.iterrows():
        reason = None
        fits_cold = np.all(demand[i] <= capacity + 1e-9)
        fits_conv = params.refrigerated and demand[i][1:].sum() <= 1e-9 and demand[i].sum() <= capacity.sum() + 1e-9
        if not (fits_cold or fits_conv):
            reason = "Supera la capacidad de un camion"
        elif expiry[i] <= ready[i]:
            reason = "Caduca antes de terminar su fabricacion"
        elif ready[i] + travel[0, i + 1] > deadline[i]:
            reason = "No llega a tiempo antes de caducar"
        if reason:
            rejected.append({"order_id": int(row["order_id"]), "dest_name": row["dest_name"], "reason": reason})
        else:
            keep.append(i)

    node_index = np.array([0] + [i + 1 for i in keep])
    kept = orders.iloc[keep].reset_index(drop=True)
    pad = lambda arr, fill: np.concatenate([[fill], np.asarray(arr)[keep]])  # noqa: E731
    sub = np.ix_(node_index, node_index)
    return Instance(
        orders=kept,
        coords=coords[node_index],
        dist=dist[sub],
        travel=travel[sub],
        demand=np.vstack([np.zeros((1, demand.shape[1])), demand[keep]]),
        capacity=capacity,
        ready=pad(ready, 0.0),
        deadline=pad(deadline, np.inf),
        expiry=pad(expiry, np.inf),
        value=pad(orders["value"].to_numpy(dtype=float), 0.0),
        params=params,
        t0=t0,
        compartments=compartments,
        rejected=rejected,
        mixed=bool(params.refrigerated),
    )

