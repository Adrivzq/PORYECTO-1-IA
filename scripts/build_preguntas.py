from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx_helpers import Doc  # noqa: E402

REPORT = json.loads((ROOT / "models" / "training_report.json").read_text(encoding="utf-8"))
BENCH = json.loads((ROOT / "docs" / "benchmark.json").read_text(encoding="utf-8"))
TESTS = json.loads((ROOT / "docs" / "test_results.json").read_text(encoding="utf-8"))
fmt = lambda v, d=0: f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731
sg = lambda v, d=2: ("+" if v >= 0 else "-") + fmt(abs(v), d)  # noqa: E731
pct = lambda v, d=1: f"{fmt(v, d)} %"  # noqa: E731


def bench(n, engine):
    return next(r for r in BENCH["scalability"] if r["orders"] == n and r["engine"] == engine)


def paired(a: str, b: str) -> tuple:
    # Mean paired difference in gap (percentage points), its standard error and the number of scenarios won by a
    diffs = [i[a]["gap_pct"] - i[b]["gap_pct"] for i in REPORT["downstream"]["instances"]]
    return st.mean(diffs), st.stdev(diffs) / len(diffs) ** 0.5, sum(v < 0 for v in diffs), len(diffs)


PREVIOUS: list = []  # question texts of the previous pass, used to resolve the P-numbers in the risk map


def ref(*parts: str) -> str:
    nums = []
    for part in parts:
        idx = next((i + 1 for i, text in enumerate(PREVIOUS) if part in text), None)
        nums.append(f"P{idx}" if idx else "P?")
    return ", ".join(nums)


def build() -> list:
    d = Doc("Preguntas y defensa", "IA Delivery · Preguntas, riesgos y respuestas · uso interno del grupo")
    counter = {"n": 0}
    asked: list = []

    def q(question, answer, deeper=None, careful=None, intent=None, risk=None):
        counter["n"] += 1
        asked.append(question)
        tag = {"alto": "  [RIESGO ALTO]", "medio": "  [RIESGO MEDIO]"}.get(risk, "")
        d.p(f"**P{counter['n']}. {question}**{tag}", after=1)
        if intent:
            d.p(f"Qué buscan: {intent}", italic=True, after=1)
        d.p(f"**Responde así:** {answer}", after=2)
        if deeper:
            d.p(f"**Si insisten:** {deeper}", after=2)
        if careful:
            d.p(f"**Ojo:** {careful}", after=2)
        d.p("", after=4)

    data, rank, down = REPORT["dataset"], REPORT["ranking"], REPORT["downstream"]["summary"]
    selected = next(c for c in REPORT["mlp_configs"] if c["hidden"] == REPORT["selected_hidden"])
    hidden = "→".join(map(str, REPORT["selected_hidden"]))
    o100, o500, n500, q500, s100 = bench(100, "ortools"), bench(500, "ortools"), bench(500, "neural"), bench(500, "nearest"), bench(100, "single")
    n_tests, coverage = len(TESTS["cases"]), TESTS["coverage_total"]
    d_nn, se_nn, w_nn, n_inst = paired("mlp", "nearest")
    d_x16, se_x16, w_x16, _ = paired("mlp_x16", "nearest")
    d_rf, _, w_rf, _ = paired("mlp", "random_forest")
    ties = sum(i["mlp_x16"]["gap_pct"] < 0 for i in REPORT["downstream"]["instances"])
    fresh = {r["freshness"]: r for r in BENCH["freshness"] if r["engine"] == "ortools"}

    d.cover("Máster IA y Big Data · Proyecto 1 · Uso interno del grupo",
            "Preguntas, riesgos y respuestas",
            "Todo lo que nos pueden preguntar en los 10 minutos de turno de preguntas",
            [("Para quién", "Los miembros del grupo (no es un entregable)"),
             ("Qué contiene", "Reglas de oro, mapa de riesgos, más de 60 preguntas con respuesta, trampas de la demo y simulacro"),
             ("Cómo se lee", "«Responde así» = lo que se dice; «Si insisten» = ampliación técnica; «Ojo» = lo que no hay que decir"),
             ("Aplicación", "IA Delivery · Planificador de rutas perecederas")])
    d.page_break()
    d.toc()

    # ------------------------------------------------------------ 0
    d.h1("0. Reglas de oro para el turno de preguntas")
    d.bullets([
        "**Responder corto**: 30–45 segundos por pregunta. Si quieren más, preguntarán. Con 10 minutos caben unas 12–15 preguntas.",
        "**Estructura de respuesta**: afirmación directa → dato o prueba → limitación o mejora. Ejemplo: «No, no supera a OR-Tools (+" + fmt(down["mlp_x16"]["gap_mean"], 1) + " % con 16 intentos), pero responde cientos de veces más rápido».",
        "**Reconocer antes de que lo encuentren**: las limitaciones que decimos nosotros suman puntos; las que descubren ellos restan. Este documento marca cada una.",
        "**No inventar números**: usar solo los de la chuleta del final. Si no está medido, decir «no lo hemos medido; lo dejamos como mejora» (es una respuesta válida).",
        "**No decir «óptimo»** de nada. Decir «buena solución», «mínima según nuestro planificador» o «cerca del resultado de OR-Tools».",
        "**Derivar con elegancia**: «Eso lo explica mejor [nombre], que hizo esa parte». Pactad quién responde qué (apartado 9) antes de entrar.",
        "**Si la pregunta es ambigua**, repetidla con vuestras palabras antes de responder. Da tiempo para pensar y asegura que respondéis lo que preguntan.",
        "**Nunca discutir**: si el profesor propone otra interpretación (por ejemplo de la caducidad), responder «se puede cambiar en una función, lo hemos dejado configurable».",
    ])
    d.callout("La regla más importante", "Un proyecto de máster no se evalúa por no tener limitaciones, sino por **saber cuáles son, por qué se aceptaron y cómo se arreglarían**. "
              "Cuando pregunten algo incómodo, es una oportunidad de enseñar criterio.")

    # ------------------------------------------------------------ 1
    d.h1("1. Mapa de riesgos: dónde nos pueden pillar")
    d.p("Ordenado de más a menos probable de que pregunten **y** de que duela. Cada fila remite a las preguntas con su respuesta.")
    d.table(["#", "Punto débil", "Por qué es débil", "Respuesta en una línea", "Preguntas"], [
        ["1", "La IA no supera a OR-Tools", "Es lo primero que se mira", "No pretende hacerlo: imita con un sobrecoste del " + fmt(down["mlp"]["gap_mean"], 1) + " % y responde cientos de veces más rápido", ref("acierto top-1 es de", "¿Qué son los 16 intentos", "¿La red le gana")],
        ["2", "Datos sintéticos", "367 de los 500 pedidos y los " + fmt(data["scenarios"]) + " escenarios de entrenamiento los hemos generado nosotros", "Base original de 133 pedidos; el resto sigue sus mismas reglas y el sistema acepta datos reales por CSV", ref("¿De dónde salen los 500", "¿Con qué datos habéis entrenado")],
        ["3", "La clase térmica la hemos asignado nosotros", "La base no dice qué es frío", "Suposición por familia, en un único sitio del código", ref("¿Cómo sabéis qué productos", "¿Qué pasa si nos pasan otra base")],
        ["4", "La flota «mínima» no está demostrada como mínima", "OR-Tools no minimiza flota directamente", "Es la mínima del plan calculado, asignada con un algoritmo voraz", ref("flota mínima» y es", "necesita más camiones")],
        ["5", "Esperas de hasta 96 h y descansos de conductores", "Parece poco realista", "Garantizamos llegar antes de caducar; los descansos están dentro de la velocidad media", ref("esperar hasta 96", "jornadas y los descansos")],
        ["6", "Fórmula literal del enunciado", "Hemos decidido no usarla", "La medimos: deja 100 de 100 pedidos inviables; queda como interruptor", ref("caducidad y por qué no la fórmula")],
        ["7", "Con flota mixta la red una sola pasada no supera al vecino más próximo", "El acierto sube pero el coste del plan mejora poco (error acumulado de la imitación)", "Lo medimos y lo explicamos; con 16 intentos sí lo mejora y el modo Automático nunca devuelve un plan peor", ref("¿Funciona con la flota mixta")],
        ["8", "Precio del gasóleo «en tiempo real»", "La API del Ministerio no respondió en nuestras pruebas", "Usamos un precio de referencia y se avisa en pantalla", ref("coste por kilómetro")],
        ["9", "Mejora poco significativa red vs vecino más próximo", "Pocos escenarios de evaluación y sin contraste formal", "Con 16 intentos gana en " + f"{w_x16} de {n_inst}" + " escenarios; con una pasada, no", ref("significativa", "¿Habéis intentado mejorar")],
        ["10", "Demo: el modo Automático elige el vecino más próximo", "Pasa con 500 pedidos y poco tiempo para OR-Tools", "Dar más tiempo a OR-Tools", ref("modo Automático") + ", apartado 10"],
    ], widths=[0.8, 3.6, 4.2, 5.6, 2.4], caption="Los diez puntos débiles principales.", font=8.4)

    # ------------------------------------------------------------ 2
    d.h1("2. Preguntas sobre el problema y el enunciado")
    q("¿Qué problema resolvéis exactamente y cómo se llama?",
      "Un problema de rutas de vehículos con capacidad y ventanas de tiempo (CVRPTW), de un único depósito en Mataró, con tres compartimentos (ambiente, refrigerado y congelado), "
      "flota heterogénea (frigoríficos y convencionales) y fechas límite de caducidad. Minimizamos kilómetros y número de viajes, y de ahí sale la flota.",
      "Es NP-difícil, por eso usamos heurísticas: OR-Tools (inserción más barata + búsqueda local guiada) y una red neuronal propia que construye las rutas paso a paso.")
    q("¿Qué decide el sistema y qué decide el usuario?",
      "El usuario elige cuántos pedidos (o sube los suyos), cómo es un camión y la frescura exigida. El sistema decide qué pedidos van juntos, el orden, cuántos camiones hacen falta, "
      "cuántos son frigoríficos, cuánto espera cada camión y el coste por kilómetro.")
    q("¿Qué habéis hecho que no pedía el enunciado?",
      "Subir pedidos propios por CSV con validación línea a línea, carreteras reales con velocidades y simulación de camiones, flota mixta frigorífica/convencional, "
      "coste por kilómetro a partir del precio del gasóleo, esperas decididas por el modelo, modo Automático y tema claro/oscuro.")
    q("¿Cómo habéis interpretado la caducidad y por qué no la fórmula literal del enunciado?",
      f"Usamos «justo a tiempo»: el producto se envía cuando está fabricado y debe llegar antes de caducar. Con la fórmula literal (fecha de pedido + fabricación + caducidad) "
      f"{BENCH['literal']['rejected']} de {BENCH['literal']['total']} pedidos son inviables: lo hemos medido y lo mostramos con un interruptor en la aplicación.",
      "La función que calcula las fechas (compute_time_windows) tiene los dos modos. Si el profesor tiene otra interpretación, se cambia en un único sitio.",
      "No decir que el enunciado «está mal». Decir que la lectura literal «no es viable con estos datos», con la medición delante.", risk="alto",
      intent="ver si hemos entendido el enunciado o nos hemos saltado una parte difícil.")
    q("¿Qué es la «flota mínima» y es realmente la mínima?",
      "Es el número mínimo de camiones que necesita **el plan calculado**: una vez decididos los viajes, los asignamos a camiones reutilizando los que vuelven a tiempo. "
      "No afirmamos que sea el mínimo absoluto posible.",
      "OR-Tools minimiza kilómetros más 80 km equivalentes por viaje, no la flota directamente. La asignación a camiones es un problema de planificación de intervalos resuelto con un algoritmo voraz "
      "(óptimo si los intervalos son fijos; heurístico cuando permitimos esperas). Por eso a veces OR-Tools da una flota ligeramente mayor que el vecino más próximo: "
      f"con 500 pedidos {o500['fleet']} frente a {q500['fleet']} camiones, aunque su coste de transporte es menor.",
      "No usar «óptima» ni «la mínima posible». Decir «mínima necesaria para este plan».", risk="alto",
      intent="detectar si afirmamos más de lo que demostramos.")
    q("¿Por qué un pedido no se divide entre varios camiones?",
      "Es un supuesto de modelado: un pedido es una unidad de entrega a un cliente y partirlo complica la operativa. Hay una prueba de aceptación que lo comprueba "
      "(cada pedido en un único vehículo y a tiempo).",
      "Permitir entregas divididas podría reducir camiones y es una mejora natural; el problema pasaría a ser de entregas divididas (split delivery VRP).")
    q("¿Por qué solo España peninsular?",
      "Porque lo pide el enunciado y porque todos los destinos son alcanzables por carretera. Las 47 provincias de la base son peninsulares; comprobamos con pruebas que no hay destinos fuera de España.")

    # ------------------------------------------------------------ 3
    d.h1("3. Preguntas sobre los datos")
    q("¿De dónde salen los 500 pedidos?",
      "La base de los profesores traía 133 pedidos. Los otros 367 los hemos generado nosotros con las mismas reglas (fechas, clientes, destinos, líneas y cantidades) y están marcados "
      "como «generado» en la columna Origen. El sistema también acepta pedidos reales por CSV.",
      f"Los {fmt(data['scenarios'])} escenarios de entrenamiento de la red también son sintéticos, construidos con volúmenes reales de la base.",
      "No decir «datos reales» sin matizar. Decir «datos de la base entregada, ampliados con pedidos generados con las mismas reglas».", risk="alto",
      intent="comprobar si distinguimos entre datos reales y sintéticos.")
    q("¿Cómo sabéis qué productos son de frío, ambiente o congelado?",
      "La base no trae esa información. La hemos deducido de la familia del producto: Fuet y Tomate triturado son ambiente, las Croquetas son congeladas y el resto (lácteos, jamón cocido, pizza, gazpacho, ensalada) refrigerado. "
      "Está en un único diccionario del código.",
      "Además el sistema no depende de esa mezcla: lo hemos probado con una base de 500 pedidos mitad solo ambiente y mitad solo frío,.",
      "Reconocerlo de entrada: es una suposición nuestra, no un dato.", risk="alto",
      intent="ver si hemos inventado un dato sin decirlo.")
    q("¿Qué pasa si nos pasan otra base con productos distintos?",
      "El script de construcción necesita saber la clase térmica de cada familia. Hoy, si aparece una familia nueva, hay que añadirla al diccionario (una línea) o añadir la columna a la base.",
      "Es una limitación conocida: la mejora sería clasificar automáticamente por caducidad y nombre. El resto del sistema (compartimentos, flota mixta, costes) se adapta solo a la mezcla.",
      "No decir «funciona con cualquier base». Decir «funciona con cualquier mezcla de productos conocidos».", risk="medio")
    q("¿Por qué SQLite si el enunciado entrega un volcado MySQL?",
      "Para que el prototipo se ejecute sin servidor de base de datos. El volcado se convierte con un script reproducible; las coordenadas se conservan en Latitud y Longitud (se descarta el tipo POINT).")
    q("¿Habéis modificado los datos originales?",
      "No hemos eliminado ninguno. Hemos añadido columnas (familia y clase térmica del producto, EsCapital en destinos y Origen en pedidos), 47 hubs de capital, la tabla del depósito y renombrado los destinos "
      "«Ciudad n» a «Provincia – Centro logístico n» para que se entiendan en un mapa.")
    q("¿Qué pasa con la privacidad de los datos?",
      "Los clientes de la base son ficticios. A servicios externos solo salen coordenadas de destinos (para dibujar carreteras en OSRM) y teselas del mapa; ningún dato personal.",
      careful="Las coordenadas de entrega sí viajan a un servidor público. En producción se usaría un servidor OSRM propio.", risk="medio")
    q("¿Cómo comprobáis que la base es correcta?",
      "Con pruebas de integración: solo España, un hub por capital, destinos dentro de la península, volumen de pedidos del enunciado e integridad referencial.")

    # ------------------------------------------------------------ 4
    d.h1("4. Preguntas sobre OR-Tools y los motores")
    q("¿Está OR-Tools entrenado para camiones y perecederos?",
      "No. Es un optimizador genérico de Google que no aprende de datos. Las capacidades por compartimento, las fechas de caducidad, la flota y los costes los modelamos nosotros.")
    q("¿Por qué OR-Tools y no otro algoritmo (genético, Clarke-Wright, programación entera)?",
      "Es el estándar de la industria para rutas con restricciones, soporta ventanas de tiempo y varias dimensiones de capacidad y nos da una referencia de calidad sólida.",
      careful="No hemos comparado con otros solvers; si insisten, decirlo y proponerlo como trabajo futuro.", risk="medio")
    q("¿Es óptima la solución de OR-Tools?",
      f"No, es una heurística con límite de tiempo. Lo demuestra que en {ties} de {n_inst} escenarios nuestra red con 16 intentos obtuvo un plan **más barato** que OR-Tools con 10 s.",
      "OR-Tools mejora con más tiempo; con 30 s en 500 pedidos ya es muy buena pero tampoco garantiza el óptimo.")
    q("¿Cuánto tarda cada motor?",
      f"Con 500 pedidos: OR-Tools {fmt(o500['seconds'], 0)} s, red neuronal con 16 intentos {fmt(n500['seconds'], 0)} s y vecino más próximo menos de 1 s. "
      f"Con escenarios de 60–120 pedidos la red en una sola pasada tarda {fmt(down['mlp']['seconds_mean'], 2)} s y OR-Tools {fmt(down['ortools']['seconds_mean'], 0)} s.")
    q("¿Qué hace el modo Automático y por qué a veces gana el vecino más próximo?",
      "Ejecuta OR-Tools, la red neuronal y el vecino más próximo y se queda con el plan de menor «km + 80 × viajes». Si a OR-Tools le damos muy poco tiempo con muchos pedidos "
      "(por ejemplo 3–5 s con 500), no llega a converger y puede ganar una heurística rápida.",
      "Con más tiempo OR-Tools suele ganar con 500 pedidos. En la demo, no bajar el tiempo máximo.", risk="alto",
      careful="Es la pregunta que sale si en directo se ve «mejor plan: Vecino más próximo».", intent="entender para qué sirve cada motor.")
    q("¿Para qué sirven «vecino más próximo» y «un camión por pedido»?",
      "Son referencias para comparar. «Un camión por pedido» mide cuánto ahorra consolidar entregas; el vecino más próximo mide cuánto aporta aprender o optimizar frente a una regla sencilla.")
    q("¿Por qué el objetivo suma 80 km por cada viaje?",
      "Es un coste fijo por viaje en kilómetros equivalentes que favorece juntar pedidos en menos viajes (y por tanto menos camiones). Es un parámetro configurable.",
      careful="No hemos hecho un estudio de sensibilidad de ese valor; decirlo así y proponerlo como mejora.", risk="medio")

    # ------------------------------------------------------------ 5
    d.h1("5. Preguntas sobre la red neuronal y el entrenamiento")
    q("¿Qué aprende exactamente la red?",
      "Aprende a decidir el siguiente paso al construir una ruta: da una nota a cada pedido candidato (y a «volver a la planta») y se elige el de mayor nota. La aprende copiando las decisiones de OR-Tools.")
    q("¿Por qué imitación y no aprendizaje por refuerzo?",
      "El refuerzo de principio a fin necesita entrenamientos muy largos y es difícil de converger con 500 destinos y fechas límite. La imitación nos da etiquetas de calidad y entrena en minutos en CPU.",
      "El inconveniente es que la red nunca será mejor que su maestro. Lo asumimos: el objetivo es velocidad con poca pérdida de calidad.")
    q("¿Por qué una red que puntúa candidatos en lugar de una con salidas fijas?",
      f"Porque el número de candidatos cambia en cada paso (de media {fmt(data['mean_candidates'], 1)}). Una red que puntúa cada candidato por separado funciona con cualquier número de opciones y no depende del orden en que se presenten.")
    q("¿Cómo evitáis el sobreajuste y la fuga de datos?",
      f"La partición es **por escenario completo** ({data['train_scenarios']} entrenamiento, {data['val_scenarios']} validación, {data['test_scenarios']} prueba), no por decisión suelta, "
      f"así que la red nunca ve decisiones de un escenario con el que luego se la evalúa. Además usamos parada temprana (paciencia 15), decaimiento de pesos y evaluamos las rutas en {n_inst} escenarios nuevos con otras semillas.")
    q("¿Por qué esa arquitectura?",
      f"Probamos {len(REPORT['mlp_configs'])} tamaños y elegimos la de menor pérdida de validación: {hidden}. Todos rinden parecido (acierto top-1 entre "
      f"{pct(100 * min(c['metrics']['top1'] for c in REPORT['mlp_configs']))} y {pct(100 * max(c['metrics']['top1'] for c in REPORT['mlp_configs']))}).",
      "Hay que ser honestos: no hemos hecho una búsqueda exhaustiva de hiperparámetros; el tamaño de lote y la tasa de aprendizaje inicial se fijaron (la tasa baja sola si la validación se estanca).",
      risk="medio")
    q("¿Qué función de pérdida usáis y por qué?",
      "Entropía cruzada sobre un softmax entre los candidatos de cada decisión: L = −log p, donde p es la probabilidad que la red dio al candidato que eligió OR-Tools. "
      "Es la pérdida de clasificación multiclase que vimos en clase (entropía cruzada categórica).")
    q("¿Cómo se actualizan los pesos?",
      f"Por retropropagación y descenso del gradiente con el optimizador Adam (tasa 2·10⁻³, decaimiento de pesos 10⁻⁵), lotes de 256 decisiones y hasta 120 épocas con parada temprana; la tasa se divide por 2 si la validación no mejora en 4 épocas. "
      f"Cada paso calcula cuánto contribuye cada peso al error y lo mueve un poco en sentido contrario al gradiente: θ ← θ − η·∇L.")
    q("¿Con qué datos habéis entrenado? ¿Son reales?",
      f"Con {fmt(data['scenarios'])} escenarios sintéticos de 30–120 pedidos, construidos con pedidos de la base y de la base de prueba (para variar la mezcla de ambiente y frío), destinos al azar, capacidades de 16.000/24.000/32.000, flota mixta o convencional y distintas frescuras. "
      f"OR-Tools los resuelve ({fmt(data['labelling_seconds'], 0)} s en total) y se convierten en {fmt(data['train_decisions'] + data['val_decisions'] + data['test_decisions'])} decisiones.",
      "El realismo está limitado a la base entregada. Para otro cliente o geografía habría que reentrenar; hay un script para ello.", risk="alto")
    q("¿Funciona con la flota mixta? ¿Está entrenada para ello?",
      "Sí. La segunda ronda de entrenamiento incluye flota mixta y mezclas de pedidos de ambiente y frío (del 0 al 70 % de pedidos solo de ambiente). Además, las reglas de factibilidad (capacidad por compartimento y caducidad) "
      "las aplica el constructor de rutas, no la red, así que los planes salen siempre válidos.",
      "Lo hemos medido con la base de prueba (mitad frío, mitad ambiente): los tres motores sirven los 500 pedidos a tiempo y sin rechazos. "
      "Con flota mixta los problemas son más difíciles: hasta el vecino más próximo queda más lejos de OR-Tools que antes.", risk="alto",
      careful="No decir que con flota mixta la red supera al vecino más próximo en una pasada: no es así. Sí lo hace con 16 intentos.")
    q("¿Habéis intentado mejorar el acierto de la red? ¿Cómo y qué ha pasado?",
      f"Sí, en una segunda ronda: pasamos de 600 a {fmt(data['scenarios'])} escenarios, variamos la mezcla de ambiente y frío y la flota, probamos redes más grandes y ajustamos la tasa de aprendizaje automáticamente. "
      f"Sobre el mismo test, el acierto top-1 sube de {pct(100 * rank['mlp_v1']['top1'])} a {pct(100 * rank['mlp']['top1'])} y el top-3 de {pct(100 * rank['mlp_v1']['top3'])} a {pct(100 * rank['mlp']['top3'])}. "
      f"El coste del plan mejora menos: {fmt(down['mlp_x16']['gap_mean'], 1)} % con 16 intentos frente a {fmt(down['mlp_v1_x16']['gap_mean'], 1)} % de la versión 1.",
      "Acertar más decisiones no se traduce proporcionalmente en rutas más baratas por el error acumulado de la imitación: un fallo lleva a estados que el maestro no visitó. La mejora pendiente es DAgger "
      "(reetiquetar con OR-Tools los estados que visita la propia red). Todo está medido contra la versión 1 en los mismos escenarios.", risk="alto",
      intent="comprobar que sabemos medir una mejora y reconocer cuándo no es completa.")
    q("¿Por qué no basta con una red más grande para acertar más?",
      f"Lo probamos: las redes de {len(REPORT['mlp_configs'])} tamaños difieren en menos de un punto de acierto top-1. El límite viene de los datos y de la imitación, no del tamaño.")
    q(f"El acierto top-1 es de {pct(100 * rank['mlp']['top1'])}: ¿no es poco?",
      f"No es un error en el {pct(100 - 100 * rank['mlp']['top1'])} restante: hay varias rutas igual de buenas y OR-Tools solo elige una. Lo que importa es el coste del plan completo, que queda a "
      f"{fmt(down['mlp']['gap_mean'], 1)} % de OR-Tools. Además, con unos {fmt(data['mean_candidates'], 0)} candidatos por decisión, el azar acertaría alrededor de un 5 %.",
      f"El top-3 es del {pct(100 * rank['mlp']['top3'])}.")
    q("¿Qué son los 16 intentos? ¿No es una trampa?",
      f"No: se construyen 16 soluciones válidas muestreando las decisiones según las probabilidades de la red (temperatura 0,15) y se queda la mejor. Baja el sobrecoste de "
      f"{fmt(down['mlp']['gap_mean'], 1)} % a {fmt(down['mlp_x16']['gap_mean'], 1)} % y tarda {fmt(down['mlp_x16']['seconds_mean'], 2)} s, todavía muchísimo menos que OR-Tools.",
      "Es una forma barata de usar tiempo de cálculo extra, parecida a lo que hace una metaheurística.")
    q("¿Qué es el «error acumulado» en imitación y cómo lo afrontáis?",
      "Al imitar, la red solo ve estados que visitó el maestro; al construir sus propias rutas puede llegar a estados que no ha visto y cometer errores que se acumulan. "
      "Lo mitigamos porque las reglas de factibilidad las impone el constructor (nunca sale un plan inválido) y porque muestreamos varios intentos.",
      "La técnica estándar para atacarlo es DAgger (reetiquetar con el maestro los estados que visita la red); es una mejora futura.", risk="medio",
      intent="nivel técnico alto; es una pregunta de profesor que conoce el tema.")
    q("¿Por qué no Transformers, redes de punteros o grafos?",
      "Por coste y datos: entrenarlos exige muchos más escenarios y mucha más computación, y con CPU y plazos de proyecto no era viable. Nuestra red pequeña es rápida, explicable y suficiente para imitar a OR-Tools. "
      "Son la mejora natural a medio plazo.")
    q("¿Podéis explicar qué variables pesan más?",
      "Las 17 variables son interpretables (distancia, desvío, ocupación, margen de caducidad, densidad…), pero no hemos hecho un análisis formal de importancia.",
      "Se podría hacer con importancia por permutación o comparando la red con modelos de árboles.", risk="medio")
    q("¿Cuánto tarda en entrenarse y se puede reentrenar?",
      f"Etiquetar con OR-Tools lleva unos {fmt(data['labelling_seconds'] / 60, 0)} minutos y entrenar la red elegida unos {fmt(selected['seconds'] / 60, 0)} minutos en CPU. "
      "Hay un script (train_models.py) que repite todo el proceso y regenera pesos e informe.")

    # ------------------------------------------------------------ 6
    d.h1("6. Preguntas sobre la comparación y los resultados")
    d.h2("¿Qué porcentaje de acierto tiene nuestra IA?")
    d.p("Es la pregunta estrella. Hay **dos** formas de medir el acierto y hay que dar las dos, porque una sola engaña:")
    names = [("mlp", "Red neuronal propia"), ("random_forest", "Random Forest"), ("logistic_regression", "Regresión logística"), ("nearest", "Vecino más próximo")]
    d.table(["Modelo", "Acierto top-1", "Acierto top-3", "MRR", "Sobrecoste del plan vs OR-Tools"],
            [[n, pct(100 * rank[k]["top1"]), pct(100 * rank[k]["top3"]) if "top3" in rank[k] else "-", fmt(rank[k]["mrr"], 2) if "mrr" in rank[k] else "-", sg(down[k]["gap_mean"]) + " %"] for k, n in names]
            + [["Red neuronal con 16 intentos", "-", "-", "-", sg(down["mlp_x16"]["gap_mean"]) + " %"],
               ["Red neuronal versión 1 (mismo test)", pct(100 * rank["mlp_v1"]["top1"]), pct(100 * rank["mlp_v1"]["top3"]), fmt(rank["mlp_v1"]["mrr"], 2), sg(down["mlp_v1"]["gap_mean"]) + " %"]],
            widths=[4.6, 2.6, 2.6, 2.0, 4.8], caption=f"Acierto medido sobre {fmt(rank['mlp']['decisions'])} decisiones de prueba y {n_inst} escenarios completos nuevos.")
    d.bullets([
        f"**Acierto de decisión (top-1): {pct(100 * rank['mlp']['top1'])}.** En cada paso, la red elige el mismo pedido que OR-Tools. Con unos {fmt(data['mean_candidates'], 0)} candidatos por paso, adivinar daría cerca de un 5 %. Es el mejor de los cuatro modelos.",
        f"**Top-3: {pct(100 * rank['mlp']['top3'])}.** La elección de OR-Tools está entre las tres primeras de la red. **MRR {fmt(rank['mlp']['mrr'], 2)}**: cuanto más cerca de 1, más arriba de la lista suele quedar la elección correcta (1 = siempre la primera).",
        f"**Calidad del plan completo: queda a un {fmt(down['mlp']['gap_mean'], 1)} % de coste de OR-Tools** ({fmt(down['mlp_x16']['gap_mean'], 1)} % con 16 intentos), y el {pct(100 * down['mlp']['valid_share'], 0)} de los planes son válidos. Es la métrica que de verdad importa.",
    ])
    d.callout("Cómo decirlo", f"«Acierta la misma decisión que OR-Tools en el {pct(100 * rank['mlp']['top1'])} de los pasos, y en el {pct(100 * rank['mlp']['top3'], 0)} está entre sus tres primeras. "
              f"Lo que importa es el plan completo: con 16 intentos cuesta solo un {fmt(down['mlp_x16']['gap_mean'], 1)} % más que el de OR-Tools ({fmt(down['mlp']['gap_mean'], 1)} % con una sola pasada). "
              f"Respecto a la primera versión de la red, el acierto subió del {pct(100 * rank['mlp_v1']['top1'], 0)} al {pct(100 * rank['mlp']['top1'], 0)}.»")
    d.callout("Ojo con la palabra «accuracy»", f"No digáis «nuestra IA tiene un 97 % de precisión». El {fmt(down['mlp']['gap_mean'], 1)} % (o el {fmt(down['mlp_x16']['gap_mean'], 1)} %) es **sobrecoste**, no acierto, y mezclarlos se nota. "
              f"Tampoco digáis que «el {pct(100 - 100 * rank['mlp']['top1'])} restante son errores sin más»: muchas veces hay varias decisiones igual de buenas y OR-Tools elige solo una (ver " + ref("acierto top-1 es de") + "). "
              "Y recordad que el acierto se mide frente a OR-Tools, no frente a la solución óptima, que no conocemos.")
    q("¿Cómo comparáis los modelos?",
      f"En dos niveles. Primero, si elige lo mismo que OR-Tools (acierto top-1, top-3 y MRR en {fmt(rank['mlp']['decisions'])} decisiones de prueba). Segundo, y más importante, el **coste del plan completo** frente a OR-Tools "
      f"en {n_inst} escenarios nuevos, además del tiempo y de que las soluciones sean válidas.")
    q("¿La mejora de la red frente al vecino más próximo es significativa?",
      f"Con 16 intentos, sí es consistente: gana en {w_x16} de {n_inst} escenarios con {fmt(abs(d_x16), 2)} puntos de media (error estándar {fmt(se_x16, 2)}). Con una sola pasada, en flota mixta, "
      f"no lo supera de forma clara: la diferencia es {sg(d_nn)} puntos (error estándar {fmt(se_nn, 2)}) y gana en {w_nn} de {n_inst}.",
      "No hemos aplicado un contraste estadístico formal y son solo 40 escenarios. Lo prudente es decir «mejor de forma consistente con 16 intentos», no «significativamente mejor».",
      "No exagerar. Si insisten, ofrecer ampliar la evaluación como mejora y recordar que el modo Automático elige siempre el plan más barato de los tres motores.", risk="alto")
    q("¿La red le gana a OR-Tools?",
      f"En media no ({sg(down['mlp']['gap_mean'])} %, {sg(down['mlp_x16']['gap_mean'])} % con 16 intentos). En algunos escenarios sí: con 16 intentos fue más barata que OR-Tools con 10 s en {ties} de {n_inst}.")
    q("¿Por qué la regresión logística es la peor?",
      f"Porque es un modelo lineal y la decisión depende de combinaciones de distancia, capacidad y caducidad que no es lineal. Queda a {sg(down['logistic_regression']['gap_mean'])} % de OR-Tools, peor incluso que el vecino más próximo.")
    q("¿Por qué Random Forest y no gradient boosting o SVM?",
      f"El Random Forest es de los contenidos de clase y era un buen candidato: bueno con variables mezcladas y poco ajuste. Queda a {sg(down['random_forest']['gap_mean'])} % y es más lento paso a paso. "
      "No hemos probado boosting ni SVM; lo dejamos como ampliación.", risk="medio")
    q("¿Cuánto ahorra el sistema?",
      f"Frente a un camión por pedido, con 100 pedidos el coste baja de {fmt(s100['cost'])} € a {fmt(o100['cost'])} €. "
      f"El grueso del ahorro viene de agrupar entregas; la optimización fina (OR-Tools frente al vecino más próximo) aporta alrededor de un {fmt(100 * (1 - o500['cost'] / q500['cost']), 1)} % con 500 pedidos.",
      careful="«Un camión por pedido» es una referencia sencilla; por eso comparamos también con el vecino más próximo y con OR-Tools.", risk="medio")
    q("¿Cuántos camiones y qué inversión hacen falta con 500 pedidos?",
      f"Con OR-Tools, {o500['fleet']} camiones y una inversión estimada de {fmt(o500['investment'])} €, con esperas elegidas por el modelo.",
      "La inversión usa un precio de 95.000 € por camión (+25 % frigorífico) que es un supuesto configurable, no un dato real.", risk="medio")
    q("¿Por qué OR-Tools necesita más camiones que el vecino más próximo si es mejor?",
      f"Porque minimiza kilómetros y viajes, no la flota. Con 500 pedidos OR-Tools necesita {o500['fleet']} camiones frente a {q500['fleet']}, pero su coste de transporte es menor "
      f"({fmt(o500['cost'])} € frente a {fmt(q500['cost'])} €).",
      "Si la prioridad fuese la inversión, bastaría con cambiar el objetivo para penalizar la flota; el modo Automático ya compara planes completos.", risk="alto")
    q("¿Qué pasa si el cliente exige más frescura?",
      f"Cuesta más y hacen falta más camiones. Con 100 pedidos y OR-Tools, exigir el 20 % de vida útil sube el coste de {fmt(fresh[1.0]['cost'])} € a {fmt(fresh[0.2]['cost'])} € "
      f"y la flota de {fresh[1.0]['fleet']} a {fresh[0.2]['fleet']} camiones.")
    q("¿Cuánto cuesta capacidad y cómo afecta al número de viajes?",
      f"Más capacidad reduce los viajes con rendimientos decrecientes: con 100 pedidos, de {next(r for r in BENCH['capacity'] if r['capacity'] == 12000)['trips']} viajes con 12.000 unidades a "
      f"{next(r for r in BENCH['capacity'] if r['capacity'] == 24000)['trips']} con 24.000 y {next(r for r in BENCH['capacity'] if r['capacity'] == 40000)['trips']} con 40.000.")

    # ------------------------------------------------------------ 7
    d.h1("7. Preguntas sobre la logística y las hipótesis del modelo")
    q("¿Por qué los camiones pueden esperar hasta 96 horas? ¿Es realista?",
      "Esperar no cuesta kilómetros y permite reutilizar el camión en otro viaje, lo que reduce la flota. La espera nunca pasa la fecha límite de caducidad: el producto llega siempre antes de caducar. "
      "El modelo elige la espera más corta que da la flota más barata.",
      "Asumimos que el producto ya fabricado se conserva en planta. La contrapartida es que llega con menos vida útil (se muestra como «vida útil consumida»); "
      "si el cliente exige más frescura, la fecha límite se adelanta y las esperas posibles disminuyen solas.",
      "Es una pregunta fácil de plantear: tener preparado el argumento de «sin pasar la caducidad» y «sale gratis».", risk="alto")
    q("¿Cómo gestionáis las jornadas y los descansos de los conductores?",
      "No los modelamos de forma explícita. Planificamos con una velocidad media de 60 km/h que incluye tráfico y descansos, y con 45 minutos de descarga por parada. "
      "Es una limitación: una ruta de 2.000 km en 1 día y 21 horas supone relevos o descansos que no desglosamos.",
      "La mejora sería añadir la normativa de tiempos de conducción como restricción (límite diario de conducción y pausas obligatorias).", risk="alto",
      careful="No decir que están incluidos «en el modelo». Decir «están absorbidos en la velocidad media de planificación».")
    q("¿De dónde sale el recargo del 25 % del frigorífico?",
      "Es un supuesto de modelado configurable (+25 % de coste por kilómetro y de precio del camión). Representa el mayor consumo y coste del equipo de frío; no es un dato real del cliente.", risk="medio")
    q("¿De dónde sale el coste por kilómetro? ¿Es en tiempo real?",
      "Se calcula como 0,67 + 0,32 × el precio del gasóleo: 0,67 € por kilómetro de costes no ligados al combustible y 0,32 litros por kilómetro de consumo. "
      "El precio se consulta a la API del Ministerio para la Transición Ecológica.",
      "Durante nuestras pruebas esa API devolvió error 503, así que no hemos podido verificar el precio en vivo; el sistema usa un precio de referencia (1,50 €/l) y lo indica en pantalla. "
      "El lector del formato está probado con una respuesta simulada.", risk="alto",
      careful="Es lo que mejor se defiende con honestidad: «está implementado y probado con datos simulados; la API no respondía».")
    q("¿Por qué Haversine × 1,25 en lugar de distancias reales?",
      "El servidor público de rutas no admite matrices de 500 puntos y pedir cada par sería inviable. Optimizamos con distancias en línea recta × 1,25 (factor típico de carretera) y dibujamos y simulamos con la carretera real.",
      "La consecuencia es que los kilómetros del plan son estimaciones y pueden diferir algo de los del mapa. Con un servidor OSRM propio se optimizaría con la matriz real.", risk="medio")
    q("¿La capacidad en «unidades» es realista?",
      "Es un supuesto: contamos unidades de producto y todas ocupan lo mismo (24.000 por camión, repartidas en compartimentos). Una versión real usaría peso, volumen y palés.", risk="medio")
    q("¿Tráfico, ventanas horarias de clientes y restricciones de vehículos pesados?",
      "Están fuera del alcance. OSRM usa un perfil de coche y aplicamos nosotros el límite de 90 km/h en autovía y 80 km/h en convencional. Se citan como mejoras futuras.")
    q("¿Cómo se decide qué camiones son frigoríficos?",
      "Cada viaje con producto refrigerado o congelado va en un camión frigorífico (tres compartimentos) y cada viaje solo de producto ambiente va en uno convencional, que no paga el recargo. "
      "Los dos tipos se asignan por separado.")
    q("¿Cómo se reparten los compartimentos del camión frigorífico?",
      "Según la mezcla de los pedidos que sí necesitan frío, en pasos del 10 %. Con la base actual sale 20 % ambiente, 70 % refrigerado y 10 % congelado.")
    q("¿Qué pasa con un pedido que no se puede servir?",
      "Se rechaza antes de planificar y se muestra un aviso con el motivo: no cabe en un camión, caduca antes de fabricarse o no llega a tiempo desde la planta.")
    q("¿Qué diferencia hay entre coste de transporte e inversión?",
      "El coste de transporte es lo que cuesta hacer los viajes (kilómetros por coste por km). La inversión es lo que cuesta comprar la flota, una sola vez. Aparecen separados en pantalla.")

    # ------------------------------------------------------------ 8
    d.h1("8. Preguntas sobre la aplicación, la arquitectura y las pruebas")
    q("¿Qué tecnologías habéis usado y por qué?",
      "Python con FastAPI y Pydantic para la API, SQLite para los datos, OR-Tools, NumPy en producción y PyTorch para entrenar, y un frontend en JavaScript sin frameworks con MapLibre GL. "
      "Se buscó simplicidad y que se ejecute con un solo comando.")
    q("¿Por qué entrenáis con PyTorch pero ejecutáis con NumPy?",
      "Para que la aplicación no dependa de PyTorch en producción: la red es pequeña y la inferencia con NumPy es muy rápida. Los pesos se exportan a un fichero .npz.")
    q("¿Cómo sabéis que funciona? ¿Qué pruebas tenéis?",
      f"{n_tests} pruebas automáticas con una cobertura del {fmt(coverage, 1)} %, en tres niveles: unitarias (distancias, ventanas de tiempo, flota), de integración (API completa, base de datos, importación de pedidos) "
      "y de aceptación (cada pedido en un único vehículo y a tiempo, capacidades por compartimento respetadas, escenario de 500 pedidos). Además, cada plan se valida al generarlo.",
      "Limitación: no hay pruebas automáticas del frontend en JavaScript; lo hemos verificado con navegadores automatizados y capturas.", risk="medio")
    q("¿Qué pasa si el servicio de carreteras (OSRM) falla o no hay internet?",
      "El plan no depende de él: se calcula con las distancias propias. Si falla, las rutas quedan como líneas rectas y se avisa. Las carreteras ya pedidas quedan en una caché local en SQLite.",
      careful="El mapa de fondo y las carreteras necesitan internet: en la demo, comprobarlo antes.")
    q("¿Escala a miles de pedidos?",
      f"Hemos llegado a 500, que es el tamaño del enunciado, con OR-Tools en {fmt(o500['seconds'], 0)} s y la red con 16 intentos en {fmt(n500['seconds'], 0)} s. Más allá habría que dividir por regiones y usar un servidor de rutas propio.")
    q("¿Cómo validáis las entradas y qué seguridad tiene?",
      "Pydantic valida rangos y tipos en la API, y el CSV se valida línea a línea con mensajes de error. Es un prototipo local sin autenticación.", risk="medio")
    q("¿Cómo se ejecuta y se reproduce?",
      "Con `python run.py`. Los scripts reproducen la base de datos, el entrenamiento, el benchmark y los gráficos, con semillas fijas, y el README lo explica paso a paso. No se ha desplegado en la nube.")
    q("¿Cómo os habéis repartido el trabajo?",
      "[Completad aquí con vuestros nombres: datos y base, optimización, red neuronal, frontend y documentación, pruebas.]",
      careful="Poned de acuerdo la respuesta antes: cada uno debe poder explicar al menos las partes de los demás.")

    # ------------------------------------------------------------ 9
    d.h1("9. Preguntas de opinión y de futuro")
    q("¿Qué haríais con más tiempo?",
      "En este orden: (1) reentrenar la red con escenarios mixtos y más variados, (2) servidor OSRM propio para optimizar con la matriz real, (3) restricciones de jornada de conducción, "
      "(4) peso y volumen en lugar de unidades, (5) entregas divididas, (6) análisis de importancia de variables y comparación con boosting y redes de grafos.")
    q("¿Lo pondríais en producción?",
      "Como asistente de planificación sí, con revisión humana. Antes faltaría validar los supuestos con datos reales del cliente (costes, tiempos de descarga, flota real), un servidor de rutas propio y pruebas con pedidos reales.")
    q("¿Cuál ha sido la mayor dificultad?",
      "Tres: que la fórmula literal de caducidad dejaba todo inviable y hubo que decidir una interpretación y medirla; hacer que la red cumpla siempre capacidad y caducidad, para lo que separamos "
      "el constructor de rutas (reglas) de la red (puntuaciones); y que la flota dependa de las esperas, lo que cambió el resultado de forma drástica.")
    q("¿Qué habéis aplicado de lo visto en clase?",
      "Redes neuronales (neurona, ReLU, softmax, entropía cruzada, retropropagación y descenso del gradiente), regresión logística, Random Forest con criterio de Gini y las métricas de clasificación. "
      "La regresión lineal y las redes convolucionales o recurrentes no encajaban con este problema.")
    q("Si empezarais de nuevo, ¿qué cambiaríais?",
      "Definiríamos antes la clase térmica con el cliente, mediríamos el objetivo de flota directamente en OR-Tools y generaríamos escenarios de entrenamiento mixtos desde el principio.")

    # ------------------------------------------------------------ 10
    d.h1("10. Trampas de la demo y cómo evitarlas")
    d.table(["Situación", "Qué puede pasar", "Qué hacer"], [
        ["500 pedidos y tiempo de OR-Tools muy bajo", "El modo Automático elige «Vecino más próximo»", "Dar más tiempo a OR-Tools o usar 100 pedidos"],
        ["Carreteras reales", "El contador «Calles reales n/N» tarda (el servidor público limita las peticiones)", "Esperar o seguir hablando; mientras tanto se ven líneas finas y la simulación funciona"],
        ["Navegador con caché antigua", "Etiquetas que no se actualizan o botones ausentes", "Recarga forzada con Ctrl+F5 antes de empezar"],
        ["Puerto 8000 ocupado", "Error al arrancar el servidor", "Cerrar instancias previas de run.py"],
        ["Sin internet", "No carga el mapa de fondo ni las carreteras", "Probar la conexión antes; tener las capturas del manual como plan B"],
        ["Precio del gasóleo", "Se muestra el precio de referencia, no el real", "Contarlo de antemano: la API del Ministerio no respondía en las pruebas"],
        ["Fórmula literal activada", "Casi ningún pedido es servible", "Es una demostración; apagarla después"],
        ["Simulación a alta velocidad", "Los camiones parecen saltar", "Usar 1 h/s para seguirlos"],
        ["Subir un CSV grande", "Tarda en validar y en cargar las carreteras", "Usar el de 500 pedidos solo si hay tiempo"],
    ], widths=[4.4, 6.0, 6.2], caption="Lista de comprobación antes y durante la demo.", font=8.6)
    d.callout("Antes de entrar", "Arrancad el servidor, abrid la página, recargad con Ctrl+F5, calculad una vez con 100 pedidos para que las carreteras queden en caché "
              "y comprobad que la simulación funciona. Así la demo en directo va casi instantánea.")

    # ------------------------------------------------------------ 11
    d.h1("11. Frases que no hay que decir")
    d.table(["En vez de decir...", "Decid...", "Por qué"], [
        ["«Nuestra IA es mejor que OR-Tools»", "«Imita a OR-Tools con un sobrecoste pequeño y responde cientos de veces más rápido»", "No es cierto en media y se puede comprobar"],
        ["«Flota óptima»", "«Flota mínima necesaria para el plan calculado»", "No lo hemos demostrado"],
        ["«Solución óptima»", "«Buena solución» o «cercana a la de OR-Tools»", "Son heurísticas"],
        ["«Datos reales»", "«Datos de la base entregada, ampliados con pedidos generados con sus mismas reglas»", "367 de 500 pedidos son nuestros"],
        ["«El enunciado está mal»", "«La fórmula literal deja 100 de 100 pedidos inviables, por eso usamos la lectura justo a tiempo, y la literal sigue disponible»", "Evita una discusión y enseña la medición"],
        ["«Los conductores están incluidos»", "«Están absorbidos en la velocidad media de planificación»", "No hay modelo de jornadas"],
        ["«El precio del gasóleo es en tiempo real»", "«Se consulta a la API del Ministerio; si no responde, usa un precio de referencia»", "La API fallaba en nuestras pruebas"],
        ["«La red ya sabe flotas mixtas»", "«Las reglas las impone el constructor; reentrenar con escenarios mixtos es la mejora»", "Se entrenó sin flota mixta"],
        ["«Funciona con cualquier base de datos»", "«Funciona con cualquier mezcla de productos conocidos»", "Una familia nueva exige clasificarla"],
        ["«No sabemos»", "«No lo hemos medido; lo dejamos como trabajo futuro»", "Suena a criterio, no a ignorancia"],
    ], widths=[4.6, 7.4, 4.6], caption="Frases peligrosas y sus alternativas.", font=8.6)

    # ------------------------------------------------------------ 12
    d.h1("12. Simulacro: 15 preguntas relámpago")
    d.p("Para practicar en voz alta. Cada respuesta debe caber en 20 segundos.")
    quick = [
        ("¿Qué hace la aplicación?", "Decide qué camión lleva qué pedido, por qué carreteras y cuándo sale, con la flota mínima y sin que caduque nada."),
        ("¿OR-Tools o IA propia?", "Las dos: OR-Tools como referencia de calidad y una red neuronal propia por imitación para responder rápido."),
        ("¿Cómo aprende la red?", "Copiando a OR-Tools: mide su error y ajusta sus pesos con retropropagación y Adam."),
        ("¿Qué mira para decidir?", "17 variables de cada candidato: distancia, desvío, ocupación, margen de caducidad y densidad de pedidos cercanos."),
        ("¿Cuánto se parece a OR-Tools?", f"Queda a un {fmt(down['mlp']['gap_mean'], 1)} % de coste ({fmt(down['mlp_x16']['gap_mean'], 1)} % con 16 intentos)."),
        ("¿Es lo mejor posible?", "No, OR-Tools sigue siendo mejor en media, pero la red es mucho más rápida."),
        ("¿Y si cambia la base de datos?", "Se regenera con un script o se suben pedidos por CSV; el sistema se adapta a cualquier mezcla de productos conocidos."),
        ("¿Cómo se decide el frío?", "Cada viaje con producto refrigerado o congelado va en frigorífico; el resto en convencional."),
        ("¿Y las esperas?", "Las decide el modelo: espera lo justo para reutilizar camiones sin pasar la caducidad."),
        ("¿Y el coste?", "Kilómetros por coste por km, que sale del precio del gasóleo, más un 25 % en frigoríficos."),
        ("¿Qué es un viaje y qué es un camión?", "Un viaje es una ruta de ida y vuelta a la planta; un mismo camión puede hacer varios viajes."),
        ("¿Por qué Haversine?", "Porque el servidor público de carreteras no admite matrices grandes; el trazado real se dibuja aparte."),
        ("¿Cómo lo habéis probado?", f"{n_tests} pruebas automáticas, {fmt(coverage, 0)} % de cobertura y validación de cada plan."),
        ("¿Qué limitación es la mayor?", "Que la red se entrenó con datos sintéticos y sin flota mixta; reentrenar es el siguiente paso."),
        ("¿Qué mejoraríais?", "Reentrenar con escenarios mixtos, servidor de rutas propio y jornadas de conducción."),
    ]
    d.table(["Pregunta", "Respuesta de 20 segundos"], [[a, b] for a, b in quick], widths=[5.0, 11.6], font=8.8)

    # ------------------------------------------------------------ 13
    d.h1("13. Reparto de respuestas y protocolo de grupo")
    d.table(["Tema", "Responde", "Si no puede, deriva a"], [
        ["Problema, enunciado, datos", "[Persona A]", "[Persona B]"],
        ["Motores, red neuronal y entrenamiento", "[Persona B]", "[Persona C]"],
        ["Comparación y resultados", "[Persona B]", "[Persona A]"],
        ["Logística, costes y supuestos", "[Persona C]", "[Persona A]"],
        ["App, arquitectura y pruebas", "[Persona C]", "[Persona B]"],
        ["Mejoras y opinión", "Quien tenga la palabra", "Cualquiera completa"],
    ], widths=[6.6, 4.6, 5.4], caption="Plantilla de reparto (rellenad los nombres).")
    d.bullets([
        "Quien no responde **mira al compañero** y no interrumpe; si ve un error grave, lo corrige al final con «si me permiten una precisión…».",
        "Si hay una pregunta que nadie domina: «lo comprobamos y lo añadimos a la memoria». Es mejor que improvisar.",
        "Acordad **una única voz** para las preguntas de enunciado y de datos: son las que más se contradicen entre compañeros.",
    ])

    # ------------------------------------------------------------ 14
    d.h1("14. Chuleta de números para las preguntas")
    d.table(["Dato", "Valor"], [
        ["Base de datos", "500 pedidos (133 originales + 367 generados) · 10.000 productos · 1.547 destinos · 47 provincias"],
        ["Fórmula literal", f"{BENCH['literal']['rejected']} de {BENCH['literal']['total']} pedidos inviables"],
        ["Red neuronal", f"17 entradas → {hidden} → 1 · {fmt(selected['parameters'])} pesos · ReLU · Adam · pérdida de entropía cruzada"],
        ["Entrenamiento", f"{data['scenarios']} escenarios sintéticos · {fmt(data['train_decisions'] + data['val_decisions'] + data['test_decisions'])} decisiones · partición {data['train_scenarios']}/{data['val_scenarios']}/{data['test_scenarios']} por escenario"],
        ["Acierto top-1", f"Red {pct(100 * rank['mlp']['top1'])} · Random Forest {pct(100 * rank['random_forest']['top1'])} · Logística {pct(100 * rank['logistic_regression']['top1'])} · Vecino {pct(100 * rank['nearest']['top1'])}"],
        ["Sobrecoste vs OR-Tools", f"Red {sg(down['mlp']['gap_mean'])} % · Red ×16 {sg(down['mlp_x16']['gap_mean'])} % · Vecino {sg(down['nearest']['gap_mean'])} % · RF {sg(down['random_forest']['gap_mean'])} % · Logística {sg(down['logistic_regression']['gap_mean'])} %"],
        ["Red frente a vecino más próximo", f"Una pasada: {sg(d_nn)} puntos (gana en {w_nn} de {n_inst}). Con 16 intentos: {sg(d_x16)} puntos (gana en {w_x16} de {n_inst})"],
        ["Versión 1 de la red (mismo test)", f"top-1 {pct(100 * rank['mlp_v1']['top1'])} · top-3 {pct(100 * rank['mlp_v1']['top3'])} · sobrecoste {sg(down['mlp_v1']['gap_mean'])} % ({sg(down['mlp_v1_x16']['gap_mean'])} % con 16 intentos)"],
        ["Red frente a Random Forest", f"Una pasada: {sg(d_rf)} puntos (gana en {w_rf} de {n_inst})"],
        ["Red ×16 mejor que OR-Tools", f"En {ties} de {n_inst} escenarios"],
        ["Tiempos", f"Red {fmt(down['mlp']['seconds_mean'], 2)} s · ×16 {fmt(down['mlp_x16']['seconds_mean'], 2)} s · OR-Tools {fmt(down['ortools']['seconds_mean'], 0)} s (60–120 pedidos); con 500 pedidos: OR-Tools {fmt(o500['seconds'], 0)} s, red ×16 {fmt(n500['seconds'], 0)} s"],
        ["500 pedidos (OR-Tools)", f"{o500['trips']} viajes · {o500['fleet']} camiones · {fmt(o500['cost'])} € de transporte · {fmt(o500['investment'])} € de inversión"],
        ["100 pedidos (OR-Tools)", f"{o100['trips']} viajes · {o100['fleet']} camiones · {fmt(o100['cost'])} € frente a {fmt(s100['cost'])} € de un camión por pedido"],
        ["Costes del modelo", "Coste por km = 0,67 + 0,32 × precio del gasóleo · frigorífico +25 % · camión 95.000 € · 24.000 unidades · 60 km/h de planificación"],
        ["Velocidades máximas", "90 km/h autovía y autopista · 80 km/h carretera convencional"],
        ["Pruebas", f"{n_tests} pruebas · cobertura {fmt(coverage, 1)} %"],
    ], widths=[4.6, 12.0], caption="Todos los números que se pueden citar.", font=8.6)

    d.save(ROOT / "docs" / "Preguntas_Defensa.docx")
    print("preguntas written", counter["n"], "preguntas")
    return asked


if __name__ == "__main__":
    PREVIOUS[:] = build()
    build()
