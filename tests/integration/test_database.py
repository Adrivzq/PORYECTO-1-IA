import pytest

from src.repository import connect, dataset_summary, load_orders


@pytest.mark.integration
def test_database_is_spain_only():
    summary = dataset_summary()
    assert summary["countries"] == ["España"]
    assert summary["provinces"] == 47


@pytest.mark.integration
def test_one_hub_per_provincial_capital():
    with connect() as con:
        hubs = con.execute("SELECT COUNT(DISTINCT IdProvincia) FROM Destinos WHERE EsCapital = 1").fetchone()[0]
    assert hubs == 47


@pytest.mark.integration
def test_destinations_inside_peninsular_bounding_box():
    with connect() as con:
        lat, lon = con.execute("SELECT MIN(Latitud), MIN(Longitud) FROM Destinos").fetchone()
        top, east = con.execute("SELECT MAX(Latitud), MAX(Longitud) FROM Destinos").fetchone()
    assert 35.9 < lat and top < 44.0 and -9.5 < lon and east < 4.5


@pytest.mark.integration
def test_orders_match_the_statement_volume():
    orders = load_orders()
    assert len(orders) == 500
    assert 90 <= orders["n_lines"].mean() <= 140
    assert orders["units"].min() > 0


@pytest.mark.integration
def test_referential_integrity():
    with connect() as con:
        orphans = con.execute(
            "SELECT COUNT(*) FROM LineasPedido l LEFT JOIN Productos p ON p.IdProducto = l.IdProducto "
            "WHERE p.IdProducto IS NULL").fetchone()[0]
        bad_qty = con.execute("SELECT COUNT(*) FROM LineasPedido WHERE Cantidad NOT BETWEEN 1 AND 500").fetchone()[0]
    assert orphans == 0 and bad_qty == 0
