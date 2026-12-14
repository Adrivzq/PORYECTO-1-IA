import pytest

from src.evaluation import assign_fleet, peak_concurrency, summarize, trip_schedule, validate_routes


@pytest.mark.unit
def test_trip_schedule_distance_and_time(tiny_instance):
    trip = trip_schedule(tiny_instance, [1])
    assert trip.km == pytest.approx(2 * tiny_instance.dist[0, 1])
    expected = 2 * tiny_instance.travel[0, 1] + tiny_instance.params.service_hours
    assert trip.duration == pytest.approx(expected)
    assert trip.feasible


@pytest.mark.unit
def test_departure_waits_for_the_slowest_order(tiny_instance):
    tiny_instance.ready[2] = tiny_instance.ready[1] + 24
    trip = trip_schedule(tiny_instance, [1, 2])
    assert trip.earliest_departure == pytest.approx(tiny_instance.ready[2])


@pytest.mark.unit
def test_overloaded_trip_is_flagged(tiny_instance):
    tiny_instance.demand[:] = tiny_instance.capacity
    assert not trip_schedule(tiny_instance, [1, 2]).feasible


@pytest.mark.unit
def test_validate_detects_missing_orders(tiny_instance):
    assert validate_routes(tiny_instance, [[1], [2]])
    assert not validate_routes(tiny_instance, [[1], [2], [3], [4]])


@pytest.mark.unit
def test_truck_is_reused_after_returning(tiny_instance):
    trips = [trip_schedule(tiny_instance, [1])]
    later = trip_schedule(tiny_instance, [2])
    later.earliest_departure += 200
    later.latest_departure += 200
    _, _, fleet = assign_fleet(tiny_instance, trips + [later])
    assert fleet == 1


@pytest.mark.unit
def test_simultaneous_trips_need_separate_trucks(tiny_instance):
    trips = [trip_schedule(tiny_instance, [1]), trip_schedule(tiny_instance, [2])]
    _, _, fleet = assign_fleet(tiny_instance, trips)
    assert fleet == 2
    assert peak_concurrency([t.earliest_departure for t in trips], trips) == 2


@pytest.mark.unit
def test_allowed_delay_reduces_the_fleet(tiny_instance):
    first, second = trip_schedule(tiny_instance, [1]), trip_schedule(tiny_instance, [2])
    _, _, without_delay = assign_fleet(tiny_instance, [first, second], max_delay_h=0)
    _, _, with_delay = assign_fleet(tiny_instance, [first, second], max_delay_h=80)
    assert with_delay < without_delay


@pytest.mark.unit
def test_summary_reports_full_on_time_delivery(tiny_instance):
    stats = summarize(tiny_instance, [[1, 2], [3, 4]])
    assert stats["on_time_pct"] == 100 and stats["trips"] == 2 and stats["cost"] > 0


@pytest.mark.unit
def test_model_chooses_waiting_only_when_it_saves_trucks(tiny_instance):
    from src.evaluation import choose_delay
    first = trip_schedule(tiny_instance, [1])
    second = trip_schedule(tiny_instance, [2])
    second.earliest_departure = first.earliest_departure
    second.latest_departure = first.earliest_departure + 80
    assert choose_delay(tiny_instance, [first, second]) > 0
    far = trip_schedule(tiny_instance, [1])
    far.earliest_departure, far.latest_departure = 500.0, 501.0
    assert choose_delay(tiny_instance, [first, far]) == 0


@pytest.mark.unit
def test_trucks_running_at_once_never_exceed_the_fleet(tiny_instance):
    stats = summarize(tiny_instance, [[1], [2], [3], [4]], max_delay_h=None)
    assert stats["peak_fleet"] <= stats["fleet"]
