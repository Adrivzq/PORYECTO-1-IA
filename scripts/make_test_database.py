"""Builds a test dump with the professors' schema: 500 orders, half ambient-only and half cold products."""
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.build_database import family_of, parse_table, random_quantity  # noqa: E402
from src.config import PRODUCT_FAMILY_CLASS, RAW_SQL_PATH  # noqa: E402

OUT_SQL = Path(__file__).resolve().parents[1] / "data" / "clean" / "BDIADelivery_prueba_500_mitad_frio.sql"
OUT_CSV = OUT_SQL.with_suffix(".csv")


def main(seed: int = 7) -> None:
    rng = np.random.default_rng(seed)
    sql = RAW_SQL_PATH.read_text(encoding="utf-8")
    products = {int(r[0]): r for r in parse_table(sql, "Productos")}
    destinations = {int(r[0]): r for r in parse_table(sql, "Destinos")}
    provinces = {int(r[0]): r[1] for r in parse_table(sql, "Provincias")}
    klass = {pid: PRODUCT_FAMILY_CLASS[family_of(r[1])] for pid, r in products.items()}
    ambient = np.array([p for p, k in klass.items() if k == "ambient"])
    chilled = np.array([p for p, k in klass.items() if k == "chilled"])
    frozen = np.array([p for p, k in klass.items() if k == "frozen"])
    dest_ids = np.array(sorted(destinations))

    kinds = np.array([True] * 250 + [False] * 250)  # True: ambient-only order
    rng.shuffle(kinds)
    orders, lines, flat = [], [], []
    for order_id, is_ambient in enumerate(kinds, start=1):
        date = f"2026-11-{25 + int(rng.integers(0, 5))} {int(rng.integers(7, 19)):02d}:{int(rng.integers(0, 60)):02d}:{int(rng.integers(0, 60)):02d}"
        client, dest = int(rng.integers(1, 501)), int(rng.choice(dest_ids))
        n_lines = int(rng.integers(40, 100))
        if is_ambient:
            picked = rng.choice(ambient, size=n_lines, replace=False)
        else:
            n_frozen = int(round(n_lines * 0.3))
            picked = np.concatenate([rng.choice(chilled, size=n_lines - n_frozen, replace=False),
                                     rng.choice(frozen, size=n_frozen, replace=False)])
        orders.append(f"({order_id},'{date}',{client},{dest})")
        d = destinations[dest]
        for number, product in enumerate(picked, start=1):
            qty = random_quantity(rng)
            lines.append(f"({order_id},{number},{int(product)},{qty})")
            pr = products[int(product)]
            flat.append(";".join(str(v) for v in (
                order_id, date, client, dest, d[1], d[2], provinces[int(d[3])], d[5], d[6], d[7],
                int(product), pr[1], pr[2], pr[3], pr[4], qty)))

    head = sql[:sql.index("-- Datos de Pedidos")]
    tail = sql[sql.index("COMMIT;", sql.index("-- Datos de LineasPedido")):]
    parts = [head, "-- Datos de Pedidos\n"]
    for i in range(0, len(orders), 1000):
        parts.append("INSERT INTO Pedidos (IdPedido, FechaPedido, IdCliente, IdDestino) VALUES\n" + ",\n".join(orders[i:i + 1000]) + ";\n")
    parts.append("COMMIT;\n\n-- Datos de LineasPedido\n")
    for i in range(0, len(lines), 1000):
        parts.append("INSERT INTO LineasPedido (IdPedido, NumeroLinea, IdProducto, Cantidad) VALUES\n" + ",\n".join(lines[i:i + 1000]) + ";\n")
    parts.append(tail)
    OUT_SQL.write_text("".join(parts), encoding="utf-8")
    header = "pedido;fecha;cliente;destino;direccion;ciudad;provincia;codigo_postal;latitud;longitud;producto;nombre_producto;precio_venta;dias_fabricacion;dias_caducidad;cantidad"
    OUT_CSV.write_text(header + "\n" + "\n".join(flat) + "\n", encoding="utf-8")
    print(OUT_SQL, len(orders), "pedidos", len(lines), "lineas")


if __name__ == "__main__":
    main()
