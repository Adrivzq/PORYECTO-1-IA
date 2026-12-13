from __future__ import annotations

import json

import numpy as np
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx_helpers import Doc  # noqa: E402

FIG, SHOT = ROOT / "docs" / "figures", ROOT / "docs" / "screenshots"
REPORT = json.loads((ROOT / "models" / "training_report.json").read_text(encoding="utf-8"))
BENCH = json.loads((ROOT / "docs" / "benchmark.json").read_text(encoding="utf-8"))
TESTS = json.loads((ROOT / "docs" / "test_results.json").read_text(encoding="utf-8"))
fmt = lambda v, d=0: f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731
pct = lambda v, d=1: f"{fmt(v, d)} %"  # noqa: E731


def bench(n, engine):
    return next(r for r in BENCH["scalability"] if r["orders"] == n and r["engine"] == engine)


def build() -> None:
    d = Doc("Guía de exposición", "IA Delivery · Guía de estudio y exposición · uso interno del grupo")
    tontos = lambda text: d.callout("En cristiano", text)  # noqa: E731
    tecnico = lambda text: d.callout("En técnico (para los profes)", text, fill="EAF0FB", bar="2563EB")  # noqa: E731

    data, rank, down = REPORT["dataset"], REPORT["ranking"], REPORT["downstream"]["summary"]
    selected = next(c for c in REPORT["mlp_configs"] if c["hidden"] == REPORT["selected_hidden"])
    hidden = "→".join(map(str, REPORT["selected_hidden"]))
    o100, o500, s100 = bench(100, "ortools"), bench(500, "ortools"), bench(100, "single")
    n_eval = len(REPORT["downstream"]["instances"])
    wait0, wait_max = BENCH["delay"][0], BENCH["delay"][-1]
    n_tests = len(TESTS["cases"])
    coverage = TESTS["coverage_total"]
    insts = REPORT["downstream"]["instances"]
    v1r, v1d = rank["mlp_v1"], down["mlp_v1"]
    gap = lambda a, b: [i[a]["gap_pct"] - i[b]["gap_pct"] for i in insts]  # noqa: E731
    d_nn, d_x16 = gap("mlp", "nearest"), gap("mlp_x16", "nearest")
    se = lambda v: float(np.std(v, ddof=1) / len(v) ** 0.5)  # noqa: E731
    n_x16_better = sum(i["mlp_x16"]["gap_pct"] < 0 for i in insts)

    d.cover("Máster IA y Big Data · Proyecto 1 · Uso interno del grupo",
            "Guía de estudio y exposición",
            "Todo lo que hay que saber para explicar IA Delivery en 15 minutos",
            [("Para quién", "Los miembros del grupo (no es un entregable)"),
             ("Cómo se lee", "Cada apartado trae «En cristiano» y «En técnico (para los profes)»"),
             ("Duración objetivo", "15 minutos (hasta 30 si preguntan)"),
             ("Aplicación", "IA Delivery · Planificador de rutas perecederas")])
    d.page_break()
    d.toc()

    # ------------------------------------------------------------ 0
    d.h1("0. Cómo usar esta guía y plan de la exposición")
    d.p("Esta guía es para que cualquiera del grupo pueda explicar el proyecto aunque no haya escrito esa parte del código. Cada apartado tiene dos capas: "
        "**«En cristiano»**, para entenderlo de verdad, y **«En técnico»**, con las palabras que esperan oír los profesores. Si dominas las dos, puedes contestar a cualquier pregunta.")
    d.h2("0.1 Plan de 15 minutos")
    d.table(["Minuto", "Qué se cuenta", "Quién (propuesta)", "Qué se enseña"], [
        ["0:00 – 1:30", "El cliente y el problema: repartir comida perecedera desde Mataró con la flota mínima y sin que caduque nada", "Persona A", "Portada y mapa de destinos"],
        ["1:30 – 3:00", "Los datos: qué nos dieron, qué hemos añadido y por qué", "Persona A", "Modelo de datos"],
        ["3:00 – 5:00", "Cómo funciona la app por dentro (del pedido al plan)", "Persona A", "Flujo de planificación"],
        ["5:00 – 8:00", "Los motores: OR-Tools, la red neuronal propia y cómo la hemos entrenado", "Persona B", "Arquitectura de la red y pipeline de entrenamiento"],
        ["8:00 – 9:30", "Comparación de modelos y por qué hemos elegido la red", "Persona B", "Gráficos de comparación"],
        ["9:30 – 13:00", "Demo en vivo (guion en el apartado 9)", "Persona C", "La aplicación"],
        ["13:00 – 14:30", "Resultados, pruebas y limitaciones", "Persona C", "Resultados de rendimiento"],
        ["14:30 – 15:00", "Cierre y turno de preguntas", "Todos", "—"],
    ], widths=[2.4, 7.2, 3.0, 4.0], caption="Reparto de tiempos propuesto (ajustadlo al número de personas del grupo).", font=8.6)
    d.callout("Si os quedáis cortos de tiempo", "Quitad primero el apartado de datos (se resume en una frase) y el detalle de las fórmulas. Lo que no se puede quitar: el problema, "
              "la idea de imitar a OR-Tools con una red neuronal, la comparación de modelos y la demo.")
    d.h2("0.2 Frase de apertura y de cierre")
    d.bullets([
        "**Apertura**: «IA Delivery reparte alimentos que caducan. Hemos hecho una plataforma que decide qué camión lleva qué pedido, por qué carreteras y a qué hora sale, "
        "con el mínimo de camiones y sin que ningún producto llegue caducado.»",
        "**Cierre**: «Hemos implementado dos motores, OR-Tools y una red neuronal propia entrenada por imitación. Con 16 intentos, la red llega a solo un {gap} % más del coste de OR-Tools en una fracción de segundo, "
        "y el sistema decide solo la flota, el frío y las esperas.»".format(gap=fmt(down["mlp_x16"]["gap_mean"], 1)),
    ])

    # ------------------------------------------------------------ 1
    d.h1("1. El proyecto en un minuto")
    d.h2("1.1 Qué problema resolvemos")
    tontos("Una fábrica en Mataró recibe pedidos de supermercados de toda España. Algunos productos duran muy poco (la ensalada preparada, 7 días) y otros mucho (el tomate triturado, 730 días). "
           "Hay que decidir: **qué pedidos van juntos en el mismo camión, en qué orden se visitan los clientes y cuándo sale cada camión**, de forma que todo llegue antes de caducar, "
           "se gasten pocos kilómetros y se necesiten **pocos camiones** (comprar camiones es carísimo). Además, algunos camiones tienen que llevar frío.")
    tecnico("Es un **problema de rutas de vehículos con capacidad y ventanas de tiempo** (CVRP con time windows), de un único depósito, con **capacidad multidimensional** "
            "(tres compartimentos: ambiente, refrigerado y congelado), **flota heterogénea** (frigoríficos y convencionales) y **minimización de flota** además de kilómetros. "
            "Es un problema NP-difícil, por eso se usan heurísticas y metaheurísticas.")
    d.h2("1.2 Qué nos pedía el enunciado y qué hemos hecho")
    d.table(["El enunciado pedía", "Lo que hemos hecho"], [
        ["Rutas óptimas para camiones con perecederos", "Planificador con dos motores (OR-Tools y red neuronal propia) más un modo automático que elige el mejor plan"],
        ["Elegir entre Google OR-Tools o una IA propia", "Hemos hecho las dos y las comparamos con datos"],
        ["Frontend tipo Google Maps, minimalista", "Mapa real de España con carreteras reales, velocidades, simulación de camiones, tema claro y oscuro"],
        ["Solo España", "47 provincias peninsulares, planta en Mataró"],
        ["Documentación visual (requisitos, casos de uso, arquitectura, pruebas, rendimiento, modelos, manual, vídeo)", "Memoria técnica y manual de usuario en Word, con figuras y capturas"],
        ["Repositorio con README e issues de GitHub", "README completo y un plan de issues (menos de 20)"],
    ], widths=[7.0, 9.6], caption="Del enunciado al producto.")
    d.h2("1.3 Qué decide el sistema solo y qué decide el usuario")
    tontos("El usuario solo dice **cuántos pedidos** quiere planificar (o sube los suyos), cómo es **un camión** (capacidad y velocidad) y **cuánta frescura** exige. "
           "Todo lo demás lo decide el sistema: cuántos camiones hacen falta, cuántos son frigoríficos y cuántos convencionales, qué pedidos van juntos, el orden, cuánto espera cada camión "
           "antes de salir y el coste por kilómetro (a partir del precio del gasóleo).")

    # ------------------------------------------------------------ 2
    d.h1("2. Los datos")
    d.figure(FIG / "modelo_datos.png", "Modelo de datos (tablas y relaciones).", 14.5)
    d.h2("2.1 Qué nos dieron los profesores")
    tontos("Una base de datos con **6 tablas**: Clientes (500), Provincias, Destinos (1.500 centros logísticos con coordenadas GPS), Productos (10.000), Pedidos y Líneas de pedido. "
           "Cada producto tiene precio, **días de fabricación** y **días de caducidad**. Un pedido es una lista de líneas (producto y cantidad) para un destino. "
           "El volcado solo traía 133 pedidos y los enunciados piden unos 500 a la vez.")
    d.h2("2.2 Qué hemos añadido y por qué")
    d.table(["Añadido", "Por qué hacía falta"], [
        ["Columnas Familia y ClaseTermica en Productos", "La base **no dice** si un producto es ambiente, refrigerado o congelado. Lo deducimos de la familia (Fuet y Tomate = ambiente, Croquetas = congelado, el resto refrigerado). Sin esto no se puede repartir la carga en compartimentos"],
        ["Hubs de capital (47 destinos nuevos) y EsCapital", "El enunciado pide al menos un destino por capital de provincia"],
        ["Capital, CapitalLat y CapitalLon en Provincias", "Para ubicar cada hub"],
        ["Tabla Depositos (planta de Mataró)", "Punto de salida y llegada de todas las rutas"],
        ["Columna Origen en Pedidos", "Distinguir los 133 pedidos originales de los 367 que generamos"],
        ["Pedidos ampliados hasta 500 (~107 líneas por pedido)", "Para tener los 500 pedidos simultáneos del enunciado"],
    ], widths=[6.0, 10.6], caption="Cambios sobre la base de datos original.")
    d.callout("Cuidado con esta pregunta", "Si os preguntan «¿cómo sabéis qué es frío?»: respondemos que la base no lo trae, que lo asignamos por familia de producto como suposición razonable "
              "y que está en un único sitio del código (PRODUCT_FAMILY_CLASS), así que se cambia en un minuto. Además, el sistema **no depende de la mezcla**: con una base de 80 % ambiente "
              "la flota sale casi toda convencional. Lo hemos probado con una base de prueba mitad frío, mitad ambiente.", fill="FFF4E5", bar="F59E0B")
    d.h2("2.3 Datos que no están en la base (y por qué)")
    d.table(["Dato", "De dónde sale"], [
        ["Precio del gasóleo y coste por km", "API del Ministerio para la Transición Ecológica; si no responde usamos 1,50 €/l. Coste por km = 0,67 + 0,32 × precio del gasóleo"],
        ["Capacidad del camión (24.000 unidades), velocidad media, precio del camión (95.000 €), recargo del frigorífico (+25 %)", "Parámetros de la flota en el código y en el panel"],
        ["Carreteras, tiempos y velocidades reales", "OSRM (rutas por carretera) y OpenFreeMap (mapa). Solo para dibujar y simular"],
    ], widths=[7.0, 9.6], caption="Datos externos a la base.")

    # ------------------------------------------------------------ 3
    d.h1("3. La logística de la aplicación, paso a paso")
    d.figure(FIG / "flujo_planificacion.png", "Flujo completo de una planificación.", 16)
    d.h2("3.1 Del pedido al problema: fechas y caducidad")
    tontos("Un pedido no se puede enviar el mismo día: hay que **fabricarlo** primero, y después tiene una **fecha límite de caducidad**. "
           "El camión solo puede salir cuando **todo lo que lleva** ya está fabricado, y cada cliente tiene que recibir su pedido antes de esa fecha límite.")
    d.p("**Ejemplo real.** Pedido del 25 de noviembre cuyo producto tarda 15 días en fabricarse y dura 7 días:")
    d.bullets([
        "Se termina de fabricar el día 16 y el camión puede salir el **11 de diciembre a las 06:00** (la hora de salida está fijada a las 6).",
        "Dura 7 días: la fecha límite es el **19 de diciembre a las 00:00**. Si el cliente exige frescura del 100 %, el camión puede llegar hasta ese momento.",
        "Si el cliente exige el 50 % de frescura, la fecha límite se adelanta a la mitad del periodo entre «listo» y «caduca».",
    ])
    tecnico("listo_i = 24·(días_hasta_pedido + 1 + fabricación_i) + hora_salida;  caducidad_i = 24·(día_listo + vida_útil_i + 1);  "
            "límite_i = listo_i + f·(caducidad_i − listo_i), con f = frescura exigida. Con varios productos en un pedido se toma la fabricación máxima y la vida útil mínima. "
            "La **fórmula literal del enunciado** (fecha pedido + fabricación + caducidad) deja casi todos los pedidos inviables (100 de 100 en nuestras pruebas); "
            "por eso usamos la lectura «justo a tiempo» y la fórmula literal queda como interruptor para demostrarlo.")
    d.h2("3.2 Qué lleva un camión: compartimentos y flota mixta")
    tontos("Un camión frigorífico se divide en tres zonas: ambiente, refrigerado y congelado. Un pedido con yogures y tomate necesita sitio en las dos zonas. "
           "**El sistema no obliga a que todos los camiones sean frigoríficos**: si un viaje solo lleva producto ambiente, va en un camión convencional, que es más barato (sin el recargo del 25 %). "
           "El reparto de las zonas se calcula según lo que hay que transportar (con la base actual sale 20 % ambiente, 70 % refrigerado, 10 % congelado).")
    tecnico("Restricción de capacidad por compartimento: Σ_{i∈ruta} q_ic ≤ Q_c para c ∈ {ambiente, refrigerado, congelado}. Un viaje sin demanda de frío puede usar un vehículo convencional "
            "con capacidad agregada Σ_c Q_c. En OR-Tools se modelan dos tipos de vehículo con distinto coste por kilómetro y capacidades; los motores constructivos aplican la misma regla de factibilidad.")
    d.h2("3.3 Distancias y tiempos")
    tontos("Para decidir las rutas medimos la distancia **en línea recta** entre cada par de clientes y la multiplicamos por 1,25 para aproximar que las carreteras no son rectas. "
           "Con esa distancia y una velocidad media de planificación (60 km/h) calculamos los tiempos. Las **carreteras reales** (por dónde pasa de verdad) las dibujamos aparte, solo para mostrarlas y simularlas.")
    tecnico("Matriz de distancias Haversine × 1,25 (factor de carretera típico en España). Usar OSRM para toda la matriz no era viable: el servidor público no admite matrices de 500 puntos. "
            "Las geometrías reales se piden de una en una, se simplifican (Douglas-Peucker), se cachean en SQLite y se limitan a 90 km/h en autovía/autopista y 80 km/h en convencional.")
    d.h2("3.4 Cómo se construye el plan")
    d.bullets([
        "**Paso 1.** Se coge la muestra de pedidos (o los que sube el usuario) y se descartan los inviables, con su motivo (no caben en un camión, caducan antes de fabricarse, no llegan a tiempo).",
        "**Paso 2.** El motor elegido reparte los pedidos en **viajes**: cada viaje es una ruta de un camión que sale de Mataró, visita varios clientes y vuelve.",
        "**Paso 3.** Se calcula la **flota mínima**: un mismo camión puede hacer varios viajes si vuelve a tiempo, así que no hace falta un camión por viaje.",
        "**Paso 4.** Se calculan los KPI: coste, kilómetros, ocupación, entregas a tiempo, ahorro y la inversión en flota.",
        "**Paso 5.** Se pintan las rutas en el mapa, se piden las carreteras reales y se prepara la simulación.",
    ], numbered=True)
    d.h2("3.5 La flota mínima y las esperas")
    tontos("Si un pedido caduca dentro de 3 meses, su camión **no tiene prisa**. Puede esperar en la planta y, mientras tanto, el mismo camión hace antes otro viaje urgente. "
           "Así hacen falta menos camiones. **Antes esto era un slider que tocaba el usuario; ahora lo decide el modelo**: prueba esperas de 0, 6, 12, 24, 48, 72 y 96 horas y se queda con la más corta "
           "que da la flota más barata, siempre sin pasar la caducidad.")
    tecnico(f"Es un problema de **asignación de intervalos** (interval scheduling) resuelto con un algoritmo voraz, por tipo de camión: se ordenan los viajes por hora de salida y cada uno se asigna "
            f"al camión que queda libre antes. El tiempo de espera máximo se elige minimizando el coste de la flota. En nuestras pruebas con 250 pedidos, sin esperas hacían falta {wait0['fleet']} camiones "
            f"y permitiendo hasta {int(wait_max['delay_h'])} h de espera bastan {wait_max['fleet']}; la diferencia es enorme.")
    d.h2("3.6 Costes")
    tecnico("Coste de transporte = Σ km_viaje × coste_km × (1,25 si el viaje es frigorífico); coste_km = 0,67 + 0,32 × precio_gasóleo (0,32 l/km de consumo). "
            "Inversión en flota = 95.000 € × (1,25 × nº frigoríficos + nº convencionales). **Son dos cosas distintas**: el coste de transporte es lo que cuesta hacer los viajes; "
            "la inversión es lo que cuesta comprar los camiones, una sola vez.")
    d.h2("3.7 Calles reales y simulación")
    tontos("Cuando el plan está listo, el servidor pide a OSRM (un servicio gratuito basado en OpenStreetMap) por qué carreteras iría cada camión. Las rutas se dibujan sobre las carreteras reales y "
           "los camiones se mueven en la simulación a velocidades realistas: nunca más de 90 km/h en autovía o 80 km/h en carretera normal.")
    d.h2("3.8 Pedidos propios y base de datos distinta")
    tontos("El usuario puede subir un CSV con sus pedidos (pedido; fecha; destino; producto; cantidad) y el sistema valida cada línea y avisa con el número de línea si hay algún error. "
           "Para otra base de datos, se vuelve a generar con un script. También tenemos una base de prueba con 500 pedidos, mitad solo ambiente y mitad solo frío, para comprobar que "
           "la flota mixta se comporta bien (con OR-Tools salen 14 frigoríficos y 12 convencionales).")

    # ------------------------------------------------------------ 4
    d.h1("4. Los motores de rutas y por qué estos")
    d.table(["Motor", "En cristiano", "En técnico", "Cuándo usarlo"], [
        ["Automático", "Prueba los tres motores y se queda con el plan más barato", "Ejecuta OR-Tools, la red neuronal y el vecino más próximo y elige el menor «km + 80 × viajes»", "Por defecto (recomendado)"],
        ["Google OR-Tools", "El optimizador de Google. Es el mejor pero tarda unos segundos", "RoutingModel con coste de arco = distancia, coste fijo por vehículo, dimensiones de capacidad y tiempo; primera solución por inserción más barata y búsqueda local guiada", "Plan definitivo del día"],
        ["Red neuronal propia", "Nuestra IA, entrenada para copiar a OR-Tools. Contesta casi al instante", "Política aprendida que puntúa candidatos paso a paso; con 16 intentos muestrea y se queda con el mejor", "Respuesta rápida, cambios sobre la marcha"],
        ["Vecino más próximo", "Va siempre al cliente más cercano", "Heurística voraz con el mismo constructor (el más lejano primero)", "Referencia para comparar"],
        ["Un camión por pedido", "Un camión por cada pedido, sin agrupar", "Caso base sin consolidación", "Mide cuánto ahorra optimizar"],
    ], widths=[2.6, 4.2, 6.0, 3.8], caption="Los cinco motores de la aplicación.", font=8.4)
    d.h2("4.1 ¿Está OR-Tools entrenado para camiones y perecederos?")
    tontos("**No.** OR-Tools no aprende de datos ni sabe qué es un camión o un yogur. Es una librería genérica de Google que busca soluciones a problemas de rutas. "
           "Lo de los camiones, el frío y la caducidad lo ponemos nosotros al describir el problema: las capacidades, las fechas límite y los costes. Es la **referencia de calidad**.")
    d.h2("4.2 Por qué una red neuronal propia y por qué «por imitación»")
    d.table(["Alternativa", "Ventaja", "Inconveniente", "Decisión"], [
        ["Aprendizaje por refuerzo de principio a fin (redes de punteros, atención)", "No necesita etiquetas", "Entrenamiento larguísimo y caro; muy difícil con 500 destinos y fechas límite", "Descartado"],
        ["**Imitar a OR-Tools con un modelo que puntúa candidatos**", "Etiquetas de calidad, entrenamiento en minutos en CPU, explicable", "Nunca será mejor que su maestro", "**Elegido**"],
        ["Predecir el coste de una solución", "Sencillo", "No construye rutas", "Descartado"],
    ], widths=[5.0, 3.8, 5.2, 2.6], caption="Alternativas de IA que hemos valorado.", font=8.6)
    tontos("Es como aprender a jugar al ajedrez mirando partidas de un gran maestro: no inventas nada, pero acabas jugando casi igual de bien. "
           "Nuestro maestro es OR-Tools; el alumno es la red neuronal; y el alumno responde en milisegundos.")

    # ------------------------------------------------------------ 5
    d.h1("5. La red neuronal: cómo está montada y cómo aprende")
    d.figure(FIG / "red_neuronal.png", "Arquitectura de la red de decisión.", 14.5)
    d.h2("5.1 Qué hace exactamente")
    tontos("La red **no resuelve todo el problema de golpe**. Construye las rutas **de una en una y paso a paso**. El camión sale hacia el pedido pendiente más lejano. "
           "Desde ahí, en cada paso mira a todos los pedidos a los que todavía puede ir (los que caben y no caducan) más la opción «volver a la planta», "
           "y la red da una **nota** a cada opción. Se elige la de mayor nota. Cuando gana «volver a la planta», se cierra la ruta y empieza otra.")
    d.h2("5.2 Qué mira la red de cada candidato: las 17 variables")
    d.table(["Variable", "En cristiano"], [
        ["dist_current_cand", "Lo lejos que está ese cliente de donde estoy"],
        ["dist_cand_depot / dist_current_depot", "Lo lejos que está de Mataró ese cliente y yo ahora mismo"],
        ["detour", "Cuánto me desvío si lo visito antes de volver"],
        ["direction_cos", "Si va en la misma dirección que la planta o en sentido contrario"],
        ["nearest_ratio / distance_rank", "Qué tal de cerca está comparado con los demás candidatos"],
        ["fill_after / remaining_after / max_demand_share", "Cuánto se llena el camión si lo cargo y cuánto hueco queda"],
        ["cand_slack / route_slack", "Cuánto margen de caducidad tiene este cliente y toda la ruta"],
        ["local_density / knn_mean_dist", "Si hay más clientes pendientes cerca (para agrupar)"],
        ["stops_in_route / unrouted_share", "Cuántas paradas llevo y cuántos pedidos quedan por asignar"],
        ["is_depot", "1 si esta opción es «volver a la planta»"],
    ], widths=[6.0, 10.6], caption="Las 17 variables de entrada (agrupadas).", font=8.8)
    d.h2("5.3 La arquitectura")
    hidden_txt = ", ".join(map(str, REPORT["selected_hidden"]))
    tontos(f"La red tiene **17 entradas** (las variables), capas ocultas de **{hidden_txt} neuronas** y **1 salida** (la nota). En total {fmt(selected['parameters'])} números ajustables, que llamamos pesos. "
           "Cada capa multiplica, suma y aplica una función que corta los negativos (ReLU).")
    tecnico(f"Perceptrón multicapa {hidden} con activación ReLU y salida escalar. Para cada decisión se puntúa cada candidato por separado con la misma red (la salida es un *score*), "
            "y un **softmax entre los candidatos** de esa decisión da la probabilidad de elegirlo. No hay un número fijo de salidas porque el número de candidatos varía en cada paso "
            f"(de media {fmt(data['mean_candidates'], 1)}). En producción la inferencia se hace con **NumPy** (sin PyTorch), con los pesos guardados en un fichero .npz.")
    d.h2("5.4 Cómo se ha entrenado, paso a paso")
    d.bullets([
        f"**1. Crear escenarios.** Generamos {fmt(data['scenarios'])} escenarios aleatorios de 30–120 pedidos con volúmenes reales de la base, **mezclando pedidos solo de ambiente con pedidos de frío** (del 0 al 70 % de ambiente), capacidades de 16.000, 24.000 y 32.000, flota mixta o convencional y distintas exigencias de frescura (100, 50, 30 y 20 %). Así la red ve flotas, mezclas y exigencias distintas.",
        f"**2. Poner un maestro a resolverlos.** OR-Tools resuelve cada escenario (unos {fmt(data['labelling_seconds'], 0)} segundos en total para etiquetar todo).",
        f"**3. Convertir las rutas en decisiones.** Se reproduce cada ruta del maestro paso a paso. En cada paso se guarda: «estas eran las opciones y el maestro eligió esta». "
        f"Salen **{fmt(data['train_decisions'] + data['val_decisions'] + data['test_decisions'])} decisiones**.",
        f"**4. Separar por escenarios.** {data['train_scenarios']} escenarios para entrenar, {data['val_scenarios']} para validar y {data['test_scenarios']} para probar. "
        "Se separa por escenario entero, no por decisión suelta, para que la red no vea en entrenamiento decisiones de una ruta que luego se usa para examinarla (evita la «fuga de datos»).",
        "**5. Entrenar.** La red puntúa las opciones, comparamos con lo que eligió el maestro, medimos el error y corregimos los pesos (siguiente apartado).",
        "**6. Parar a tiempo.** Si durante 15 épocas seguidas no mejora en validación, paramos y nos quedamos con los mejores pesos.",
        f"**7. Probar con datos nuevos.** Se evalúa en {n_eval} escenarios que la red nunca ha visto, de 60–120 pedidos con la misma variedad de mezclas y flotas, resueltos también por OR-Tools con 10 s.",
    ])
    d.figure(FIG / "pipeline_entrenamiento.png", "Pipeline de entrenamiento por imitación.", 16)
    d.h2("5.5 Cómo se van cambiando los pesos (la parte clave)")
    tontos("Imagina la red como una mesa de mezclas con miles de ruedecitas (los pesos). Al principio están a medio girar al azar y la red da notas sin sentido. "
           "Para cada decisión que el maestro ya resolvió hacemos esto:")
    d.bullets([
        "**Pasada hacia delante.** La red da una nota a cada opción.",
        "**Medir el error.** Convertimos las notas en probabilidades (softmax) y miramos qué probabilidad le dio a la opción que eligió el maestro. Si le dio poca probabilidad, el error es grande.",
        "**Pasada hacia atrás (backpropagation).** Calculamos cuánto influye cada ruedecita en ese error y en qué dirección habría que girarla.",
        "**Girar cada ruedecita un poquito.** El tamaño del giro lo controla la tasa de aprendizaje (0,002). Lo hace un optimizador llamado Adam.",
        "**Repetir.** Se hace por lotes de 256 decisiones (unos 290 lotes por pasada completa a los datos, llamada «época») y hasta 120 épocas. Al final son varios miles de pequeños ajustes.",
    ], numbered=True)
    tecnico("**Función de pérdida**: entropía cruzada categórica sobre un softmax entre los candidatos de cada decisión: L = −log p_(j*), con p_j = e^(s_j) / Σ_k e^(s_k), donde j* es el candidato que eligió OR-Tools. "
            "**Optimizador**: Adam (η = 2·10⁻³) con decaimiento de pesos (L2) 10⁻⁵ y lotes de 256 decisiones. **Inicialización**: la de PyTorch por defecto (variante Kaiming/He, adecuada con ReLU). "
            "**Regularización**: parada temprana con paciencia de 15 épocas y selección del mejor modelo por pérdida de validación. **Tasa de aprendizaje adaptativa** (ReduceLROnPlateau): se divide por 2 si la pérdida de validación no mejora en 4 épocas. "
            "El gradiente se calcula por **retropropagación** (regla de la cadena) y los pesos se actualizan en dirección opuesta al gradiente: θ ← θ − η·∇L.")
    d.h2("5.6 Cómo hemos elegido el tamaño de la red")
    d.table(["Arquitectura", "Pesos", "Épocas", "Pérdida en validación", "Acierto top-1", "Tiempo"], [
        ["→".join(map(str, c["hidden"])) + (" ✔" if c["hidden"] == REPORT["selected_hidden"] else ""), fmt(c["parameters"]), c["epochs_run"],
         fmt(c["best_val_loss"], 3), pct(100 * c["metrics"]["top1"]), f"{fmt(c['seconds'], 0)} s"] for c in REPORT["mlp_configs"]
    ], widths=[3.2, 2.2, 1.7, 3.4, 3.2, 2.9], caption="Tamaños de red probados (✔ = la elegida, la de menor pérdida de validación).", align_right=(1, 2, 3, 4, 5))
    tontos("Probamos redes pequeñas, medianas y grandes. La grande gana por poco (menos error en validación) pero tarda mucho más en entrenar. Elegimos la de menos error.")
    d.h2("5.7 Los 16 intentos")
    tecnico(f"Con una sola pasada la red elige siempre la opción con más nota (greedy) y queda un {down['mlp']['gap_mean']:+.2f} % sobre OR-Tools. "
            f"Con **16 intentos** se muestrea cada decisión según las probabilidades del softmax con temperatura 0,15, se construyen 16 soluciones y nos quedamos con la mejor: "
            f"baja a **{down['mlp_x16']['gap_mean']:+.2f} %** en {fmt(down['mlp_x16']['seconds_mean'], 2)} s.")
    d.callout("Limitación que hay que reconocer", "La red se entrena con escenarios sintéticos (con la geografía y los pedidos de la base) y copia a OR-Tools, así que nunca será mejor que su maestro. "
              "Además, al imitar solo ve las situaciones que visitó el maestro; cuando construye sus propias rutas puede llegar a situaciones nuevas y los errores se acumulan. "
              "Por eso, con una sola pasada, sus planes no mejoran al vecino más próximo en escenarios mixtos; con 16 intentos sí. La mejora pendiente es reetiquetar con el maestro los estados que visita la red (técnica DAgger).", fill="FFF4E5", bar="F59E0B")
    d.h2("5.8 Segunda ronda de entrenamiento: cómo la mejoramos y qué resultó")
    tontos("La primera red se entrenó con pocos ejemplos y casi siempre con la misma mezcla de pedidos. Le dimos **3 veces más ejercicios** y más variados, "
           "y la examinamos con un test más difícil (flotas mixtas y mezclas de ambiente y frío). Para ser justos, **examinamos también la red antigua con ese mismo test**.")
    d.table(["Qué cambiamos", "Versión 1", "Versión 2", "Por qué ayuda"], [
        ["Escenarios de entrenamiento", "600", fmt(data["scenarios"]), "Más ejemplos: menos sobreajuste"],
        ["Decisiones", "26.467", fmt(data["train_decisions"] + data["val_decisions"] + data["test_decisions"]), "Cuatro veces más datos de aprendizaje"],
        ["Tamaño de los problemas", "30–90 pedidos", "30–120", "Cubre los tamaños de la evaluación y de la app"],
        ["Mezcla de pedidos", "Siempre la de la base", "0–70 % solo ambiente", "Aprende los casos de la flota mixta"],
        ["Flota", "Frigorífica o convencional", "Mixta (frigoríficos y convencionales)", "Es la que usa ahora la app"],
        ["Redes probadas", "3 (hasta 64→64→32→1)", f"{len(REPORT['mlp_configs'])} (hasta 128→128→64)", "Más capacidad de aprendizaje"],
        ["Tasa de aprendizaje", "Fija", "Se reduce sola al estancarse", "Ajuste fino al final del entrenamiento"],
        ["Épocas / paciencia", "60 / 10", "120 / 15", "Más tiempo para converger"],
        ["Escenarios de evaluación", "20", str(n_eval), "Medida más fiable"],
    ], widths=[4.0, 3.2, 4.0, 5.4], caption="Qué cambiamos entre la primera y la segunda ronda de entrenamiento.", font=8.6)
    d.figure(FIG / "mejora_entrenamiento.png", "Versión 1 frente a versión 2 sobre los mismos escenarios nuevos.", 16)
    d.table(["Medida (mismos escenarios nuevos)", "Versión 1", "Versión 2"], [
        ["Acierto top-1", pct(100 * v1r["top1"]), pct(100 * rank["mlp"]["top1"])],
        ["Acierto top-3", pct(100 * v1r["top3"]), pct(100 * rank["mlp"]["top3"])],
        ["MRR", fmt(v1r["mrr"], 3), fmt(rank["mlp"]["mrr"], 3)],
        ["Sobrecoste del plan (una pasada)", f"{v1d['gap_mean']:+.2f} %", f"{down['mlp']['gap_mean']:+.2f} %"],
        ["Sobrecoste del plan (16 intentos)", f"{down['mlp_v1_x16']['gap_mean']:+.2f} %", f"{down['mlp_x16']['gap_mean']:+.2f} %"],
    ], widths=[7.4, 4.6, 4.6], caption="Resultado de la mejora medido con los mismos datos.", align_right=(1, 2))
    tecnico(f"El acierto de decisión sube **{100 * (rank['mlp']['top1'] - v1r['top1']):.1f} puntos** (top-1) y {100 * (rank['mlp']['top3'] - v1r['top3']):.1f} (top-3). "
            f"El sobrecoste del plan completo mejora menos ({down['mlp_x16']['gap_mean'] - down['mlp_v1_x16']['gap_mean']:+.2f} puntos con 16 intentos) y la diferencia con una sola pasada queda dentro del ruido estadístico "
            f"({np.mean(gap('mlp', 'mlp_v1')):+.2f} ± {se(gap('mlp', 'mlp_v1')):.2f} puntos, error estándar sobre {n_eval} escenarios). "
            "Explicación: al imitar, un pequeño error de decisión no se paga solo una vez: lleva a estados que el maestro no visitó, donde la red vuelve a fallar. "
            "Acertar más pasos ayuda, pero el coste final depende también de esos errores encadenados (exposure bias).")
    d.callout("Cómo contarlo", f"«Entrenamos con 3 veces más datos y más variados. El acierto por decisión subió del {pct(100 * v1r['top1'], 0)} al {pct(100 * rank['mlp']['top1'], 0)} sobre el mismo test, "
              f"y con 16 intentos el sobrecoste del plan baja al {down['mlp_x16']['gap_mean']:.1f} % sobre OR-Tools. Con una sola pasada, en flotas mixtas, "
              "la red todavía no mejora al vecino más próximo, y lo atribuimos al error acumulado de la imitación.»")

    # ------------------------------------------------------------ 6
    d.h1("6. Cómo comparamos los modelos")
    d.figure(FIG / "comparacion_modelos.png", "Acierto frente al maestro y sobrecoste de las rutas.", 16)
    d.h2("6.1 Los modelos que enfrentamos")
    d.table(["Modelo", "En cristiano", "En técnico"], [
        ["Vecino más próximo", "Siempre al cliente más cercano. Sin aprender nada", "Regla voraz"],
        ["Regresión logística", "Una fórmula sencilla que da la probabilidad de «elegir / no elegir»", "Clasificador lineal con sigmoide y entropía cruzada binaria, clases balanceadas"],
        ["Random Forest", "Un comité de 150 árboles de decisión que votan", "Conjunto de árboles (bagging), criterio de Gini, profundidad máxima 14, mínimo 5 muestras por hoja"],
        ["Red neuronal (MLP)", "Nuestra red", f"Perceptrón multicapa {hidden} con ReLU, entropía cruzada y Adam"],
    ], widths=[3.6, 6.4, 6.6], caption="Los cuatro modelos comparados.", font=8.6)
    d.h2("6.2 Primer examen: ¿elige lo mismo que el maestro?")
    names = {"nearest": "Vecino más próximo", "logistic_regression": "Regresión logística", "random_forest": "Random Forest", "mlp": "Red neuronal (MLP)"}
    d.table(["Modelo", "Top-1", "Top-3", "MRR"], [
        [names[k], pct(100 * rank[k]["top1"]), pct(100 * rank[k]["top3"]), fmt(rank[k]["mrr"], 3)] for k in names
    ], widths=[6.0, 3.4, 3.4, 3.4], caption=f"Acierto en {fmt(rank['mlp']['decisions'])} decisiones de escenarios de prueba.", align_right=(1, 2, 3))
    tontos("**Top-1**: el % de veces que la primera opción del modelo coincide con la del maestro. **Top-3**: el % de veces que la elección del maestro está entre las tres mejores del modelo. "
           "**MRR**: una nota entre 0 y 1 que premia que la opción correcta esté lo más arriba posible (1 = siempre la primera).")
    d.h2("6.3 Segundo examen (el importante): ¿qué tan buenas son las rutas?")
    keys = ["nearest", "logistic_regression", "random_forest", "mlp", "mlp_x16", "ortools"]
    labels = {**names, "mlp_x16": "Red neuronal (16 intentos)", "ortools": "OR-Tools (10 s)"}
    d.table(["Modelo", "Sobrecoste vs OR-Tools", "Tiempo medio", "Soluciones válidas"], [
        [labels[k], ("—" if k == "ortools" else f"{down[k]['gap_mean']:+.2f} %"), f"{fmt(down[k]['seconds_mean'], 2)} s", pct(100 * down[k]["valid_share"], 0)] for k in keys
    ], widths=[5.4, 4.2, 3.4, 3.6], caption="Calidad de las rutas en escenarios que ninguno había visto.", align_right=(1, 2, 3))
    tontos("Acertar decisiones es solo un indicador. Lo que de verdad importa es **cuánto cuesta el plan completo**. Por eso construimos las rutas con cada modelo y medimos el sobrecoste "
           "frente al de OR-Tools (si sale +3 %, es un 3 % más caro).")
    d.h2("6.4 Qué concluimos")
    d.bullets([
        f"La **red neuronal** es el modelo que más acierta (top-1 {pct(100 * rank['mlp']['top1'])}, top-3 {pct(100 * rank['mlp']['top3'])}). Con una sola pasada su plan cuesta un {down['mlp']['gap_mean']:.1f} % más que el de OR-Tools; "
        f"con 16 intentos, un {down['mlp_x16']['gap_mean']:.1f} % más, y es instantánea.",
        f"La **regresión logística** es la peor ({down['logistic_regression']['gap_mean']:+.2f} %): una fórmula lineal no captura cómo se combinan distancia, capacidad y caducidad.",
        f"El **Random Forest** ({down['random_forest']['gap_mean']:+.2f} %) queda cerca del vecino más próximo y es más lento de ejecutar paso a paso.",
        f"El **vecino más próximo** es un rival duro ({down['nearest']['gap_mean']:+.2f} %): «ir primero al más lejano» da mucha estructura. Con 16 intentos la red lo mejora en {sum(v < 0 for v in d_x16)} de {n_eval} escenarios "
        f"({abs(np.mean(d_x16)):.2f} ± {se(d_x16):.2f} puntos); con una sola pasada no lo supera de forma clara ({np.mean(d_nn):+.2f} ± {se(d_nn):.2f}).",
        f"**OR-Tools** sigue siendo el mejor en media, pero tarda {fmt(down['ortools']['seconds_mean'], 0)} s frente a menos de un segundo de la red; con 16 intentos la red lo supera en {n_x16_better} de {n_eval} escenarios.",
    ])
    d.callout("La frase que lo resume", "No hemos intentado batir a OR-Tools: hemos construido una IA que **imita** a OR-Tools con un sobrecoste pequeño ("
              f"{down['mlp_x16']['gap_mean']:.1f} % con 16 intentos) y responde cientos de veces más rápido. Para el plan definitivo usamos OR-Tools; para respuestas rápidas, la red.")

    # ------------------------------------------------------------ 7
    d.h1("7. Las fórmulas, explicadas")
    d.p("Las fórmulas están agrupadas en las que vienen **de clase** y las que son **del problema**. Cuando os pregunten «¿qué habéis usado de lo que vimos en clase?», se contesta con la primera tabla.")
    d.h2("7.1 Las de clase")
    d.table(["Fórmula", "En cristiano", "Dónde la usamos", "PDF de clase"], [
        ["z = w·x + b", "Cada neurona multiplica sus entradas por unos pesos, suma y añade un sesgo", "Cada neurona de la red", "Guia_Clase3_Regresion_Lineal; Deep Learning i Xarxes Neuronals"],
        ["ReLU(z) = max(0, z)", "Si el resultado es negativo se pone a 0; si no, se deja", "Capas ocultas", "Clase_19102026, 3.4"],
        ["σ(z) = 1/(1+e^(−z))", "Aplasta cualquier número a una probabilidad entre 0 y 1", "Regresión logística", "Clase_19102026, 3.1"],
        ["Softmax: p_j = e^(s_j)/Σ e^(s_k)", "Convierte las notas de todas las opciones en probabilidades que suman 1", "Elegir entre candidatos", "Clase_19102026, 3.3"],
        ["Entropía cruzada: L = −log p", "Mide cuánto «se sorprende» la red de la respuesta correcta. Cuanto menos probabilidad le dio, más grande el error", "Pérdida de entrenamiento", "Deep Learning i Xarxes Neuronals, 2.5.2"],
        ["θ ← θ − η·∇L", "Gira cada ruedecita un poco en la dirección que baja el error", "Entrenamiento (Adam)", "Clase_19102026 y Guia_Clase3"],
        ["Gini = 1 − Σ p_k²", "Mide lo «mezclado» que está un grupo: 0 = todos iguales", "Árboles del Random Forest", "Arboles-Random Forest, 1.6"],
    ], widths=[3.8, 5.4, 3.4, 4.0], caption="Fórmulas vistas en clase y aplicadas.", font=8.4)
    d.h2("7.2 Las del problema")
    d.table(["Fórmula", "En cristiano"], [
        ["Haversine: d = 2R·asin(√(sin²(Δφ/2) + cos φ₁·cos φ₂·sin²(Δλ/2)))", "Distancia en línea recta entre dos puntos de la Tierra (R = 6.371 km). Después ×1,25 para aproximar la carretera"],
        ["límite_i = listo_i + f·(caducidad_i − listo_i)", "Hora máxima de entrega de un pedido según la frescura exigida (f)"],
        ["Objetivo: mín Σ km + 80 × nº de viajes", "Gastar pocos km y pocos viajes. El 80 es un «castigo» por cada viaje extra que favorece juntar pedidos"],
        ["Coste = Σ km × coste_km × (1,25 si frigorífico)", "Lo que cuesta hacer los viajes"],
        ["Coste_km = 0,67 + 0,32 × precio del gasóleo", "0,67 € de gastos que no dependen del combustible, más 0,32 litros por km al precio del gasóleo"],
        ["Inversión = 95.000 × (1,25 × frigoríficos + convencionales)", "Lo que cuesta comprar la flota"],
        ["Ahorro = 1 − coste del plan / coste de un camión por pedido", "Cuánto mejor es agrupar que mandar un camión por pedido"],
        ["Ocupación = unidades / (capacidad × nº de viajes)", "Cuánto va lleno el camión de media"],
        ["Vida útil consumida = (llegada − listo)/(caducidad − listo)", "Qué parte de la vida del producto se ha gastado cuando llega"],
        ["Brecha = (coste modelo − coste OR-Tools)/coste OR-Tools", "Cuánto más caro sale un modelo que el maestro"],
    ], widths=[7.2, 9.4], caption="Fórmulas del problema.", font=8.6)
    d.callout("De clase no hemos usado", "La regresión lineal (MSE) y las redes convolucionales, recurrentes o de atención: nuestro problema no es de predecir un número ni trabaja con imágenes, "
              "secuencias o texto. La regresión lineal solo ayuda a entender que una neurona es una regresión lineal con una activación.", fill="FFF4E5", bar="F59E0B")

    # ------------------------------------------------------------ 8
    d.h1("8. Qué significa cada cosa de la pantalla")
    d.h2("8.1 Panel izquierdo: configurar el escenario")
    d.figure(SHOT / "01_escenario.png", "Panel de configuración.", 9.0)
    d.table(["Elemento", "En cristiano", "En técnico"], [
        ["Pedidos simultáneos (25, 50, 100, 250, 500)", "Cuántos pedidos se planifican a la vez, cogidos de la base de datos", "Tamaño de la muestra de la instancia del problema"],
        ["Botón del dado", "Cambia qué pedidos salen", "Cambia la semilla del muestreo"],
        ["Unidades · valor · provincias", "Resumen de lo que se va a repartir", "Agregados de la instancia"],
        ["Aviso de pedidos inviables", "Pedidos que no se pueden servir y por qué", "Pedidos rechazados en el preprocesado (capacidad, fabricación o caducidad)"],
        ["Usar mis propios pedidos (CSV)", "Subir tus pedidos en lugar de los de la base", "Importación con validación línea a línea (máx. 500)"],
        ["Flota con frío", "Activado: el modelo decide qué viajes llevan frigorífico y cuáles camión normal. Apagado: todos normales", "Flota heterogénea con 3 compartimentos o carga única"],
        ["Barra de compartimentos", "Reparto del camión frigorífico en ambiente / refrigerado / congelado", "Layout calculado según la mezcla de demanda"],
        ["Coste por km automático", "El coste por km sale del precio del gasóleo, no se escribe a mano", "0,67 + 0,32 × precio (API del Ministerio, con valor de referencia si falla)"],
        ["Características del camión: capacidad", "Unidades de producto que caben en un camión. Un pedido no se parte", "Capacidad total repartida entre compartimentos"],
        ["Velocidad media", "Velocidad de planificación (incluye tráfico y descansos), solo para calcular tiempos al decidir las rutas. En el mapa los camiones circulan con las velocidades reales de cada carretera", "Parámetro de la matriz de tiempos"],
        ["Frescura exigida", "100 % = basta con llegar antes de caducar. Menos del 100 % = el cliente quiere recibirlo más fresco", "f en la ventana de tiempo"],
        ["Fórmula literal del enunciado", "Interruptor para ver que la lectura literal del enunciado deja casi todos los pedidos inviables", "expiry_mode = literal"],
        ["Texto «las esperas las decide el modelo»", "No hay slider: lo decide el modelo", "Elección del tiempo de espera máximo"],
    ], widths=[4.4, 6.4, 5.8], caption="Panel de configuración.", font=8.2)
    d.h2("8.2 Motor de rutas")
    d.table(["Elemento", "Qué es"], [
        ["Automático", "Recomendado: prueba OR-Tools, la red y el vecino más próximo y se queda con el más barato"],
        ["Google OR-Tools", "Optimizador de Google. Máxima calidad, tarda unos segundos"],
        ["Red neuronal propia", "Nuestra IA. Respuesta casi instantánea"],
        ["Opciones avanzadas > Tiempo máximo OR-Tools", "Cuántos segundos se le deja pensar a OR-Tools"],
        ["Opciones avanzadas > Intentos de la red", "Cuántas soluciones prueba la red (16 por defecto) antes de quedarse con la mejor"],
        ["Opciones avanzadas > Vecino más próximo / Un camión por pedido", "Referencias para comparar (no son para usar en producción)"],
        ["Calcular rutas", "Lanza el cálculo"],
    ], widths=[6.0, 10.6], caption="Elección de motor.")
    d.h2("8.3 Resultados (tarjetas)")
    d.figure(SHOT / "02_resultados.png", "Pantalla de resultados.", 16.0)
    d.table(["Tarjeta", "En cristiano", "Cómo se calcula"], [
        ["Flota mínima necesaria", "Cuántos camiones hay que tener (y cuántos frigoríficos y cuántos convencionales), cuántos viajes y cuánto cuesta comprarlos", "Asignación de viajes a camiones reutilizando los que vuelven a tiempo"],
        ["Coste de transporte", "Lo que cuesta hacer todos los viajes. Debajo, el coste por unidad", "Σ km × coste_km (+25 % en frigoríficos)"],
        ["Distancia total", "Todos los kilómetros de todas las rutas, con el regreso. Debajo, km por ruta", "Σ km (estimados con Haversine × 1,25)"],
        ["Ahorro vs 1 camión/pedido", "Cuánto mejor es esto que mandar un camión por cada pedido", "1 − coste / coste sin agrupar"],
        ["Entregas a tiempo", "% de pedidos que llegan antes de caducar. Debajo, vida útil consumida: cuánto de la vida del producto se ha gastado al llegar", "Llegada ≤ fecha límite"],
        ["Ocupación media", "Cuánto va lleno el camión de media", "Unidades / (capacidad × viajes)"],
        ["Coste / valor mercancía", "Qué parte del valor de la mercancía se va en transporte", "Coste de transporte / valor de lo transportado"],
    ], widths=[3.6, 8.4, 4.6], caption="Tarjetas de resultados.", font=8.4)
    d.callout("Dos números que se confunden", "**Coste de transporte** (por ejemplo 191.125 €): lo que cuesta *hacer* los viajes. **Inversión** (por ejemplo 2,80 M€): lo que cuesta *comprar* los camiones, una sola vez. "
              "Son cosas distintas y las dos aparecen en pantalla.", fill="FFF4E5", bar="F59E0B")
    d.h2("8.4 La lista de rutas")
    d.bullets([
        "**Ruta 1 · Camión 15 · convencional**: la ruta (viaje), el camión que la hace (los frigoríficos van numerados primero) y el tipo.",
        "**Punto de color**: la **prioridad**. Va de **rojo (la ruta más urgente, con menos margen de caducidad) a verde (la que tiene más margen)**. Hay una leyenda encima de la lista.",
        "**dom, 13 dic · 06:00**: la hora de salida de la planta.",
        "**7 paradas · 2.387 km · 2.745 € · 1 d 21 h**: clientes que visita, kilómetros, coste del viaje y duración (conducción más 45 minutos de descarga por parada).",
        "**Barra de colores**: lo que lleva el camión (naranja ambiente, azul refrigerado, morado congelado).",
        "**Al pulsar una ruta**: se resalta en el mapa, aparece la línea de tiempo de sus paradas con la hora de llegada, el pedido, las unidades por compartimento y un **anillo de vida útil**.",
    ])
    d.h2("8.5 El mapa")
    d.table(["Elemento", "Qué es"], [
        ["Punto grande «Mataró · Planta»", "La planta de IA Delivery, origen y destino de todas las rutas"],
        ["Puntos pequeños", "Destinos de los pedidos"],
        ["Líneas de colores", "Las rutas. Con «Calles reales» activado siguen las carreteras reales; las que aún no se han cargado se ven como líneas finas rectas"],
        ["Contador «Calles reales n/N»", "Cuántas rutas han recibido ya su carretera real (el servidor público de rutas limita las peticiones)"],
        ["Ruta seleccionada coloreada por velocidad", "Rojo = lento (menos de 40 km/h), naranja 40–70, amarillo 70–85, verde 85–90 km/h. Máximo 90 en autovía y 80 en carretera convencional"],
        ["Botón Comparar motores", "Resuelve el mismo escenario con todos los motores y los compara"],
        ["Botón Modelo IA", "Explica cómo se ha entrenado la red, con gráficos y comparativas"],
        ["Botón de la luna/sol", "Cambia entre tema claro y oscuro"],
    ], widths=[5.6, 11.0], caption="Elementos del mapa.")
    d.h2("8.6 Barra inferior: simulación y flota")
    d.figure(SHOT / "05_simulacion_camiones.png", "Simulación de camiones circulando.", 16.0)
    d.table(["Elemento", "Qué es"], [
        ["Botón play/pausa", "Hace avanzar el tiempo y mueve los camiones por sus carreteras"],
        ["Reloj", "La hora simulada. Se puede arrastrar para ir a cualquier momento"],
        ["30min/s, 1h/s, 3h/s, 12h/s, 36h/s", "Cuánto tiempo simulado pasa por cada segundo real. 1h/s permite seguir a los camiones con detalle"],
        ["Insignia de velocidad", "Con una ruta seleccionada, muestra a cuántos km/h va su camión en ese instante"],
        ["Botón Flota", "Abre el diagrama de Gantt: una fila por camión y una barra por viaje. Con ❄ los frigoríficos. Muestra cuántos camiones hay a la vez en la calle y la inversión"],
    ], widths=[5.6, 11.0], caption="Controles de simulación.")
    d.figure(SHOT / "04_flota_gantt.png", "Diagrama de flota (Gantt).", 16.0)
    d.h2("8.7 Comparar motores y Modelo IA")
    d.figure(SHOT / "06_comparativa_motores.png", "Comparativa de motores.", 15.0)
    d.bullets([
        "**Comparar motores**: tabla con coste, flota, kilómetros, ocupación, tiempo de cálculo y brecha frente al mejor. La mejor opción por coste lleva una insignia.",
        "**Modelo IA**: datos de entrenamiento, curvas de aprendizaje, comparación con regresión logística y Random Forest, y las 17 variables.",
    ])

    # ------------------------------------------------------------ 9
    d.h1("9. Guion de la demo en vivo (3,5 minutos)")
    d.p("Practicadlo antes. Orden pensado para que cada paso enseñe una idea distinta.")
    d.bullets([
        "**Pantalla inicial (20 s)**. «Esto son 100 pedidos de la base de datos. Cada punto es un destino. La planta está en Mataró.»",
        "**Configurar (30 s)**. Enseñar «Flota con frío» y que el coste por km sale del gasóleo. «Solo decimos qué camión tenemos; el sistema decide cuántos.»",
        "**Calcular con Automático (40 s)**. «Lanza los tres motores y elige el mejor.» Mientras tarda, explicar el proceso.",
        "**Resultados (40 s)**. «Flota mínima de X camiones, el coste, el ahorro frente a un camión por pedido y el 100 % de entregas a tiempo.» Señalar los colores de prioridad.",
        "**Una ruta (30 s)**. Pulsar una ruta: carreteras reales, paradas, anillo de vida útil, velocidades por tramo.",
        "**Simulación (30 s)**. Play a 1h/s: ver cómo salen los camiones por las carreteras.",
        "**Flota (20 s)**. Abrir el Gantt: «un camión hace varios viajes; por eso la flota es pequeña».",
        "**Comparar motores y Modelo IA (30 s)**. Enseñar la tabla y los gráficos de entrenamiento.",
        "**Extra si hay tiempo**. Subir el CSV de la base de prueba mitad frío y mostrar la flota mixta.",
    ], numbered=True)
    d.callout("Plan B si falla algo", "Tened las capturas del manual a mano (carpeta docs/screenshots). Si el servidor público de carreteras va lento, el contador «Calles reales» tardará: "
              "mientras, las rutas aparecen como líneas finas y la simulación funciona igual. Si no hay internet, el mapa de fondo no carga, pero el resto sí.", fill="FFF4E5", bar="F59E0B")

    # ------------------------------------------------------------ 10
    d.h1("10. Resultados y números para recordar")
    d.h2("10.1 Escalabilidad")
    d.figure(FIG / "benchmark_escalabilidad.png", "Rendimiento según el número de pedidos.", 16)
    d.table(["Pedidos", "Motor", "Viajes", "Flota", "Coste (€)", "Tiempo (s)"], [
        [r["orders"], {"single": "1 camión/pedido", "nearest": "Vecino próximo", "neural": "Red neuronal", "ortools": "OR-Tools"}[r["engine"]],
         r["trips"], r["fleet"], fmt(r["cost"]), fmt(r["seconds"], 2)] for r in BENCH["scalability"] if r["orders"] in (100, 500)
    ], widths=[2.0, 4.4, 2.2, 2.2, 3.4, 2.4], caption="Resultados con 100 y 500 pedidos.", align_right=(0, 2, 3, 4, 5), font=8.8)
    d.bullets([
        f"Con 100 pedidos, un camión por pedido costaría {fmt(s100['cost'])} € y OR-Tools lo deja en {fmt(o100['cost'])} €.",
        f"Con 500 pedidos, OR-Tools tarda {fmt(o500['seconds'], 0)} s y la red {fmt(bench(500, 'neural')['seconds'], 0)} s (con 16 intentos); la diferencia de coste entre ellos es muy pequeña.",
        "La ocupación media de los camiones pasa de un 25 % (un camión por pedido) a más del 84 % al agrupar.",
    ])
    d.h2("10.2 Otros resultados que se pueden citar")
    fr = [r for r in BENCH["refrigeration"]]
    cold = next(r for r in fr if r["refrigerated"])
    plain = next(r for r in fr if not r["refrigerated"])
    d.bullets([
        f"**Coste del frío**: con 100 pedidos, la flota con frío cuesta {fmt(cold['cost'])} € frente a {fmt(plain['cost'])} € con camiones convencionales.",
        f"**Esperas**: permitir que los camiones esperen reduce la flota (con 250 pedidos, de {BENCH['delay'][0]['fleet']} camiones sin esperas a {BENCH['delay'][-1]['fleet']} con hasta {int(BENCH['delay'][-1]['delay_h'])} h). Ahora lo decide el modelo.",
        f"**Fórmula literal del enunciado**: {BENCH['literal']['rejected']} de {BENCH['literal']['total']} pedidos serían inviables.",
        "**Frescura exigida**: cuanto más fresco se exige el producto, menos pedidos se pueden servir y más cuesta.",
    ])

    # ------------------------------------------------------------ 11
    d.h1("11. Cómo está hecho por dentro")
    d.h2("11.1 Arquitectura")
    d.figure(FIG / "arquitectura.png", "Arquitectura en capas.", 14.0)
    d.table(["Capa", "Qué hace", "Con qué"], [
        ["Presentación", "Pantalla, mapa, simulación, gráficos", "HTML, CSS y JavaScript con MapLibre GL"],
        ["API", "Recibe peticiones, las valida y llama al núcleo", "FastAPI y Pydantic"],
        ["Núcleo", "Construye el problema, lo resuelve, lo valida y calcula la flota y los KPI", "Python, OR-Tools, NumPy"],
        ["Datos y modelos", "Base de datos y pesos de la red", "SQLite, fichero .npz con los pesos"],
        ["Servicios externos", "Mapa de fondo, carreteras reales y precio del gasóleo", "OpenFreeMap, OSRM y API del Ministerio"],
    ], widths=[3.4, 7.2, 6.0], caption="Capas del sistema.")
    d.h2("11.2 Pruebas y calidad")
    d.p(f"Hay **{n_tests} pruebas automáticas** con una **cobertura del {fmt(coverage, 1)} %**, en tres niveles: **unitarias** (piezas sueltas como la distancia, las ventanas de tiempo o la flota), "
        "**de integración** (la API completa: planificar, comparar, importar pedidos, carreteras) y **de aceptación** (escenarios del enunciado: todo pedido en un único vehículo, "
        "100 % de entregas a tiempo, capacidades por compartimento respetadas).")
    d.h2("11.3 Decisiones de ingeniería que merece la pena contar")
    d.bullets([
        "**Entrenamiento con PyTorch, producción con NumPy**: la aplicación no necesita PyTorch para funcionar, solo NumPy.",
        "**Caché de carreteras en SQLite**: cada ruta de carretera se pide una sola vez al servidor público.",
        "**Mismas reglas para todos los motores**: capacidad, caducidad y salida se validan igual; la validación final comprueba que cada pedido va en un único camión y a tiempo.",
        "**Código con comentarios solo donde aclaran la intención** y documentación fuera del código (README y memoria).",
    ])

    # ------------------------------------------------------------ 12
    d.h1("12. Preguntas que os pueden hacer")
    qa = [
        ("¿Habéis intentado mejorar la red? ¿Cómo y qué ha pasado?",
         f"Sí. En una segunda ronda triplicamos los escenarios de entrenamiento ({fmt(data['scenarios'])}), añadimos mezclas de pedidos de ambiente y frío y flota mixta, probamos redes más grandes y ajustamos la tasa de aprendizaje automáticamente. "
         f"Sobre el mismo test, el acierto por decisión pasó del {pct(100 * v1r['top1'])} al {pct(100 * rank['mlp']['top1'])}. El coste del plan mejoró menos: {down['mlp_x16']['gap_mean']:.1f} % con 16 intentos frente a {down['mlp_v1_x16']['gap_mean']:.1f} % de la versión anterior. "
         "Lo reconocemos: acertar más decisiones no se traduce proporcionalmente en rutas más baratas por el error acumulado de la imitación; la mejora pendiente es DAgger."),
        ("¿Por qué no habéis puesto una red más grande para acertar más?",
         f"Lo probamos: la de {'→'.join(map(str, REPORT['mlp_configs'][0]['hidden']))} y la de {hidden} difieren en menos de un punto de acierto. Es un límite de los datos y de la imitación, no del tamaño de la red."),
        ("¿Por qué no habéis usado aprendizaje por refuerzo?",
         "Entrena durante muchísimo tiempo y con 500 destinos y fechas límite es muy difícil de hacer converger. La imitación nos da etiquetas buenas y entrena en minutos con CPU."),
        ("¿Entonces vuestra IA no mejora a OR-Tools?",
         f"Correcto, y no pretendía hacerlo: copia a OR-Tools con un sobrecoste del {fmt(down['mlp']['gap_mean'], 1)} % ({fmt(down['mlp_x16']['gap_mean'], 1)} % con 16 intentos) y responde cientos de veces más rápido. "
         "Es una elección de compromiso entre calidad y velocidad."),
        ("¿OR-Tools está entrenado para camiones y perecederos?",
         "No, es un optimizador genérico. Las restricciones de capacidad, caducidad y frío las modelamos nosotros."),
        ("¿Cómo evitáis que la red haga trampa con los datos de entrenamiento?",
         f"La partición es por escenario completo, no por decisión, y se evalúa en {n_eval} escenarios nuevos con otras semillas. Así no hay fuga de datos."),
        ("¿Por qué Haversine y no distancias reales?",
         "El servidor público de rutas no admite matrices de 500 puntos. Optimizamos con Haversine × 1,25 y dibujamos y simulamos con la carretera real. Como mejora, un servidor OSRM propio."),
        ("¿Por qué la fórmula literal del enunciado deja todo inviable?",
         "Porque suma fecha de pedido, fabricación y caducidad desde el principio, y casi ningún pedido llega a tiempo. Lo hemos medido y lo mostramos con un interruptor; usamos la lectura «justo a tiempo»."),
        ("¿Cómo sabéis qué productos son de frío?",
         "La base no lo dice. Lo asignamos por familia de producto, está en un único sitio del código y el sistema se adapta a cualquier mezcla (probado con 50 % frío y con 80 % ambiente)."),
        ("¿Qué pasa si la base de datos cambia?",
         "Se regenera con un script o se suben pedidos por CSV. La flota, los compartimentos y los costes se recalculan solos."),
        ("¿Por qué los números del plan no coinciden con los kilómetros reales del mapa?",
         "El plan optimiza con distancias estimadas (Haversine × 1,25) y el mapa dibuja la carretera real. La diferencia es pequeña y está documentada como limitación."),
        ("¿Y el tráfico, los descansos de los conductores o las ventanas horarias de los clientes?",
         "Fuera del alcance. Usamos una velocidad media de planificación y tiempos de descarga fijos. Se citan como mejoras futuras."),
        ("¿Por qué decide el modelo las esperas?",
         "Porque esperar es gratis si el producto aguanta y reduce la flota. El modelo prueba varias esperas y elige la más corta que da la flota más barata, sin pasar nunca la caducidad."),
        ("¿Cómo sabéis que funciona?",
         f"{n_tests} pruebas automáticas con {fmt(coverage, 0)} % de cobertura, validación de cada plan (cada pedido en un solo camión, a tiempo, con capacidades respetadas) y un benchmark con 5 tamaños de escenario."),
    ]
    for question, answer in qa:
        d.p(f"**{question}**", after=1)
        d.p(answer, after=6)

    # ------------------------------------------------------------ 13
    d.h1("13. Glosario")
    d.table(["Palabra", "Qué significa"], [
        ["CVRP", "Problema de rutas de vehículos con capacidad: repartir con varios camiones que tienen una capacidad máxima"],
        ["Ventana de tiempo", "El intervalo en el que hay que entregar. Aquí: desde que está fabricado hasta que caduca"],
        ["Depósito / planta", "El punto de salida y llegada: la fábrica de Mataró"],
        ["Heurística", "Un método que encuentra buenas soluciones rápido sin garantizar la mejor"],
        ["Metaheurística", "Una heurística que mejora soluciones probando cambios (por ejemplo, búsqueda local guiada)"],
        ["Búsqueda local guiada", "Prueba pequeños cambios en la solución y penaliza lo que se repite para no quedarse atascada"],
        ["Imitación (behavioral cloning)", "Entrenar un modelo para copiar las decisiones de un experto"],
        ["Política", "La regla que decide qué hacer en cada paso. Aquí, la red que puntúa los candidatos"],
        ["Peso", "Cada número ajustable de la red"],
        ["Época", "Una pasada completa por todos los datos de entrenamiento"],
        ["Lote (batch)", "Grupo de ejemplos con el que se hace cada ajuste de pesos (256 decisiones)"],
        ["Validación", "Datos que no se usan para ajustar los pesos pero sí para elegir el mejor modelo y parar a tiempo"],
        ["Prueba (test)", "Datos que no se tocan nunca hasta el examen final"],
        ["Fuga de datos", "Que información del examen se cuele en el entrenamiento y las notas salgan infladas"],
        ["Softmax", "Función que convierte notas en probabilidades que suman 1"],
        ["Backpropagation", "El método que calcula cuánto hay que corregir cada peso"],
        ["Adam", "Un optimizador: la forma concreta de girar las ruedecitas con pasos adaptados a cada una"],
        ["Top-1 / Top-3 / MRR", "Cómo de arriba pone el modelo la opción correcta"],
        ["Brecha (gap)", "Cuánto más caro sale un plan que el de referencia"],
        ["Haversine", "La fórmula de la distancia en línea recta entre dos puntos de la Tierra"],
        ["OSRM", "Servicio libre que calcula rutas por carretera con datos de OpenStreetMap"],
        ["Flota mínima", "El menor número de camiones que permite hacer todos los viajes"],
        ["Flota heterogénea / mixta", "Camiones de distinto tipo: frigoríficos y convencionales"],
        ["JIT («justo a tiempo»)", "Lectura de la caducidad: el producto se envía en cuanto está fabricado y debe llegar antes de caducar"],
    ], widths=[4.4, 12.2], caption="Palabras que conviene dominar.", font=8.8)

    # ------------------------------------------------------------ 14
    d.h1("14. Chuleta: los números que hay que saberse")
    d.table(["Dato", "Valor"], [
        ["Planta", "Mataró (41,5381; 2,4445)"],
        ["Base de datos", "500 pedidos · 10.000 productos · 1.547 destinos · 47 provincias"],
        ["Camión", "24.000 unidades · 95.000 € (+25 % frigorífico) · 60 km/h de planificación"],
        ["Límites de velocidad", "90 km/h autovía y autopista · 80 km/h carretera convencional"],
        ["Compartimentos (base actual)", "20 % ambiente · 70 % refrigerado · 10 % congelado"],
        ["Coste por km", "0,67 + 0,32 × precio del gasóleo (1,15 €/km con el gasóleo a 1,50 €/l)"],
        ["Red neuronal", f"17 entradas → {hidden} → 1 salida · {fmt(selected['parameters'])} pesos · ReLU · Adam"],
        ["Entrenamiento", f"{data['scenarios']} escenarios · {fmt(data['train_decisions'] + data['val_decisions'] + data['test_decisions'])} decisiones · partición {data['train_scenarios']}/{data['val_scenarios']}/{data['test_scenarios']}"],
        ["Versión 1 de la red (mismo test)", f"top-1 {pct(100 * v1r['top1'])} · sobrecoste {v1d['gap_mean']:+.2f} % ({down['mlp_v1_x16']['gap_mean']:+.2f} % con 16 intentos)"],
        ["Acierto top-1", f"Red {pct(100 * rank['mlp']['top1'])} · Random Forest {pct(100 * rank['random_forest']['top1'])} · Logística {pct(100 * rank['logistic_regression']['top1'])} · Vecino {pct(100 * rank['nearest']['top1'])}"],
        ["Sobrecoste vs OR-Tools", f"Red {down['mlp']['gap_mean']:+.2f} % · Red ×16 {down['mlp_x16']['gap_mean']:+.2f} % · Vecino {down['nearest']['gap_mean']:+.2f} % · Random Forest {down['random_forest']['gap_mean']:+.2f} % · Logística {down['logistic_regression']['gap_mean']:+.2f} %"],
        ["Tiempo de cálculo", f"Red {fmt(down['mlp']['seconds_mean'], 2)} s (×16: {fmt(down['mlp_x16']['seconds_mean'], 2)} s) · OR-Tools {fmt(down['ortools']['seconds_mean'], 0)} s"],
        ["Pruebas", f"{n_tests} pruebas · cobertura {fmt(coverage, 1)} %"],
        ["Fórmula literal", f"{BENCH['literal']['rejected']} de {BENCH['literal']['total']} pedidos inviables"],
    ], widths=[4.6, 12.0], caption="Todo lo que cabe en una tarjeta.", font=8.8)

    d.save(ROOT / "docs" / "Guia_Exposicion.docx")
    print("guia written")


if __name__ == "__main__":
    build()
