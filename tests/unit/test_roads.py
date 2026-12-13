import numpy as np
import pytest

from src import roads


def fake_route():
    # Two legs along a gently curved line with a constant 25 m/s speed
    xs = np.linspace(2.0, 3.0, 41)
    ys = 41.0 + 0.01 * np.sin(xs * 20)
    coords = [[float(x), float(y)] for x, y in zip(xs, ys)]
    legs = [{"annotation": {"distance": [2500.0] * 20, "duration": [100.0] * 20}},
            {"annotation": {"distance": [2500.0] * 20, "duration": [100.0] * 20}}]
    return {"geometry": {"coordinates": coords}, "legs": legs}


@pytest.mark.unit
def test_payload_keeps_totals_and_waypoints():
    payload = roads.build_payload(fake_route())
    assert payload["km"] == pytest.approx(100.0)
    assert sum(payload["seg_s"]) == pytest.approx(4000.0)
    assert len(payload["wp"]) == 3 and payload["wp"][0] == 0 and payload["wp"][-1] == len(payload["coords"]) - 1
    assert len(payload["seg_kmh"]) == len(payload["coords"]) - 1


@pytest.mark.unit
def test_payload_speed_is_consistent_with_annotations():
    payload = roads.build_payload(fake_route())
    assert all(kmh == 90 for kmh in payload["seg_kmh"])


@pytest.mark.unit
def test_simplification_reduces_points():
    payload = roads.build_payload(fake_route())
    assert len(payload["coords"]) < 41


@pytest.mark.unit
def test_road_route_uses_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(roads, "ROAD_CACHE_PATH", tmp_path / "cache.db")
    calls = []
    monkeypatch.setattr(roads, "_fetch_osrm", lambda points: calls.append(points) or fake_route())
    points = [[2.0, 41.0], [2.5, 41.0], [3.0, 41.0]]
    first = roads.road_route(points)
    second = roads.road_route(points)
    assert first == second and len(calls) == 1


@pytest.mark.unit
def test_speed_is_capped_by_road_type():
    distance = np.array([33000.0, 22000.0, 11000.0])  # 1000 s each: 119 km/h, 79 km/h and 40 km/h
    duration = np.array([1000.0, 1000.0, 1000.0])
    capped = roads.cap_speeds(distance, duration)
    speeds = distance / capped * 3.6
    assert speeds[0] == pytest.approx(90.0)
    assert speeds[1] == pytest.approx(79.2)
    assert speeds[2] == pytest.approx(39.6)
