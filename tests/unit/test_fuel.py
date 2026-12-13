import pytest

from src import fuel


@pytest.mark.unit
def test_parse_price_uses_median_and_comma_decimals():
    payload = {"ListaEESSPrecio": [{"Precio Gasoleo A": "1,400"}, {"Precio Gasoleo A": "1,500"},
                                   {"Precio Gasoleo A": "9,900"}, {"Precio Gasoleo A": ""}]}
    assert fuel.parse_price(payload) == pytest.approx(1.5)


@pytest.mark.unit
def test_parse_price_rejects_empty_response():
    with pytest.raises(ValueError):
        fuel.parse_price({"ListaEESSPrecio": []})


@pytest.mark.unit
def test_cost_per_km_follows_the_diesel_price(monkeypatch):
    monkeypatch.setattr(fuel, "diesel_info", lambda: {"price": 1.5})
    base = fuel.cost_per_km_auto()
    monkeypatch.setattr(fuel, "diesel_info", lambda: {"price": 1.8})
    assert fuel.cost_per_km_auto() == pytest.approx(base + 0.3 * fuel.FUEL_L_PER_KM, abs=1e-3)
    assert 0.9 < base < 1.4


@pytest.mark.unit
def test_falls_back_to_reference_price_without_data(monkeypatch, tmp_path):
    monkeypatch.setattr(fuel, "FUEL_CACHE_PATH", tmp_path / "none.json")
    monkeypatch.setattr(fuel, "_state", {"price": None, "date": None, "fetched": 0.0, "failed": 0.0, "running": True})
    info = fuel.diesel_info()
    assert info["price"] == fuel.FUEL_REFERENCE_PRICE and not info["live"]
