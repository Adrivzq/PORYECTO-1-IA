from __future__ import annotations

import sqlite3
from functools import lru_cache

import numpy as np
import pandas as pd

from .config import DB_PATH, THERMAL_CLASSES

ORDER_QUERY = """
SELECT p.IdPedido AS order_id, p.FechaPedido AS order_date, p.IdCliente AS client_id,
       d.IdDestino AS dest_id, d.Ciudad AS dest_name, d.Latitud AS lat, d.Longitud AS lon,
       pr.Nombre AS province, d.EsCapital AS is_capital,
       SUM(l.Cantidad) AS units, COUNT(*) AS n_lines,
       SUM(l.Cantidad * pd.PrecioVenta) AS value,
       SUM(CASE WHEN pd.ClaseTermica = 'ambient' THEN l.Cantidad ELSE 0 END) AS ambient,
       SUM(CASE WHEN pd.ClaseTermica = 'chilled' THEN l.Cantidad ELSE 0 END) AS chilled,
       SUM(CASE WHEN pd.ClaseTermica = 'frozen' THEN l.Cantidad ELSE 0 END) AS frozen,
       MAX(pd.TiempoFabricacionMedioDias) AS max_fab,
       MIN(pd.CaducidadDias) AS min_shelf,
       MIN(pd.TiempoFabricacionMedioDias + pd.CaducidadDias) AS min_expiry_literal
FROM Pedidos p
JOIN Destinos d ON d.IdDestino = p.IdDestino
JOIN Provincias pr ON pr.IdProvincia = d.IdProvincia
JOIN LineasPedido l ON l.IdPedido = p.IdPedido
JOIN Productos pd ON pd.IdProducto = l.IdProducto
GROUP BY p.IdPedido
ORDER BY p.IdPedido
"""


def connect() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


@lru_cache(maxsize=4)
def _load_all_orders(db_path: str, mtime: float) -> pd.DataFrame:
    with sqlite3.connect(db_path) as con:
        frame = pd.read_sql_query(ORDER_QUERY, con)
    frame["order_date"] = pd.to_datetime(frame["order_date"])
    return frame


def load_orders() -> pd.DataFrame:
    return _load_all_orders(str(DB_PATH), DB_PATH.stat().st_mtime).copy()


def select_orders(n_orders: int, seed: int) -> pd.DataFrame:
    frame = load_orders()
    if n_orders >= len(frame):
        return frame
    rng = np.random.default_rng(seed)
    picked = rng.choice(len(frame), size=n_orders, replace=False)
    return frame.iloc[np.sort(picked)].reset_index(drop=True)


def load_depot() -> dict:
    with connect() as con:
        row = con.execute("SELECT Nombre, Latitud, Longitud FROM Depositos WHERE IdDeposito = 1").fetchone()
    return {"name": row[0], "lat": row[1], "lon": row[2]}


def load_destinations() -> pd.DataFrame:
    with connect() as con:
        return pd.read_sql_query(
            "SELECT d.IdDestino AS dest_id, d.Ciudad AS dest_name, d.Latitud AS lat, d.Longitud AS lon, "
            "pr.Nombre AS province, d.EsCapital AS is_capital FROM Destinos d "
            "JOIN Provincias pr ON pr.IdProvincia = d.IdProvincia",
            con,
        )


def dataset_summary() -> dict:
    with connect() as con:
        scalar = lambda q: con.execute(q).fetchone()[0]  # noqa: E731
        return {
            "orders": scalar("SELECT COUNT(*) FROM Pedidos"),
            "lines": scalar("SELECT COUNT(*) FROM LineasPedido"),
            "products": scalar("SELECT COUNT(*) FROM Productos"),
            "destinations": scalar("SELECT COUNT(*) FROM Destinos"),
            "provinces": scalar("SELECT COUNT(*) FROM Provincias"),
            "countries": [r[0] for r in con.execute("SELECT DISTINCT Pais FROM Destinos")],
            "thermal_classes": list(THERMAL_CLASSES),
        }
