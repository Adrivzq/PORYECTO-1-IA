from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import DEPOT_LAT, DEPOT_LON, TRAINING_REPORT_PATH  # noqa: E402
from src.repository import load_destinations, load_orders  # noqa: E402

FIG = ROOT / "docs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

INK, TEAL, BLUE, AMBER, ICE, VIOLET, GRAY, LIGHT = (
    "#0E1A1F", "#0EA5A4", "#2F80ED", "#E6A93A", "#3BB4E0", "#8B7CF6", "#7A8B91", "#F2F7F7")
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#B9C6C8", "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})


def canvas(width, height):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, fc="#FFFFFF", ec=TEAL, fs=9, bold=False, color=INK, lw=1.4):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color,
            fontweight="bold" if bold else "normal", linespacing=1.35)


def arrow(ax, p, q, label=None, color=GRAY, style="-|>", rad=0.0, fs=8):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=13, color=color, lw=1.5,
                                 connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 0.12, label, ha="center", fontsize=fs, color=GRAY)


def save(fig, name):
    fig.savefig(FIG / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def architecture():
    fig, ax = canvas(11.3, 8.0)
    layers = [
        (6.0, "PRESENTACIÓN · navegador", TEAL, [("Mapa MapLibre\n(OpenFreeMap + OSRM)", 0.4), ("Paneles de escenario\ny resultados", 3.1),
                                                 ("Simulación y\nGantt de flota", 5.8), ("Comparador y\ninforme del modelo", 8.5)]),
        (4.2, "API · FastAPI (Python)", BLUE, [("/api/scenario", 0.4), ("/api/plan", 3.1), ("/api/compare", 5.8), ("/api/model-report", 8.5)]),
        (2.4, "NÚCLEO DE OPTIMIZACIÓN", VIOLET, [("Constructor de\ninstancia", 0.4), ("Motores de ruta\nOR-Tools · MLP · reglas", 3.1),
                                                  ("Evaluador y validador\nde rutas", 5.8), ("Planificador de flota\nmínima", 8.5)]),
        (0.6, "DATOS Y MODELOS", AMBER, [("SQLite\nia_delivery.db", 0.4), ("Pesos de la red\nneural_policy.npz", 3.1),
                                          ("Informe de entrenamiento\n(JSON)", 5.8), ("Benchmark y\nfiguras", 8.5)]),
    ]
    for y, title, color, items in layers:
        ax.add_patch(FancyBboxPatch((0.15, y - 0.12), 11.0, 1.45, boxstyle="round,pad=0.02,rounding_size=0.15", fc=LIGHT, ec=color, lw=1.6))
        ax.text(0.35, y + 1.17, title, fontsize=9, fontweight="bold", color=color)
        for text, x in items:
            box(ax, x + 0.05, y + 0.05, 2.4, 0.72, text, ec=color, fs=8.6)
    for y in (5.45, 3.65, 1.85):
        arrow(ax, (5.65, y + 0.55), (5.65, y - 0.05), color=GRAY, style="<|-|>")
    ax.text(5.65, 7.75, "Arquitectura del sistema IA Delivery", ha="center", fontsize=13, fontweight="bold", color=INK)
    save(fig, "arquitectura.png")


def planning_flow():
    fig, ax = canvas(11, 4.6)
    steps = [("1. Selección de\npedidos", TEAL), ("2. Fechas de\nfabricación y\ncaducidad", TEAL), ("3. Matriz de\ndistancias\n(Haversine × 1,25)", BLUE),
             ("4. Filtro de pedidos\ninviables", BLUE), ("5. Motor de rutas\n(OR-Tools / MLP)", VIOLET),
             ("6. Validación de\ncapacidad y\ncaducidad", VIOLET), ("7. Asignación de\nflota mínima", AMBER), ("8. KPIs y JSON\npara el mapa", AMBER)]
    for i, (text, color) in enumerate(steps):
        x, y = 0.3 + (i % 4) * 2.7, 3.0 if i < 4 else 0.9
        box(ax, x, y, 2.2, 1.15, text, ec=color, fs=9, bold=False)
        if i % 4 != 3:
            arrow(ax, (x + 2.25, y + 0.57), (x + 2.7 - 0.05, y + 0.57))
    arrow(ax, (9.2, 3.0), (1.4, 2.05), rad=0.0)
    ax.text(5.4, 4.45, "Flujo de planificación de rutas", ha="center", fontsize=12, fontweight="bold")
    save(fig, "flujo_planificacion.png")


def use_cases():
    fig, ax = canvas(11, 6.8)
    ax.add_patch(FancyBboxPatch((2.6, 0.3), 7.9, 5.9, boxstyle="round,pad=0.02,rounding_size=0.2", fc=LIGHT, ec=TEAL, lw=1.6))
    ax.text(6.55, 5.95, "Sistema IA Delivery", ha="center", fontsize=10, fontweight="bold", color=TEAL)
    cases = [("CU1 Configurar escenario", 4.4, 5.2), ("CU2 Calcular rutas", 4.4, 4.2), ("CU3 Elegir motor\nOR-Tools / red neuronal", 4.4, 3.1),
             ("CU4 Consultar ruta\ny entregas", 8.4, 5.2), ("CU5 Ver flota mínima\ne inversión", 8.4, 4.2),
             ("CU6 Simular la\ncirculación de camiones", 8.4, 3.1), ("CU7 Comparar motores", 4.4, 1.9),
             ("CU8 Consultar el informe\ndel modelo IA", 8.4, 1.9), ("CU9 Reentrenar la red", 6.4, 0.8)]
    for text, x, y in cases:
        ax.add_patch(Ellipse((x, y), 3.3, 0.85, fc="white", ec=BLUE, lw=1.3))
        ax.text(x, y, text, ha="center", va="center", fontsize=8.2)
    actors = [("Planificador\nlogístico", 1.1, 4.4), ("Responsable\nde flota", 1.1, 2.6), ("Equipo\nde datos", 1.1, 0.9)]
    for text, x, y in actors:
        ax.add_patch(plt.Circle((x, y + 0.55), 0.2, fc=INK))
        ax.plot([x, x], [y + 0.35, y - 0.1], color=INK, lw=2)
        ax.plot([x - 0.3, x + 0.3], [y + 0.2, y + 0.2], color=INK, lw=2)
        ax.plot([x, x - 0.25], [y - 0.1, y - 0.5], color=INK, lw=2)
        ax.plot([x, x + 0.25], [y - 0.1, y - 0.5], color=INK, lw=2)
        ax.text(x, y - 0.95, text, ha="center", fontsize=8.5, fontweight="bold")
    links = [(0, [0, 1, 2, 3, 5, 6]), (1, [3, 4, 6, 7]), (2, [7, 8])]
    for actor, idx in links:
        ax_, ay_ = actors[actor][1] + 0.3, actors[actor][2] + 0.2
        for i in idx:
            _, cx, cy = cases[i]
            ax.plot([ax_, cx - 1.65], [ay_, cy], color="#B9C6C8", lw=1)
    save(fig, "casos_uso.png")


def data_model():
    fig, ax = canvas(11, 6.8)
    tables = {
        "Clientes": (0.3, 4.2, ["IdCliente (PK)", "Nombre", "CIF", "Telefono", "Email"], BLUE),
        "Pedidos": (3.9, 4.2, ["IdPedido (PK)", "FechaPedido", "IdCliente (FK)", "IdDestino (FK)", "Origen"], TEAL),
        "Destinos": (7.5, 4.2, ["IdDestino (PK)", "Ciudad / Direccion", "IdProvincia (FK)", "Latitud, Longitud", "EsCapital"], BLUE),
        "LineasPedido": (3.9, 1.5, ["IdPedido (PK, FK)", "NumeroLinea (PK)", "IdProducto (FK)", "Cantidad"], TEAL),
        "Productos": (0.3, 0.6, ["IdProducto (PK)", "Nombre, Familia", "ClaseTermica", "PrecioVenta", "TiempoFabricacionMedioDias", "CaducidadDias"], AMBER),
        "Provincias": (7.5, 2.2, ["IdProvincia (PK)", "Nombre", "Capital, CapitalLat/Lon"], BLUE),
        "Depositos": (7.5, 0.3, ["IdDeposito (PK)", "Nombre", "Latitud, Longitud"], VIOLET),
    }
    row = 0.27
    for name, (x, y, fields, color) in tables.items():
        h = 0.36 + row * len(fields) + 0.12
        ax.add_patch(FancyBboxPatch((x, y), 3.0, h, boxstyle="round,pad=0.01,rounding_size=0.08", fc="white", ec=color, lw=1.5))
        ax.add_patch(FancyBboxPatch((x, y + h - 0.36), 3.0, 0.36, boxstyle="round,pad=0.01,rounding_size=0.08", fc=color, ec=color))
        ax.text(x + 1.5, y + h - 0.18, name, ha="center", va="center", color="white", fontweight="bold", fontsize=9)
        for i, field in enumerate(fields):
            ax.text(x + 0.14, y + h - 0.36 - row * (i + 0.65), field, fontsize=7.8, va="center")
    for q, p in [((3.3, 5.1), (3.9, 5.1)), ((6.9, 5.1), (7.5, 5.1)), ((5.4, 4.2), (5.4, 3.0)), ((3.9, 2.0), (3.3, 2.0)), ((9.0, 4.2), (9.0, 3.45))]:
        arrow(ax, p, q, color=INK, style="-|>")
    ax.text(5.5, 6.5, "Modelo de datos (SQLite) tras la adaptación a España", ha="center", fontsize=12, fontweight="bold")
    save(fig, "modelo_datos.png")


def network_diagram():
    fig, ax = canvas(11, 5.4)
    layers = [("17 variables\ndel candidato", 17, "#D6EEF0"), ("Capa oculta 1\n64 neuronas · ReLU", 8, "#D8E6FB"),
              ("Capa oculta 2\n64 neuronas · ReLU", 8, "#D8E6FB"), ("Puntuación\ndel candidato", 1, "#E5E0FD")]
    xs = [1.4, 4.0, 6.6, 9.0]
    coords = []
    for (label, n, color), x in zip(layers, xs):
        ys = np.linspace(1.5, 4.3, n) if n > 1 else [2.9]
        coords.append([(x, y) for y in ys])
        for y in ys:
            ax.add_patch(plt.Circle((x, y), 0.11 if n > 8 else 0.15, fc=color, ec=TEAL, lw=1))
        ax.text(x, 0.55, label, ha="center", fontsize=9)
    rng = np.random.default_rng(1)
    for a, b in zip(coords[:-1], coords[1:]):
        for p in a:
            for q in rng.choice(len(b), size=min(3, len(b)), replace=False):
                ax.plot([p[0], b[q][0]], [p[1], b[q][1]], color="#B9C6C8", lw=0.5, zorder=0)
    box(ax, 9.9, 2.45, 1.0, 0.9, "softmax\nentre\ncandidatos", ec=VIOLET, fs=8)
    arrow(ax, (9.2, 2.9), (9.9, 2.9))
    ax.text(5.5, 5.15, "Red neuronal de decisión (MLP): puntúa cada pedido candidato", ha="center", fontsize=12, fontweight="bold")
    save(fig, "red_neuronal.png")


def training_pipeline():
    fig, ax = canvas(11, 3.6)
    steps = [("Escenarios\naleatorios\n(600)", TEAL), ("OR-Tools\nresuelve cada\nescenario", BLUE), ("Rutas de\nreferencia", BLUE),
             ("Reproducción\npaso a paso:\n(estado, candidatos)", VIOLET), ("Dataset\nsupervisado", AMBER), ("Entrenar MLP,\nRegresión y\nRandom Forest", VIOLET),
             ("Evaluar en\nescenarios\nnuevos", TEAL)]
    w = 1.3
    for i, (text, color) in enumerate(steps):
        x = 0.2 + i * 1.55
        box(ax, x, 1.2, w, 1.4, text, ec=color, fs=8)
        if i < len(steps) - 1:
            arrow(ax, (x + w + 0.02, 1.9), (x + 1.55 - 0.02, 1.9))
    ax.text(5.5, 3.2, "Pipeline de entrenamiento por imitación", ha="center", fontsize=12, fontweight="bold")
    ax.text(5.5, 0.6, "Pesos exportados a NumPy (neural_policy.npz): la aplicación no necesita PyTorch para ejecutarse", ha="center", fontsize=8.5, color=GRAY)
    save(fig, "pipeline_entrenamiento.png")


def data_figures():
    orders = load_orders()
    dest = load_destinations()
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.3))
    axes[0].hist(orders["units"], bins=30, color=TEAL)
    axes[0].set(title="Unidades por pedido", xlabel="unidades", ylabel="pedidos")
    axes[1].hist(orders["n_lines"], bins=25, color=BLUE)
    axes[1].set(title="Líneas por pedido", xlabel="líneas")
    shares = orders[["ambient", "chilled", "frozen"]].sum()
    axes[2].pie(shares, labels=["Ambiente", "Refrigerado", "Congelado"], colors=[AMBER, ICE, VIOLET], autopct="%1.0f%%",
                wedgeprops={"width": 0.45, "edgecolor": "white"}, textprops={"fontsize": 8})
    axes[2].set_title("Reparto térmico de la carga")
    fig.tight_layout()
    save(fig, "dataset_pedidos.png")

    fig, ax = plt.subplots(figsize=(6.2, 5))
    ax.scatter(dest["lon"], dest["lat"], s=5, c=TEAL, alpha=0.55, label="Centros logísticos (1.547)")
    hubs = dest[dest["is_capital"] == 1]
    ax.scatter(hubs["lon"], hubs["lat"], s=22, c=BLUE, label="Hub por capital de provincia (47)")
    ax.scatter([DEPOT_LON], [DEPOT_LAT], s=160, c="#EF5B4C", marker="*", label="Planta de Mataró", zorder=5)
    ax.set(xlabel="longitud", ylabel="latitud", title="Destinos de reparto (solo España peninsular)")
    ax.set_aspect(1.25)
    ax.legend(fontsize=7.5, loc="lower left", frameon=False)
    save(fig, "mapa_destinos.png")


def model_figures():
    if not TRAINING_REPORT_PATH.exists():
        return
    report = json.loads(TRAINING_REPORT_PATH.read_text(encoding="utf-8"))
    selected = next(c for c in report["mlp_configs"] if c["hidden"] == report["selected_hidden"])

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6))
    axes[0].plot(selected["history"]["train_loss"], color=TEAL, lw=2, label="entrenamiento")
    axes[0].plot(selected["history"]["val_loss"], color=VIOLET, lw=2, label="validación")
    axes[0].set(title="Curva de aprendizaje de la red elegida", xlabel="época", ylabel="entropía cruzada")
    axes[0].legend(frameon=False)
    for cfg, color in zip(report["mlp_configs"], (ICE, TEAL, VIOLET)):
        axes[1].plot(cfg["history"]["val_top1"], color=color, lw=2, label="x".join(map(str, cfg["hidden"])))
    axes[1].set(title="Acierto en validación por arquitectura", xlabel="época", ylabel="acierto top-1")
    axes[1].legend(frameon=False, title="capas ocultas", fontsize=8)
    fig.tight_layout()
    save(fig, "entrenamiento_curvas.png")

    names = {"nearest": "Vecino más\npróximo", "logistic_regression": "Regresión\nlogística", "random_forest": "Random\nForest", "mlp": "Red neuronal\n(MLP)"}
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6))
    x = np.arange(len(names))
    top1 = [report["ranking"][k]["top1"] * 100 for k in names]
    top3 = [report["ranking"][k]["top3"] * 100 for k in names]
    axes[0].bar(x - 0.2, top1, 0.4, color=TEAL, label="top-1")
    axes[0].bar(x + 0.2, top3, 0.4, color=ICE, label="top-3")
    axes[0].set_xticks(x, list(names.values()), fontsize=8)
    axes[0].set(title="¿Elige el mismo destino que OR-Tools?", ylabel="% de decisiones")
    axes[0].legend(frameon=False)
    down = report["downstream"]["summary"]
    keys = ["nearest", "logistic_regression", "random_forest", "mlp", "mlp_x16"]
    labels = list(names.values()) + ["MLP\n×16 intentos"]
    gaps = [down[k]["gap_mean"] for k in keys]
    bars = axes[1].bar(range(len(keys)), gaps, color=[GRAY, AMBER, AMBER, TEAL, BLUE])
    axes[1].set_xticks(range(len(keys)), labels, fontsize=8)
    axes[1].axhline(0, color=INK, lw=0.8)
    axes[1].set(title="Sobrecoste frente a OR-Tools (10 s)", ylabel="% del objetivo")
    for bar, g in zip(bars, gaps):
        axes[1].text(bar.get_x() + bar.get_width() / 2, g + (0.1 if g >= 0 else -0.35), f"{g:+.2f}%", ha="center", fontsize=8)
    fig.tight_layout()
    save(fig, "comparacion_modelos.png")

    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    secs = [down[k]["seconds_mean"] for k in ["nearest", "logistic_regression", "random_forest", "mlp", "mlp_x16", "ortools"]]
    ax.barh(["Vecino próximo", "Reg. logística", "Random Forest", "MLP", "MLP ×16", "OR-Tools"], secs,
            color=[GRAY, AMBER, AMBER, TEAL, BLUE, VIOLET])
    ax.set_xscale("log")
    ax.set(title="Tiempo medio de cálculo (60-120 pedidos)", xlabel="segundos (escala log)")
    fig.tight_layout()
    save(fig, "tiempos_modelos.png")

    if "mlp_v1" in report["ranking"]:
        # Before/after the second training round, both networks on the same unseen scenarios
        fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6))
        rk = report["ranking"]
        axes[0].bar([0, 1], [rk["mlp_v1"]["top1"] * 100, rk["mlp"]["top1"] * 100], 0.5, color=[GRAY, TEAL])
        axes[0].bar([2.2, 3.2], [rk["mlp_v1"]["top3"] * 100, rk["mlp"]["top3"] * 100], 0.5, color=[GRAY, TEAL])
        axes[0].set_xticks([0.5, 2.7], ["top-1", "top-3"])
        axes[0].set(title="Acierto frente a OR-Tools (misma prueba)", ylabel="% de decisiones", ylim=(0, 100))
        for xv, v in zip([0, 1, 2.2, 3.2], [rk["mlp_v1"]["top1"], rk["mlp"]["top1"], rk["mlp_v1"]["top3"], rk["mlp"]["top3"]]):
            axes[0].text(xv, v * 100 + 1, f"{v * 100:.1f}%", ha="center", fontsize=8)
        axes[0].legend(handles=[plt.Rectangle((0, 0), 1, 1, color=GRAY), plt.Rectangle((0, 0), 1, 1, color=TEAL)],
                       labels=["Versión 1", "Versión 2"], frameon=False, loc="upper left")
        keys = ["nearest", "mlp_v1", "mlp", "mlp_v1_x16", "mlp_x16"]
        vals = [down[k]["gap_mean"] for k in keys]
        axes[1].bar(range(5), vals, color=[AMBER, GRAY, TEAL, GRAY, TEAL])
        axes[1].set_xticks(range(5), ["Vecino\npróximo", "v1", "v2", "v1\n×16", "v2\n×16"], fontsize=8)
        axes[1].set(title="Sobrecoste del plan frente a OR-Tools", ylabel="% del objetivo")
        for xv, v in enumerate(vals):
            axes[1].text(xv, v + 0.1, f"{v:+.2f}%", ha="center", fontsize=8)
        fig.tight_layout()
        save(fig, "mejora_entrenamiento.png")


def benchmark_figures():
    path = ROOT / "docs" / "benchmark.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    colors = {"single": GRAY, "nearest": AMBER, "neural": TEAL, "ortools": VIOLET}
    labels = {"single": "1 camión/pedido", "nearest": "Vecino próximo", "neural": "Red neuronal", "ortools": "OR-Tools"}
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.6))
    for engine in colors:
        rows = [r for r in data["scalability"] if r["engine"] == engine]
        axes[0].plot([r["orders"] for r in rows], [r["cost"] / 1000 for r in rows], "o-", color=colors[engine], label=labels[engine], lw=2)
        axes[1].plot([r["orders"] for r in rows], [r["fleet"] for r in rows], "o-", color=colors[engine], lw=2)
        axes[2].plot([r["orders"] for r in rows], [max(r["seconds"], 1e-3) for r in rows], "o-", color=colors[engine], lw=2)
    axes[0].set(title="Coste de transporte", xlabel="pedidos", ylabel="miles de €")
    axes[1].set(title="Flota mínima", xlabel="pedidos", ylabel="camiones")
    axes[2].set(title="Tiempo de cálculo", xlabel="pedidos", ylabel="segundos (log)", yscale="log")
    axes[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, "benchmark_escalabilidad.png")

    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.4))
    for engine in ("ortools", "neural"):
        rows = [r for r in data["freshness"] if r["engine"] == engine]
        axes[0].plot([r["freshness"] * 100 for r in rows], [r["cost"] / 1000 for r in rows], "o-", color=colors[engine], label=labels[engine], lw=2)
    axes[0].set(title="Coste según exigencia de frescura", xlabel="% de vida útil permitida", ylabel="miles de €")
    axes[0].invert_xaxis()
    axes[0].legend(frameon=False, fontsize=8)
    rows = data["delay"]
    axes[1].bar([str(r["delay_h"]) for r in rows], [r["fleet"] for r in rows], color=TEAL)
    axes[1].set(title="Flota con retraso permitido (250 pedidos)", xlabel="horas de retraso", ylabel="camiones")
    rows = data["capacity"]
    axes[2].plot([r["capacity"] for r in rows], [r["trips"] for r in rows], "o-", color=BLUE, lw=2, label="viajes")
    axes[2].set(title="Efecto de la capacidad del camión", xlabel="unidades por camión", ylabel="viajes")
    fig.tight_layout()
    save(fig, "benchmark_escenarios.png")

    fig, ax = plt.subplots(figsize=(6, 3.2))
    rows = data["refrigeration"]
    ax.bar(["Flota frigorífica\n(3 compartimentos)", "Flota convencional\n(sin separar)"], [next(r for r in rows if r["refrigerated"])["cost"] / 1000,
           next(r for r in rows if not r["refrigerated"])["cost"] / 1000], color=[ICE, GRAY])
    ax.set(title="Coste de transporte, 100 pedidos", ylabel="miles de €")
    fig.tight_layout()
    save(fig, "benchmark_refrigeracion.png")


if __name__ == "__main__":
    for fn in (architecture, planning_flow, use_cases, data_model, network_diagram, training_pipeline,
               data_figures, model_figures, benchmark_figures):
        fn()
    print("figures written to", FIG)
