from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx_helpers import BLUE, GRAY, Doc  # noqa: E402
from src.repository import dataset_summary, load_orders  # noqa: E402

FIG_ES, FIG_EN, SHOT = ROOT / "docs" / "figures", ROOT / "docs" / "figures_en", ROOT / "docs" / "screenshots"
REPORT = json.loads((ROOT / "models" / "training_report.json").read_text(encoding="utf-8"))
BENCH = json.loads((ROOT / "docs" / "benchmark.json").read_text(encoding="utf-8"))
TESTS = json.loads((ROOT / "docs" / "test_results.json").read_text(encoding="utf-8"))
# English number format: thousands comma, decimal point
fmt = lambda v, d=0: f"{v:,.{d}f}"  # noqa: E731
pct = lambda v, d=1: f"{fmt(v, d)} %"  # noqa: E731


def fig(name: str) -> Path:
    """Use the English figure when it exists, otherwise fall back to the Spanish one."""
    english = FIG_EN / name
    return english if english.exists() else FIG_ES / name


def bench(n, engine):
    return next(r for r in BENCH["scalability"] if r["orders"] == n and r["engine"] == engine)


def build() -> None:
    d = Doc("Project 1 Technical Report", "IA Delivery · Project 1 technical report · AI & Big Data Master", lang="en")
    orders = load_orders()
    summary = dataset_summary()
    rep_data, rank, down = REPORT["dataset"], REPORT["ranking"], REPORT["downstream"]["summary"]
    selected = next(c for c in REPORT["mlp_configs"] if c["hidden"] == REPORT["selected_hidden"])
    o500, n500, s500, q500 = bench(500, "ortools"), bench(500, "neural"), bench(500, "single"), bench(500, "nearest")

    d.cover("Vocational Master’s in Artificial Intelligence and Big Data · Project 1",
            "Perishable Goods Distribution Platform",
            "Route and minimum-fleet planner for IA DELIVERY SL",
            [("Client", "IA DELIVERY SL · Mataró (Barcelona)"), ("Scope", "Mainland Spain (47 provinces)"),
             ("Deliverable", "Technical documentation of the prototype"), ("Team", "[Names of the group members]"),
             ("Version", "1.0 · December 2026"), ("Repository", "github.com/Adrivzq/PORYECTO-1-IA")])
    d.page_break()
    d.toc()

    # ---------------------------------------------------------------- 1
    d.h1("1. Introduction")
    d.h2("1.1 Client background")
    d.p("IA DELIVERY SL manufactures short-shelf-life perishable foods at its plant in Mataró and currently delivers through "
        "third-party distribution companies. A cost study has shown that this outsourcing accounts for a significant share "
        "of its expenses, so the company is considering an **in-house fleet, owned and managed internally**, and needs to know, "
        "before investing, the minimum number of vehicles required and which routes each one should drive.")
    d.h2("1.2 Objectives of the prototype")
    d.bullets([
        "**Calculate the optimal delivery routes** from Mataró for a set of simultaneous orders, delivering each order in full "
        "with a single vehicle and before its most perishable product expires.",
        "**Determine the minimum fleet** of trucks (and the associated investment), reusing each truck when it returns to the plant.",
        "**Let the user choose the calculation engine**: Google’s optimiser (OR-Tools) or an **in-house artificial intelligence** "
        "based on neural networks, and compare them with data.",
        "**Show the result as an interactive map** in the style of a navigation app: route, stops, arrival times, expiry margin, "
        "load per refrigerated compartment and a simulation of the trucks’ movements.",
    ])
    d.h2("1.3 Scope")
    d.p("Deliveries cover **mainland Spain only**. The original project statement included Andorra and Portugal; in this version "
        "they have been removed and the database has been adapted (section 4.2). The destinations are customers’ logistics "
        "centres, with at least one per provincial capital.")
    d.h2("1.4 Result in one sentence")
    d.callout("Executive summary",
              f"With the **500 simultaneous orders** of the project statement, OR-Tools plans **{o500['trips']} trips** with a minimum fleet of "
              f"**{o500['fleet']} trucks** and a transport cost of **€{fmt(o500['cost'])}**, "
              f"**{pct(100 * (1 - o500['cost'] / s500['cost']))}** less than sending one truck per order (€{fmt(s500['cost'])}). "
              f"The in-house neural network solves the same scenario in **{fmt(n500['seconds'], 1)} s** versus "
              f"{fmt(o500['seconds'], 0)} s for OR-Tools, with an overhead of {pct(100 * (n500['cost'] / o500['cost'] - 1))}. "
              f"All deliveries arrive on time ({pct(o500['on_time_pct'], 0)}).")
    d.h2("1.5 Deliverables and where to find them")
    d.table(["Deliverable", "Evidence", "Location"], [
        ["Documentation", "Functional and non-functional requirements", "Section 2"],
        ["", "Use cases and user scenarios", "Section 3"],
        ["", "Architecture diagrams", "Sections 4 and 5"],
        ["", "Technical and implementation specifications", "Sections 6 and 7"],
        ["", "Results of unit, integration and acceptance tests", "Section 8"],
        ["", "Performance analysis of results", "Section 9"],
        ["Source code", "Repository with commented functions", "GitHub · folders src/, web/, scripts/, tests/"],
        ["Prototype video", "Use cases for choosing the best route", "Script in Annex A"],
        ["User manual", "Step-by-step guide with examples", "docs/User_Manual_EN.docx"],
    ], widths=[3.6, 7.2, 5.8], caption="Map of deliverables.")

    # ---------------------------------------------------------------- 2
    d.h1("2. Requirements analysis")
    d.h2("2.1 Assumptions of the statement and modelling decisions")
    d.p("The project statement fixes the input data and several assumptions. The table lists each one and how we have "
        "implemented it; the decisions that the statement leaves open have been taken explicitly and are configurable.")
    d.table(["ID", "Assumption in the statement", "Decision in the prototype"], [
        ["A1", "Trucks of a single capacity (refrigerated and conventional); constant average cost per km and speed", "Single parameters: €1.15/km and 60 km/h (editable on screen)"],
        ["A2", "Capacity = number of products that fit; everything weighs and takes up the same", "Capacity in units (24,000 by default); with refrigeration it is split into 3 compartments of 20/70/10 %"],
        ["A3", "One driver per trip, round trip", "Each trip leaves from and returns to Mataró; the truck is reused after 2 h of unloading and loading"],
        ["A4", "Each order arrives with a single vehicle", "An order is indivisible: each order belongs to exactly one route"],
        ["A5", "Order expiry = minimum of the expiry dates of its products", "Computed per order over all its lines (section 2.2)"],
        ["A6", "Manufacturing starts the day after the order", "Earliest departure = order day + 1 + longest manufacturing time among its lines, at 06:00"],
        ["A7", "Distance in km or GPS coordinates", "Coordinates are used: Haversine distance × 1.25 (road factor); the real road path, with times and speeds, is obtained from OSRM only for visualisation and simulation"],
        ["A8", "~500 simultaneous orders, ~100 lines, max. 500 units per line", "Database with 500 orders, an average of 107 lines and quantities between 1 and 500"],
        ["A9", "Fixed destinations, at least one per provincial capital", "1,500 logistics centres + 47 capital hubs = 1,547 destinations"],
    ], widths=[1.0, 7.0, 8.6], caption="Assumptions of the statement and their implementation.")
    d.h2("2.2 Finding: the literal expiry formula makes every order infeasible")
    d.p("The statement defines Expiry Date = Order Date + Manufacturing Time + Shelf-life Days, and the expiry of an order "
        "as the minimum over its products. Applied literally, an order can only depart when **all** its lines have been manufactured "
        "(order day + 1 + the longest manufacturing time, up to 15 days), but its expiry is set by the product with the shortest shelf "
        "life (salads: 7 days). With ~100 lines per order there is always a product with 15 days of manufacturing and another with 7 days of shelf life, "
        "so **the order expires before it is ready**. We measured this on the database (section 9.6): "
        f"the literal mode rejects {pct(100 * BENCH['literal']['rejected'] / BENCH['literal']['total'], 0)} of the orders.")
    d.callout("Decision adopted: just-in-time production per line",
              "The plant schedules each line to finish on the day of departure, so the shelf life of each product is counted from "
              "that date. Deadline = departure day + the order’s minimum shelf life. This is the interpretation that makes the problem feasible and "
              "keeps the idea of the statement (the product that expires first governs). The literal formula remains available in the application "
              "(the “Literal statement formula” switch; Spanish label “Fórmula literal del enunciado”) to demonstrate the effect.")
    d.h2("2.3 Functional requirements")
    d.table(["ID", "Functional requirement", "Priority", "Verification"], [
        ["FR01", "Load orders, products and destinations from the database and choose how many orders to plan (25–500)", "High", "test_database, test_scenario_preview"],
        ["FR02", "Calculate the departure date and the delivery deadline of each order", "High", "test_instance (4 tests)"],
        ["FR03", "Detect and list infeasible orders (capacity, expiry before manufacturing, cannot arrive in time)", "High", "test_instance, literal acceptance test"],
        ["FR04", "Assign each order to a single truck without exceeding capacity", "High", "test_solvers, acceptance"],
        ["FR05", "Guarantee arrival before the expiry of the most perishable product", "High", "acceptance (on_time = 100 %)"],
        ["FR06", "Split the load into ambient / chilled / frozen compartments in refrigerated trucks", "High", "acceptance (refrigeration)"],
        ["FR07", "Calculate the cost of each route (km × cost/km, with refrigeration surcharge)", "High", "test_evaluation"],
        ["FR08", "Calculate the minimum fleet by reusing trucks, and the estimated investment", "High", "test_evaluation (fleet)"],
        ["FR09", "Offer several calculation engines and let the user choose", "High", "test_api (plan, compare)"],
        ["FR10", "Train an in-house neural network and use it as a routing engine", "High", "test_solvers (neural), section 7"],
        ["FR11", "Show routes, stops, arrival times and expiry margin on an interactive map", "High", "Manual acceptance (screenshots)"],
        ["FR12", "Show all routes over real roads, coloured by travel speed, and simulate the trucks on them", "High", "Manual acceptance"],
        ["FR13", "Simulate the movement of the trucks over time", "Medium", "Manual acceptance"],
        ["FR14", "Compare engines on the same scenario (cost, fleet, time, gap)", "Medium", "test_api (compare)"],
        ["FR15", "Show the training report and the model comparison", "Medium", "Manual acceptance"],
        ["FR16", "Configure the fleet (capacity, speed, cost/km) and the required freshness; the model decides the departure delay", "Medium", "test_api (validation)"],
        ["FR17", "Load the user’s own orders from a CSV (with template and catalogues) and plan them under the same rules", "High", "test_api (import, 4 tests)"],
        ["FR18", "Automatic engine that tries all engines and returns the cheapest plan", "Medium", "test_api (automatic engine)"],
        ["FR20", "Calculate the cost per km automatically: fixed costs + consumption × diesel price (Ministry API, with a reference value if it does not respond)", "Medium", "test_fuel (4 tests)"],
        ["FR19", "Cap the travel speed at 90 km/h on motorways and dual carriageways and at 80 km/h on conventional roads", "High", "test_roads (speed caps)"],
    ], widths=[1.3, 9.2, 1.7, 4.4], caption="Functional requirements.", font=8.5)
    d.h2("2.4 Non-functional requirements")
    d.table(["ID", "Non-functional requirement", "Measurable criterion"], [
        ["NFR01", "Neural network performance", f"500 orders in under 30 s ({fmt(n500['seconds'], 1)} s measured)"],
        ["NFR02", "OR-Tools performance", "Configurable time limit (3–120 s); 100 orders in 10 s"],
        ["NFR03", "Solution quality", "Cost gap of the neural network versus OR-Tools below 5 % with 16 attempts (section 7)"],
        ["NFR04", "Reliability", "Every solution is validated (single coverage, capacity, expiry) before being displayed"],
        ["NFR05", "Usability", "Scenario → result in 2 actions; minimalist interface with light and dark themes"],
        ["NFR06", "Portability", "Installation with pip; serverless SQLite database; the app does not require PyTorch"],
        ["NFR07", "Maintainability", "Separate modules (data, instance, engines, API); code commented in English; automated tests"],
        ["NFR08", "Reproducibility", "Fixed seeds; scripts to regenerate the database, training, benchmark and figures"],
        ["NFR09", "Security", "Input validation with Pydantic; no personal data; only fictitious coordinates are sent to OSRM"],
        ["NFR10", "Compatibility", "Browsers with WebGL; adapts to narrow screens"],
    ], widths=[1.4, 5.8, 9.4], caption="Non-functional requirements.", font=8.5)
    d.h2("2.5 Out of scope")
    d.bullets(["Andorra, Portugal and the islands (removed from the statement).",
               "Real-time traffic, tolls and detailed driving-time regulations: the average speed already includes breaks.",
               "Orders that arrive continuously: the prototype plans a batch of simultaneous orders."])

    # ---------------------------------------------------------------- 3
    d.h1("3. Use cases and user scenarios")
    d.callout("Language of the user interface",
              "The prototype’s user interface is in Spanish, so every screenshot in this report shows Spanish labels. In the text, "
              "interface elements are quoted by their English equivalents, listed in the table below.")
    d.table(["Label in the interface (Spanish)", "English equivalent used in this report"], [
        ["Calcular rutas", "Calculate routes"], ["Google OR-Tools · Red neuronal propia", "Google OR-Tools · Own neural network"],
        ["Opciones avanzadas", "Advanced options"], ["Flota", "Fleet"], ["Calles reales", "Real roads"],
        ["Pedidos propios", "Own orders"], ["Motor automático · Automático", "Automatic engine · Automatic mode"],
        ["Comparar motores", "Compare engines"], ["Modelo IA", "AI model"],
        ["Fórmula literal del enunciado", "Literal statement formula"], ["Tema claro / oscuro", "Light / dark theme"],
    ], widths=[8.0, 8.6], caption="Interface labels (Spanish) and the English equivalents used in this report.", font=8.8)
    d.figure(fig("casos_uso.png"), "Use case diagram.", 14.5)
    d.table(["ID", "Use case", "Actor", "Outcome"], [
        ["UC1", "Configure scenario", "Planner", "Orders, fleet and expiry rules defined"],
        ["UC2", "Calculate routes", "Planner", "Routes, KPIs and minimum fleet on the map"],
        ["UC3", "Choose engine: OR-Tools / neural network", "Planner", "Same scenario solved with the chosen engine"],
        ["UC4", "View route and deliveries", "Planner, Fleet manager", "Stops, times, expiry margin and load"],
        ["UC5", "View minimum fleet and investment", "Fleet manager", "Gantt chart of trucks and investment"],
        ["UC6", "Simulate truck movements", "Planner", "Trucks moving on the map over time"],
        ["UC7", "Compare engines", "Planner, Fleet manager", "Table of cost, fleet, time and gap"],
        ["UC8", "View the AI model report", "Fleet manager, Data team", "Training metrics and curves"],
        ["UC9", "Retrain the network", "Data team", "New weights and report (training script)"],
    ], widths=[1.2, 5.2, 4.6, 5.6], caption="Use cases.")
    d.h2("3.1 Specification of the main use cases")
    for title, rows in [
        ("UC2 · Calculate routes", [
            ("Precondition", "Database available and scenario configured (UC1)."),
            ("Main flow", "1) The user clicks “Calculate routes”. 2) The system builds the problem (dates, distances, compartments) and discards infeasible orders. "
                          "3) It runs the chosen engine. 4) It validates the solution. 5) It assigns trips to trucks. 6) It returns KPIs and routes and the map draws them."),
            ("Alternative flows", "AF1) There are infeasible orders: they are listed with their reason and the rest are planned. AF2) The neural engine is not trained: the option appears disabled. "
                                  "AF3) OR-Tools finds no solution: the route builder is used as a fallback."),
            ("Postcondition", "Every serviceable order belongs to a route; capacity and expiry verified."),
        ]),
        ("UC3 · Choose engine", [
            ("Precondition", "Scenario screen open."),
            ("Main flow", "1) The user selects the “Google OR-Tools” or “Own neural network” card. 2) They adjust the time limit (OR-Tools) or the number of attempts (network). 3) They calculate."),
            ("Alternative flows", "Under “Advanced options” the user can choose the nearest neighbour or “one truck per order” as a baseline."),
            ("Postcondition", "The result states which engine computed it and how long it took."),
        ]),
        ("UC5 · View minimum fleet", [
            ("Precondition", "Routes calculated."),
            ("Main flow", "1) The user clicks “Fleet”. 2) The Gantt chart opens with one row per truck and one bar per trip. 3) Clicking a bar highlights its route."),
            ("Postcondition", "The user knows the number of trucks, the peak of simultaneous trucks and the estimated investment."),
        ]),
    ]:
        d.h3(title)
        d.table(["Field", "Description"], [list(r) for r in rows], widths=[3.2, 13.4], font=8.8)
    d.h2("3.2 User scenarios")
    scenarios = [
        ("S1 · Daily planning with OR-Tools", "Marta (planner) loads the 100 orders of the day, leaves the refrigerated fleet switched on and calculates with OR-Tools. "
         "She gets 31 routes, reviews the longest ones and checks that every order arrives with an expiry margin.", "02_resultados.png"),
        ("S2 · Quick response with the neural network", "A customer asks to change 250 orders in the middle of the morning. Carlos selects the neural network and gets a plan "
         "in under a second; he then runs OR-Tools to confirm that the cost difference is minimal.", "09_red_neuronal.png"),
        ("S3 · How many trucks do we buy?", "The operations director opens the fleet diagram with 500 orders and checks the peak of simultaneous trucks and the investment; "
         "the model has already chosen how long the trucks can wait at the plant (without exceeding expiry) so that they can be reused, and the diagram shows the saving.", "04_flota_gantt.png"),
        ("S4 · Customers very demanding on freshness", "A supermarket chain requires delivery with at least 80 % of the shelf life remaining. The planner sets the freshness requirement "
         "to 20 % of the margin and observes the increase in cost and fleet.", "10_frescura_estricta.png"),
        ("S5 · No refrigeration", "To estimate the cost of refrigeration, the refrigerated trucks are switched off and the result is compared with the three-compartment fleet.", "11_flota_convencional.png"),
    ]
    for title, text, shot in scenarios:
        d.h3(title)
        d.p(text)
        name = title.split('·')[1].strip()
        d.figure(SHOT / shot, f"Application screen for scenario {title.split('·')[0].strip()}: {name}{'' if name.endswith('?') else '.'}", 14.5)

    # ---------------------------------------------------------------- 4
    d.h1("4. Data")
    d.h2("4.1 Data model")
    d.figure(fig("modelo_datos.png"), "Entity-relationship model of the SQLite database.", 14.5)
    d.table(["Table", "Contents", "Records"], [
        ["Provincias (provinces)", "47 mainland provinces with their capital and coordinates", fmt(summary["provinces"])],
        ["Clientes (customers)", "Distributor customers of IA Delivery", "500"],
        ["Destinos (destinations)", "Logistics centres with GPS coordinates; EsCapital flags the hubs", fmt(summary["destinations"])],
        ["Productos (products)", "Price, manufacturing time, shelf life, family and thermal class", fmt(summary["products"])],
        ["Pedidos (orders)", "Date, customer and destination", fmt(summary["orders"])],
        ["LineasPedido (order lines)", "Product and quantity of each line", fmt(summary["lines"])],
        ["Depositos (depots)", "Mataró plant (origin of all routes)", "1"],
    ], widths=[4.4, 9.0, 3.2], caption="Database tables.", align_right=(2,))
    d.h2("4.2 Adaptation to Spain and data extension")
    d.p("The MySQL dump provided (data/raw/BDIADelivery_MySQL.sql) has six tables (Clientes, Provincias, Destinos, Productos, Pedidos and LineasPedido) and "
        "does not cover everything the statement requires: it does not state the storage temperature of each product, it has no plant location or capital hubs, "
        "and it contains only 133 orders. It was converted to SQLite with scripts/build_database.py and the following changes were made, all reproducible and without deleting any original data:")
    d.table(["Change", "Reason"], [
        ["MySQL → SQLite conversion (without the POINT type)", "Runs without a database server; coordinates remain in Latitud/Longitud"],
        ["Check of a single country “España” and of 47 provinces", "Ensures that no destinations in Andorra or Portugal remain"],
        ["+47 “Hub capital” destinations", "The statement requires at least one destination per provincial capital"],
        ["Readable destination names (“Sevilla – Centro logístico 3”)", "The dump used “Ciudad 1…1500”, which is of little use on a map"],
        ["Orders extended from 133 to 500, ~107 lines per order", "The statement fixes ~500 simultaneous orders; the dump only had 133"],
        ["Familia and ClaseTermica columns in Productos", "The original database does not say whether a product is ambient, chilled or frozen; this is derived from the family (name without the number). It makes it possible to split the load into compartments and to decide which trucks must be refrigerated"],
        ["Capital, CapitalLat and CapitalLon columns in Provincias", "Locate the logistics hub of each province and calculate its distance to the plant"],
        ["EsCapital column in Destinos", "Distinguish the capital hubs from the original logistics centres"],
        ["Origen column in Pedidos (“dump” or “generado” = generated)", "Traceability: separates the 133 original orders from the 367 added"],
        ["Depositos table with the Mataró plant", "The statement fixes the origin of the routes; it is stored with its coordinates instead of being repeated in the code"],
    ], widths=[6.0, 10.6], caption="Changes to the original database.")
    d.callout("An assumption worth validating", "The thermal class does not appear in the database provided. It has been assigned by family: ambient for Fuet extra (dry-cured sausage) and Tomate triturado (crushed tomatoes), "
              "frozen for Croquetas congeladas (frozen croquettes) and chilled for the rest (dairy, cooked ham, pizza, gazpacho and salad). If the customer provides another database with other "
              "families, it is enough to give their class in a table in the code (PRODUCT_FAMILY_CLASS) or to add the column to the database; the rest of the system "
              "(compartments, mixed fleet and costs) adapts by itself to the mix of products it receives.")
    d.table(["Product family", "Thermal class", "Shelf life (days)"], [
        ["Fuet extra (dry-cured sausage), Tomate triturado (crushed tomatoes)", "Ambient", "90 · 730"],
        ["Yogur (yoghurt), Leche (milk), Queso (cheese), Jamón cocido (cooked ham), Pizza refrigerada (chilled pizza), Gazpacho, Ensalada (salad)", "Chilled", "30 · 15 · 120 · 45 · 20 · 10 · 7"],
        ["Croquetas congeladas (frozen croquettes)", "Frozen", "365"],
    ], widths=[9.0, 3.2, 4.4], caption="Thermal class of each product family.")
    d.h2("4.3 Data that is not in the database")
    d.p("Some data used by the algorithm is not stored in the database because it changes frequently or describes the fleet rather than the orders. It is kept separately "
        "so that it can be modified without touching the data:")
    d.table(["Data", "Where it is", "Reason"], [
        ["Diesel price and cost per km", "API of the Spanish Ministry for the Ecological Transition (src/fuel.py); reference price of €1.50/l if it does not respond", "Changes daily; cost per km = 0.67 + 0.32 × diesel price"],
        ["Truck capacity (24,000 units), average speed, truck price, refrigeration surcharge (+25 %)", "src/config.py and fleet panel", "They describe the fleet, not the orders"],
        ["Service time per stop and waiting time at the plant", "src/config.py", "Operating parameters; the maximum wait before departure is decided by the model"],
        ["Real roads, times and speeds", "OSRM and OpenFreeMap (visualisation and simulation only)", "External geographic data; the optimisation uses Haversine distances × 1.25"],
    ], widths=[5.2, 6.4, 5.0], caption="Data external to the database.")
    d.h2("4.4 Test database with half cold-chain orders")
    d.p("To check that the system does not depend on the composition of the database provided, scripts/make_test_database.py generates a dump with the same schema as the original "
        "(same tables and columns, including Coordenadas) with 500 orders: 250 with ambient product only and 250 with cold-chain product only (70 % chilled and 30 % frozen). "
        "It also generates a flat CSV with all fields, coordinates included, which can be uploaded with the Own orders button. With this database all 500 orders are served on time, "
        "with no rejections and with a mixed fleet (14 refrigerated and 12 conventional trucks with OR-Tools): cold-chain orders go in refrigerated trucks and ambient ones in conventional trucks, "
        "with no surcharge.")
    d.h2("4.5 Dataset statistics")
    d.figure(fig("dataset_pedidos.png"), "Distribution of units, lines and thermal load per order.", 16)
    d.table(["Indicator", "Value"], [
        ["Orders", fmt(len(orders))], ["Order lines", fmt(orders["n_lines"].sum())],
        ["Lines per order (mean)", fmt(orders["n_lines"].mean(), 1)], ["Units per order (mean / max.)", f"{fmt(orders['units'].mean())} / {fmt(orders['units'].max())}"],
        ["Value of goods per order (mean)", f"€{fmt(orders['value'].mean())}"],
        ["Ambient / chilled / frozen load", " / ".join(pct(100 * orders[c].sum() / orders["units"].sum(), 0) for c in ("ambient", "chilled", "frozen"))],
    ], widths=[8.6, 8.0], caption="Order statistics.")
    d.figure(fig("mapa_destinos.png"), "Delivery destinations and the Mataró plant.", 9.5)

    # ---------------------------------------------------------------- 5
    d.h1("5. System architecture")
    d.figure(fig("arquitectura.png"), "Layered architecture.", 14.0)
    d.table(["Layer", "Components", "Responsibility"], [
        ["Presentation", "web/ (HTML, CSS, JavaScript, MapLibre GL)", "Configure the scenario; draw the map, routes, simulation, Gantt chart, comparator and report"],
        ["API", "src/api.py, src/service.py (FastAPI + Pydantic)", "Validate inputs, orchestrate use cases and serve the frontend"],
        ["Core", "instance.py, solvers/, evaluation.py", "Build the problem, solve it, validate it and compute KPIs and fleet"],
        ["Data and models", "SQLite, neural_policy.npz, training_report.json", "Persistence of the data and of the trained model"],
        ["External services", "OpenFreeMap / OpenStreetMap (map), OSRM (roads and speeds)", "Visualisation only; no personal data"],
    ], widths=[3.0, 6.2, 7.4], caption="Architecture components.")
    d.h2("5.1 Planning flow")
    d.figure(fig("flujo_planificacion.png"), "Data flow of a planning run.", 16)
    d.h2("5.2 Sequence of a “Calculate routes” request")
    d.table(["Step", "Origin → destination", "Description"], [
        ["1", "Browser → API", "POST /api/plan with engine, number of orders, fleet and expiry rules"],
        ["2", "API → repository", "Selects N orders with a seed and aggregates lines, value and thermal load per order"],
        ["3", "API → instance", "Calculates departure and deadline dates and the distance/time matrix, and discards infeasible orders"],
        ["4", "API → engine", "OR-Tools, neural network or heuristic return the list of routes"],
        ["5", "API → evaluator", "Validates coverage, capacity and expiry; calculates km, cost, load and minimum fleet"],
        ["6", "API → browser", "JSON with KPIs, routes, stops and rejected orders"],
        ["7", "Browser → map", "Draws routes, trip list, simulation and fleet diagram"],
    ], widths=[1.3, 4.0, 11.3], caption="Sequence of a planning run.")
    d.h2("5.3 Architecture decisions")
    d.table(["Decision", "Alternative", "Reason"], [
        ["SQLite", "MySQL / SQL Server", "No installation or server; the dump is converted with a reproducible script"],
        ["FastAPI", "Flask, Django", "Automatic validation with Pydantic, OpenAPI documentation and good performance"],
        ["Frontend with no framework or build step", "React, Vue", "Less complexity for a master’s project; the team can edit it directly"],
        ["MapLibre GL + OpenFreeMap", "Google Maps, Leaflet", "No API key or cost; realistic map with sea, relief and motorways; smooth vector rendering"],
        ["OSRM only for drawing", "OSRM distance matrix", "The public server does not accept 500-point matrices; Haversine × 1.25 is sufficient for optimisation"],
        ["Neural network in NumPy in production", "PyTorch in the app", "The network is small; it avoids a heavy dependency to run the prototype"],
        ["In-house, independent validator", "Trusting the engine", "All engines are judged with the same rules"],
    ], widths=[4.4, 4.0, 8.2], caption="Architecture decisions.")

    # ---------------------------------------------------------------- 6
    d.h1("6. Technical and implementation specifications")
    d.h2("6.1 Technologies")
    d.table(["Area", "Technology", "Use"], [
        ["Language", "Python 3.12", "Core, API, training and tests"],
        ["Optimisation", "Google OR-Tools 9.x", "Routing with capacities and deadlines"],
        ["AI", "PyTorch (training), NumPy (inference), scikit-learn", "Neural network, logistic regression and Random Forest"],
        ["API", "FastAPI, Uvicorn, Pydantic", "REST services and static server"],
        ["Data", "SQLite, pandas", "Querying and aggregating orders"],
        ["Frontend", "HTML5, CSS3, JavaScript (ES modules), MapLibre GL JS", "Map and panels"],
        ["Quality", "pytest, pytest-cov, Playwright", "Tests and screenshots"],
    ], widths=[3.0, 6.6, 7.0], caption="Technology stack.")
    d.h2("6.2 Problem formulation")
    d.p("This is a **capacitated vehicle routing problem with deadlines** (CVRP with time windows) from a single depot, "
        "with multidimensional capacity when the trucks are refrigerated. Let 0 be the plant and i = 1…n the orders.")
    d.table(["Element", "Definition"], [
        ["Order data i", "demand q_i (per compartment), earliest departure time r_i, delivery deadline e_i, value v_i"],
        ["Arc data", "distance d_ij (km) and time t_ij = d_ij / speed"],
        ["Variables", "Routes R_k = (0, i_1, …, i_m, 0); each order belongs to a single route"],
        ["Capacity constraint", "Σ_{i∈R_k} q_ic ≤ Q_c for each compartment c"],
        ["Truck departure", "s_k = max_{i∈R_k} r_i (it leaves when everything it carries has been manufactured)"],
        ["Expiry constraint", "s_k + Σ travel and unloading times up to i ≤ e_i for every i on the route"],
        ["Objective", "Minimise Σ route km + c_fixed × number of routes (c_fixed = 80 equivalent km, favours consolidation)"],
        ["Economic cost", "km × cost/km × (1.25 only on trips with chilled or frozen load)"],
    ], widths=[4.4, 12.2], caption="Mathematical formulation.")
    d.h2("6.3 Departure and expiry dates")
    d.bullets([
        "**Earliest departure** = order date + 1 day + longest manufacturing time among its lines, at 06:00.",
        "**Expiry (just-in-time)** = departure day + shelf life of the most perishable product + 1 day (valid throughout the expiry day).",
        "**Expiry (literal formula)** = order date + min(manufacturing + shelf life of each line) + 1 day.",
        "**Required freshness f** (0.05–1): deadline = departure + f × (expiry − departure). With f = 1 the statement is followed.",
        "**Expiry margin** of a stop = deadline − arrival time; **shelf life consumed** = (arrival − departure) / (expiry − departure).",
    ])
    d.h2("6.4 Refrigerated compartments")
    d.p("The fleet is mixed: a trip that carries chilled or frozen product goes in a refrigerated truck with three compartments, and a trip with ambient product only "
        "goes in a conventional truck (single load space, with no cost or price surcharge). Each truck type is assigned separately, so the model decides how many refrigerated trucks "
        "and how many conventional trucks are needed; OR-Tools models both types with different costs per km and the heuristic engines accept ambient load in a conventional truck. "
        "The split of the refrigerated truck’s compartments is calculated from the mix of the orders that do need cold (rounded to steps of 10 %; with the current database it ends up "
        "at 20 / 70 / 10 % of the 24,000 units), so the system does not depend on the composition of a specific database: with a database that is 80 % ambient product "
        "the resulting fleet is mostly conventional. The units of each order are distributed by thermal class and the engine respects a capacity per compartment. "
        "The order still travels complete in a single truck. With the option switched off the fleet is conventional (single load space), which makes it possible to quantify "
        "the cost of refrigeration (section 9.3).")
    d.h2("6.5 OR-Tools engine")
    d.table(["Element", "Configuration"], [
        ["Model", "RoutingModel with arc cost = distance, fixed cost per vehicle = 80 km"],
        ["Capacity", "One dimension per compartment (3 with refrigeration, 1 without)"],
        ["Time", "“time” dimension with travel + unloading (45 min); arrival at each order ≤ deadline"],
        ["Departure", "Auxiliary zero-transit “departure” dimension: all nodes of a route share the departure, which must be ≥ the readiness of each order"],
        ["Search", "First solution: parallel cheapest insertion; metaheuristic: Guided Local Search"],
        ["Limit", "Time configurable on screen (10 s by default, 30 s with 250–500 orders in the benchmark)"],
    ], widths=[3.6, 13.0], caption="OR-Tools configuration.")
    d.h2("6.6 Route builder and in-house neural network")
    d.p("The in-house AI **does not solve the problem from scratch**: it builds each route step by step. The truck leaves for the farthest pending order; at each step, "
        "the model scores the candidate orders that still fit (capacity and expiry) and the “return to the plant” option, and chooses the one with the highest score. "
        "When it chooses to return, the route is closed and the next one is opened until all orders are served. With several attempts, decisions are sampled according to "
        "the scores and the best solution is kept.")
    d.figure(fig("red_neuronal.png"), "Architecture of the decision network.", 14.5)
    d.table(["Variable", "Description"], [
        ["dist_current_cand", "Distance from the current position to the candidate"],
        ["dist_cand_depot / dist_current_depot", "Distance from the candidate and from the current position to the plant"],
        ["detour", "Detour added by visiting the candidate before returning"],
        ["direction_cos", "Cosine of the angle with respect to the plant: is it heading in the same direction?"],
        ["nearest_ratio / distance_rank", "How far it is compared with the nearest candidate, and its position in the distance ranking"],
        ["fill_after / remaining_after / max_demand_share", "Truck fill after adding it, remaining space and the order’s share of the capacity"],
        ["cand_slack / route_slack", "Expiry margin of the candidate and of the whole route if it is added"],
        ["local_density / knn_mean_dist", "Density of pending orders near the candidate (clustering)"],
        ["stops_in_route / unrouted_share", "Stops already made and share of unassigned orders"],
        ["is_depot", "1 if the option is to return to the plant"],
    ], widths=[5.4, 11.2], caption="The 17 variables that describe each candidate.", font=8.6)
    d.p(f"**Network**: multilayer perceptron with {REPORT['selected_hidden'][0]}→{REPORT['selected_hidden'][1]} hidden neurons with ReLU and one output (score), "
        f"{fmt(selected['parameters'])} parameters. **Loss**: cross-entropy over a softmax among the candidates of each decision. "
        "**Optimiser**: Adam (rate 2·10⁻³, weight decay 10⁻⁵), batches of 256 decisions, early stopping with a patience of 10 epochs.")
    d.h2("6.7 Minimum fleet")
    d.p("Each route is a trip with an earliest departure, a departure deadline and a duration. Trips are sorted by departure and assigned greedily to the truck "
        "that becomes free first (it has returned to the plant and the 2 h of unloading and loading have passed); if none is free, another one is bought. The fleet is the number of trucks "
        "used. Optionally, a trip can be delayed up to a maximum (0–72 h) and always within its deadline, in order to reuse trucks. "
        "The peak of simultaneous trucks is shown as a reference.")
    d.h2("6.8 REST API")
    d.table(["Method and path", "Input", "Output"], [
        ["GET /api/meta", "—", "Plant, engines and availability, default values, data summary"],
        ["POST /api/scenario", "Scenario parameters", "Orders with dates and coordinates, rejected orders, totals"],
        ["POST /api/plan", "Scenario + engine + fleet + rules", "KPIs, routes with stops, rejected orders, plant"],
        ["POST /api/compare", "Same + list of engines", "One row of KPIs per engine and the cost gap"],
        ["GET /api/model-report", "—", "Training and comparison report"],
        ["POST /api/roads", "List of [lon, lat] points", "Road path, times and speeds (OSRM with local cache; caps of 90 and 80 km/h)"],
        ["POST /api/import", "Orders as CSV text", "Validated orders or a list of errors with line number"],
        ["GET /api/orders/template.csv · /api/catalog/{destinos|productos}.csv", "—", "Template and catalogues (destinations | products) for preparing the user’s own orders"],
        ["GET /api/health", "—", "Service status"],
    ], widths=[4.2, 5.4, 7.0], caption="Endpoints.")
    d.h2("6.9 Frontend")
    d.bullets([
        "**Full-screen map** with floating glass panels: configuration on the left, controls at the top right and simulation clock at the bottom.",
        "**Results**: highlighted KPI (minimum fleet), route list with a load bar per compartment and a timeline per stop with a ring showing the shelf life consumed.",
        "**Simulation**: trucks animated according to departure and arrival times; speed control.",
        "**Fleet Gantt chart**: one row per truck and one bar per trip; the selection is synchronised with the map.",
        "**Real roads**: all routes are drawn along roads with OSRM; the selected route is coloured by travel speed and the simulated trucks drive along it. **Own orders**: the user uploads or pastes a CSV (order; date; destination; product; quantity); the system validates it and calculates expiry dates, compartments, trucks and routes. **Automatic engine**: tries OR-Tools, the neural network and the heuristic and keeps the cheapest plan. **Light/dark theme** and responsive design.",
    ])
    d.h2("6.10 Repository structure and conventions")
    d.table(["Folder", "Contents"], [
        ["src/", "Application: api, service, instance, evaluation, repository, orders_import, roads, fuel, solvers/, ml/"],
        ["web/", "Interface: index.html, styles.css, js/ (map, charts, panels)"],
        ["scripts/", "build_database, train_models, benchmark, make_figures, capture_screenshots, build_docs"],
        ["tests/", "unit/, integration/, acceptance/"],
        ["data/ · models/ · docs/", "Data and SQLite database · weights and report · report, manual, figures and screenshots"],
    ], widths=[4.0, 12.6], caption="Repository structure.")
    d.p("The code is commented in English only where this clarifies the intent; the documentation lives in the README and in this report. Functions are small and "
        "each module has a single responsibility.")

    d.h2("6.11 Formulas used and relation to the course material")
    d.p("This table gathers the mathematical expressions used by the system, where they are applied and in which course material they are explained. "
        "The last column refers to the course PDF; rows without a reference belong to the logistics domain and are defined by the statement or by the modelling of the problem.")
    d.table(["Concept", "Expression", "Where it is used", "Course material"], [
        ["Artificial neuron", "z = w·x + b", "Each neuron of the decision network and the logistic regression", "Guia_Clase3_Regresion_Lineal (a neuron is a linear regression) and Deep Learning i Xarxes Neuronals"],
        ["ReLU activation", "ReLU(z) = max(0, z)", "Hidden layers of the network (17→128→128→64→1)", "Clase_19102026, section 3.4"],
        ["Sigmoid activation", "σ(z) = 1 / (1 + e^(−z))", "Logistic regression (comparison)", "Clase_19102026, section 3.1"],
        ["Softmax", "p_j = e^(s_j) / Σ_k e^(s_k)", "Probability of choosing each candidate among those of a decision", "Clase_19102026, section 3.3"],
        ["Cross-entropy (categorical)", "L = −log p_(j*)", "Training loss: j* is the candidate chosen by OR-Tools", "Deep Learning i Xarxes Neuronals, section 2.5.2 (CCE)"],
        ["Binary cross-entropy", "L = −[y·log p + (1−y)·log(1−p)]", "Fitting the logistic regression", "Deep Learning i Xarxes Neuronals, section 2.5.2 (BCE)"],
        ["Gradient descent and backpropagation", "θ ← θ − η·∇L (Adam: η = 2·10⁻³, decay 10⁻⁵)", "Training of the network; Adam adapts the step of each weight", "Clase_19102026 (backpropagation) and Guia_Clase3_Regresion_Lineal"],
        ["Adaptive learning rate", "η ← η/2 if the validation loss does not improve in 4 epochs (ReduceLROnPlateau)", "Training: large steps at the start and fine tuning at the end", "Optimisers in Deep Learning i Xarxes Neuronals"],
        ["MRR (mean reciprocal rank)", "MRR = (1/N) · Σ 1/rank_i; top-k = number of decisions with rank ≤ k / N", "Evaluation: position of OR-Tools’ choice in the network’s ranking", "Classification metrics covered in class"],
        ["Weight initialisation", "Kaiming (He) uniform, PyTorch default", "Initial weights of the layers with ReLU", "Clase_19102026 (He/Kaiming initialisation)"],
        ["Gini impurity", "Gini = 1 − Σ_k p_k²", "Split criterion of the Random Forest trees", "Arboles-Random Forest y Sistemas Expertos, section 1.6"],
        ["Random Forest (bagging)", "150 trees, each with a bootstrap sample (≈ 63.2 % of the data); the result is the vote of the trees", "Model compared with the network", "Arboles-Random Forest y Sistemas Expertos"],
        ["Top-1 accuracy and cost gap", "top-1 = correct decisions / decisions; gap = (cost_model − cost_OR-Tools) / cost_OR-Tools", "Evaluation of the models (sections 7.5 and 7.6)", "Classification metrics covered in class"],
        ["Haversine distance", "d = 2R·asin(√(sin²(Δφ/2) + cos φ₁·cos φ₂·sin²(Δλ/2))), R = 6,371 km; road distance ≈ 1.25·d", "Distance matrix for optimisation", "—"],
        ["Manufacturing and expiry dates", "ready_i = 24·(day + 1 + manufacturing_i) + 6 h; deadline_i = ready_i + f·(expiry_i − ready_i)", "Time windows of each order (f = required freshness)", "Project statement"],
        ["Optimisation objective", "min Σ km + 80 · number of trips", "OR-Tools and comparison of plans", "—"],
        ["Transport cost", "Σ km_v · c · (1.25 if the trip is refrigerated); c = 0.67 + 0.32 · diesel price (€/l)", "Cost KPI and selection of the best plan", "—"],
        ["Fleet investment", "P · (1.25 · no. of refrigerated + no. of conventional), P = €95,000", "Minimum fleet KPI", "—"],
    ], widths=[3.0, 5.8, 4.2, 3.6], caption="System formulas and their origin in the course material.", font=8.2)
    d.p("Of the course contents, the project directly applies neural networks (neuron, ReLU, softmax, cross-entropy, gradient descent), "
        "logistic regression and the Random Forest. Linear regression, MSE and convolutional, recurrent or attention networks are not used, "
        "because the problem is not one of numerical regression and does not involve images, sequences or text; linear regression only serves as a basis for understanding "
        "that a neuron is a linear regression with an activation.")

    # ---------------------------------------------------------------- 7
    d.h1("7. AI models: training and comparison")
    d.h2("7.1 Why imitate OR-Tools?")
    d.table(["Approach", "Advantage", "Drawback", "Decision"], [
        ["End-to-end reinforcement learning (pointer / attention networks)", "Needs no labels", "Long and costly training; hard with 500 destinations and deadlines", "Discarded"],
        ["**Imitation of OR-Tools with a scoring model**", "High-quality labels; training in minutes on a CPU; explainable", "Limited by the quality of the teacher", "**Chosen**"],
        ["Predict the cost directly", "Simple", "Does not build routes", "Discarded"],
    ], widths=[4.8, 4.2, 5.0, 2.6], caption="AI alternatives considered.", font=8.6)
    d.figure(fig("pipeline_entrenamiento.png"), "Imitation training pipeline.", 16)
    d.h2("7.2 How it was trained")
    d.bullets([
        f"**Scenarios**: {fmt(rep_data['scenarios'])} random scenarios of 30–120 orders with the real volumes of the database, random destinations, **a variable mix of ambient-only orders (0–70 %) and cold-chain orders**, capacity 16,000/24,000/32,000, "
        "mixed or conventional fleet and freshness 100/50/30/20 %. This way the model sees different fleets, mixes and requirements.",
        f"**Labels**: OR-Tools solves each scenario (2 s + 0.06 s per order). The routes are oriented “farthest first” and replayed step by step: "
        f"each step is a decision (state, candidates, chosen one). Result: **{fmt(rep_data['train_decisions'] + rep_data['val_decisions'] + rep_data['test_decisions'])} decisions** "
        f"with a mean of {fmt(rep_data['mean_candidates'], 1)} candidates.",
        f"**Split by scenario** (avoids leakage between sets): {fmt(rep_data['train_scenarios'])} training, {fmt(rep_data['val_scenarios'])} validation and {fmt(rep_data['test_scenarios'])} test.",
        f"**Final evaluation** on {len(REPORT['downstream']['instances'])} new scenarios of 60–120 orders solved with OR-Tools (10 s): the overhead of the routes built by each model is measured.",
    ])
    d.table(["Set", "Scenarios", "Decisions"], [
        ["Training", fmt(rep_data["train_scenarios"]), fmt(rep_data["train_decisions"])], ["Validation", fmt(rep_data["val_scenarios"]), fmt(rep_data["val_decisions"])],
        ["Test", fmt(rep_data["test_scenarios"]), fmt(rep_data["test_decisions"])],
    ], widths=[5.0, 5.8, 5.8], caption="Size of the training datasets.", align_right=(1, 2))
    d.h2("7.3 Models compared")
    d.table(["Model", "Type", "Configuration"], [
        ["Nearest neighbour", "Rule (no learning)", "Chooses the closest candidate; does not return to the plant until nothing more can be added"],
        ["Logistic regression", "Linear (classical learning)", "Classifies “candidate chosen / not chosen”; balanced classes"],
        ["Random Forest", "Ensemble of trees", "150 trees, maximum depth 14, minimum 5 samples per leaf"],
        ["MLP neural network", "In-house neural network (PyTorch)", "Three architectures: " + ", ".join("→".join(map(str, c["hidden"])) for c in REPORT["mlp_configs"]) + " hidden neurons"],
    ], widths=[3.8, 4.4, 8.4], caption="Models trained and compared.")
    d.h2("7.4 Training results")
    d.table(["Architecture", "Parameters", "Epochs", "Validation loss", "Top-1 accuracy (test)", "Training time"], [
        ["→".join(map(str, c["hidden"])) + (" ✔" if c["hidden"] == REPORT["selected_hidden"] else ""), fmt(c["parameters"]), c["epochs_run"],
         fmt(c["best_val_loss"], 3), pct(100 * c["metrics"]["top1"]), f"{fmt(c['seconds'], 0)} s"] for c in REPORT["mlp_configs"]
    ], widths=[3.2, 2.2, 1.7, 3.2, 3.2, 3.1], caption="Neural network architecture search (✔ = chosen for the lowest validation loss).", align_right=(1, 2, 3, 4, 5))
    d.figure(fig("entrenamiento_curvas.png"), "Learning curves and validation accuracy.", 16)
    d.h2("7.5 Comparison: does it choose the same destination as OR-Tools?")
    names = {"nearest": "Nearest neighbour", "logistic_regression": "Logistic regression", "random_forest": "Random Forest", "mlp": "Neural network (MLP)"}
    d.table(["Model", "Top-1 accuracy", "Top-3 accuracy", "MRR", "Training"], [
        [names[k], pct(100 * rank[k]["top1"]), pct(100 * rank[k]["top3"]), fmt(rank[k]["mrr"], 3),
         f"{fmt(rank[k]['train_seconds'], 1)} s" if "train_seconds" in rank[k] else ("—" if k == "nearest" else f"{fmt(selected['seconds'], 0)} s")] for k in names
    ], widths=[4.8, 2.9, 2.9, 2.6, 3.4], caption=f"Accuracy on {fmt(rank['mlp']['decisions'])} decisions from test scenarios.", align_right=(1, 2, 3, 4))
    d.h2("7.6 Comparison: route quality")
    keys = ["nearest", "logistic_regression", "random_forest", "mlp", "mlp_x16", "ortools"]
    labels = {**names, "mlp_x16": "Neural network (16 attempts)", "ortools": "OR-Tools (10 s)"}
    d.table(["Model", "Overhead vs OR-Tools", "Std. dev.", "Trips (mean)", "Mean time", "Valid solutions"], [
        [labels[k], ("—" if k == "ortools" else f"{down[k]['gap_mean']:+.2f} %"), ("—" if k == "ortools" else f"{down[k]['gap_std']:.2f}"),
         fmt(down[k]["trips_mean"], 1), f"{fmt(down[k]['seconds_mean'], 2)} s", pct(100 * down[k]["valid_share"], 0)] for k in keys
    ], widths=[4.6, 3.2, 2.2, 2.4, 2.2, 2.0], caption="Route overhead versus OR-Tools on unseen scenarios.", align_right=(1, 2, 3, 4, 5), font=8.6)
    d.figure(fig("comparacion_modelos.png"), "Accuracy against the teacher and route overhead.", 16)
    d.figure(fig("tiempos_modelos.png"), "Mean computation time per model.", 10.5)
    d.h2("7.7 Conclusions on the models")
    best_gap = down["mlp"]["gap_mean"]
    d.bullets([
        f"The **neural network** is the model with the best accuracy ({pct(100 * rank['mlp']['top1'])}) and its overhead versus OR-Tools is **{best_gap:+.2f} %** with a single pass "
        f"and **{down['mlp_x16']['gap_mean']:+.2f} %** with 16 attempts (the nearest neighbour is at {down['nearest']['gap_mean']:+.2f} %), in {fmt(down['mlp']['seconds_mean'], 2)}–{fmt(down['mlp_x16']['seconds_mean'], 2)} s versus {fmt(down['ortools']['seconds_mean'], 0)} s.",
        f"**Logistic regression** ({down['logistic_regression']['gap_mean']:+.2f} %) does not capture the interactions between distance, capacity and expiry; the **Random Forest** "
        f"({down['random_forest']['gap_mean']:+.2f} %) improves on it but is slower to run step by step.",
        "The **nearest neighbour** is already competitive because the “farthest first” construction provides a lot of structure; the network learns when to close the route and which orders to group.",
        "Limitation: the network imitates OR-Tools with 10 s of search and will never be better than its teacher; with a single pass, on mixed fleets, it does not clearly improve on the nearest neighbour (section 7.8). In scenarios very different from those of training (another geography) it would need to be retrained.",
    ])
    d.h2("7.8 Second training round: how we improved the network and what came of it")
    insts = REPORT["downstream"]["instances"]
    v1r, v1d = rank["mlp_v1"], down["mlp_v1"]
    gapd = lambda a, b: np.array([i[a]["gap_pct"] - i[b]["gap_pct"] for i in insts])  # noqa: E731
    sem = lambda v: float(v.std(ddof=1) / len(v) ** 0.5)  # noqa: E731
    d.p("**Motivation.** The first network (version 1) was trained with 600 scenarios that almost always had the same order mix and homogeneous fleets. "
        "To increase accuracy and reliability, the training was repeated with more data, more varied and closer to the real use of the application, "
        "and **both the new and the old version were evaluated on the same unseen scenarios**, so that the comparison is fair.")
    d.table(["Change", "Version 1", "Version 2", "Reason"], [
        ["Training scenarios", "600", fmt(rep_data["scenarios"]), "More examples reduce overfitting"],
        ["Labelled decisions", "26,467", fmt(rep_data["train_decisions"] + rep_data["val_decisions"] + rep_data["test_decisions"]), "Four times more learning data"],
        ["Problem size", "30–90 orders", "30–120 orders", "Covers the range of the evaluation and of the application"],
        ["Order mix", "That of the database", "0–70 % ambient-only orders", "The half-cold test database showed that the mix changes the routes"],
        ["Fleet", "Refrigerated or conventional", "Mixed (refrigerated and conventional)", "It is the fleet that the application now uses"],
        ["Architectures tried", "3 (up to 128→64→32→1)", f"{len(REPORT['mlp_configs'])} (up to 128→128→64→1)", "More learning capacity"],
        ["Learning rate", "Fixed (2·10⁻³)", "Halved if validation does not improve in 4 epochs", "Large steps at the start and fine tuning at the end"],
        ["Maximum epochs / patience", "60 / 10", "120 / 15", "More room to converge"],
        ["Evaluation scenarios", "20", str(len(insts)), "More reliable measurement"],
    ], widths=[3.6, 3.2, 4.4, 5.4], caption="Changes between the first and the second training round.", font=8.6)
    d.p("**Formulas used** (the same as in the table in section 6.11): for each decision, the network gives a score s_j to each candidate; the softmax p_j = e^(s_j) / Σ_k e^(s_k) converts the scores into probabilities; "
        "the loss is the cross-entropy L = −log p_(j*), where j* is the candidate chosen by OR-Tools; the weights are updated by backpropagation with Adam, θ ← θ − η·∇L; "
        "and the rate η is halved when the validation loss stagnates. Quality is measured with the top-k accuracy, the MRR = (1/N)·Σ 1/rank_i and the overhead of the complete plan "
        "(cost_model − cost_OR-Tools) / cost_OR-Tools.")
    d.figure(fig("mejora_entrenamiento.png"), "Version 1 versus version 2 on the same unseen scenarios.", 16)
    d.table(["Measure (same unseen scenarios)", "Version 1", "Version 2"], [
        ["Top-1 accuracy", pct(100 * v1r["top1"]), pct(100 * rank["mlp"]["top1"])],
        ["Top-3 accuracy", pct(100 * v1r["top3"]), pct(100 * rank["mlp"]["top3"])],
        ["MRR", fmt(v1r["mrr"], 3), fmt(rank["mlp"]["mrr"], 3)],
        ["Plan overhead, single pass", f"{v1d['gap_mean']:+.2f} %", f"{down['mlp']['gap_mean']:+.2f} %"],
        ["Plan overhead, 16 attempts", f"{down['mlp_v1_x16']['gap_mean']:+.2f} %", f"{down['mlp_x16']['gap_mean']:+.2f} %"],
    ], widths=[7.4, 4.6, 4.6], caption="Result of the second training round.", align_right=(1, 2))
    d.p("**Results and interpretation.**")
    d.bullets([
        f"The **accuracy per decision improves clearly**: top-1 from {pct(100 * v1r['top1'])} to {pct(100 * rank['mlp']['top1'])} and top-3 from {pct(100 * v1r['top3'])} to {pct(100 * rank['mlp']['top3'])} on the same test set.",
        f"The **plan cost improves less**: with 16 attempts it goes from {down['mlp_v1_x16']['gap_mean']:+.2f} % to {down['mlp_x16']['gap_mean']:+.2f} % over OR-Tools. With a single pass, the difference "
        f"({gapd('mlp', 'mlp_v1').mean():+.2f} ± {sem(gapd('mlp', 'mlp_v1')):.2f} points, standard error over {len(insts)} scenarios) is within statistical noise.",
        f"Compared with the **nearest neighbour**, with 16 attempts the network improves on it in {int((gapd('mlp_x16', 'nearest') < 0).sum())} of {len(insts)} scenarios ({abs(gapd('mlp_x16', 'nearest').mean()):.2f} ± {sem(gapd('mlp_x16', 'nearest')):.2f} points); "
        f"with a single pass it does not clearly outperform it ({gapd('mlp', 'nearest').mean():+.2f} ± {sem(gapd('mlp', 'nearest')):.2f}).",
        "**Why higher accuracy does not translate proportionally into cost.** Training is by imitation: the network only sees situations that OR-Tools visited. When building its own routes, a decision error leads to "
        "new states where it can fail again and the errors accumulate (exposure bias, or compounding error). Moreover, in a harder mixed scenario even the nearest neighbour drifts away from OR-Tools "
        f"({down['nearest']['gap_mean']:+.2f} %), so the cost gap of all models rises compared with the first measurement.",
        "**Decision.** Version 2 is adopted in the application, since it is more accurate and its result with 16 attempts is better; Automatic mode always compares the plans of the three engines and chooses the cheapest, "
        "so the user never receives a plan worse than that of the nearest neighbour.",
        "**Future work**: relabel with the teacher the states visited by the network itself (DAgger), try graph or pointer networks, and extend the scenarios with other geographies and capacities.",
    ])
    d.table(["Situation", "Recommended engine"], [
        ["Final plan of the day, computation time is available", "OR-Tools (30–60 s with 250–500 orders)"],
        ["Replan instantly, explore fleet or freshness variants", "Neural network (under 1 s)"],
        ["Measure the saving from consolidation", "Baseline “one truck per order”"],
    ], widths=[8.6, 8.0], caption="When to use each engine.")

    # ---------------------------------------------------------------- 8
    d.h1("8. Tests")
    d.p("The strategy follows three levels. **Unit** tests verify each function in isolation (dates, distances, evaluation, route builder). "
        "**Integration** tests check the database and the API endpoints with a test client. **Acceptance** tests reproduce the "
        "assumptions of the statement on the real data. They are run with python -m pytest.")
    cases = TESTS["cases"]
    levels = {"unit": "Unit", "integration": "Integration", "acceptance": "Acceptance"}
    rows = []
    for key, label in levels.items():
        subset = [c for c in cases if f"tests.{key}" in c["file"]]
        rows.append([label, len(subset), sum(c["status"] == "passed" for c in subset), sum(c["status"] == "failed" for c in subset),
                     sum(c["status"] == "skipped" for c in subset), f"{fmt(sum(c['time'] for c in subset), 1)} s"])
    rows.append(["**Total**", len(cases), sum(c["status"] == "passed" for c in cases), sum(c["status"] == "failed" for c in cases),
                 sum(c["status"] == "skipped" for c in cases), f"{fmt(sum(c['time'] for c in cases), 1)} s"])
    d.table(["Level", "Tests", "Passed", "Failed", "Skipped", "Duration"], rows, widths=[4.2, 2.4, 2.6, 2.4, 2.4, 2.6],
            caption="Summary of test execution.", align_right=(1, 2, 3, 4, 5))
    for key, label in levels.items():
        d.h2(f"8.{list(levels).index(key) + 1} " + {"unit": "Unit tests", "integration": "Integration tests", "acceptance": "Acceptance tests"}[key])
        d.table(["Test", "Result", "Time"], [
            [c["name"].replace("test_", "").replace("_", " "), {"passed": "✔ passed", "failed": "✘ failed", "skipped": "skipped"}[c["status"]], f"{c['time']:.2f} s"]
            for c in cases if f"tests.{key}" in c["file"]
        ], widths=[11.0, 3.2, 2.4], font=8.4, caption=f"Detail of the {label.lower()} tests.")
    d.h2("8.4 Code coverage")
    d.table(["Module", "Coverage"], [[m, pct(v, 0)] for m, v in sorted(TESTS["coverage_modules"].items()) if "__init__" not in m] + [["**Total src/**", pct(TESTS["coverage_total"], 0)]],
            widths=[11.6, 5.0], caption="Line coverage per module.", align_right=(1,), font=8.6)
    d.p("The training modules (src/ml) are exercised through the training script and not by pytest, which explains their lower coverage.")
    d.h2("8.5 Acceptance criteria")
    d.table(["Criterion (statement)", "Test", "Result"], [
        ["Each order arrives with a single vehicle", "Single coverage of orders in test_every_order_goes_in_a_single_vehicle", "Met"],
        ["It arrives before the most perishable product expires", "on_time_pct = 100 % in OR-Tools, network and heuristic", "Met"],
        ["Truck capacity respected, also per compartment", "test_refrigerated_compartments_are_never_exceeded", "Met"],
        ["500 simultaneous orders", "test_full_scale_scenario_of_500_orders", "Met"],
        ["Destinations only in Spain, one hub per capital", "test_database_is_spain_only, test_one_hub_per_provincial_capital", "Met"],
        ["Literal formula of the statement", "test_literal_statement_formula_exposes_infeasible_orders", "Documented (infeasible)"],
    ], widths=[6.0, 7.6, 3.0], caption="Traceability of acceptance criteria.", font=8.6)
    d.h2("8.6 Issues found during testing")
    d.bullets([
        "The Mataró–Madrid distance expected in a test (504 km) corresponded to Barcelona; the correct value from Mataró is ≈ 531 km. The test was corrected, not the code.",
        "OR-Tools works in whole minutes and the evaluator in real hours: a tolerance of 3 minutes was added to avoid false negatives in the expiry validation.",
        "With the literal formula of the statement 100 % of the orders were infeasible, which motivated the just-in-time production decision (section 2.2).",
    ])

    # ---------------------------------------------------------------- 9
    d.h1("9. Performance analysis of results")
    d.p("All figures come from scripts/benchmark.py and scripts/train_models.py (fixed seeds) on a desktop computer with a CPU and no GPU. "
        "Base parameters: capacity 24,000, 60 km/h, €1.15/km (+25 % with refrigeration), 45 min unloading, freshness 100 %.")
    d.h2("9.1 Scalability by number of orders")
    labels2 = {"single": "One truck per order", "nearest": "Nearest neighbour", "neural": "Neural network (16 attempts)", "ortools": "OR-Tools"}
    d.table(["Orders", "Engine", "Trips", "Fleet", "Total km", "Cost (€)", "Load factor", "Time"], [
        [r["orders"], labels2[r["engine"]], r["trips"], r["fleet"], fmt(r["km"]), fmt(r["cost"]), pct(r["avg_load_pct"], 0), f"{fmt(r['seconds'], 2)} s"]
        for r in BENCH["scalability"]], widths=[1.6, 4.4, 1.5, 1.4, 2.2, 2.2, 1.9, 1.6], caption="Results by scenario size.", align_right=(0, 2, 3, 4, 5, 6, 7), font=8.2)
    d.figure(fig("benchmark_escalabilidad.png"), "Cost, fleet and computation time by number of orders.", 16.4)
    ratio = [(bench(n, "ortools")["cost"] / bench(n, "single")["cost"]) for n in (25, 50, 100, 250, 500)]
    d.bullets([
        f"Consolidating deliveries reduces the cost by between {pct(100 * (1 - max(ratio)), 0)} and {pct(100 * (1 - min(ratio)), 0)} compared with sending one truck per order; the saving grows with the number of orders because there are more opportunities to group.",
        f"With 500 orders the neural network takes {fmt(n500['seconds'], 1)} s and OR-Tools {fmt(o500['seconds'], 0)} s; the cost difference is {pct(100 * (n500['cost'] / o500['cost'] - 1))}.",
        "The time of OR-Tools is set by the configured limit; that of the network grows almost linearly with the number of orders.",
        "At all sizes 100 % of the deliveries arrive on time.",
    ])
    d.h2("9.2 Minimum fleet and investment")
    d.p(f"With 500 orders, OR-Tools needs **{o500['fleet']} trucks** and an estimated investment of **€{fmt(o500['investment'])}** "
        f"(€95,000 per truck, +25 % if refrigerated), with the departure waits chosen by the model. The unconsolidated plan would require {s500['fleet']} trucks.")
    d.h2("9.3 Effect of refrigeration")
    rf = BENCH["refrigeration"]
    cold, plain = next(r for r in rf if r["refrigerated"]), next(r for r in rf if not r["refrigerated"])
    d.figure(fig("benchmark_refrigeracion.png"), "Cost with a refrigerated and a conventional fleet (100 orders, OR-Tools).", 8.5)
    d.p(f"The three-compartment refrigerated fleet costs €{fmt(cold['cost'])} versus €{fmt(plain['cost'])} for the conventional one "
        f"({pct(100 * (cold['cost'] / plain['cost'] - 1))}): the 25 % per-km surcharge is combined with compartments that fill less evenly "
        f"({pct(cold['avg_load_pct'], 0)} load factor versus {pct(plain['avg_load_pct'], 0)}).")
    d.h2("9.4 Freshness requirement, allowed delay and capacity")
    d.figure(fig("benchmark_escenarios.png"), "Required freshness, allowed delay to reuse trucks, and capacity.", 16.4)
    fr = [r for r in BENCH["freshness"] if r["engine"] == "ortools"]
    d.table(["Required freshness", "Serviceable orders", "Rejected", "Cost (€)", "Fleet", "Shelf life consumed"], [
        [pct(100 * r["freshness"], 0), r["orders"], r["rejected"], fmt(r["cost"]), r["fleet"], pct(r["avg_shelf_used_pct"], 1)] for r in fr
    ], widths=[3.0, 3.0, 2.6, 2.9, 2.0, 3.1], caption="Effect of the required freshness (100 orders, OR-Tools).", align_right=(1, 2, 3, 4, 5))
    dl = BENCH["delay"]
    d.p(f"The model decides by itself how long each truck can wait at the plant (waits from 0 to 96 h are tried and the smallest one that gives the cheapest fleet is chosen, always within expiry). Allowing departures to be delayed reduces the fleet from {dl[0]['fleet']} to {dl[-1]['fleet']} trucks (250 orders) by accepting up to {dl[-1]['delay_h']:g} h of delay, "
        "always within the expiry date: it is the cheapest lever to reduce the investment. A larger capacity per truck reduces the number of trips, "
        "with diminishing returns above 32,000 units.")
    d.h2("9.5 Quality of the AI model compared with OR-Tools")
    d.p(f"On {len(REPORT['downstream']['instances'])} unseen scenarios, the neural network is at {down['mlp']['gap_mean']:+.2f} % (single pass) and {down['mlp_x16']['gap_mean']:+.2f} % (16 attempts) "
        f"from the cost of OR-Tools with 10 s of search, and all its solutions are valid. Since the teacher is a heuristic with a time limit, "
        "the cost gap can be negative in scenarios where OR-Tools does not converge.")
    d.h2("9.6 Literal formula of the statement")
    lit = BENCH["literal"]
    d.p(f"With the literal formula, {lit['rejected']} of {lit['total']} orders ({pct(100 * lit['rejected'] / lit['total'], 0)}) are infeasible: they expire before they finish being manufactured. "
        "This is an expected result of the combination of manufacturing times of up to 15 days and products with 7 days of shelf life, and it justifies the decision in section 2.2.")
    d.h2("9.7 Limitations and proposed improvements")
    d.table(["Limitation", "Proposed improvement"], [
        ["Optimisation with Haversine distances × 1.25 (the path shown is real)", "Distance matrix from a self-hosted OSRM server, to optimise with real kilometres and speeds"],
        ["The teacher of the network is OR-Tools with limited time", "Label with a longer search time or refine the network with reinforcement learning"],
        ["Single batch of orders", "Continuous replanning with orders arriving during the day"],
        ["A single depot and a single truck capacity", "Several plants and trucks of different sizes (rigid and articulated)"],
        ["No unloading time windows or exact driver breaks", "Per-customer windows and a driving-time model based on European regulations"],
        ["Local improvement of the routes built by the network", "Apply 2-opt / relocation after building the routes"],
    ], widths=[7.0, 9.6], caption="Limitations and future work.")

    # ---------------------------------------------------------------- 10
    d.h1("10. Conclusions")
    d.bullets([
        "The prototype **answers the client’s two questions**: which route each truck drives and the minimum number of trucks needed, with all deliveries within expiry.",
        f"Consolidating deliveries with an in-house fleet saves **{pct(100 * (1 - o500['cost'] / s500['cost']), 0)}** of the transport cost compared with one truck per order with 500 orders.",
        f"The **in-house AI** achieves routes within {pct(abs(down['mlp_x16']['gap_mean']))} of OR-Tools in a fraction of the time, which makes interactive replanning possible.",
        "It has been detected and documented that the literal expiry formula is infeasible, and a coherent and configurable interpretation has been proposed.",
        "The interface turns the calculation into a decision tool: map, simulation, fleet and investment on a single screen.",
    ])

    # ---------------------------------------------------------------- Annexes
    d.h1("Annex A. Prototype video script")
    d.table(["Scene", "Duration", "What is shown", "Message"], [
        ["1. Introduction", "0:30", "Cover, the problem of IA DELIVERY SL, map with the 100 orders", "What the client needs and which data are used"],
        ["2. Scenario", "0:45", "Panel: 100 orders, refrigerated fleet, freshness 100 %", "Simple configuration; what each setting means"],
        ["3. OR-Tools", "1:00", "Calculate routes, KPIs, minimum fleet, route list", "The complete plan in 10 s"],
        ["4. Route in detail", "1:00", "Select a route, real roads, timeline, load per compartment", "Times, expiry margin and split of the cold load"],
        ["5. Simulation and fleet", "0:45", "Simulation clock and Gantt chart", "How many trucks are needed and when they run"],
        ["6. Neural network", "1:00", "Switch engine and calculate 250 orders", "Almost instant response"],
        ["7. Compare engines", "0:45", "Click “Compare engines”", "Cost, fleet, time and gap side by side"],
        ["8. AI model", "0:45", "“AI model”: curves and comparison", "How it was trained and why it is reliable"],
        ["9. Use cases", "1:15", "Strict freshness, no refrigeration, literal formula", "Choosing the best route according to the scenario"],
        ["10. Close", "0:30", "Conclusions and repository", "Results and next steps"],
    ], widths=[3.2, 1.8, 7.0, 4.6], caption="Video script (≈ 8 minutes).", font=8.8)
    d.h1("Annex B. Traceability with the rubric")
    d.table(["Rubric evidence", "How it is covered", "Where"], [
        ["Functional and non-functional requirements", "20 FR and 10 NFR with priority and verification", "Section 2"],
        ["Use cases and user scenarios", "9 use cases, 3 specifications and 5 scenarios with screenshots", "Section 3"],
        ["Architecture diagrams", "Layers, flow, data model, pipeline and neural network", "Sections 4–7"],
        ["Technical and implementation specifications", "Formulation, engines, API, frontend, justified decisions", "Sections 5–7"],
        ["Unit, integration and acceptance tests", "Results by level, coverage and acceptance criteria", "Section 8"],
        ["Performance analysis", "Scalability, refrigeration, freshness, fleet, model comparison", "Sections 7 and 9"],
        ["Source code", "Structured repository, commented and with a README", "GitHub"],
        ["Video", "Script with use cases", "Annex A"],
        ["User manual", "Document with screenshots and examples", "docs/User_Manual_EN.docx"],
    ], widths=[5.2, 8.0, 3.4], caption="Traceability.", font=8.8)
    d.h1("Annex C. Work plan and GitHub issues")
    d.p("The work is organised in GitHub issues, one per work package, so that the team can split and review them. The current list is in the "
        "Issues tab of the repository.")
    d.table(["Issue", "Work package"], [
        ["#2", "Spain-only database and 500 orders"], ["#3", "Domain model: expiry dates, windows and capacity"],
        ["#4", "Routing engine with Google OR-Tools"], ["#5", "In-house neural network: builder and MLP policy"],
        ["#6", "Training and model comparison"], ["#7", "Minimum fleet and refrigerated compartments"],
        ["#8", "REST API with FastAPI"], ["#9", "Frontend: map, routes and results panel"],
        ["#10", "Truck simulation and fleet diagram"], ["#11", "Engine comparator and model report"],
        ["#12", "Unit, integration and acceptance tests"], ["#13", "Performance analysis and benchmark"],
        ["#14", "Technical report"], ["#15", "User manual"], ["#16", "Prototype video"], ["#17", "README and getting started"],
    ], widths=[2.4, 14.2], caption="GitHub issues of the project (repository Adrivzq/PORYECTO-1-IA).")
    d.h1("Annex D. Glossary")
    d.table(["Term", "Meaning"], [
        ["VRP / CVRP", "Vehicle routing problem (capacitated)"], ["Minimum fleet", "Number of distinct trucks needed after reusing those that return to the plant"],
        ["Just-in-time", "Manufacturing each line so that it finishes on the day of departure"], ["Cost gap", "Overhead of a solution compared with the reference one"],
        ["Top-1 / Top-3", "Percentage of decisions in which the correct option is the first / among the first three"],
        ["MLP", "Multilayer perceptron, a fully connected neural network"], ["OSRM", "Open-source routing engine used to draw the road path"],
    ], widths=[4.0, 12.6], caption="Glossary.")
    d.save(ROOT / "docs" / "Project_Report_EN.docx")
    print("report written")


if __name__ == "__main__":
    build()
