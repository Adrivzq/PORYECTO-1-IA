from __future__ import annotations

import csv
import io
import unicodedata
from datetime import datetime
from functools import lru_cache

import pandas as pd
from pydantic import BaseModel, Field

from .config import DB_PATH
from .repository import connect, load_destinations

MAX_ORDERS = 500
MAX_ERRORS = 15
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M")
COLUMN_ALIASES = {
    "order": {"pedido", "id_pedido", "idpedido", "order", "order_id"},
    "date": {"fecha", "fecha_pedido", "date", "order_date"},
    "dest": {"destino", "id_destino", "iddestino", "destination", "dest"},
    "product": {"producto", "id_producto", "idproducto", "product"},
    "qty": {"cantidad", "unidades", "qty", "quantity"},
    "client": {"cliente", "id_cliente", "idcliente", "client"},
}


class CustomOrder(BaseModel):
    id: int
    date: str
    dest: int
    client: int = 0
    label: str = ""
    lines: list[tuple[int, int]] = Field(min_length=1)


class OrdersError(ValueError):
    pass


def normalize(text: str) -> str:
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return plain.strip().lower()


@lru_cache(maxsize=2)
def _catalog(db_path: str) -> dict:
    with connect() as con:
        products = pd.read_sql_query(
            "SELECT IdProducto AS id, Nombre AS name, Familia AS family, ClaseTermica AS thermal, PrecioVenta AS price, "
            "TiempoFabricacionMedioDias AS fab, CaducidadDias AS shelf FROM Productos ORDER BY IdProducto", con)
    destinations = load_destinations()
    by_name = {normalize(n): int(i) for i, n in zip(destinations["dest_id"], destinations["dest_name"])}
    # A province name resolves to the hub of its capital city
    for dest_id, name in zip(destinations.loc[destinations["is_capital"] == 1, "dest_id"],
                             destinations.loc[destinations["is_capital"] == 1, "dest_name"]):
        by_name.setdefault(normalize(name.split(" - ")[0]), int(dest_id))
    return {
        "products": products.set_index("id"), "product_names": {normalize(n): int(i) for i, n in zip(products["id"], products["name"])},
        "destinations": destinations.set_index("dest_id"), "dest_names": by_name,
    }


def catalog() -> dict:
    return _catalog(str(DB_PATH))


def parse_date(text: str) -> datetime:
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt)
        except ValueError:
            continue
    raise ValueError(f"fecha no válida '{text}' (usa AAAA-MM-DD o DD/MM/AAAA)")


def resolve(value: str, ids, names: dict, label: str) -> int:
    text = value.strip()
    if text.lstrip("-").isdigit() and int(text) in ids:
        return int(text)
    if normalize(text) in names:
        return names[normalize(text)]
    raise ValueError(f"{label} desconocido '{text}'")


def parse_csv(text: str) -> tuple[list[dict], list[str]]:
    cat = catalog()
    errors: list[str] = []
    text = text.lstrip("﻿").strip()
    if not text:
        return [], ["El archivo está vacío"]
    delimiter = max(";,\t", key=lambda d: text.splitlines()[0].count(d))
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header = [normalize(h) for h in next(reader)]
    columns = {}
    for key, aliases in COLUMN_ALIASES.items():
        for position, name in enumerate(header):
            if name in aliases:
                columns[key] = position
                break
    missing = [k for k in ("order", "date", "dest", "product", "qty") if k not in columns]
    if missing:
        return [], [f"Faltan columnas: {', '.join(missing)}. Se esperan: pedido; fecha; destino; producto; cantidad"]

    orders: dict[str, dict] = {}
    for line_no, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        try:
            if len(row) <= max(columns.values()):
                raise ValueError("fila incompleta")
            key = row[columns["order"]].strip()
            dest = resolve(row[columns["dest"]], cat["destinations"].index, cat["dest_names"], "destino")
            product = resolve(row[columns["product"]], cat["products"].index, cat["product_names"], "producto")
            qty = int(float(row[columns["qty"]].replace(",", ".")))
            if qty <= 0:
                raise ValueError("la cantidad debe ser positiva")
            date = parse_date(row[columns["date"]])
            order = orders.setdefault(key, {"key": key, "date": date, "dest": dest, "lines": {}})
            if order["dest"] != dest:
                raise ValueError(f"el pedido {key} tiene varios destinos")
            order["lines"][product] = order["lines"].get(product, 0) + qty
        except (ValueError, KeyError) as exc:
            errors.append(f"Línea {line_no}: {exc}")
            if len(errors) >= MAX_ERRORS:
                errors.append("Demasiados errores: corrige los primeros y vuelve a probar")
                break
    if len(orders) > MAX_ORDERS:
        errors.append(f"Demasiados pedidos ({len(orders)}); el máximo es {MAX_ORDERS}")
    result = []
    for number, order in enumerate(orders.values(), start=1):
        result.append({"id": number, "label": order["key"], "date": order["date"].strftime("%Y-%m-%d %H:%M:%S"),
                       "dest": order["dest"], "client": 0, "lines": [[p, q] for p, q in order["lines"].items()]})
    return result, errors


def orders_frame(orders: list[CustomOrder]) -> pd.DataFrame:
    # Aggregate the order lines with the same columns the database query produces
    cat = catalog()
    products, destinations = cat["products"], cat["destinations"]
    rows = []
    for order in orders:
        if order.dest not in destinations.index:
            raise OrdersError(f"Pedido {order.id}: destino desconocido {order.dest}")
        if any(product not in products.index for product, _ in order.lines):
            raise OrdersError(f"Pedido {order.id}: producto desconocido")
        qty = pd.Series({p: q for p, q in order.lines})
        info = products.loc[qty.index]
        dest = destinations.loc[order.dest]
        by_class = {c: float(qty[info["thermal"] == c].sum()) for c in ("ambient", "chilled", "frozen")}
        rows.append({
            "order_id": order.id, "order_label": order.label or str(order.id), "order_date": pd.Timestamp(parse_date(order.date)), "client_id": order.client,
            "dest_id": order.dest, "dest_name": dest["dest_name"], "lat": dest["lat"], "lon": dest["lon"],
            "province": dest["province"], "is_capital": dest["is_capital"],
            "units": float(qty.sum()), "n_lines": len(qty), "value": float((qty * info["price"]).sum()),
            **by_class, "max_fab": int(info["fab"].max()), "min_shelf": int(info["shelf"].min()),
            "min_expiry_literal": int((info["fab"] + info["shelf"]).min()),
        })
    return pd.DataFrame(rows)


def template_csv() -> str:
    # A few real lines from the database so the format is easy to copy
    with connect() as con:
        data = con.execute(
            "SELECT p.IdPedido, substr(p.FechaPedido, 1, 10), d.Ciudad, pr.Nombre, l.Cantidad FROM Pedidos p "
            "JOIN Destinos d ON d.IdDestino = p.IdDestino JOIN LineasPedido l ON l.IdPedido = p.IdPedido "
            "JOIN Productos pr ON pr.IdProducto = l.IdProducto WHERE p.IdPedido IN (1, 2, 3) "
            "AND l.NumeroLinea <= 4 ORDER BY p.IdPedido, l.NumeroLinea"
        ).fetchall()
    lines = ["pedido;fecha;destino;producto;cantidad"] + [";".join(str(v) for v in row) for row in data]
    return "\n".join(lines) + "\n"


def catalog_csv(kind: str) -> str:
    cat = catalog()
    if kind == "destinos":
        frame = cat["destinations"].reset_index()[["dest_id", "dest_name", "province", "lat", "lon"]]
        frame.columns = ["id", "nombre", "provincia", "latitud", "longitud"]
    else:
        frame = cat["products"].reset_index()[["id", "name", "family", "thermal", "price", "fab", "shelf"]]
        frame.columns = ["id", "nombre", "familia", "clase_termica", "precio", "dias_fabricacion", "dias_caducidad"]
    return frame.to_csv(sep=";", index=False)
