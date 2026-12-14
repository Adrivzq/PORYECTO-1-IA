"""Draw every figure used in the documentation.

Usage:
    python scripts/make_figures.py              # Spanish  -> docs/figures/
    python scripts/make_figures.py --lang en    # English  -> docs/figures_en/  (same file names)

All user-visible text is written in Spanish in the drawing code and passed through ``T()``.
With ``--lang es`` ``T`` is the identity, so the Spanish figures are produced exactly as always;
with ``--lang en`` ``T`` looks the text up in the ``EN`` dictionary below.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import DEPOT_LAT, DEPOT_LON, TRAINING_REPORT_PATH  # noqa: E402
from src.repository import load_destinations, load_orders  # noqa: E402

LANG = "es"
FIG = ROOT / "docs" / "figures"
OUTPUT_DIRS = {"es": ROOT / "docs" / "figures", "en": ROOT / "docs" / "figures_en"}

INK, TEAL, BLUE, AMBER, ICE, VIOLET, GRAY, LIGHT = (
    "#0E1A1F", "#0EA5A4", "#2F80ED", "#E6A93A", "#3BB4E0", "#8B7CF6", "#7A8B91", "#F2F7F7")
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#B9C6C8", "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})

# --------------------------------------------------------------------------------------------------
# Translations (Spanish source text -> English). Identifiers that must stay verbatim (API paths,
# file names, SQL table/column names) are not passed through T() at all.
# --------------------------------------------------------------------------------------------------
EN = {
    # architecture
    "PRESENTACIÓN · navegador": "PRESENTATION · browser",
    "Mapa MapLibre\n(OpenFreeMap + OSRM)": "MapLibre map\n(OpenFreeMap + OSRM)",
    "Paneles de escenario\ny resultados": "Scenario and\nresults panels",
    "Simulación y\nGantt de flota": "Simulation and\nfleet Gantt chart",
    "Comparador y\ninforme del modelo": "Comparison and\nmodel report",
    "NÚCLEO DE OPTIMIZACIÓN": "OPTIMISATION CORE",
    "Constructor de\ninstancia": "Instance\nbuilder",
    "Motores de ruta\nOR-Tools · MLP · reglas": "Routing engines\nOR-Tools · MLP · rules",
    "Evaluador y validador\nde rutas": "Route evaluator\nand validator",
    "Planificador de flota\nmínima": "Minimum fleet\nplanner",
    "DATOS Y MODELOS": "DATA AND MODELS",
    "Pesos de la red\nneural_policy.npz": "Network weights\nneural_policy.npz",
    "Informe de entrenamiento\n(JSON)": "Training report\n(JSON)",
    "Benchmark y\nfiguras": "Benchmark and\nfigures",
    "Arquitectura del sistema IA Delivery": "IA Delivery system architecture",
    # planning flow
    "1. Selección de\npedidos": "1. Order\nselection",
    "2. Fechas de\nfabricación y\ncaducidad": "2. Manufacturing\nand expiry\ndates",
    "3. Matriz de\ndistancias\n(Haversine × 1,25)": "3. Distance\nmatrix\n(Haversine × 1.25)",
    "4. Filtro de pedidos\ninviables": "4. Infeasible\norder filter",
    "5. Motor de rutas\n(OR-Tools / MLP)": "5. Routing engine\n(OR-Tools / MLP)",
    "6. Validación de\ncapacidad y\ncaducidad": "6. Capacity and\nexpiry\nvalidation",
    "7. Asignación de\nflota mínima": "7. Minimum fleet\nassignment",
    "8. KPIs y JSON\npara el mapa": "8. KPIs and JSON\nfor the map",
    "Flujo de planificación de rutas": "Route planning flow",
    # use cases
    "Sistema IA Delivery": "IA Delivery system",
    "CU1 Configurar escenario": "UC1 Configure scenario",
    "CU2 Calcular rutas": "UC2 Calculate routes",
    "CU3 Elegir motor\nOR-Tools / red neuronal": "UC3 Choose engine\nOR-Tools / neural network",
    "CU4 Consultar ruta\ny entregas": "UC4 View route\nand deliveries",
    "CU5 Ver flota mínima\ne inversión": "UC5 View minimum fleet\nand investment",
    "CU6 Simular la\ncirculación de camiones": "UC6 Simulate\ntruck movements",
    "CU7 Comparar motores": "UC7 Compare engines",
    "CU8 Consultar el informe\ndel modelo IA": "UC8 View the AI\nmodel report",
    "CU9 Reentrenar la red": "UC9 Retrain the network",
    "Planificador\nlogístico": "Logistics planner",
    "Responsable\nde flota": "Fleet manager",
    "Equipo\nde datos": "Data team",
    # data model (table names are real SQL identifiers: kept, with an English gloss in the header)
    "Clientes": "Clientes (customers)",
    "Pedidos": "Pedidos (orders)",
    "Destinos": "Destinos (destinations)",
    "LineasPedido": "LineasPedido (order lines)",
    "Productos": "Productos (products)",
    "Provincias": "Provincias (provinces)",
    "Depositos": "Depositos (depots)",
    "Modelo de datos (SQLite) tras la adaptación a España": "Data model (SQLite) after the adaptation to Spain",
    # neural network diagram
    "17 variables\ndel candidato": "17 candidate\nfeatures",
    "Capa oculta 1\n64 neuronas · ReLU": "Hidden layer 1\n64 neurons · ReLU",
    "Capa oculta 2\n64 neuronas · ReLU": "Hidden layer 2\n64 neurons · ReLU",
    "Puntuación\ndel candidato": "Candidate\nscore",
    "softmax\nentre\ncandidatos": "softmax\nover\ncandidates",
    "Red neuronal de decisión (MLP): puntúa cada pedido candidato": "Decision neural network (MLP): scores each candidate order",
    # training pipeline
    "Escenarios\naleatorios\n(600)": "Random\nscenarios\n(600)",
    "OR-Tools\nresuelve cada\nescenario": "OR-Tools\nsolves each\nscenario",
    "Rutas de\nreferencia": "Reference\nroutes",
    "Reproducción\npaso a paso:\n(estado, candidatos)": "Step-by-step\nreplay:\n(state, candidates)",
    "Dataset\nsupervisado": "Supervised\ndataset",
    "Entrenar MLP,\nRegresión y\nRandom Forest": "Train MLP,\nLogistic Reg.\nand Random\nForest",
    "Evaluar en\nescenarios\nnuevos": "Evaluate on\nunseen\nscenarios",
    "Pipeline de entrenamiento por imitación": "Imitation-learning training pipeline",
    "Pesos exportados a NumPy (neural_policy.npz): la aplicación no necesita PyTorch para ejecutarse":
        "Weights exported to NumPy (neural_policy.npz): the application does not need PyTorch to run",
    # dataset figures
    "Unidades por pedido": "Units per order",
    "unidades": "units",
    "pedidos": "orders",
    "Líneas por pedido": "Lines per order",
    "líneas": "lines",
    "Ambiente": "Ambient",
    "Refrigerado": "Chilled",
    "Congelado": "Frozen",
    "Reparto térmico de la carga": "Load split by temperature class",
    "Centros logísticos (1.547)": "Logistics centres (1,547)",
    "Hub por capital de provincia (47)": "Hub per provincial capital (47)",
    "Planta de Mataró": "Mataró plant",
    "longitud": "longitude",
    "latitud": "latitude",
    "Destinos de reparto (solo España peninsular)": "Delivery destinations (mainland Spain only)",
    # training / model figures
    "entrenamiento": "training",
    "validación": "validation",
    "Curva de aprendizaje de la red elegida": "Learning curve of the selected network",
    "época": "epoch",
    "entropía cruzada": "cross-entropy",
    "Acierto en validación por arquitectura": "Validation accuracy by architecture",
    "acierto top-1": "top-1 accuracy",
    "capas ocultas": "hidden layers",
    "Vecino más\npróximo": "Nearest\nneighbour",
    "Vecino\npróximo": "Nearest\nneighbour",
    "Regresión\nlogística": "Logistic\nregression",
    "Random\nForest": "Random\nForest",
    "Red neuronal\n(MLP)": "Neural network\n(MLP)",
    "top-1": "top-1",
    "top-3": "top-3",
    "¿Elige el mismo destino que OR-Tools?": "Does it pick OR-Tools' destination?",
    "% de decisiones": "% of decisions",
    "MLP\n×16 intentos": "MLP\n×16 attempts",
    "Sobrecoste frente a OR-Tools (10 s)": "Cost overhead vs OR-Tools (10 s)",
    "% del objetivo": "% of objective value",
    "Vecino próximo": "Nearest neighbour",
    "Reg. logística": "Logistic reg.",
    "Random Forest": "Random Forest",
    "MLP": "MLP",
    "MLP ×16": "MLP ×16",
    "OR-Tools": "OR-Tools",
    "Tiempo medio de cálculo (60-120 pedidos)": "Mean computation time (60-120 orders)",
    "segundos (escala log)": "seconds (log scale)",
    "Acierto frente a OR-Tools (misma prueba)": "Accuracy vs OR-Tools (same test set)",
    "Versión 1": "Version 1",
    "Versión 2": "Version 2",
    "v1": "v1",
    "v2": "v2",
    "v1\n×16": "v1\n×16",
    "v2\n×16": "v2\n×16",
    "Sobrecoste del plan frente a OR-Tools": "Plan cost overhead vs OR-Tools",
    # benchmark figures
    "1 camión/pedido": "1 truck/order",
    "Red neuronal": "Neural network",
    "Coste de transporte": "Transport cost",
    "miles de €": "thousand €",
    "Flota mínima": "Minimum fleet",
    "camiones": "trucks",
    "Tiempo de cálculo": "Computation time",
    "segundos (log)": "seconds (log)",
    "Coste según exigencia de frescura": "Cost by freshness requirement",
    "% de vida útil permitida": "% of shelf life allowed",
    "Flota con retraso permitido (250 pedidos)": "Fleet with allowed delay (250 orders)",
    "horas de retraso": "hours of delay",
    "Efecto de la capacidad del camión": "Effect of truck capacity",
    "unidades por camión": "units per truck",
    "viajes": "trips",
    "Flota frigorífica\n(3 compartimentos)": "Refrigerated fleet\n(3 compartments)",
    "Flota convencional\n(sin separar)": "Conventional fleet\n(no temperature separation)",
    "Coste de transporte, 100 pedidos": "Transport cost, 100 orders",
}
MISSING: list[str] = []
USED: set[str] = set()


def T(text: str) -> str:
    """Translate a Spanish source string into the active language (identity for Spanish)."""
    if LANG == "es":
        return text
    if text in EN:
        USED.add(text)
        return EN[text]
    MISSING.append(text)
    return text


def configure(lang: str) -> None:
    global LANG, FIG
    LANG = lang
    FIG = OUTPUT_DIRS[lang]
    FIG.mkdir(parents=True, exist_ok=True)


def thousands(axis, labelsize=None):
    """English number style (comma thousands) on an integer-valued axis; Spanish figures keep matplotlib's default."""
    if LANG != "es":
        axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
        if labelsize:
            axis.set_tick_params(labelsize=labelsize)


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
        (6.0, T("PRESENTACIÓN · navegador"), TEAL, [(T("Mapa MapLibre\n(OpenFreeMap + OSRM)"), 0.4), (T("Paneles de escenario\ny resultados"), 3.1),
                                                    (T("Simulación y\nGantt de flota"), 5.8), (T("Comparador y\ninforme del modelo"), 8.5)]),
        (4.2, "API · FastAPI (Python)", BLUE, [("/api/scenario", 0.4), ("/api/plan", 3.1), ("/api/compare", 5.8), ("/api/model-report", 8.5)]),
        (2.4, T("NÚCLEO DE OPTIMIZACIÓN"), VIOLET, [(T("Constructor de\ninstancia"), 0.4), (T("Motores de ruta\nOR-Tools · MLP · reglas"), 3.1),
                                                     (T("Evaluador y validador\nde rutas"), 5.8), (T("Planificador de flota\nmínima"), 8.5)]),
        (0.6, T("DATOS Y MODELOS"), AMBER, [("SQLite\nia_delivery.db", 0.4), (T("Pesos de la red\nneural_policy.npz"), 3.1),
                                             (T("Informe de entrenamiento\n(JSON)"), 5.8), (T("Benchmark y\nfiguras"), 8.5)]),
    ]
    for y, title, color, items in layers:
        ax.add_patch(FancyBboxPatch((0.15, y - 0.12), 11.0, 1.45, boxstyle="round,pad=0.02,rounding_size=0.15", fc=LIGHT, ec=color, lw=1.6))
        ax.text(0.35, y + 1.17, title, fontsize=9, fontweight="bold", color=color)
        for text, x in items:
            box(ax, x + 0.05, y + 0.05, 2.4, 0.72, text, ec=color, fs=8.6)
    for y in (5.45, 3.65, 1.85):
        arrow(ax, (5.65, y + 0.55), (5.65, y - 0.05), color=GRAY, style="<|-|>")
    ax.text(5.65, 7.75, T("Arquitectura del sistema IA Delivery"), ha="center", fontsize=13, fontweight="bold", color=INK)
    save(fig, "arquitectura.png")


def planning_flow():
    fig, ax = canvas(11, 4.6)
    steps = [(T("1. Selección de\npedidos"), TEAL), (T("2. Fechas de\nfabricación y\ncaducidad"), TEAL),
             (T("3. Matriz de\ndistancias\n(Haversine × 1,25)"), BLUE),
             (T("4. Filtro de pedidos\ninviables"), BLUE), (T("5. Motor de rutas\n(OR-Tools / MLP)"), VIOLET),
             (T("6. Validación de\ncapacidad y\ncaducidad"), VIOLET), (T("7. Asignación de\nflota mínima"), AMBER),
             (T("8. KPIs y JSON\npara el mapa"), AMBER)]
    for i, (text, color) in enumerate(steps):
        x, y = 0.3 + (i % 4) * 2.7, 3.0 if i < 4 else 0.9
        box(ax, x, y, 2.2, 1.15, text, ec=color, fs=9, bold=False)
        if i % 4 != 3:
            arrow(ax, (x + 2.25, y + 0.57), (x + 2.7 - 0.05, y + 0.57))
    arrow(ax, (9.2, 3.0), (1.4, 2.05), rad=0.0)
    ax.text(5.4, 4.45, T("Flujo de planificación de rutas"), ha="center", fontsize=12, fontweight="bold")
    save(fig, "flujo_planificacion.png")


def use_cases():
    fig, ax = canvas(11, 6.8)
    ax.add_patch(FancyBboxPatch((2.6, 0.3), 7.9, 5.9, boxstyle="round,pad=0.02,rounding_size=0.2", fc=LIGHT, ec=TEAL, lw=1.6))
    ax.text(6.55, 5.95, T("Sistema IA Delivery"), ha="center", fontsize=10, fontweight="bold", color=TEAL)
    cases = [(T("CU1 Configurar escenario"), 4.4, 5.2), (T("CU2 Calcular rutas"), 4.4, 4.2),
             (T("CU3 Elegir motor\nOR-Tools / red neuronal"), 4.4, 3.1),
             (T("CU4 Consultar ruta\ny entregas"), 8.4, 5.2), (T("CU5 Ver flota mínima\ne inversión"), 8.4, 4.2),
             (T("CU6 Simular la\ncirculación de camiones"), 8.4, 3.1), (T("CU7 Comparar motores"), 4.4, 1.9),
             (T("CU8 Consultar el informe\ndel modelo IA"), 8.4, 1.9), (T("CU9 Reentrenar la red"), 6.4, 0.8)]
    for text, x, y in cases:
        ax.add_patch(Ellipse((x, y), 3.3, 0.85, fc="white", ec=BLUE, lw=1.3))
        ax.text(x, y, text, ha="center", va="center", fontsize=8.2)
    actors = [(T("Planificador\nlogístico"), 1.1, 4.4), (T("Responsable\nde flota"), 1.1, 2.6), (T("Equipo\nde datos"), 1.1, 0.9)]
    for text, x, y in actors:
        ax.add_patch(plt.Circle((x, y + 0.55), 0.2, fc=INK))
        ax.plot([x, x], [y + 0.35, y - 0.1], color=INK, lw=2)
        ax.plot([x - 0.3, x + 0.3], [y + 0.2, y + 0.2], color=INK, lw=2)
        ax.plot([x, x - 0.25], [y - 0.1, y - 0.5], color=INK, lw=2)
        ax.plot([x, x + 0.25], [y - 0.1, y - 0.5], color=INK, lw=2)
        # English labels are single-line and sit closer to the figure so they do not touch the next actor's head
        ax.text(x, y - (0.95 if LANG == "es" else 0.75), text, ha="center", fontsize=8.5, fontweight="bold")
    links = [(0, [0, 1, 2, 3, 5, 6]), (1, [3, 4, 6, 7]), (2, [7, 8])]
    for actor, idx in links:
        ax_, ay_ = actors[actor][1] + 0.3, actors[actor][2] + 0.2
        for i in idx:
            _, cx, cy = cases[i]
            ax.plot([ax_, cx - 1.65], [ay_, cy], color="#B9C6C8", lw=1)
    save(fig, "casos_uso.png")


def data_model():
    fig, ax = canvas(11, 6.8)
    # Table and column names are the real (Spanish) SQL identifiers: they stay verbatim in both
    # languages. Only the table header gets an English gloss through T().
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
        ax.text(x + 1.5, y + h - 0.18, T(name), ha="center", va="center", color="white", fontweight="bold", fontsize=9)
        for i, field in enumerate(fields):
            ax.text(x + 0.14, y + h - 0.36 - row * (i + 0.65), field, fontsize=7.8, va="center")
    for q, p in [((3.3, 5.1), (3.9, 5.1)), ((6.9, 5.1), (7.5, 5.1)), ((5.4, 4.2), (5.4, 3.0)), ((3.9, 2.0), (3.3, 2.0)), ((9.0, 4.2), (9.0, 3.45))]:
        arrow(ax, p, q, color=INK, style="-|>")
    ax.text(5.5, 6.5, T("Modelo de datos (SQLite) tras la adaptación a España"), ha="center", fontsize=12, fontweight="bold")
    if LANG != "es":
        ax.text(5.6, 0.75, "Table and column names are the actual\n(Spanish) identifiers of the SQLite schema;\nthe English gloss is added in the table headers.",
                ha="center", va="center", fontsize=7.5, color=GRAY, linespacing=1.35)
    save(fig, "modelo_datos.png")


def network_diagram():
    fig, ax = canvas(11, 5.4)
    layers = [(T("17 variables\ndel candidato"), 17, "#D6EEF0"), (T("Capa oculta 1\n64 neuronas · ReLU"), 8, "#D8E6FB"),
              (T("Capa oculta 2\n64 neuronas · ReLU"), 8, "#D8E6FB"), (T("Puntuación\ndel candidato"), 1, "#E5E0FD")]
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
    box(ax, 9.9, 2.45, 1.0, 0.9, T("softmax\nentre\ncandidatos"), ec=VIOLET, fs=8)
    arrow(ax, (9.2, 2.9), (9.9, 2.9))
    ax.text(5.5, 5.15, T("Red neuronal de decisión (MLP): puntúa cada pedido candidato"), ha="center", fontsize=12, fontweight="bold")
    save(fig, "red_neuronal.png")


def training_pipeline():
    fig, ax = canvas(11, 3.6)
    steps = [(T("Escenarios\naleatorios\n(600)"), TEAL), (T("OR-Tools\nresuelve cada\nescenario"), BLUE), (T("Rutas de\nreferencia"), BLUE),
             (T("Reproducción\npaso a paso:\n(estado, candidatos)"), VIOLET), (T("Dataset\nsupervisado"), AMBER),
             (T("Entrenar MLP,\nRegresión y\nRandom Forest"), VIOLET),
             (T("Evaluar en\nescenarios\nnuevos"), TEAL)]
    w = 1.3
    for i, (text, color) in enumerate(steps):
        x = 0.2 + i * 1.55
        box(ax, x, 1.2, w, 1.4, text, ec=color, fs=8)
        if i < len(steps) - 1:
            arrow(ax, (x + w + 0.02, 1.9), (x + 1.55 - 0.02, 1.9))
    ax.text(5.5, 3.2, T("Pipeline de entrenamiento por imitación"), ha="center", fontsize=12, fontweight="bold")
    ax.text(5.5, 0.6, T("Pesos exportados a NumPy (neural_policy.npz): la aplicación no necesita PyTorch para ejecutarse"), ha="center", fontsize=8.5, color=GRAY)
    save(fig, "pipeline_entrenamiento.png")


def data_figures():
    orders = load_orders()
    dest = load_destinations()
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.3))
    axes[0].hist(orders["units"], bins=30, color=TEAL)
    axes[0].set(title=T("Unidades por pedido"), xlabel=T("unidades"), ylabel=T("pedidos"))
    thousands(axes[0].xaxis)
    axes[1].hist(orders["n_lines"], bins=25, color=BLUE)
    axes[1].set(title=T("Líneas por pedido"), xlabel=T("líneas"))
    shares = orders[["ambient", "chilled", "frozen"]].sum()
    axes[2].pie(shares, labels=[T("Ambiente"), T("Refrigerado"), T("Congelado")], colors=[AMBER, ICE, VIOLET], autopct="%1.0f%%",
                wedgeprops={"width": 0.45, "edgecolor": "white"}, textprops={"fontsize": 8})
    axes[2].set_title(T("Reparto térmico de la carga"))
    fig.tight_layout()
    save(fig, "dataset_pedidos.png")

    fig, ax = plt.subplots(figsize=(6.2, 5))
    ax.scatter(dest["lon"], dest["lat"], s=5, c=TEAL, alpha=0.55, label=T("Centros logísticos (1.547)"))
    hubs = dest[dest["is_capital"] == 1]
    ax.scatter(hubs["lon"], hubs["lat"], s=22, c=BLUE, label=T("Hub por capital de provincia (47)"))
    ax.scatter([DEPOT_LON], [DEPOT_LAT], s=160, c="#EF5B4C", marker="*", label=T("Planta de Mataró"), zorder=5)
    ax.set(xlabel=T("longitud"), ylabel=T("latitud"), title=T("Destinos de reparto (solo España peninsular)"))
    ax.set_aspect(1.25)
    if LANG == "es":
        ax.legend(fontsize=7.5, loc="lower left", frameon=False)
    else:  # the English entries are drawn under the axes so they never sit on top of the data points
        ax.legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3, frameon=False, columnspacing=1.2, handletextpad=0.3)
    save(fig, "mapa_destinos.png")


def model_figures():
    if not TRAINING_REPORT_PATH.exists():
        return
    report = json.loads(TRAINING_REPORT_PATH.read_text(encoding="utf-8"))
    selected = next(c for c in report["mlp_configs"] if c["hidden"] == report["selected_hidden"])

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6))
    axes[0].plot(selected["history"]["train_loss"], color=TEAL, lw=2, label=T("entrenamiento"))
    axes[0].plot(selected["history"]["val_loss"], color=VIOLET, lw=2, label=T("validación"))
    axes[0].set(title=T("Curva de aprendizaje de la red elegida"), xlabel=T("época"), ylabel=T("entropía cruzada"))
    axes[0].legend(frameon=False)
    for cfg, color in zip(report["mlp_configs"], (ICE, TEAL, VIOLET)):
        axes[1].plot(cfg["history"]["val_top1"], color=color, lw=2, label="x".join(map(str, cfg["hidden"])))
    axes[1].set(title=T("Acierto en validación por arquitectura"), xlabel=T("época"), ylabel=T("acierto top-1"))
    axes[1].legend(frameon=False, title=T("capas ocultas"), fontsize=8)
    fig.tight_layout()
    save(fig, "entrenamiento_curvas.png")

    names = {"nearest": T("Vecino más\npróximo"), "logistic_regression": T("Regresión\nlogística"), "random_forest": T("Random\nForest"),
             "mlp": T("Red neuronal\n(MLP)")}
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6))
    x = np.arange(len(names))
    top1 = [report["ranking"][k]["top1"] * 100 for k in names]
    top3 = [report["ranking"][k]["top3"] * 100 for k in names]
    axes[0].bar(x - 0.2, top1, 0.4, color=TEAL, label=T("top-1"))
    axes[0].bar(x + 0.2, top3, 0.4, color=ICE, label=T("top-3"))
    axes[0].set_xticks(x, list(names.values()), fontsize=8)
    axes[0].set(title=T("¿Elige el mismo destino que OR-Tools?"), ylabel=T("% de decisiones"))
    if LANG == "es":
        axes[0].legend(frameon=False)
    else:  # keep the legend clear of the tallest (MLP top-3) bar
        axes[0].set_ylim(0, 105)
        axes[0].legend(frameon=False, loc="upper left", ncol=2)
    down = report["downstream"]["summary"]
    keys = ["nearest", "logistic_regression", "random_forest", "mlp", "mlp_x16"]
    labels = list(names.values()) + [T("MLP\n×16 intentos")]
    gaps = [down[k]["gap_mean"] for k in keys]
    bars = axes[1].bar(range(len(keys)), gaps, color=[GRAY, AMBER, AMBER, TEAL, BLUE])
    axes[1].set_xticks(range(len(keys)), labels, fontsize=8)
    axes[1].axhline(0, color=INK, lw=0.8)
    axes[1].set(title=T("Sobrecoste frente a OR-Tools (10 s)"), ylabel=T("% del objetivo"))
    for bar, g in zip(bars, gaps):
        axes[1].text(bar.get_x() + bar.get_width() / 2, g + (0.1 if g >= 0 else -0.35), f"{g:+.2f}%", ha="center", fontsize=8)
    fig.tight_layout()
    save(fig, "comparacion_modelos.png")

    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    secs = [down[k]["seconds_mean"] for k in ["nearest", "logistic_regression", "random_forest", "mlp", "mlp_x16", "ortools"]]
    ax.barh([T("Vecino próximo"), T("Reg. logística"), T("Random Forest"), T("MLP"), T("MLP ×16"), T("OR-Tools")], secs,
            color=[GRAY, AMBER, AMBER, TEAL, BLUE, VIOLET])
    ax.set_xscale("log")
    ax.set(title=T("Tiempo medio de cálculo (60-120 pedidos)"), xlabel=T("segundos (escala log)"))
    fig.tight_layout()
    save(fig, "tiempos_modelos.png")

    if "mlp_v1" in report["ranking"]:
        # Before/after the second training round, both networks on the same unseen scenarios
        fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6))
        rk = report["ranking"]
        axes[0].bar([0, 1], [rk["mlp_v1"]["top1"] * 100, rk["mlp"]["top1"] * 100], 0.5, color=[GRAY, TEAL])
        axes[0].bar([2.2, 3.2], [rk["mlp_v1"]["top3"] * 100, rk["mlp"]["top3"] * 100], 0.5, color=[GRAY, TEAL])
        axes[0].set_xticks([0.5, 2.7], [T("top-1"), T("top-3")])
        axes[0].set(title=T("Acierto frente a OR-Tools (misma prueba)"), ylabel=T("% de decisiones"), ylim=(0, 100))
        for xv, v in zip([0, 1, 2.2, 3.2], [rk["mlp_v1"]["top1"], rk["mlp"]["top1"], rk["mlp_v1"]["top3"], rk["mlp"]["top3"]]):
            axes[0].text(xv, v * 100 + 1, f"{v * 100:.1f}%", ha="center", fontsize=8)
        axes[0].legend(handles=[plt.Rectangle((0, 0), 1, 1, color=GRAY), plt.Rectangle((0, 0), 1, 1, color=TEAL)],
                       labels=[T("Versión 1"), T("Versión 2")], frameon=False, loc="upper left")
        keys = ["nearest", "mlp_v1", "mlp", "mlp_v1_x16", "mlp_x16"]
        vals = [down[k]["gap_mean"] for k in keys]
        axes[1].bar(range(5), vals, color=[AMBER, GRAY, TEAL, GRAY, TEAL])
        axes[1].set_xticks(range(5), [T("Vecino\npróximo"), T("v1"), T("v2"), T("v1\n×16"), T("v2\n×16")], fontsize=8)
        axes[1].set(title=T("Sobrecoste del plan frente a OR-Tools"), ylabel=T("% del objetivo"))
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
    labels = {"single": T("1 camión/pedido"), "nearest": T("Vecino próximo"), "neural": T("Red neuronal"), "ortools": T("OR-Tools")}
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.6))
    for engine in colors:
        rows = [r for r in data["scalability"] if r["engine"] == engine]
        axes[0].plot([r["orders"] for r in rows], [r["cost"] / 1000 for r in rows], "o-", color=colors[engine], label=labels[engine], lw=2)
        axes[1].plot([r["orders"] for r in rows], [r["fleet"] for r in rows], "o-", color=colors[engine], lw=2)
        axes[2].plot([r["orders"] for r in rows], [max(r["seconds"], 1e-3) for r in rows], "o-", color=colors[engine], lw=2)
    axes[0].set(title=T("Coste de transporte"), xlabel=T("pedidos"), ylabel=T("miles de €"))
    thousands(axes[0].yaxis)
    axes[1].set(title=T("Flota mínima"), xlabel=T("pedidos"), ylabel=T("camiones"))
    axes[2].set(title=T("Tiempo de cálculo"), xlabel=T("pedidos"), ylabel=T("segundos (log)"), yscale="log")
    axes[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, "benchmark_escalabilidad.png")

    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.4))
    for engine in ("ortools", "neural"):
        rows = [r for r in data["freshness"] if r["engine"] == engine]
        axes[0].plot([r["freshness"] * 100 for r in rows], [r["cost"] / 1000 for r in rows], "o-", color=colors[engine], label=labels[engine], lw=2)
    axes[0].set(title=T("Coste según exigencia de frescura"), xlabel=T("% de vida útil permitida"), ylabel=T("miles de €"))
    axes[0].invert_xaxis()
    axes[0].legend(frameon=False, fontsize=8)
    rows = data["delay"]
    axes[1].bar([str(r["delay_h"]) for r in rows], [r["fleet"] for r in rows], color=TEAL)
    axes[1].set(title=T("Flota con retraso permitido (250 pedidos)"), xlabel=T("horas de retraso"), ylabel=T("camiones"))
    rows = data["capacity"]
    axes[2].plot([r["capacity"] for r in rows], [r["trips"] for r in rows], "o-", color=BLUE, lw=2, label=T("viajes"))
    axes[2].set(title=T("Efecto de la capacidad del camión"), xlabel=T("unidades por camión"), ylabel=T("viajes"))
    thousands(axes[2].xaxis, labelsize=8.5)
    fig.tight_layout()
    save(fig, "benchmark_escenarios.png")

    fig, ax = plt.subplots(figsize=(6, 3.2))
    rows = data["refrigeration"]
    ax.bar([T("Flota frigorífica\n(3 compartimentos)"), T("Flota convencional\n(sin separar)")], [next(r for r in rows if r["refrigerated"])["cost"] / 1000,
           next(r for r in rows if not r["refrigerated"])["cost"] / 1000], color=[ICE, GRAY])
    ax.set(title=T("Coste de transporte, 100 pedidos"), ylabel=T("miles de €"))
    fig.tight_layout()
    save(fig, "benchmark_refrigeracion.png")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Draw the documentation figures.")
    parser.add_argument("--lang", choices=("es", "en"), default="es",
                        help="es (default) -> docs/figures/ ; en -> docs/figures_en/ (same file names)")
    args = parser.parse_args(argv)
    configure(args.lang)
    for fn in (architecture, planning_flow, use_cases, data_model, network_diagram, training_pipeline,
               data_figures, model_figures, benchmark_figures):
        fn()
    if MISSING:
        print("WARNING: strings without translation:", sorted(set(MISSING)), file=sys.stderr)
    if LANG != "es":
        unused = sorted(set(EN) - USED)
        if unused:
            print("note: translation entries not used by any figure:", unused, file=sys.stderr)
    print("figures written to", FIG)


if __name__ == "__main__":
    main()
