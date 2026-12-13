from __future__ import annotations

import re
import sqlite3
import sys
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import (  # noqa: E402
    DB_PATH,
    DEPOT_LAT,
    DEPOT_LON,
    DEPOT_NAME,
    PRODUCT_FAMILY_CLASS,
    RAW_SQL_PATH,
)

TARGET_ORDERS = 500
MEAN_LINES = 100
SEED = 7

# Provincial capitals (name, latitude, longitude) in the same order as the Provincias table
CAPITALS = [
    ("Vitoria-Gasteiz", 42.8467, -2.6716), ("Albacete", 38.9943, -1.8585),
    ("Alicante", 38.3452, -0.4810), ("Almería", 36.8340, -2.4637),
    ("Oviedo", 43.3614, -5.8494), ("Ávila", 40.6564, -4.6818),
    ("Badajoz", 38.8794, -6.9707), ("Barcelona", 41.3874, 2.1686),
    ("Burgos", 42.3439, -3.6969), ("Cáceres", 39.4753, -6.3724),
    ("Cádiz", 36.5271, -6.2886), ("Santander", 43.4623, -3.8099),
    ("Castellón de la Plana", 39.9864, -0.0513), ("Ciudad Real", 38.9863, -3.9291),
    ("Córdoba", 37.8882, -4.7794), ("A Coruña", 43.3623, -8.4115),
    ("Cuenca", 40.0704, -2.1374), ("Girona", 41.9794, 2.8214),
    ("Granada", 37.1773, -3.5986), ("Guadalajara", 40.6337, -3.1667),
    ("San Sebastián", 43.3183, -1.9812), ("Huelva", 37.2614, -6.9447),
    ("Huesca", 42.1401, -0.4089), ("Jaén", 37.7796, -3.7849),
    ("León", 42.5987, -5.5671), ("Lleida", 41.6176, 0.6200),
    ("Lugo", 43.0097, -7.5568), ("Madrid", 40.4168, -3.7038),
    ("Málaga", 36.7213, -4.4214), ("Murcia", 37.9922, -1.1307),
    ("Pamplona", 42.8125, -1.6458), ("Ourense", 42.3358, -7.8639),
    ("Palencia", 42.0096, -4.5288), ("Pontevedra", 42.4310, -8.6444),
    ("Logroño", 42.4627, -2.4450), ("Salamanca", 40.9701, -5.6635),
    ("Segovia", 40.9429, -4.1088), ("Sevilla", 37.3891, -5.9845),
    ("Soria", 41.7636, -2.4649), ("Tarragona", 41.1189, 1.2445),
    ("Teruel", 40.3456, -1.1065), ("Toledo", 39.8628, -4.0273),
    ("Valencia", 39.4699, -0.3763), ("Valladolid", 41.6523, -4.7245),
    ("Bilbao", 43.2630, -2.9350), ("Zamora", 41.5033, -5.7446),
    ("Zaragoza", 41.6488, -0.8891),
]

SCHEMA = """
CREATE TABLE Depositos (
    IdDeposito INTEGER PRIMARY KEY, Nombre TEXT NOT NULL, Latitud REAL NOT NULL, Longitud REAL NOT NULL
);
CREATE TABLE Provincias (
    IdProvincia INTEGER PRIMARY KEY, Nombre TEXT NOT NULL,
    Capital TEXT NOT NULL, CapitalLat REAL NOT NULL, CapitalLon REAL NOT NULL
);
CREATE TABLE Clientes (
    IdCliente INTEGER PRIMARY KEY, Nombre TEXT NOT NULL, CIF TEXT UNIQUE, Telefono TEXT, Email TEXT
);
CREATE TABLE Destinos (
    IdDestino INTEGER PRIMARY KEY, Direccion TEXT NOT NULL, Ciudad TEXT NOT NULL,
    IdProvincia INTEGER NOT NULL REFERENCES Provincias(IdProvincia), Pais TEXT NOT NULL,
    CodigoPostal TEXT, Latitud REAL NOT NULL, Longitud REAL NOT NULL, EsCapital INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE Productos (
    IdProducto INTEGER PRIMARY KEY, Nombre TEXT NOT NULL, Familia TEXT NOT NULL, ClaseTermica TEXT NOT NULL,
    PrecioVenta REAL NOT NULL, TiempoFabricacionMedioDias INTEGER NOT NULL, CaducidadDias INTEGER NOT NULL
);
CREATE TABLE Pedidos (
    IdPedido INTEGER PRIMARY KEY, FechaPedido TEXT NOT NULL,
    IdCliente INTEGER NOT NULL REFERENCES Clientes(IdCliente),
    IdDestino INTEGER NOT NULL REFERENCES Destinos(IdDestino), Origen TEXT NOT NULL
);
CREATE TABLE LineasPedido (
    IdPedido INTEGER NOT NULL REFERENCES Pedidos(IdPedido), NumeroLinea INTEGER NOT NULL,
    IdProducto INTEGER NOT NULL REFERENCES Productos(IdProducto), Cantidad INTEGER NOT NULL,
    PRIMARY KEY (IdPedido, NumeroLinea)
);
CREATE INDEX idx_lineas_producto ON LineasPedido(IdProducto);
CREATE INDEX idx_pedidos_destino ON Pedidos(IdDestino);
"""


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def parse_table(sql: str, table: str) -> list[list[str]]:
    rows: list[list[str]] = []
    pattern = r"INSERT INTO %s \([^)]*\) VALUES\s*(.*?);\n" % table
    for match in re.finditer(pattern, sql, re.S):
        for line in match.group(1).split("\n"):
            line = line.strip().rstrip(",")
            if not line.startswith("("):
                continue
            line = re.sub(r",ST_GeomFromText\(.*\)\)$", ")", line)
            tokens = re.findall(r"'((?:[^']|'')*)'|([^,]+)", line[1:-1])
            rows.append([(quoted if quoted else plain).strip() for quoted, plain in tokens])
    return rows


def family_of(product_name: str) -> str:
    return re.sub(r"\s+\d+$", "", strip_accents(product_name))


def random_quantity(rng: np.random.Generator) -> int:
    roll = rng.random()
    if roll < 0.60:
        return int(rng.integers(1, 26))
    if roll < 0.90:
        return int(rng.integers(25, 125))
    return int(rng.integers(125, 501))


def build(db_path: Path = DB_PATH, sql_path: Path = RAW_SQL_PATH) -> dict:
    sql = sql_path.read_text(encoding="utf-8")
    rng = np.random.default_rng(SEED)

    provinces = parse_table(sql, "Provincias")
    clients = parse_table(sql, "Clientes")
    destinations = parse_table(sql, "Destinos")
    products = parse_table(sql, "Productos")
    orders = parse_table(sql, "Pedidos")
    lines = parse_table(sql, "LineasPedido")
    assert len(provinces) == len(CAPITALS) == 47

    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA)
    con.execute("INSERT INTO Depositos VALUES (1, ?, ?, ?)", (DEPOT_NAME, DEPOT_LAT, DEPOT_LON))

    for (pid, name), (capital, lat, lon) in zip(provinces, CAPITALS):
        con.execute("INSERT INTO Provincias VALUES (?,?,?,?,?)", (int(pid), name, capital, lat, lon))
    con.executemany(
        "INSERT INTO Clientes VALUES (?,?,?,?,?)", [(int(r[0]), r[1], r[2], r[3], r[4]) for r in clients]
    )

    # Keep the original logistic centres but give them readable names
    capital_by_province = {int(p[0]): c[0] for p, c in zip(provinces, CAPITALS)}
    per_province: dict[int, int] = {}
    dest_rows = []
    for r in destinations:
        province_id = int(r[3])
        per_province[province_id] = per_province.get(province_id, 0) + 1
        city = f"{capital_by_province[province_id]} - Centro logístico {per_province[province_id]}"
        dest_rows.append((int(r[0]), r[1], city, province_id, "España", r[5], float(r[6]), float(r[7]), 0))
    # One hub per provincial capital (required by the statement)
    next_id = max(d[0] for d in dest_rows) + 1
    for i, (capital, lat, lon) in enumerate(CAPITALS):
        dest_rows.append((next_id + i, f"Polígono logístico de {capital}", f"{capital} - Hub capital", i + 1,
                          "España", "", lat, lon, 1))
    con.executemany("INSERT INTO Destinos VALUES (?,?,?,?,?,?,?,?,?)", dest_rows)

    product_rows = []
    for r in products:
        family = family_of(r[1])
        product_rows.append(
            (int(r[0]), r[1], family, PRODUCT_FAMILY_CLASS[family], float(r[2]), int(r[3]), int(r[4]))
        )
    con.executemany("INSERT INTO Productos VALUES (?,?,?,?,?,?,?)", product_rows)

    order_rows = [(int(r[0]), r[1], int(r[2]), int(r[3]), "dump") for r in orders]
    line_rows = [(int(r[0]), int(r[1]), int(r[2]), int(r[3])) for r in lines]

    # The dump only holds 133 orders: extend it to the 500 simultaneous orders of the statement
    base_date = datetime.strptime(orders[0][1], "%Y-%m-%d %H:%M:%S")
    dest_ids = [d[0] for d in dest_rows]
    used_products = sorted({int(r[2]) for r in lines})
    for order_id in range(len(order_rows) + 1, TARGET_ORDERS + 1):
        date = base_date + timedelta(days=int(rng.integers(0, 5)), seconds=int(rng.integers(0, 3600)))
        order_rows.append((order_id, date.strftime("%Y-%m-%d %H:%M:%S"), int(rng.integers(1, 501)),
                           int(rng.choice(dest_ids)), "generado"))
        n_lines = int(np.clip(rng.normal(MEAN_LINES, 15), 50, 150))
        chosen = rng.choice(used_products, size=n_lines, replace=False)
        for number, product_id in enumerate(chosen, start=1):
            line_rows.append((order_id, number, int(product_id), random_quantity(rng)))
    con.executemany("INSERT INTO Pedidos VALUES (?,?,?,?,?)", order_rows)
    con.executemany("INSERT INTO LineasPedido VALUES (?,?,?,?)", line_rows)
    con.commit()

    summary = {
        "provincias": con.execute("SELECT COUNT(*) FROM Provincias").fetchone()[0],
        "destinos": con.execute("SELECT COUNT(*) FROM Destinos").fetchone()[0],
        "productos": con.execute("SELECT COUNT(*) FROM Productos").fetchone()[0],
        "pedidos": con.execute("SELECT COUNT(*) FROM Pedidos").fetchone()[0],
        "lineas": con.execute("SELECT COUNT(*) FROM LineasPedido").fetchone()[0],
        "paises": [r[0] for r in con.execute("SELECT DISTINCT Pais FROM Destinos")],
    }
    con.execute("VACUUM")
    con.close()
    return summary


if __name__ == "__main__":
    # Optional arguments: source .sql dump and output .db file
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else RAW_SQL_PATH
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else DB_PATH
    print(build(target, source))
