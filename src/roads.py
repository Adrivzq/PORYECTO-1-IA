from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.request

import numpy as np

from .config import CACHE_DIR

ROAD_CACHE_PATH = CACHE_DIR / "road_cache.db"
# Routing server (public demo by default; point OSRM_URL to a self-hosted OSRM for production use)
OSRM_URL = os.getenv("OSRM_URL", "https://router.project-osrm.org/route/v1/driving/").rstrip("/") + "/"
USER_AGENT = "school-route-planner/1.0"
MIN_INTERVAL_S = 1.05  # public demo server fair-use limit
SIMPLIFY_TOLERANCE_DEG = 0.0004  # about 40 m
RETRIES = 3
# Legal limits for trucks in Spain: motorways and dual carriageways vs conventional roads
HIGHWAY_CAP_KMH = 90.0
ROAD_CAP_KMH = 80.0
HIGHWAY_THRESHOLD_KMH = 82.0  # segments faster than this are treated as high-speed roads
CACHE_VERSION = "v2"

_lock = threading.Lock()
_last_call = 0.0


class RoadServiceError(RuntimeError):
    pass


def _connect() -> sqlite3.Connection:
    ROAD_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ROAD_CACHE_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS roads (key TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    return conn


def cache_key(points: list[list[float]]) -> str:
    text = CACHE_VERSION + ";".join(f"{lon:.4f},{lat:.4f}" for lon, lat in points)
    return hashlib.sha1(text.encode()).hexdigest()


def _fetch_osrm(points: list[list[float]]) -> dict:
    global _last_call
    path = ";".join(f"{lon:.5f},{lat:.5f}" for lon, lat in points)
    url = f"{OSRM_URL}{path}?overview=full&geometries=geojson&annotations=distance,duration&continue_straight=false"
    last_error = "unknown error"
    for attempt in range(RETRIES):
        # Serialize calls so the shared server is never hit faster than its fair-use limit
        with _lock:
            wait = MIN_INTERVAL_S - (time.monotonic() - _last_call)
            if wait > 0:
                time.sleep(wait)
            _last_call = time.monotonic()
            try:
                request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(request, timeout=60) as response:
                    data = json.load(response)
                if data.get("code") == "Ok" and data.get("routes"):
                    return data["routes"][0]
                last_error = data.get("message") or data.get("code", "no route")
                if data.get("code") in ("NoRoute", "InvalidQuery"):
                    break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_error = str(exc)
        time.sleep(1.5 * (attempt + 1))
    raise RoadServiceError(last_error)


def _simplify(coords: np.ndarray, tolerance: float) -> list[int]:
    # Iterative Douglas-Peucker returning the indices of the kept vertices
    keep = np.zeros(len(coords), dtype=bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(coords) - 1)]
    while stack:
        lo, hi = stack.pop()
        if hi <= lo + 1:
            continue
        a, b = coords[lo], coords[hi]
        segment = coords[lo + 1:hi]
        ab = b - a
        norm = np.hypot(ab[0], ab[1])
        if norm == 0:
            dist = np.hypot(segment[:, 0] - a[0], segment[:, 1] - a[1])
        else:
            dist = np.abs(ab[0] * (segment[:, 1] - a[1]) - ab[1] * (segment[:, 0] - a[0])) / norm
        far = int(np.argmax(dist))
        if dist[far] > tolerance:
            mid = lo + 1 + far
            keep[mid] = True
            stack.extend([(lo, mid), (mid, hi)])
    return np.flatnonzero(keep).tolist()


def cap_speeds(distance: np.ndarray, duration: np.ndarray) -> np.ndarray:
    # Recompute segment durations so no truck exceeds the legal limit of its road type
    with np.errstate(divide="ignore", invalid="ignore"):
        speed = np.where(duration > 0, distance / duration * 3.6, 0.0)
    cap = np.where(speed > HIGHWAY_THRESHOLD_KMH, HIGHWAY_CAP_KMH, ROAD_CAP_KMH)
    capped = np.minimum(speed, cap)
    return np.where(capped > 0, distance / np.maximum(capped, 1e-6) * 3.6, duration)


def build_payload(route: dict) -> dict:
    coords = np.array(route["geometry"]["coordinates"], dtype=float)
    distance = np.array([d for leg in route["legs"] for d in leg["annotation"]["distance"]], dtype=float)
    duration = np.array([d for leg in route["legs"] for d in leg["annotation"]["duration"]], dtype=float)
    duration = cap_speeds(distance, duration)
    # Leg boundaries are original vertex indices: they are always kept so stops stay on the line
    boundaries = np.cumsum([0] + [len(leg["annotation"]["distance"]) for leg in route["legs"]])
    kept: list[int] = []
    for lo, hi in zip(boundaries[:-1], boundaries[1:]):
        part = _simplify(coords[lo:hi + 1], SIMPLIFY_TOLERANCE_DEG)
        kept.extend(int(lo + i) for i in part)
    kept = sorted(set(kept))
    cum_d = np.concatenate([[0.0], np.cumsum(distance)])
    cum_t = np.concatenate([[0.0], np.cumsum(duration)])
    idx = np.array(kept)
    seg_m = np.diff(cum_d[idx])
    seg_s = np.diff(cum_t[idx])
    speed = np.where(seg_s > 0, seg_m / np.maximum(seg_s, 1e-6) * 3.6, 0.0)
    position = {int(v): i for i, v in enumerate(kept)}
    return {
        "coords": [[round(float(x), 5), round(float(y), 5)] for x, y in coords[idx]],
        "seg_s": [round(float(v), 1) for v in seg_s],
        "seg_kmh": [int(round(v)) for v in speed],
        "wp": [position[int(b)] for b in boundaries],
        "km": round(float(cum_d[-1]) / 1000, 1),
        "hours": round(float(cum_t[-1]) / 3600, 2),
    }


def road_route(points: list[list[float]]) -> dict:
    key = cache_key(points)
    with contextlib.closing(_connect()) as conn:
        row = conn.execute("SELECT payload FROM roads WHERE key = ?", (key,)).fetchone()
    if row:
        return json.loads(row[0])
    payload = build_payload(_fetch_osrm(points))
    with contextlib.closing(_connect()) as conn, conn:
        conn.execute("INSERT OR REPLACE INTO roads (key, payload) VALUES (?, ?)", (key, json.dumps(payload, separators=(",", ":"))))
    return payload
