from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx_helpers import Doc  # noqa: E402

SHOT = ROOT / "docs" / "screenshots"

# Convention used throughout: the interface is in Spanish, so every control is named in bold English
# and, on first mention, followed by the exact Spanish on-screen label in guillemets.


def glossary(d: Doc, rows: list, caption: str) -> None:
    d.table(["Spanish label (on screen)", "English meaning", "What it is / what it does"],
            [[f"**{es}**", en, note] for es, en, note in rows],
            widths=[4.6, 4.2, 7.8], caption=caption, font=8.6)


def build() -> None:
    d = Doc("User manual", "IA Delivery · Route planner user manual", lang="en")
    d.cover("User manual · Project 1", "IA Delivery · Route planner",
            "Step-by-step guide to the perishable-goods delivery simulator",
            [("Audience", "Logistics planners and fleet managers"), ("Version", "1.0 · December 2026"),
             ("Application", "http://127.0.0.1:8000 (after running python run.py)"),
             ("Interface language", "Spanish. Every label you see on screen is quoted in this manual and translated in Appendix A")])
    d.page_break()
    d.toc()

    # ------------------------------------------------------------------ 1
    d.h1("1. What the planner is for")
    d.p("The planner works out **which route each truck should follow** to deliver a set of perishable-food orders from the Mataró plant (the depot), "
        "and **how many trucks you need as a minimum**. Every order travels complete in a single truck and arrives before its most perishable product expires.")
    d.callout("What you will get", "A map with all the routes, the arrival time at every customer, the expiry margin, the split of the load between "
              "ambient / chilled / frozen compartments, the transport cost, the minimum fleet and the estimated investment.")
    d.h2("1.1 Reading this manual: the interface is in Spanish")
    d.p("The application was built for a Spanish company, so every button, field and label on screen is in Spanish. To make things easy to find, this manual always "
        "gives the **English meaning first** and, the first time a control appears, the **exact Spanish label in guillemets**: for example, Real roads («Calles reales») "
        "or AI model («Modelo IA»). Appendix A lists every label used in this manual, grouped by area of the screen, with a one-line explanation.")
    d.bullets([
        "**Bold text** is the name of a button, field, card or option on screen.",
        "Text in «guillemets» is the exact Spanish label you will see.",
        "Numbers follow Spanish conventions on screen: a dot separates thousands and a comma separates decimals. For example, 67.701 € means 67,701 euros "
        "and 100,0 % means 100.0 %. Dates use Spanish abbreviations: «vie, 11 dic · 06:00» is Friday 11 December, 06:00 (see Appendix A).",
        "In this manual a **route** and a **trip** are the same thing: one outing of one truck, which leaves the plant, visits several customers and comes back. "
        "A truck can make several trips, one after the other.",
    ])

    # ------------------------------------------------------------------ 2
    d.h1("2. Getting started")
    d.h2("2.1 Requirements")
    d.bullets(["Python 3.10 or later.",
               "An internet connection (to draw the map and, optionally, the real roads).",
               "A current browser (Chrome, Edge or Firefox)."])
    d.h2("2.2 Installation and start-up")
    d.bullets([
        "Open a terminal in the project folder.",
        "Create the environment with python -m venv .venv and activate it (.venv\\Scripts\\activate).",
        "Install the dependencies: pip install -r requirements.txt.",
        "Start the application: python run.py.",
        "Open http://127.0.0.1:8000 in your browser.",
    ], numbered=True)

    # ------------------------------------------------------------------ 3
    d.h1("3. Getting to know the screen")
    d.figure(SHOT / "01_escenario.png", "Start screen: setup panel on the left and the map with the orders.", 16.4)
    d.table(["Area", "What it contains"], [
        ["Left panel", "The setup, in four blocks: Scenario («Escenario»), Fleet («Flota»), Expiry («Caducidad») and Routing engine («Motor de rutas»). "
                       "Once the routes are calculated, it turns into the results panel."],
        ["Map", "The Mataró plant («Mataró · Planta», a pulsing dot) and one dot per order. After you calculate, the routes are drawn coloured by priority: "
                "red for the most urgent (smallest expiry margin) through to green for those with the most margin."],
        ["Top-right toolbar", "Real roads («Calles reales») · Compare engines («Comparar motores») · AI model («Modelo IA») · "
                              "a moon or sun button to switch between the light and the dark theme."],
        ["Bottom bar", "The simulation clock, the speed selector and the Fleet («Flota») button, which opens the fleet diagram. "
                       "It appears once the routes have been calculated."],
    ], widths=[4.0, 12.6], caption="Areas of the application.")

    # ------------------------------------------------------------------ 4
    d.h1("4. Calculating routes step by step")
    d.h2("Step 1 · Choose the scenario")
    d.p("Under **Scenario** («Escenario»), choose how many **simultaneous orders** («Pedidos simultáneos») you want to plan: 25, 50, 100, 250 or 500. "
        "The dice button picks a different sample of orders from the database. Below it, four small cards summarise the sample: orders that can be served "
        "(«pedidos servibles»), units («unidades»), goods value («valor mercancía») and provinces («provincias»). "
        "If some order cannot be delivered, a notice such as «5 pedidos inviables» (5 infeasible orders) appears; click it to read the reason.")
    d.h2("Step 1b · Use your own orders (optional)")
    d.p("By default the application takes a sample of the 500 orders in the database. To plan **your own** orders, click **Use my own orders (CSV)** "
        "(«Usar mis propios pedidos (CSV)»):")
    d.bullets([
        "Download the **order template** («Plantilla de pedidos») and fill it in with one line per product of each order, using the columns "
        "«pedido; fecha; destino; producto; cantidad» (order; date; destination; product; quantity). English column names are also accepted.",
        "The destination can be an id, a name or a province (for example «Sevilla»); the product can be its id or its name. "
        "The date can be written YYYY-MM-DD or DD/MM/YYYY. The catalogues of destinations («destinos») and products («productos») can be downloaded from the same window.",
        "Upload the file or paste the text, then click **Validate and use these orders** («Validar y usar estos pedidos»). "
        "If there are errors, they are listed with their line number (the first 15 are shown, in Spanish) and nothing is loaded until you fix them. You can load up to 500 orders.",
        "While your orders are in use, the panel says «Usando N pedidos propios» (Using N own orders), and the order-count buttons and the dice are disabled. "
        "To return to the database, click **Back to the database** («Volver a la base de datos»).",
    ], numbered=True)
    d.figure(SHOT / "13_pedidos_propios.png", "Window for loading your own orders.", 14.0)
    d.h2("Step 2 · Set up the fleet")
    d.bullets([
        "**Cold-chain fleet** («Flota con frío»): when switched on, the model decides which trips need a refrigerated truck (three compartments, sized according to the "
        "mix of products) and which can go in a cheaper conventional truck. If the database has few cold products, the fleet turns out almost entirely conventional. "
        "A coloured bar shows how the refrigerated truck is split between ambient, chilled and frozen compartments. "
        "When switched off, all trucks are conventional and carry a single load.",
        "**Automatic cost per km** («Coste por km automático»): the cost per km is calculated from the diesel price (average price in Spain from the Ministry; "
        "if the Ministry's service does not answer, a reference price of 1.50 €/l is used). Switch it off to set the cost by hand.",
        "**Truck characteristics** («Características del camión») is an expandable section with three values that are constant for the whole fleet. "
        "**Capacity** («Capacidad») is the number of units of product that fit in one truck (8,000 to 40,000; 24,000 by default); an order is never split between trucks.",
        "**Average speed** («Velocidad media»), also in that section, is a planning speed that allows for traffic and breaks (40 to 90 km/h; 60 by default). "
        "On the map the trucks never exceed 90 km/h on motorways and dual carriageways or 80 km/h on conventional roads.",
        "**Cost per km** («Coste por km»), also in that section, ranges from 0.60 to 2.40 €/km and can only be edited when the automatic cost is switched off. "
        "Refrigerated trucks cost 25 % more.",
    ])
    d.callout("What does the model decide, and what do I decide?",
              "The model decides how many trucks are needed, which orders each one carries, the order of the stops, how the load is split between compartments, "
              "and how many trucks are refrigerated and how many conventional. You only describe what a truck is like (capacity and average speed) and whether you have refrigeration. "
              "The cost per km is worked out automatically from the diesel price; you can set it by hand by switching off «Coste por km automático».")
    d.h2("Step 3 · Define expiry")
    d.bullets([
        "**Required freshness** («Frescura exigida»): at 100 % (shown as «100 % · enunciado», meaning \"as in the project brief\") an order only has to arrive before it expires; "
        "the expiry date of an order is that of its most perishable product. With lower values (down to 10 %) the customer demands more remaining shelf life: "
        "at 20 %, for example, the order must arrive having used at most 20 % of its shelf life (counted from the moment it is ready to leave).",
        "**Literal formula from the brief** («Fórmula literal del enunciado»): applies order date + manufacturing time + expiry. "
        "With it, most orders become infeasible (use it to demonstrate this).",
        "**Waiting times** are not configured; the model decides them (a note in the panel says «Las esperas las decide el modelo»). "
        "If an order expires later, its truck can leave later and the same truck can serve another route first, so fewer trucks are needed. Expiry is never exceeded.",
    ])
    d.h2("Step 4 · Choose the routing engine")
    d.figure(SHOT / "01_escenario.png", "The setup blocks (scroll down the panel to reach the routing engine block, «Motor de rutas»).", 12.5)
    d.table(["Engine", "When to use it"], [
        ["**Automatic** («Automatico») (recommended)", "Tries OR-Tools, the neural network and the nearest-neighbour heuristic, and keeps the cheapest plan. "
                                                       "It takes about as long as the OR-Tools time limit plus a couple of seconds."],
        ["**Google OR-Tools**", "The definitive plan. Highest quality; it takes the maximum time you set (10 s by default)."],
        ["**Own neural network** («Red neuronal propia»)", "Near-instant answer; ideal for trying variants. Trained to imitate OR-Tools."],
        ["**Nearest neighbour** («Vecino mas proximo») / **One truck per order** («Un camion por pedido») (under Advanced options)",
         "Reference points to measure how much better the plan is."],
    ], widths=[6.0, 10.6], caption="Available engines.")
    d.p("Under **Advanced options** («Opciones avanzadas») you can adjust **OR-Tools maximum time** («Tiempo máximo OR-Tools», 3 to 60 s, 10 s by default; "
        "shown with Automatic and OR-Tools) and **Neural network attempts** («Intentos de la red neuronal», 1 to 64, 16 by default; shown with the neural network). "
        "With more attempts the network builds more candidate plans and keeps the cheapest one. If the neural network card is greyed out and says «Modelo sin entrenar» "
        "(untrained model), see Section 8.")
    d.h2("Step 5 · Calculate the routes")
    d.p("Click **Calculate routes** («Calcular rutas»). An animation appears while the plan is computed (its title depends on the engine, for example "
        "«Buscando el plan más rentable…» for Automatic). Then the panel shows the results and the map draws all the routes.")
    d.figure(SHOT / "02_resultados.png", "Results: key figures, route list and map with all the routes.", 16.4)

    # ------------------------------------------------------------------ 5
    d.h1("5. Reading the results")
    d.p("At the top of the results panel, the heading gives the number of orders and routes (for example «100 pedidos · 31 rutas»). The line below shows the engine used and the "
        "calculation time; in Automatic mode it also says which engine produced the best plan («Automático · mejor plan: Google OR-Tools · calculado en 14,6 s»). "
        "The arrow button on the left takes you back to the setup panel.")
    d.table(["Indicator", "Meaning"], [
        ["**Minimum fleet needed** («FLOTA MÍNIMA NECESARIA»)", "Number of distinct trucks needed, reusing each one when it returns to the plant. "
                                                                 "The line below shows how many are refrigerated and how many conventional, the number of trips and the estimated investment."],
        ["**Transport cost** («COSTE DE TRANSPORTE»)", "Kilometres × cost per km (+25 % only on trips made in refrigerated trucks). Below: the cost per unit."],
        ["**Total distance** («DISTANCIA TOTAL»)", "Kilometres of all the routes, outbound and return. Below: kilometres per route."],
        ["**Saving vs 1 truck per order** («AHORRO vs 1 CAMIÓN/PEDIDO»)", "How much is saved by grouping deliveries compared with sending one truck per order."],
        ["**On-time deliveries** («ENTREGAS A TIEMPO»)", "Percentage of orders that arrive before they expire. It should be 100 %. "
                                                           "Below: shelf life used («vida útil consumida»), the share of the product's life that has passed by the time of delivery. Lower is better."],
        ["**Average occupancy** («OCUPACIÓN MEDIA»)", "Average load compared with the truck capacity, with a small bar."],
        ["**Cost / goods value** («COSTE / VALOR MERCANCÍA»)", "Weight of transport in the value of the goods delivered. Below: the goods value."],
    ], widths=[5.6, 11.0], caption="Key figures (KPI) in the results panel.")
    d.callout("Two figures that are easy to mix up", "**Transport cost** is what it costs to run the trips. **Investment** (in the fleet card) is what it costs to buy the trucks, "
              "once. They are different things and both are shown on screen.")
    d.h2("5.1 Inspecting a route")
    d.p("The **Routes** list («Rutas») shows one card per route, for example «Ruta 1 · Camión 1 · frigorífico» (route 1, truck 1, refrigerated; the other type is «convencional»). "
        "Each card shows the departure date and time from the plant, the number of stops («paradas»), the kilometres, the cost of the trip and its duration, "
        "plus a coloured load bar (orange = ambient, blue = chilled, purple = frozen). The coloured dot on the left is the **priority**: "
        "red for the most urgent route (smallest expiry margin) through to green for the one with the most margin. A legend («Más urgente» to «Más margen») sits above the list, "
        "and the counter beside it reads, for example, «31 viajes · 7 camiones» (31 trips, 7 trucks).")
    d.p("Click a route in the list (or its line on the map). It is highlighted with an animated stroke, the other routes fade and the stops are numbered. "
        "The timeline shows the departure from the plant («Salida de Mataró») with the units loaded and the occupancy; then, for each customer, the arrival time, "
        "the order («Pedido #107»), the province, the number of order lines («líneas»), the units in each compartment (ambient, chilled, frozen), the value of the goods "
        "and the **shelf-life ring** with the expiry margin («margen 5 d 10 h»). The ring shows the percentage of shelf life used on arrival: "
        "green below 40 %, amber below 75 % and red above. The timeline ends with the return to the plant («Regreso a la planta»). "
        "Click the same route again, or press Esc, to deselect it.")
    d.p("With **Real roads** («Calles reales») switched on (the default), every route follows the real roads, and a counter on the button (for example «Calles reales 12/31») "
        "shows how many routes have already loaded theirs. The selected route is coloured by driving speed: red below 40 km/h, orange 40–70, yellow 70–85 and green 85–90 km/h "
        "(a legend appears at the bottom of the map); hover over it to read the exact km/h. Above the timeline, a box compares the road figures "
        "(«Por carretera: … km · … al volante · media … km/h · máx. … km/h») with the distance estimated in the plan. Switch the button off to see straight lines instead.")
    d.figure(SHOT / "03_ruta_calles_reales.png", "Selected route drawn on the real roads.", 16.4)
    d.h2("5.2 Traffic simulation")
    d.p("Drag the clock on the bottom bar or click the play button: the trucks drive along the roads according to their departure and arrival times, and the simulation starts again "
        "from the beginning when it reaches the end. With a route selected, a badge shows the speed of its truck at each moment (for example «90 km/h»), or «Entregando…» "
        "(delivering) while the truck is stopped at a customer. You can choose the speed of time: 30 minutes, 1, 3 (the default), 12 or 36 hours per real second "
        "(«30min/s», «1h/s», «3h/s», «12h/s», «36h/s»). The slowest setting lets you follow each truck in detail.")
    d.figure(SHOT / "05_simulacion_camiones.png", "Trucks driving at one moment of the simulation.", 16.4)
    d.h2("5.3 Minimum fleet")
    d.p("Click **Fleet** («Flota») to open the Gantt diagram: one row per truck («Camión 1», «Camión 2»…, with a ❄ for refrigerated trucks) and one bar per trip, "
        "in the priority colours. Click a bar to select its route on the map; a vertical line follows the simulation clock. The heading gives the minimum fleet («Flota mínima: 7 camiones») "
        "with its breakdown, the trips planned, the peak number of trucks on the road at the same time («pico de N camiones circulando a la vez») and the estimated investment "
        "(«inversión estimada»). If the model chose to make trucks wait, it also shows the longest wait («espera máxima elegida: 96 h»). Close the diagram with the ✕ button or Esc.")
    d.figure(SHOT / "04_flota_gantt.png", "Fleet diagram showing how trucks are reused.", 16.4)

    # ------------------------------------------------------------------ 6
    d.h1("6. Comparing engines and understanding the AI")
    d.h2("6.1 Comparing engines")
    d.p("**Compare engines** («Comparar motores») solves the same scenario with each engine (OR-Tools, own neural network, nearest neighbour and one truck per order) "
        "and shows the transport cost, fleet, calculation time and gap («BRECHA»). It uses your current setup, except that the OR-Tools time is capped at 20 s here. "
        "The cheapest option is marked with a badge («MEJOR COSTE», best cost) and the fastest with «⚡ más rápido» (fastest). The gap is the extra cost compared with the cheapest plan "
        "(for example «+3,1 % vs mejor», meaning 3.1 % more expensive than the best).")
    d.figure(SHOT / "06_comparativa_motores.png", "Engine comparison.", 16.4)
    d.h2("6.2 The model report")
    d.p("**AI model** («Modelo IA») opens a window titled «Cómo aprende la IA propia» (How the in-house AI learns). It explains how the neural network was trained: "
        "the data used (scenarios solved with OR-Tools, labelled decisions, variables per candidate and network parameters), a comparison with logistic regression and Random Forest "
        "(accuracy «Acierto», «Top-3» and cost gap «Brecha de coste») and the training curve (training and validation loss). "
        "Accuracy is how often the model picks the same next destination as OR-Tools; the cost gap is how much more expensive its routes are than OR-Tools on scenarios it never saw during training.")
    d.figure(SHOT / "07_modelo_ia.png", "Training report and model comparison.", 16.4)

    # ------------------------------------------------------------------ 7
    d.h1("7. Usage examples")
    d.h2("Example 1 · Daily plan with OR-Tools")
    d.bullets(["Scenario: 100 orders, cold-chain fleet, freshness 100 %.",
               "Engine: Google OR-Tools, 10 s.",
               "Expected result: routes with a few stops (typically 2–4), 100 % on-time deliveries and the minimum fleet in the highlighted card at the top."], numbered=True)
    d.h2("Example 2 · Re-planning with the neural network")
    d.bullets(["Scenario: 250 orders.",
               "Engine: Own neural network with 16 attempts.",
               "Result: a plan in a couple of seconds; click Compare engines to see the difference with OR-Tools."], numbered=True)
    d.figure(SHOT / "09_red_neuronal.png", "Result calculated with the own neural network.", 16.4)
    d.h2("Example 3 · A customer who demands freshness")
    d.bullets(["Lower Required freshness to 20 %.",
               "Calculate again: cost and fleet increase because the routes must be shorter and more direct.",
               "Compare the shelf-life margin in the timeline."], numbered=True)
    d.figure(SHOT / "10_frescura_estricta.png", "Plan with required freshness of 20 %.", 16.4)
    d.h2("Example 4 · How much does refrigeration cost?")
    d.bullets(["Switch off Cold-chain fleet («Flota con frío») and calculate.",
               "Compare cost and fleet with the plan with refrigeration."], numbered=True)
    d.figure(SHOT / "11_flota_convencional.png", "Plan with a conventional fleet (no separate compartments).", 16.4)
    d.h2("Example 5 · Literal formula from the brief")
    d.bullets(["Switch on Literal formula from the brief («Fórmula literal del enunciado»).",
               "Look at the notice of infeasible orders: manufacturing finishes after the product has already expired."], numbered=True)
    d.figure(SHOT / "12_formula_literal.png", "Notice of infeasible orders with the literal formula.", 12.5)
    d.h2("Example 6 · Dark theme")
    d.p("The moon button switches between the light and the dark theme (handy on control-room screens); in the dark theme it turns into a sun. "
        "The application remembers your choice and, the first time, follows your system setting.")
    d.figure(SHOT / "08_tema_oscuro.png", "Dark theme with a route selected.", 16.4)

    # ------------------------------------------------------------------ 8
    d.h1("8. Frequently asked questions and troubleshooting")
    d.table(["Problem", "Solution"], [
        ["The «Red neuronal propia» option is greyed out (it says «Modelo sin entrenar»)", "The file models/neural_policy.npz is missing. Run python scripts/train_models.py."],
        ["The map is blank", "Check your internet connection: the map (OpenFreeMap, or CARTO in the dark theme) and the roads (OSRM) are downloaded from online services."],
        ["«Calles reales» draws nothing", "The public OSRM service may be overloaded: straight lines are shown instead, with the message «Servicio de carreteras no disponible: se muestra el trazado directo». "
                                          "Switch Real roads off and on again to retry. Routes already calculated are stored and load instantly."],
        ["OR-Tools takes longer than expected", "OR-Tools uses the full time limit you set. Lower the maximum time under Advanced options or use fewer orders."],
        ["There are infeasible orders («pedidos inviables»)", "With very demanding freshness or the literal formula, some orders cannot be served; they are listed with their reason."],
        ["The numbers look odd (for example 67.701 €)", "The interface uses Spanish number format: a dot for thousands and a comma for decimals, so 67.701 € is 67,701 euros."],
        ["I want to regenerate the data", "Run python scripts/build_database.py."],
    ], widths=[6.0, 10.6], caption="Troubleshooting.")

    # ------------------------------------------------------------------ Appendix A
    d.h1("Appendix A. User interface glossary (Spanish label → English meaning)")
    d.p("This appendix lists every control, card and label mentioned in the manual, grouped by area of the screen. Labels are written exactly as they appear. "
        "A few have no accents on screen (for example «Vecino mas proximo»), and the name of the Automatic engine appears as «Automatico» on its card but as «Automático» in the results heading.")

    d.h2("A.1 Toolbar, map and general elements")
    glossary(d, [
        ("«Calles reales»", "Real roads", "Switch. Draws every route along the real road network instead of straight lines and colours the selected route by driving speed. While roads load it shows a counter such as «Calles reales 12/31»."),
        ("«Comparar motores»", "Compare engines", "Solves the same scenario with every engine and shows the results side by side."),
        ("«Modelo IA»", "AI model", "Opens the report on how the neural network was trained."),
        ("Moon / sun button («Cambiar tema»)", "Change theme", "Switches between the light and the dark theme."),
        ("«Mataró · Planta»", "Mataró · Plant", "Label of the pulsing dot on the map: the IA Delivery plant (depot), where every route starts and ends."),
        ("Small dots on the map («Pedido #N»)", "Order #N", "One dot per order in the scenario (hidden once the routes are drawn). Click one to see its destination, units («uds») and value."),
        ("Numbered circles", "Stop numbers", "Appear on the selected route; the number is the order in which the customers are visited."),
        ("«Velocidad (máx. 90 autovía · 80 carretera)»", "Speed (max. 90 motorway · 80 conventional road)", "Legend shown when a route is selected with real roads on: «< 40» red, «40–70» orange, «70–85» yellow, «85–90 km/h» green."),
        ("«N km/h»", "N km/h", "Speed of the selected route's truck, in the badge on the bottom bar or in the popup when you hover over the coloured route."),
        ("«Entregando…»", "Delivering…", "Shown in the bottom-bar badge while the selected truck is stopped at a customer."),
    ], "Toolbar, map and general elements.")

    d.h2("A.2 Scenario block")
    glossary(d, [
        ("«Escenario»", "Scenario", "Block 1 of the setup panel: which orders to plan."),
        ("«Pedidos simultáneos»", "Simultaneous orders", "How many orders are planned at once: 25, 50, 100, 250 or 500."),
        ("Dice button («Otra muestra de pedidos»)", "Another sample of orders", "Picks a different sample of orders from the database."),
        ("«pedidos servibles»", "orders that can be served", "Card with the number of orders in the scenario that can actually be delivered."),
        ("«unidades»", "units", "Card with the total units of product to deliver."),
        ("«valor mercancía»", "goods value", "Card with the total value of the goods (for example «6,60 M€»)."),
        ("«provincias»", "provinces", "Card with the number of provinces the orders are spread over."),
        ("«N pedidos inviables» / «N pedidos no se pueden servir»", "N infeasible orders / N orders cannot be served", "Notice (in the setup panel and in the results panel respectively). Click it to read why those orders cannot be delivered."),
        ("«Usar mis propios pedidos (CSV)»", "Use my own orders (CSV)", "Opens the window for loading your own orders from a CSV file."),
        ("«Plantilla de pedidos»", "Order template", "Downloads an example CSV with the right columns."),
        ("«pedido; fecha; destino; producto; cantidad»", "order; date; destination; product; quantity", "The columns of the CSV file (one line per product of each order)."),
        ("«destinos» / «productos»", "destinations / products", "Links that download the catalogues of valid destinations and products."),
        ("«Validar y usar estos pedidos»", "Validate and use these orders", "Checks the file or pasted text; if there are no errors, the orders are loaded."),
        ("«Hay que corregir N problemas»", "N problems must be fixed", "List of errors found in the CSV, each with its line number («Línea N»)."),
        ("«Usando N pedidos propios»", "Using N own orders", "Note shown while your own orders replace the database sample."),
        ("«Volver a la base de datos»", "Back to the database", "Discards your orders and returns to the database sample."),
    ], "Scenario block.")

    d.h2("A.3 Fleet block")
    glossary(d, [
        ("«Flota»", "Fleet", "Block 2 of the setup panel (also the name of the bottom-bar button, see A.8)."),
        ("«Flota con frío»", "Cold-chain fleet", "Switch. On: the model decides which trips use refrigerated trucks (3 compartments) and which use conventional ones. Off: all trucks are conventional."),
        ("«Ambiente» · «Refrigerado» · «Congelado»", "Ambient · Chilled · Frozen", "The three compartments of a refrigerated truck, shown as an orange, blue and purple bar with their share of the capacity."),
        ("«Solo convencionales · carga única»", "Conventional only · single load", "Shown instead of the bar when the cold-chain fleet is off."),
        ("«Coste por km automático»", "Automatic cost per km", "Switch. On: the cost per km comes from the diesel price («Gasóleo … €/l») instead of being typed in."),
        ("«Características del camión»", "Truck characteristics", "Expandable section with the three truck values below; its title summarises them."),
        ("«Capacidad»", "Capacity", "Units of product that fit in one truck. An order is never split between trucks."),
        ("«Velocidad media»", "Average speed", "Planning speed (includes traffic and breaks), used to compute times when deciding the routes."),
        ("«Coste por km»", "Cost per km", "Cost of driving one kilometre; refrigerated trucks cost 25 % more. Editable only when the automatic cost is off («· auto» is shown otherwise)."),
        ("«uds»", "units", "Abbreviation of «unidades», used for quantities."),
    ], "Fleet block.")

    d.h2("A.4 Expiry block")
    glossary(d, [
        ("«Caducidad»", "Expiry", "Block 3 of the setup panel: how fresh the customer demands the product to be."),
        ("«Frescura exigida»", "Required freshness", "Slider from 10 % to 100 %. At 100 % an order only has to arrive before it expires; lower values demand more remaining shelf life."),
        ("«100 % · enunciado»", "100 % · as in the project brief", "How the slider reads at 100 %, the requirement of the original project statement."),
        ("«Fórmula literal del enunciado»", "Literal formula from the brief", "Switch. Applies order date + manufacturing + expiry exactly as written; almost every order becomes infeasible."),
        ("«Las esperas las decide el modelo»", "Waiting times are decided by the model", "Note explaining that a truck may wait at the plant (never beyond expiry) so that another route can be served first."),
    ], "Expiry block.")

    d.h2("A.5 Routing engine block")
    glossary(d, [
        ("«Motor de rutas»", "Routing engine", "Block 4 of the setup panel: the method used to build the routes."),
        ("«Automatico»", "Automatic", "Tries OR-Tools, the neural network and the nearest-neighbour heuristic and keeps the cheapest plan. Recommended."),
        ("«Google OR-Tools»", "Google OR-Tools", "Google's optimiser. Highest quality; takes a few seconds."),
        ("«Red neuronal propia»", "Own neural network", "The in-house AI that imitates OR-Tools. Near-instant answer."),
        ("«Modelo sin entrenar»", "Untrained model", "Shown on the neural network card when the trained weights file is missing; the card is then disabled."),
        ("«Opciones avanzadas»", "Advanced options", "Expandable section with the settings below and the two reference engines."),
        ("«Tiempo máximo OR-Tools»", "OR-Tools maximum time", "Seconds OR-Tools may spend searching (3 to 60; 10 by default). Shown with Automatic and OR-Tools."),
        ("«Intentos de la red neuronal»", "Neural network attempts", "How many candidate plans the network builds before keeping the best (1 to 64; 16 by default)."),
        ("«Vecino mas proximo»", "Nearest neighbour", "Classic heuristic: always go to the closest customer. A reference for comparison."),
        ("«Un camion por pedido»", "One truck per order", "Baseline with no grouping of deliveries. Measures how much optimising saves."),
        ("«Calcular rutas»", "Calculate routes", "Starts the calculation."),
        ("«Buscando el plan más rentable…» / «Optimizando con OR-Tools…» / «Construyendo rutas con la red neuronal…» / «Calculando rutas…»", "Looking for the most profitable plan… / Optimising with OR-Tools… / Building routes with the neural network… / Calculating routes…", "Titles of the loading animation, depending on the engine."),
    ], "Routing engine block.")

    d.h2("A.6 Results panel")
    glossary(d, [
        ("«N pedidos · M rutas»", "N orders · M routes", "Heading of the results panel."),
        ("«Automático · mejor plan: …» / «calculado en N s»", "Automatic · best plan: … / calculated in N s", "Engine used (in Automatic mode, the engine that produced the cheapest plan) and calculation time."),
        ("Left arrow button", "Back", "Returns to the setup panel and clears the plan from the map."),
        ("«FLOTA MÍNIMA NECESARIA»", "Minimum fleet needed", "Highlighted card: number of trucks («N camiones»), with the breakdown, trips and investment below."),
        ("«frigoríficos» / «convencionales» / «todos frigoríficos» / «todos convencionales»", "refrigerated / conventional / all refrigerated / all conventional", "Fleet breakdown in the line under the minimum fleet (for example «3 frigoríficos + 4 convencionales»)."),
        ("«viajes»", "trips", "Number of trips (routes) in the plan."),
        ("«inversión ≈ …»", "investment ≈ …", "Estimated purchase cost of the fleet («k€» = thousand euros, «M€» = million euros)."),
        ("«COSTE DE TRANSPORTE»", "Transport cost", "Cost of making all the trips. Sub-line «€ por unidad» (€ per unit)."),
        ("«DISTANCIA TOTAL»", "Total distance", "Kilometres of all routes, outbound and return. Sub-line «km por ruta» (km per route)."),
        ("«AHORRO vs 1 CAMIÓN/PEDIDO»", "Saving vs 1 truck per order", "Saving from grouping deliveries. Sub-line «por consolidar entregas» (for consolidating deliveries)."),
        ("«ENTREGAS A TIEMPO»", "On-time deliveries", "Share of orders that arrive before expiry (turns red if below 100 %)."),
        ("«vida útil consumida»", "shelf life used", "Sub-line of the on-time card: share of the product's life used up on arrival."),
        ("«OCUPACIÓN MEDIA»", "Average occupancy", "Average load against capacity. Sub-line «de la capacidad» (of the capacity)."),
        ("«COSTE / VALOR MERCANCÍA»", "Cost / goods value", "Transport cost as a percentage of the value of the goods delivered."),
        ("«Rutas»", "Routes", "Heading of the route list."),
        ("«N viajes · M camiones»", "N trips · M trucks", "Counter beside the heading of the route list."),
        ("«Más urgente» → «Más margen»", "Most urgent → Most margin", "Priority colour legend: red (smallest expiry margin) to green (most margin)."),
    ], "Results panel.")

    d.h2("A.7 Route list and route detail")
    glossary(d, [
        ("«Ruta N»", "Route N", "Number of the route (trip)."),
        ("«Camión K» · «frigorífico» / «convencional»", "Truck K · refrigerated / conventional", "Truck that makes the trip and its type."),
        ("Date and time («vie, 11 dic · 06:00»)", "Fri 11 Dec · 06:00", "Departure from the plant."),
        ("«N paradas»", "N stops", "Number of customers visited on the route."),
        ("km · € · duration", "km · € · duration", "Distance, cost of the trip and total duration (for example «17 h 34 min»; «d» = days, «h» = hours)."),
        ("Coloured bar under the card", "Load bar", "What the truck carries: orange = ambient, blue = chilled, purple = frozen."),
        ("Coloured dot on the card", "Priority dot", "Red = most urgent route (smallest expiry margin), green = most margin."),
        ("«Por carretera: … km · … al volante · media … km/h · máx. … km/h»", "By road: … km · … at the wheel · average … km/h · max. … km/h", "Real-road figures for the selected route."),
        ("«Estimado en el plan: … km»", "Estimated in the plan: … km", "Distance the plan assumed (straight-line distance × 1.25)."),
        ("«Calculando el trazado por carretera…» / «Activa «Calles reales» para ver el trazado por carretera.»", "Calculating the road route… / Switch on «Calles reales» to see the road route.", "Messages shown in the box above the timeline while roads are loading or switched off."),
        ("«Salida de Mataró»", "Departure from Mataró", "Start of the timeline: departure time, units loaded, goods value and occupancy."),
        ("«1. Granada - Centro logístico 2»", "Stop 1: Granada - Logistics centre 2", "Stop number and name of the customer destination, with the arrival date and time."),
        ("«Pedido #107» · province · «N líneas»", "Order #107 · province · N lines", "Order number, province and number of order lines."),
        ("Coloured number tags", "Units per compartment", "Orange = ambient, blue = chilled, purple = frozen; then the value of the goods in euros. With a conventional fleet, a single «uds» tag."),
        ("Ring and «margen 5 d 10 h»", "Shelf-life ring and margin", "The ring (title «Vida útil consumida al llegar») shows the percentage of shelf life used on arrival (green below 40 %, amber below 75 %, red above); the margin is the time left before expiry."),
        ("«Regreso a la planta»", "Return to the plant", "End of the timeline: return time, kilometres, cost and duration."),
    ], "Route list and route detail.")

    d.h2("A.8 Bottom bar and fleet diagram")
    glossary(d, [
        ("Play / pause button", "Play / pause", "Starts or stops the simulation of the trucks."),
        ("Clock slider and label («vie 11, 06:00»)", "Simulation clock", "Simulated day and time (Fri 11, 06:00). Drag to jump to any moment."),
        ("«30min/s» · «1h/s» · «3h/s» · «12h/s» · «36h/s»", "30 min/s · 1 h/s · 3 h/s · 12 h/s · 36 h/s", "Simulated time that passes per real second (3h/s by default)."),
        ("«Flota»", "Fleet", "Opens or closes the Gantt fleet diagram."),
        ("«Flota mínima: N camiones»", "Minimum fleet: N trucks", "Title of the fleet diagram."),
        ("«viajes planificados»", "trips planned", "Number of trips shown in the diagram."),
        ("«pico de N camiones circulando a la vez»", "peak of N trucks on the road at the same time", "Largest number of trucks driving simultaneously."),
        ("«inversión estimada»", "estimated investment", "Estimated purchase cost of the fleet."),
        ("«espera máxima elegida: N h»", "maximum wait chosen: N h", "Longest wait at the plant the model chose (shown only if it chose to make trucks wait)."),
        ("«Camión N» (with ❄)", "Truck N", "One row per truck; ❄ marks a refrigerated truck."),
        ("Coloured bars", "Trips", "One bar per trip, in its priority colour. Click to select the route on the map; hover for «Ruta N · N paradas · km · duration»."),
        ("Vertical line", "Current time", "Follows the simulation clock."),
    ], "Bottom bar and fleet diagram.")

    d.h2("A.9 Compare engines and AI model windows")
    glossary(d, [
        ("«Comparativa de motores»", "Engine comparison", "Title of the comparison window."),
        ("«MOTOR»", "ENGINE", "Column: the engine used, with a short description (for example «Heuristica clasica» = classic heuristic)."),
        ("«COSTE DE TRANSPORTE»", "TRANSPORT COST", "Column: bar and figures with cost, kilometres and occupancy («ocupación»)."),
        ("«FLOTA»", "FLEET", "Column: number of trucks («camiones»)."),
        ("«CÁLCULO»", "CALCULATION", "Column: calculation time."),
        ("«BRECHA»", "GAP", "Column: extra cost compared with the cheapest plan («vs mejor» = vs best)."),
        ("«MEJOR COSTE»", "BEST COST", "Badge on the cheapest valid plan."),
        ("«⚡ más rápido»", "⚡ fastest", "Mark on the engine that finished first."),
        ("«Cómo aprende la IA propia»", "How the in-house AI learns", "Title of the AI model window."),
        ("«escenarios resueltos con OR-Tools» · «decisiones etiquetadas» · «variables por candidato» · «parámetros de la red»", "scenarios solved with OR-Tools · labelled decisions · variables per candidate · network parameters", "The four figure cards at the top of the window."),
        ("«COMPARACIÓN DE MODELOS»", "MODEL COMPARISON", "Table with «Modelo», «Acierto» (accuracy), «Top-3» and «Brecha de coste» (cost gap)."),
        ("«Vecino más próximo (regla)» · «Regresión logística» · «Random Forest» · «Red neuronal (MLP)» · «Red neuronal v1 (entrenamiento anterior)» · «Red neuronal ×16 intentos»", "Nearest neighbour (rule) · Logistic regression · Random Forest · Neural network (MLP) · Neural network v1 (earlier training) · Neural network ×16 attempts", "The models compared in the table."),
        ("«CURVA DE ENTRENAMIENTO»", "TRAINING CURVE", "Chart of the error («pérdida», loss) during training («entrenamiento») and validation («validación»)."),
        ("«Entrena el modelo con scripts/train_models.py para ver su informe»", "Train the model with scripts/train_models.py to see its report", "Message shown if the AI model has not been trained yet."),
    ], "Compare engines and AI model windows.")

    d.h2("A.10 Messages and on-screen abbreviations")
    glossary(d, [
        ("«Servicio de carreteras no disponible: se muestra el trazado directo»", "Road service not available: the direct route is shown", "Message shown when the public road service does not answer; straight lines are drawn instead."),
        ("«N pedidos cargados (M líneas)»", "N orders loaded (M lines)", "Confirmation after your own orders have been loaded successfully."),
        ("«Gasóleo … €/l → … €/km»", "Diesel … €/l → … €/km", "Text under the automatic cost switch: the diesel price used and the resulting cost per km (a reference price is used if the Ministry's service does not answer)."),
        ("«lun» · «mar» · «mié» · «jue» · «vie» · «sáb» · «dom»", "Mon · Tue · Wed · Thu · Fri · Sat · Sun", "Abbreviated days of the week."),
        ("«ene» · «feb» · «mar» · «abr» · «may» · «jun» · «jul» · «ago» · «sept» · «oct» · «nov» · «dic»", "Jan · Feb · Mar · Apr · May · Jun · Jul · Aug · Sep · Oct · Nov · Dec", "Abbreviated months."),
        ("«d» · «h» · «min» · «s»", "days · hours · minutes · seconds", "Time units used for durations (for example «1 d 21 h»)."),
        ("«k€» · «M€»", "thousand euros · million euros", "Short forms for large amounts (for example «831 k€», «6,60 M€»)."),
    ], "Messages and on-screen abbreviations.")

    d.save(ROOT / "docs" / "User_Manual_EN.docx")
    print("manual (EN) written")


if __name__ == "__main__":
    build()
