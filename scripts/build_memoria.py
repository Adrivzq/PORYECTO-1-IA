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

FIG, SHOT = ROOT / "docs" / "figures", ROOT / "docs" / "screenshots"
REPORT = json.loads((ROOT / "models" / "training_report.json").read_text(encoding="utf-8"))
BENCH = json.loads((ROOT / "docs" / "benchmark.json").read_text(encoding="utf-8"))
TESTS = json.loads((ROOT / "docs" / "test_results.json").read_text(encoding="utf-8"))
fmt = lambda v, d=0: f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731
pct = lambda v, d=1: f"{fmt(v, d)} %"  # noqa: E731


def bench(n, engine):
    return next(r for r in BENCH["scalability"] if r["orders"] == n and r["engine"] == engine)


def build() -> None:
    d = Doc("Memoria del Proyecto 1", "IA Delivery · Memoria técnica del Proyecto 1 · Máster IA y Big Data")
    orders = load_orders()
    summary = dataset_summary()
    rep_data, rank, down = REPORT["dataset"], REPORT["ranking"], REPORT["downstream"]["summary"]
    selected = next(c for c in REPORT["mlp_configs"] if c["hidden"] == REPORT["selected_hidden"])
    o500, n500, s500, q500 = bench(500, "ortools"), bench(500, "neural"), bench(500, "single"), bench(500, "nearest")

    d.cover("Máster de FP en Inteligencia Artificial y Big Data · Proyecto 1",
            "Plataforma de Distribución de Mercancías Perecederas",
            "Planificador de rutas y flota mínima para IA DELIVERY SL",
            [("Cliente", "IA DELIVERY SL · Mataró (Barcelona)"), ("Ámbito", "España peninsular (47 provincias)"),
             ("Entregable", "Documentación técnica del prototipo"), ("Equipo", "[Nombres de los integrantes del grupo]"),
             ("Versión", "1.0 · diciembre de 2026"), ("Repositorio", "github.com/Adrivzq/PORYECTO-1-IA")])
    d.page_break()
    d.toc()

    # ---------------------------------------------------------------- 1
    d.h1("1. Introducción")
    d.h2("1.1 Contexto del cliente")
    d.p("IA DELIVERY SL fabrica alimentos perecederos a corto plazo en su planta de Mataró y reparte hoy a través de "
        "terceras empresas distribuidoras. Un estudio de costes ha mostrado que esa externalización supone una parte "
        "importante de sus gastos, por lo que la empresa se plantea una **flota propia de titularidad y gestión "
        "internas** y necesita saber, antes de invertir, cuántos vehículos mínimos necesita y qué rutas debe hacer cada uno.")
    d.h2("1.2 Objetivos del prototipo")
    d.bullets([
        "**Calcular las rutas óptimas** de distribución desde Mataró para un conjunto de pedidos simultáneos, "
        "entregando cada pedido completo con un único vehículo y antes de que caduque su producto más perecedero.",
        "**Determinar la flota mínima** de camiones (y la inversión asociada) reutilizando cada camión cuando regresa a la planta.",
        "**Permitir elegir el motor de cálculo**: el optimizador de Google (OR-Tools) o una **inteligencia artificial "
        "propia** basada en redes neuronales, y compararlos con datos.",
        "**Mostrar el resultado como un mapa interactivo** tipo navegador: ruta, paradas, horas de llegada, margen de "
        "caducidad, carga por compartimento refrigerado y simulación de la circulación.",
    ])
    d.h2("1.3 Alcance")
    d.p("El reparto cubre **solo España peninsular**. El enunciado original incluía Andorra y Portugal; en esta versión "
        "se han retirado y la base de datos se ha adaptado (apartado 4.2). Los destinos son centros logísticos de los "
        "clientes, con al menos uno por capital de provincia.")
    d.h2("1.4 Resultado en una frase")
    d.callout("Resumen ejecutivo",
              f"Con los **500 pedidos simultáneos** del enunciado, OR-Tools planifica **{o500['trips']} viajes** con una flota mínima de "
              f"**{o500['fleet']} camiones** y un coste de transporte de **{fmt(o500['cost'])} €**, un "
              f"**{pct(100 * (1 - o500['cost'] / s500['cost']))}** menos que enviar un camión por pedido ({fmt(s500['cost'])} €). "
              f"La red neuronal propia resuelve el mismo escenario en **{fmt(n500['seconds'], 1)} s** frente a "
              f"{fmt(o500['seconds'], 0)} s de OR-Tools, con un sobrecoste del {pct(100 * (n500['cost'] / o500['cost'] - 1))}. "
              f"Todas las entregas llegan a tiempo ({pct(o500['on_time_pct'], 0)}).")
    d.h2("1.5 Entregables y dónde encontrarlos")
    d.table(["Entregable", "Evidencia", "Ubicación"], [
        ["Documentación", "Requisitos funcionales y no funcionales", "Apartado 2"],
        ["", "Casos de uso y escenarios de usuario", "Apartado 3"],
        ["", "Diagramas de arquitectura", "Apartados 4 y 5"],
        ["", "Especificaciones técnicas y de implementación", "Apartados 6 y 7"],
        ["", "Resultados de pruebas unitarias, integración y aceptación", "Apartado 8"],
        ["", "Análisis de rendimiento de resultados", "Apartado 9"],
        ["Código fuente", "Repositorio con funciones comentadas", "GitHub · carpetas src/, web/, scripts/, tests/"],
        ["Vídeo del prototipo", "Casos de uso para elegir la mejor ruta", "Guion en el Anexo A"],
        ["Manual de usuario", "Guía paso a paso con ejemplos", "docs/Manual_Usuario.docx"],
    ], widths=[3.6, 7.2, 5.8], caption="Mapa de entregables.")

    # ---------------------------------------------------------------- 2
    d.h1("2. Análisis de requisitos")
    d.h2("2.1 Supuestos del enunciado y decisiones de modelado")
    d.p("El enunciado fija los datos de entrada y varios supuestos. La tabla recoge cada uno y cómo lo hemos "
        "implementado; las decisiones que el enunciado no cierra se han tomado de forma explícita y son configurables.")
    d.table(["ID", "Supuesto del enunciado", "Decisión en el prototipo"], [
        ["S1", "Camiones de una única capacidad (frigoríficos y convencionales); coste por km y velocidad medios constantes", "Parámetros únicos: 1,15 €/km y 60 km/h (editables en pantalla)"],
        ["S2", "Capacidad = número de productos que caben; todo pesa y ocupa igual", "Capacidad en unidades (24.000 por defecto); con frío se reparte en 3 compartimentos 20/70/10 %"],
        ["S3", "Un conductor por viaje, ida y vuelta", "Cada viaje sale y regresa a Mataró; el camión se reutiliza tras 2 h de descarga y carga"],
        ["S4", "Cada pedido llega con un único vehículo", "Un pedido es indivisible: cada pedido pertenece a exactamente una ruta"],
        ["S5", "Caducidad del pedido = mínimo de las caducidades de sus productos", "Se calcula por pedido sobre todas sus líneas (apartado 2.2)"],
        ["S6", "La fabricación empieza el día siguiente al pedido", "Salida mínima = día del pedido + 1 + mayor tiempo de fabricación de sus líneas, a las 06:00"],
        ["S7", "Distancia en km o coordenadas GPS", "Se usan las coordenadas: distancia Haversine × 1,25 (factor de carretera); el trazado por carretera real, con tiempos y velocidades, se obtiene de OSRM solo para visualizar y simular"],
        ["S8", "~500 pedidos simultáneos, ~100 líneas, máx. 500 uds por línea", "Base de datos con 500 pedidos, media de 107 líneas y cantidades entre 1 y 500"],
        ["S9", "Destinos fijos, al menos uno por capital de provincia", "1.500 centros logísticos + 47 hubs de capital = 1.547 destinos"],
    ], widths=[1.0, 7.0, 8.6], caption="Supuestos del enunciado y su implementación.")
    d.h2("2.2 Hallazgo: la fórmula literal de caducidad deja todos los pedidos inviables")
    d.p("El enunciado define Fecha Caducidad = Fecha Pedido + Tiempo de Fabricación + Días de Caducidad, y la caducidad del pedido "
        "como el mínimo de sus productos. Aplicada literalmente, un pedido solo puede salir cuando **todas** sus líneas están fabricadas "
        "(día del pedido + 1 + el mayor tiempo de fabricación, hasta 15 días), pero su caducidad la marca el producto con menos vida "
        "útil (ensaladas: 7 días). Con ~100 líneas por pedido siempre hay un producto con fabricación de 15 días y otro con 7 de caducidad, "
        "de modo que **el pedido caduca antes de estar listo**. Lo hemos medido sobre la base de datos (apartado 9.6): "
        f"el modo literal rechaza el {pct(100 * BENCH['literal']['rejected'] / BENCH['literal']['total'], 0)} de los pedidos.")
    d.callout("Decisión adoptada: producción just-in-time por línea",
              "La planta programa cada línea para que termine el día de la salida, de modo que la vida útil de cada producto se cuenta desde "
              "esa fecha. Fecha límite = día de salida + caducidad mínima del pedido. Es la interpretación que hace viable el problema y "
              "mantiene la idea del enunciado (el producto que antes caduca manda). La fórmula literal sigue disponible en la aplicación "
              "(interruptor «Fórmula literal del enunciado») para demostrar el efecto.")
    d.h2("2.3 Requisitos funcionales")
    d.table(["ID", "Requisito funcional", "Prioridad", "Verificación"], [
        ["RF01", "Cargar pedidos, productos y destinos desde la base de datos y elegir cuántos pedidos planificar (25–500)", "Alta", "test_database, test_scenario_preview"],
        ["RF02", "Calcular la fecha de salida y la fecha límite de entrega de cada pedido", "Alta", "test_instance (4 pruebas)"],
        ["RF03", "Detectar y listar los pedidos inviables (capacidad, caducidad antes de fabricar, no llega a tiempo)", "Alta", "test_instance, acceptance literal"],
        ["RF04", "Asignar cada pedido a un único camión sin superar la capacidad", "Alta", "test_solvers, acceptance"],
        ["RF05", "Garantizar la llegada antes de la caducidad del producto más perecedero", "Alta", "acceptance (on_time = 100 %)"],
        ["RF06", "Separar la carga en compartimentos ambiente / refrigerado / congelado en camiones frigoríficos", "Alta", "acceptance refrigeración"],
        ["RF07", "Calcular el coste de cada ruta (km × coste/km, con recargo frigorífico)", "Alta", "test_evaluation"],
        ["RF08", "Calcular la flota mínima reutilizando camiones y la inversión estimada", "Alta", "test_evaluation (flota)"],
        ["RF09", "Ofrecer varios motores de cálculo y permitir elegirlo", "Alta", "test_api (plan, compare)"],
        ["RF10", "Entrenar una red neuronal propia y usarla como motor de rutas", "Alta", "test_solvers (neuronal), apartado 7"],
        ["RF11", "Mostrar rutas, paradas, horas de llegada y margen de caducidad en un mapa interactivo", "Alta", "Aceptación manual (capturas)"],
        ["RF12", "Mostrar todas las rutas por carretera real, coloreadas por velocidad de circulación, y simular los camiones sobre ellas", "Alta", "Aceptación manual"],
        ["RF13", "Simular en el tiempo la circulación de los camiones", "Media", "Aceptación manual"],
        ["RF14", "Comparar motores sobre el mismo escenario (coste, flota, tiempo, brecha)", "Media", "test_api (compare)"],
        ["RF15", "Mostrar el informe de entrenamiento y comparación de modelos", "Media", "Aceptación manual"],
        ["RF16", "Configurar flota (capacidad, velocidad, coste/km), frescura exigida; el retraso de las salidas lo decide el modelo", "Media", "test_api (validación)"],
        ["RF17", "Cargar pedidos propios desde un CSV (con plantilla y catálogos) y planificarlos con las mismas reglas", "Alta", "test_api (importación, 4 pruebas)"],
        ["RF18", "Motor automático que prueba todos los motores y devuelve el plan más barato", "Media", "test_api (motor automático)"],
        ["RF20", "Calcular el coste por km automáticamente: costes fijos + consumo × precio del gasóleo (API del Ministerio, con valor de referencia si no responde)", "Media", "test_fuel (4 pruebas)"],
        ["RF19", "Limitar la velocidad de circulación a 90 km/h en autovía/autopista y 80 km/h en carretera convencional", "Alta", "test_roads (topes de velocidad)"],
    ], widths=[1.3, 9.2, 1.7, 4.4], caption="Requisitos funcionales.", font=8.5)
    d.h2("2.4 Requisitos no funcionales")
    d.table(["ID", "Requisito no funcional", "Criterio medible"], [
        ["RNF01", "Rendimiento de la red neuronal", f"500 pedidos en menos de 30 s ({fmt(n500['seconds'], 1)} s medidos)"],
        ["RNF02", "Rendimiento de OR-Tools", "Tiempo máximo configurable (3–120 s); 100 pedidos en 10 s"],
        ["RNF03", "Calidad de la solución", "Brecha de la red neuronal frente a OR-Tools inferior al 5 % con 16 intentos (apartado 7)"],
        ["RNF04", "Fiabilidad", "Toda solución se valida (cobertura única, capacidad, caducidad) antes de mostrarse"],
        ["RNF05", "Usabilidad", "Escenario → resultado en 2 acciones; interfaz minimalista con tema claro y oscuro"],
        ["RNF06", "Portabilidad", "Instalación con pip; base SQLite sin servidor; la app no requiere PyTorch"],
        ["RNF07", "Mantenibilidad", "Módulos separados (datos, instancia, motores, API); código comentado en inglés; pruebas automáticas"],
        ["RNF08", "Reproducibilidad", "Semillas fijas; scripts para regenerar BD, entrenamiento, benchmark y figuras"],
        ["RNF09", "Seguridad", "Validación de entradas con Pydantic; sin datos personales; solo se envían coordenadas ficticias a OSRM"],
        ["RNF10", "Compatibilidad", "Navegadores con WebGL; adaptable a pantallas estrechas"],
    ], widths=[1.4, 5.8, 9.4], caption="Requisitos no funcionales.", font=8.5)
    d.h2("2.5 Fuera de alcance")
    d.bullets(["Andorra, Portugal e islas (retirados del enunciado).", "Tráfico en tiempo real, peajes y normativa detallada de tiempos de conducción: la velocidad media ya incluye descansos.",
               "Pedidos que llegan de forma continua: el prototipo planifica un lote de pedidos simultáneos."])

    # ---------------------------------------------------------------- 3
    d.h1("3. Casos de uso y escenarios de usuario")
    d.figure(FIG / "casos_uso.png", "Diagrama de casos de uso.", 14.5)
    d.table(["ID", "Caso de uso", "Actor", "Resultado"], [
        ["CU1", "Configurar escenario", "Planificador", "Pedidos, flota y reglas de caducidad definidos"],
        ["CU2", "Calcular rutas", "Planificador", "Rutas, KPIs y flota mínima sobre el mapa"],
        ["CU3", "Elegir motor OR-Tools / red neuronal", "Planificador", "Mismo escenario resuelto con el motor elegido"],
        ["CU4", "Consultar ruta y entregas", "Planificador, Responsable de flota", "Paradas, horas, margen de caducidad y carga"],
        ["CU5", "Ver flota mínima e inversión", "Responsable de flota", "Diagrama de Gantt de camiones e inversión"],
        ["CU6", "Simular la circulación", "Planificador", "Camiones moviéndose sobre el mapa en el tiempo"],
        ["CU7", "Comparar motores", "Planificador, Responsable de flota", "Tabla de coste, flota, tiempo y brecha"],
        ["CU8", "Consultar el informe del modelo IA", "Responsable de flota, Equipo de datos", "Métricas y curvas del entrenamiento"],
        ["CU9", "Reentrenar la red", "Equipo de datos", "Nuevos pesos e informe (script de entrenamiento)"],
    ], widths=[1.2, 5.2, 4.6, 5.6], caption="Casos de uso.")
    d.h2("3.1 Especificación de los casos principales")
    for title, rows in [
        ("CU2 · Calcular rutas", [
            ("Precondición", "Base de datos disponible y escenario configurado (CU1)."),
            ("Flujo principal", "1) El usuario pulsa «Calcular rutas». 2) El sistema construye el problema (fechas, distancias, compartimentos) y descarta pedidos inviables. "
                                "3) Ejecuta el motor elegido. 4) Valida la solución. 5) Asigna viajes a camiones. 6) Devuelve KPIs y rutas y el mapa las dibuja."),
            ("Flujos alternativos", "A1) Hay pedidos inviables: se listan con su motivo y el resto se planifica. A2) El motor neuronal no está entrenado: la opción aparece desactivada. "
                                    "A3) OR-Tools no encuentra solución: se usa el constructor de rutas como respaldo."),
            ("Postcondición", "Cada pedido servible pertenece a una ruta; capacidad y caducidad verificadas."),
        ]),
        ("CU3 · Elegir motor", [
            ("Precondición", "Pantalla de escenario abierta."),
            ("Flujo principal", "1) El usuario selecciona la tarjeta «Google OR-Tools» o «Red neuronal propia». 2) Ajusta el tiempo máximo (OR-Tools) o los intentos (red). 3) Calcula."),
            ("Flujos alternativos", "En «Opciones avanzadas» puede elegir el vecino más próximo o «un camión por pedido» como referencia."),
            ("Postcondición", "El resultado indica qué motor lo calculó y en cuánto tiempo."),
        ]),
        ("CU5 · Ver flota mínima", [
            ("Precondición", "Rutas calculadas."),
            ("Flujo principal", "1) El usuario pulsa «Flota». 2) Se abre el diagrama de Gantt con una fila por camión y una barra por viaje. 3) Al pulsar una barra se resalta su ruta."),
            ("Postcondición", "El usuario conoce el número de camiones, el pico de camiones simultáneos y la inversión estimada."),
        ]),
    ]:
        d.h3(title)
        d.table(["Campo", "Descripción"], [list(r) for r in rows], widths=[3.2, 13.4], font=8.8)
    d.h2("3.2 Escenarios de usuario")
    scenarios = [
        ("E1 · Planificación diaria con OR-Tools", "Marta (planificadora) carga los 100 pedidos del día, deja la flota frigorífica activada y calcula con OR-Tools. "
         "Obtiene 31 rutas, revisa las de mayor distancia y comprueba que todos los pedidos llegan con margen de caducidad.", "02_resultados.png"),
        ("E2 · Respuesta rápida con la red neuronal", "Un cliente pide cambiar 250 pedidos a media mañana. Carlos selecciona la red neuronal y obtiene un plan "
         "en menos de un segundo; después lanza OR-Tools para confirmar que la diferencia de coste es mínima.", "09_red_neuronal.png"),
        ("E3 · ¿Cuántos camiones compramos?", "La directora de operaciones abre el diagrama de flota con 500 pedidos y comprueba el pico de camiones simultáneos y la inversión; "
         "el modelo ya ha elegido cuánto pueden esperar los camiones en la planta (sin pasar la caducidad) para reutilizarlos, y el diagrama muestra el ahorro.", "04_flota_gantt.png"),
        ("E4 · Clientes muy exigentes con la frescura", "Una cadena de supermercados exige recibir con al menos el 80 % de vida útil. El planificador baja la exigencia "
         "de frescura al 20 % del margen y observa el aumento de coste y de flota.", "10_frescura_estricta.png"),
        ("E5 · Sin frío", "Para estimar el coste del frío se desactivan los camiones frigoríficos y se compara con la flota de tres compartimentos.", "11_flota_convencional.png"),
    ]
    for title, text, shot in scenarios:
        d.h3(title)
        d.p(text)
        d.figure(SHOT / shot, f"Pantalla del escenario: {title.split('·')[1].strip()}.", 14.5)

    # ---------------------------------------------------------------- 4
    d.h1("4. Datos")
    d.h2("4.1 Modelo de datos")
    d.figure(FIG / "modelo_datos.png", "Modelo entidad-relación de la base de datos SQLite.", 14.5)
    d.table(["Tabla", "Contenido", "Registros"], [
        ["Provincias", "47 provincias peninsulares con su capital y coordenadas", fmt(summary["provinces"])],
        ["Clientes", "Distribuidores clientes de IA Delivery", "500"],
        ["Destinos", "Centros logísticos con coordenadas GPS; EsCapital marca los hubs", fmt(summary["destinations"])],
        ["Productos", "Precio, tiempo de fabricación, caducidad, familia y clase térmica", fmt(summary["products"])],
        ["Pedidos", "Fecha, cliente y destino", fmt(summary["orders"])],
        ["LineasPedido", "Producto y cantidad de cada línea", fmt(summary["lines"])],
        ["Depositos", "Planta de Mataró (origen de todas las rutas)", "1"],
    ], widths=[3.2, 10.0, 3.4], caption="Tablas de la base de datos.", align_right=(2,))
    d.h2("4.2 Adaptación a España y ampliación de datos")
    d.p("El volcado MySQL entregado (data/raw/BDIADelivery_MySQL.sql) tiene seis tablas (Clientes, Provincias, Destinos, Productos, Pedidos y LineasPedido) y "
        "no cubre todo lo que necesita el enunciado: no indica la temperatura de conservación de cada producto, no tiene la ubicación de la planta ni los hubs por capital, "
        "y solo contiene 133 pedidos. Se ha convertido a SQLite con scripts/build_database.py y se han hecho estos cambios, todos reproducibles y sin eliminar ningún dato original:")
    d.table(["Cambio", "Motivo"], [
        ["Conversión MySQL → SQLite (sin tipo POINT)", "Ejecución sin servidor de base de datos; las coordenadas siguen en Latitud/Longitud"],
        ["Comprobación de país único «España» y de 47 provincias", "Garantiza que no quedan destinos de Andorra o Portugal"],
        ["+47 destinos «Hub capital»", "El enunciado exige al menos un destino por capital de provincia"],
        ["Nombres legibles de destino («Sevilla – Centro logístico 3»)", "El volcado usaba «Ciudad 1…1500», poco útil en un mapa"],
        ["Pedidos ampliados de 133 a 500, ~107 líneas por pedido", "El enunciado fija ~500 pedidos simultáneos; el volcado solo traía 133"],
        ["Columnas Familia y ClaseTermica en Productos", "La base original no indica si un producto es ambiente, refrigerado o congelado; se deduce de la familia (nombre sin número). Permite repartir la carga en compartimentos y decidir qué camiones deben ser frigoríficos"],
        ["Columnas Capital, CapitalLat y CapitalLon en Provincias", "Ubicar el hub logístico de cada provincia y calcular su distancia a la planta"],
        ["Columna EsCapital en Destinos", "Distinguir los hubs de capital de los centros logísticos originales"],
        ["Columna Origen en Pedidos («dump» o «generado»)", "Trazabilidad: separa los 133 pedidos originales de los 367 añadidos"],
        ["Tabla Depositos con la planta de Mataró", "El enunciado fija el origen de las rutas; se guarda con sus coordenadas en lugar de repetirlo en el código"],
    ], widths=[6.0, 10.6], caption="Cambios sobre la base de datos original.")
    d.callout("Una suposición que conviene validar", "La clase térmica no figura en la base de datos entregada. Se ha asignado por familia: ambiente para Fuet extra y Tomate triturado, "
              "congelado para las Croquetas congeladas y refrigerado para el resto (lácteos, embutido cocido, pizza, gazpacho y ensalada). Si el cliente aporta otra base con otras "
              "familias, basta con indicar su clase en una tabla del código (PRODUCT_FAMILY_CLASS) o añadir la columna a la base; el resto del sistema "
              "(compartimentos, flota mixta y costes) se adapta solo a la mezcla de productos que reciba.")
    d.table(["Familia de producto", "Clase térmica", "Caducidad (días)"], [
        ["Fuet extra, Tomate triturado", "Ambiente", "90 · 730"],
        ["Yogur, Leche, Queso, Jamón cocido, Pizza refrigerada, Gazpacho, Ensalada", "Refrigerado", "30 · 15 · 120 · 45 · 20 · 10 · 7"],
        ["Croquetas congeladas", "Congelado", "365"],
    ], widths=[9.0, 3.2, 4.4], caption="Clase térmica de cada familia de productos.")
    d.h2("4.3 Datos que no están en la base de datos")
    d.p("Algunos datos que usa el algoritmo no se guardan en la base porque cambian con frecuencia o describen la flota y no los pedidos. Se mantienen aparte "
        "para poder modificarlos sin tocar los datos:")
    d.table(["Dato", "Dónde está", "Motivo"], [
        ["Precio del gasóleo y coste por km", "API del Ministerio para la Transición Ecológica (src/fuel.py); precio de referencia de 1,50 €/l si no responde", "Cambia a diario; coste por km = 0,67 + 0,32 × precio del gasóleo"],
        ["Capacidad del camión (24.000 uds), velocidad media, precio del camión, recargo del frigorífico (+25 %)", "src/config.py y panel de flota", "Describen la flota, no los pedidos"],
        ["Horas de servicio por parada y de espera en la planta", "src/config.py", "Parámetros de operación; la espera máxima antes de salir la decide el modelo"],
        ["Carreteras, tiempos y velocidades reales", "OSRM y OpenFreeMap (solo visualización y simulación)", "Datos geográficos externos; la optimización usa distancias Haversine × 1,25"],
    ], widths=[5.2, 6.4, 5.0], caption="Datos externos a la base de datos.")
    d.h2("4.4 Base de datos de prueba con la mitad de pedidos de frío")
    d.p("Para comprobar que el sistema no depende de la composición de la base entregada, scripts/make_test_database.py genera un volcado con el mismo esquema que el original "
        "(mismas tablas y columnas, incluida Coordenadas) con 500 pedidos: 250 solo con producto ambiente y 250 solo con frío (70 % refrigerado y 30 % congelado). "
        "También genera un CSV plano con todos los campos, coordenadas incluidas, que se puede subir desde el botón de pedidos propios. Con esta base los 500 pedidos se sirven a tiempo, "
        "sin rechazos y con flota mixta (14 camiones frigoríficos y 12 convencionales con OR-Tools): los pedidos de frío van en frigoríficos y los ambiente en convencionales, "
        "sin recargo.")
    d.h2("4.5 Estadísticas del conjunto de datos")
    d.figure(FIG / "dataset_pedidos.png", "Distribución de unidades, líneas y carga térmica por pedido.", 16)
    d.table(["Indicador", "Valor"], [
        ["Pedidos", fmt(len(orders))], ["Líneas de pedido", fmt(orders["n_lines"].sum())],
        ["Líneas por pedido (media)", fmt(orders["n_lines"].mean(), 1)], ["Unidades por pedido (media / máx.)", f"{fmt(orders['units'].mean())} / {fmt(orders['units'].max())}"],
        ["Valor de la mercancía por pedido (media)", f"{fmt(orders['value'].mean())} €"],
        ["Carga ambiente / refrigerada / congelada", " / ".join(pct(100 * orders[c].sum() / orders["units"].sum(), 0) for c in ("ambient", "chilled", "frozen"))],
    ], widths=[8.6, 8.0], caption="Estadísticas de los pedidos.")
    d.figure(FIG / "mapa_destinos.png", "Destinos de reparto y planta de Mataró.", 9.5)

    # ---------------------------------------------------------------- 5
    d.h1("5. Arquitectura del sistema")
    d.figure(FIG / "arquitectura.png", "Arquitectura en capas.", 14.0)
    d.table(["Capa", "Componentes", "Responsabilidad"], [
        ["Presentación", "web/ (HTML, CSS, JavaScript, MapLibre GL)", "Configurar escenario, dibujar mapa, rutas, simulación, Gantt, comparador e informe"],
        ["API", "src/api.py, src/service.py (FastAPI + Pydantic)", "Validar entradas, orquestar casos de uso y servir el frontend"],
        ["Núcleo", "instance.py, solvers/, evaluation.py", "Construir el problema, resolverlo, validarlo y calcular KPIs y flota"],
        ["Datos y modelos", "SQLite, neural_policy.npz, training_report.json", "Persistencia de datos y del modelo entrenado"],
        ["Servicios externos", "OpenFreeMap / OpenStreetMap (mapa), OSRM (carreteras y velocidades)", "Solo visualización; sin datos personales"],
    ], widths=[3.0, 6.2, 7.4], caption="Componentes de la arquitectura.")
    d.h2("5.1 Flujo de planificación")
    d.figure(FIG / "flujo_planificacion.png", "Flujo de datos de una planificación.", 16)
    d.h2("5.2 Secuencia de una petición «Calcular rutas»")
    d.table(["Paso", "Origen → destino", "Descripción"], [
        ["1", "Navegador → API", "POST /api/plan con motor, nº de pedidos, flota y reglas de caducidad"],
        ["2", "API → repositorio", "Selecciona N pedidos con semilla y agrega líneas, valor y carga térmica por pedido"],
        ["3", "API → instancia", "Calcula fechas de salida y límite, matriz de distancias/tiempos y descarta inviables"],
        ["4", "API → motor", "OR-Tools, red neuronal o heurística devuelven la lista de rutas"],
        ["5", "API → evaluador", "Valida cobertura, capacidad y caducidad; calcula km, coste, ocupación y flota mínima"],
        ["6", "API → navegador", "JSON con KPIs, rutas, paradas y pedidos rechazados"],
        ["7", "Navegador → mapa", "Dibuja rutas, lista de viajes, simulación y diagrama de flota"],
    ], widths=[1.3, 4.0, 11.3], caption="Secuencia de una planificación.")
    d.h2("5.3 Decisiones de arquitectura")
    d.table(["Decisión", "Alternativa", "Motivo"], [
        ["SQLite", "MySQL / SQL Server", "Sin instalación ni servidor; el volcado se convierte con un script reproducible"],
        ["FastAPI", "Flask, Django", "Validación automática con Pydantic, documentación OpenAPI y buen rendimiento"],
        ["Frontend sin framework ni build", "React, Vue", "Menos complejidad para un proyecto de máster; el equipo puede editarlo directamente"],
        ["MapLibre GL + OpenFreeMap", "Google Maps, Leaflet", "Sin clave de API ni coste; mapa realista con mar, relieve y autopistas; trazado vectorial fluido"],
        ["OSRM solo para dibujar", "Matriz de distancias OSRM", "El servidor público no admite matrices de 500 puntos; Haversine × 1,25 es suficiente para optimizar"],
        ["Red neuronal en NumPy en producción", "PyTorch en la app", "La red es pequeña; evita una dependencia pesada para ejecutar el prototipo"],
        ["Validador propio e independiente", "Confiar en el motor", "Todos los motores se juzgan con las mismas reglas"],
    ], widths=[4.4, 4.0, 8.2], caption="Decisiones de arquitectura.")

    # ---------------------------------------------------------------- 6
    d.h1("6. Especificaciones técnicas y de implementación")
    d.h2("6.1 Tecnologías")
    d.table(["Ámbito", "Tecnología", "Uso"], [
        ["Lenguaje", "Python 3.12", "Núcleo, API, entrenamiento y pruebas"],
        ["Optimización", "Google OR-Tools 9.x", "Ruteo con capacidades y fechas límite"],
        ["IA", "PyTorch (entrenamiento), NumPy (inferencia), scikit-learn", "Red neuronal, regresión logística y Random Forest"],
        ["API", "FastAPI, Uvicorn, Pydantic", "Servicios REST y servidor estático"],
        ["Datos", "SQLite, pandas", "Consulta y agregación de pedidos"],
        ["Frontend", "HTML5, CSS3, JavaScript (módulos ES), MapLibre GL JS", "Mapa y paneles"],
        ["Calidad", "pytest, pytest-cov, Playwright", "Pruebas y capturas"],
    ], widths=[3.0, 6.6, 7.0], caption="Pila tecnológica.")
    d.h2("6.2 Formulación del problema")
    d.p("Se trata de un **problema de ruteo de vehículos con capacidad y fechas límite** (CVRP con ventanas de tiempo) desde un único almacén, "
        "con capacidad multidimensional cuando los camiones son frigoríficos. Sea 0 la planta e i = 1…n los pedidos.")
    d.table(["Elemento", "Definición"], [
        ["Datos del pedido i", "demanda q_i (por compartimento), instante de salida mínimo r_i, fecha límite de entrega e_i, valor v_i"],
        ["Datos del arco", "distancia d_ij (km) y tiempo t_ij = d_ij / velocidad"],
        ["Variables", "Rutas R_k = (0, i_1, …, i_m, 0); cada pedido pertenece a una única ruta"],
        ["Restricción de capacidad", "Σ_{i∈R_k} q_ic ≤ Q_c para cada compartimento c"],
        ["Salida del camión", "s_k = max_{i∈R_k} r_i (sale cuando todo lo que lleva está fabricado)"],
        ["Restricción de caducidad", "s_k + Σ tiempos de viaje y descarga hasta i ≤ e_i para todo i de la ruta"],
        ["Objetivo", "Minimizar Σ km de las rutas + c_fijo × nº de rutas (c_fijo = 80 km equivalentes, favorece consolidar)"],
        ["Coste económico", "km × coste/km × (1,25 solo en los viajes con carga refrigerada o congelada)"],
    ], widths=[4.4, 12.2], caption="Formulación matemática.")
    d.h2("6.3 Fechas de salida y de caducidad")
    d.bullets([
        "**Salida mínima** = fecha del pedido + 1 día + mayor tiempo de fabricación de sus líneas, a las 06:00.",
        "**Caducidad (just-in-time)** = día de salida + caducidad del producto más perecedero + 1 día (válido todo el día de caducidad).",
        "**Caducidad (fórmula literal)** = fecha del pedido + min(fabricación + caducidad de cada línea) + 1 día.",
        "**Frescura exigida f** (0,05–1): fecha límite = salida + f × (caducidad − salida). Con f = 1 se cumple el enunciado.",
        "**Margen de caducidad** de una parada = fecha límite − hora de llegada; **vida útil consumida** = (llegada − salida) / (caducidad − salida).",
    ])
    d.h2("6.4 Compartimentos refrigerados")
    d.p("La flota es mixta: un viaje que lleva producto refrigerado o congelado va en un camión frigorífico de tres compartimentos y un viaje solo de producto ambiente "
        "va en un camión convencional (carga única, sin recargo de coste ni de precio). Cada tipo de camión se asigna por separado, de modo que el modelo decide cuántos frigoríficos "
        "y cuántos convencionales hacen falta; OR-Tools modela ambos tipos con costes por km distintos y los motores heurísticos aceptan la carga ambiente en convencional. "
        "El reparto de los compartimentos del frigorífico se calcula a partir de la mezcla de los pedidos que sí necesitan frío (redondeada a pasos del 10 %; con la base actual "
        "queda en 20 / 70 / 10 % de las 24.000 unidades), de modo que el sistema no depende de la composición de una base de datos concreta: con una base de un 80 % de producto ambiente "
        "la flota resultante es mayoritariamente convencional. Las unidades de cada pedido se reparten por clase térmica y el motor respeta una capacidad por compartimento. "
        "El pedido sigue viajando completo en un único camión. Con la opción desactivada la flota es convencional (carga única), lo que permite cuantificar "
        "el coste del frío (apartado 9.3).")
    d.h2("6.5 Motor OR-Tools")
    d.table(["Elemento", "Configuración"], [
        ["Modelo", "RoutingModel con coste de arco = distancia, coste fijo por vehículo = 80 km"],
        ["Capacidad", "Una dimensión por compartimento (3 con frío, 1 sin frío)"],
        ["Tiempo", "Dimensión «time» con viaje + descarga (45 min); la llegada a cada pedido ≤ fecha límite"],
        ["Salida", "Dimensión auxiliar «departure» de tránsito cero: todos los nodos de una ruta comparten la salida, que debe ser ≥ la preparación de cada pedido"],
        ["Búsqueda", "Primera solución: inserción paralela más barata; metaheurística: búsqueda local guiada (Guided Local Search)"],
        ["Límite", "Tiempo configurable en pantalla (10 s por defecto, 30 s con 250–500 pedidos en el benchmark)"],
    ], widths=[3.6, 13.0], caption="Configuración de OR-Tools.")
    d.h2("6.6 Constructor de rutas y red neuronal propia")
    d.p("La IA propia **no resuelve el problema de cero**: construye cada ruta paso a paso. El camión sale hacia el pedido pendiente más lejano; en cada paso, "
        "el modelo puntúa a los pedidos candidatos que todavía caben (capacidad y caducidad) y a la opción «volver a la planta», y elige la de mayor puntuación. "
        "Cuando elige volver, se cierra la ruta y se abre la siguiente hasta servir todos los pedidos. Con varios intentos, se muestrean las decisiones según "
        "las puntuaciones y se conserva la mejor solución.")
    d.figure(FIG / "red_neuronal.png", "Arquitectura de la red de decisión.", 14.5)
    d.table(["Variable", "Descripción"], [
        ["dist_current_cand", "Distancia desde la posición actual al candidato"],
        ["dist_cand_depot / dist_current_depot", "Distancia del candidato y de la posición actual a la planta"],
        ["detour", "Desvío que añade visitar al candidato antes de volver"],
        ["direction_cos", "Coseno del ángulo respecto a la planta: ¿va en la misma dirección?"],
        ["nearest_ratio / distance_rank", "Qué lejos está respecto al candidato más cercano y su posición en el ranking de distancias"],
        ["fill_after / remaining_after / max_demand_share", "Ocupación del camión tras añadirlo, hueco restante y peso del pedido en la capacidad"],
        ["cand_slack / route_slack", "Margen de caducidad del candidato y de toda la ruta si se le añade"],
        ["local_density / knn_mean_dist", "Densidad de pedidos pendientes cerca del candidato (agrupación)"],
        ["stops_in_route / unrouted_share", "Paradas ya hechas y proporción de pedidos sin asignar"],
        ["is_depot", "1 si la opción es volver a la planta"],
    ], widths=[5.4, 11.2], caption="Las 17 variables que describen cada candidato.", font=8.6)
    d.p(f"**Red**: perceptrón multicapa de {REPORT['selected_hidden'][0]}→{REPORT['selected_hidden'][1]} neuronas ocultas con ReLU y una salida (puntuación), "
        f"{fmt(selected['parameters'])} parámetros. **Pérdida**: entropía cruzada sobre un softmax entre los candidatos de cada decisión. "
        "**Optimizador**: Adam (tasa 2·10⁻³, decaimiento de pesos 10⁻⁵), lotes de 256 decisiones, parada temprana con paciencia de 10 épocas.")
    d.h2("6.7 Flota mínima")
    d.p("Cada ruta es un viaje con salida más temprana, fecha límite de salida y duración. Los viajes se ordenan por salida y se asignan de forma voraz al camión "
        "que queda libre antes (volvió a la planta y pasó el tiempo de descarga y carga de 2 h); si ninguno está libre, se compra otro. La flota es el número de camiones "
        "usados. Opcionalmente, el viaje puede retrasarse hasta un máximo (0–72 h) y siempre dentro de su fecha límite, para reutilizar camiones. "
        "El pico de camiones simultáneos se muestra como referencia.")
    d.h2("6.8 API REST")
    d.table(["Método y ruta", "Entrada", "Salida"], [
        ["GET /api/meta", "—", "Planta, motores y disponibilidad, valores por defecto, resumen de datos"],
        ["POST /api/scenario", "Parámetros de escenario", "Pedidos con fechas y coordenadas, rechazados, totales"],
        ["POST /api/plan", "Escenario + motor + flota + reglas", "KPIs, rutas con paradas, rechazados, planta"],
        ["POST /api/compare", "Igual + lista de motores", "Una fila de KPIs por motor y brecha de coste"],
        ["GET /api/model-report", "—", "Informe de entrenamiento y comparación"],
        ["POST /api/roads", "Lista de puntos [lon, lat]", "Trazado por carretera, tiempos y velocidades (OSRM con caché local; topes de 90 y 80 km/h)"],
        ["POST /api/import", "Texto CSV de pedidos", "Pedidos validados o lista de errores con número de línea"],
        ["GET /api/orders/template.csv · /api/catalog/{destinos|productos}.csv", "—", "Plantilla y catálogos para preparar pedidos propios"],
        ["GET /api/health", "—", "Estado del servicio"],
    ], widths=[4.2, 5.4, 7.0], caption="Endpoints.")
    d.h2("6.9 Frontend")
    d.bullets([
        "**Mapa a pantalla completa** con paneles de cristal flotantes: configuración a la izquierda, controles arriba a la derecha y reloj de simulación abajo.",
        "**Resultados**: KPI destacados (flota mínima), lista de rutas con barra de carga por compartimento y línea de tiempo por parada con anillo de vida útil consumida.",
        "**Simulación**: camiones animados según las horas de salida y llegada; control de velocidad.",
        "**Gantt de flota**: una fila por camión y una barra por viaje; la selección se sincroniza con el mapa.",
        "**Calles reales**: todas las rutas se dibujan por carretera con OSRM; la ruta seleccionada se colorea por velocidad de circulación y los camiones de la simulación circulan sobre ella. **Pedidos propios**: el usuario sube o pega un CSV (pedido; fecha; destino; producto; cantidad); el sistema lo valida y calcula caducidades, compartimentos, camiones y rutas. **Motor automático**: prueba OR-Tools, la red neuronal y la heurística y se queda con el plan más barato. **Tema claro/oscuro** y diseño adaptable.",
    ])
    d.h2("6.10 Estructura del repositorio y convenciones")
    d.table(["Carpeta", "Contenido"], [
        ["src/", "Aplicación: api, service, instance, evaluation, repository, orders_import, roads, fuel, solvers/, ml/"],
        ["web/", "Interfaz: index.html, styles.css, js/ (mapa, gráficos, paneles)"],
        ["scripts/", "build_database, train_models, benchmark, make_figures, capture_screenshots, build_docs"],
        ["tests/", "unit/, integration/, acceptance/"],
        ["data/ · models/ · docs/", "Datos y base SQLite · pesos e informe · memoria, manual, figuras y capturas"],
    ], widths=[4.0, 12.6], caption="Estructura del repositorio.")
    d.p("El código se comenta en inglés solo donde aclara la intención; la documentación vive en el README y en esta memoria. Las funciones son pequeñas y "
        "cada módulo tiene una única responsabilidad.")

    d.h2("6.11 Fórmulas utilizadas y relación con la materia")
    d.p("Esta tabla reúne las expresiones matemáticas que usa el sistema, dónde se aplican y en qué material de clase se explican. "
        "La última columna remite al PDF de la asignatura; las filas sin referencia son del dominio logístico y las define el enunciado o el modelado del problema.")
    d.table(["Concepto", "Expresión", "Dónde se usa", "Material de clase"], [
        ["Neurona artificial", "z = w·x + b", "Cada neurona de la red de decisión y la regresión logística", "Guia_Clase3_Regresion_Lineal (la neurona es una regresión lineal) y Deep Learning i Xarxes Neuronals"],
        ["Activación ReLU", "ReLU(z) = max(0, z)", "Capas ocultas de la red (17→128→128→64→1)", "Clase_19102026, apartado 3.4"],
        ["Activación sigmoide", "σ(z) = 1 / (1 + e^(−z))", "Regresión logística (comparación)", "Clase_19102026, apartado 3.1"],
        ["Softmax", "p_j = e^(s_j) / Σ_k e^(s_k)", "Probabilidad de elegir cada candidato entre los de una decisión", "Clase_19102026, apartado 3.3"],
        ["Entropía cruzada (categórica)", "L = −log p_(j*)", "Pérdida de entrenamiento: j* es el candidato que eligió OR-Tools", "Deep Learning i Xarxes Neuronals, apartado 2.5.2 (CCE)"],
        ["Entropía cruzada binaria", "L = −[y·log p + (1−y)·log(1−p)]", "Ajuste de la regresión logística", "Deep Learning i Xarxes Neuronals, apartado 2.5.2 (BCE)"],
        ["Descenso del gradiente y backpropagation", "θ ← θ − η·∇L (Adam: η = 2·10⁻³, decaimiento 10⁻⁵)", "Entrenamiento de la red; Adam adapta el paso de cada peso", "Clase_19102026 (backpropagation) y Guia_Clase3_Regresion_Lineal"],
        ["Tasa de aprendizaje adaptativa", "η ← η/2 si la pérdida de validación no mejora en 4 épocas (ReduceLROnPlateau)", "Entrenamiento: pasos grandes al principio y ajuste fino al final", "Optimizadores en Deep Learning i Xarxes Neuronals"],
        ["MRR (rango recíproco medio)", "MRR = (1/N) · Σ 1/rango_i; top-k = nº de decisiones con rango ≤ k / N", "Evaluación: posición que ocupa la elección de OR-Tools en el ranking de la red", "Métricas de clasificación vistas en clase"],
        ["Inicialización de pesos", "Kaiming (He) uniforme, por defecto en PyTorch", "Pesos iniciales de las capas con ReLU", "Clase_19102026 (inicialización He/Kaiming)"],
        ["Impureza de Gini", "Gini = 1 − Σ_k p_k²", "Criterio de división de los árboles del Random Forest", "Arboles-Random Forest y Sistemas Expertos, apartado 1.6"],
        ["Random Forest (bagging)", "150 árboles, cada uno con una muestra bootstrap (≈ 63,2 % de los datos); el resultado es el voto de los árboles", "Modelo comparado con la red", "Arboles-Random Forest y Sistemas Expertos"],
        ["Acierto top-1 y brecha de coste", "top-1 = decisiones acertadas / decisiones; brecha = (coste_modelo − coste_OR-Tools) / coste_OR-Tools", "Evaluación de los modelos (apartados 7.5 y 7.6)", "Métricas de clasificación vistas en clase"],
        ["Distancia Haversine", "d = 2R·asin(√(sin²(Δφ/2) + cos φ₁·cos φ₂·sin²(Δλ/2))), R = 6.371 km; distancia por carretera ≈ 1,25·d", "Matriz de distancias para optimizar", "—"],
        ["Fechas de fabricación y caducidad", "listo_i = 24·(día + 1 + fabricación_i) + 6 h; límite_i = listo_i + f·(caducidad_i − listo_i)", "Ventanas de tiempo de cada pedido (f = frescura exigida)", "Enunciado del proyecto"],
        ["Objetivo de la optimización", "mín Σ km + 80 · nº de viajes", "OR-Tools y comparación de planes", "—"],
        ["Coste de transporte", "Σ km_v · c · (1,25 si el viaje es frigorífico); c = 0,67 + 0,32 · precio del gasóleo (€/l)", "KPI de coste y selección del mejor plan", "—"],
        ["Inversión en flota", "P · (1,25 · nº frigoríficos + nº convencionales), P = 95.000 €", "KPI de flota mínima", "—"],
    ], widths=[3.0, 5.8, 4.2, 3.6], caption="Fórmulas del sistema y su origen en el material de clase.", font=8.2)
    d.p("De los contenidos de clase, el proyecto aplica de forma directa las redes neuronales (neurona, ReLU, softmax, entropía cruzada, descenso del gradiente), "
        "la regresión logística y el Random Forest. La regresión lineal, el MSE y las redes convolucionales, recurrentes o de atención no se usan, "
        "porque el problema no es de regresión numérica ni trabaja con imágenes, secuencias o texto; la regresión lineal solo sirve como base para entender "
        "que una neurona es una regresión lineal con una activación.")

    # ---------------------------------------------------------------- 7
    d.h1("7. Modelos de IA: entrenamiento y comparación")
    d.h2("7.1 ¿Por qué imitar a OR-Tools?")
    d.table(["Enfoque", "Ventaja", "Inconveniente", "Decisión"], [
        ["Aprendizaje por refuerzo end-to-end (redes de punteros / atención)", "No necesita etiquetas", "Entrenamiento largo y costoso; difícil con 500 destinos y fechas límite", "Descartado"],
        ["**Imitación de OR-Tools con un modelo de puntuación**", "Etiquetas de buena calidad; entrenamiento en minutos en CPU; explicable", "Limitada por la calidad del maestro", "**Elegido**"],
        ["Predecir directamente el coste", "Sencillo", "No construye rutas", "Descartado"],
    ], widths=[4.8, 4.2, 5.0, 2.6], caption="Alternativas de IA consideradas.", font=8.6)
    d.figure(FIG / "pipeline_entrenamiento.png", "Pipeline de entrenamiento por imitación.", 16)
    d.h2("7.2 Cómo se ha entrenado")
    d.bullets([
        f"**Escenarios**: {fmt(rep_data['scenarios'])} escenarios aleatorios de 30–120 pedidos con los volúmenes reales de la base de datos, destinos al azar, **mezcla variable de pedidos solo de ambiente (0–70 %) y de frío**, capacidad 16.000/24.000/32.000, "
        "flota mixta o convencional y frescura 100/50/30/20 %. Así el modelo ve flotas, mezclas y exigencias distintas.",
        f"**Etiquetas**: OR-Tools resuelve cada escenario (2 s + 0,06 s por pedido). Las rutas se orientan «primero el más lejano» y se reproducen paso a paso: "
        f"cada paso es una decisión (estado, candidatos, elegido). Resultado: **{fmt(rep_data['train_decisions'] + rep_data['val_decisions'] + rep_data['test_decisions'])} decisiones** "
        f"con una media de {fmt(rep_data['mean_candidates'], 1)} candidatos.",
        f"**Partición por escenario** (evita fugas entre conjuntos): {rep_data['train_scenarios']} entrenamiento, {rep_data['val_scenarios']} validación y {rep_data['test_scenarios']} prueba.",
        f"**Evaluación final** en {len(REPORT['downstream']['instances'])} escenarios nuevos de 60–120 pedidos resueltos con OR-Tools (10 s): se mide el sobrecoste de las rutas construidas.",
    ])
    d.table(["Conjunto", "Escenarios", "Decisiones"], [
        ["Entrenamiento", rep_data["train_scenarios"], fmt(rep_data["train_decisions"])], ["Validación", rep_data["val_scenarios"], fmt(rep_data["val_decisions"])],
        ["Prueba", rep_data["test_scenarios"], fmt(rep_data["test_decisions"])],
    ], widths=[5.0, 5.8, 5.8], caption="Tamaño de los conjuntos de datos de entrenamiento.", align_right=(1, 2))
    d.h2("7.3 Modelos comparados")
    d.table(["Modelo", "Tipo", "Configuración"], [
        ["Vecino más próximo", "Regla (sin aprendizaje)", "Elige el candidato más cercano; no vuelve a la planta hasta no poder añadir más"],
        ["Regresión logística", "Lineal (aprendizaje clásico)", "Clasifica «candidato elegido / no elegido»; clases balanceadas"],
        ["Random Forest", "Conjunto de árboles", "150 árboles, profundidad máxima 14, mínimo 5 muestras por hoja"],
        ["Red neuronal MLP", "Red neuronal propia (PyTorch)", "Tres arquitecturas: " + ", ".join("→".join(map(str, c["hidden"])) for c in REPORT["mlp_configs"]) + " neuronas ocultas"],
    ], widths=[3.8, 4.4, 8.4], caption="Modelos entrenados y comparados.")
    d.h2("7.4 Resultados de entrenamiento")
    d.table(["Arquitectura", "Parámetros", "Épocas", "Pérdida de validación", "Acierto top-1 (prueba)", "Tiempo de entrenamiento"], [
        ["→".join(map(str, c["hidden"])) + (" ✔" if c["hidden"] == REPORT["selected_hidden"] else ""), fmt(c["parameters"]), c["epochs_run"],
         fmt(c["best_val_loss"], 3), pct(100 * c["metrics"]["top1"]), f"{fmt(c['seconds'], 0)} s"] for c in REPORT["mlp_configs"]
    ], widths=[3.2, 2.2, 1.7, 3.2, 3.2, 3.1], caption="Búsqueda de arquitectura de la red neuronal (✔ = elegida por menor pérdida de validación).", align_right=(1, 2, 3, 4, 5))
    d.figure(FIG / "entrenamiento_curvas.png", "Curvas de aprendizaje y acierto en validación.", 16)
    d.h2("7.5 Comparación: ¿elige el mismo destino que OR-Tools?")
    names = {"nearest": "Vecino más próximo", "logistic_regression": "Regresión logística", "random_forest": "Random Forest", "mlp": "Red neuronal (MLP)"}
    d.table(["Modelo", "Acierto top-1", "Acierto top-3", "MRR", "Entrenamiento"], [
        [names[k], pct(100 * rank[k]["top1"]), pct(100 * rank[k]["top3"]), fmt(rank[k]["mrr"], 3),
         f"{fmt(rank[k]['train_seconds'], 1)} s" if "train_seconds" in rank[k] else ("—" if k == "nearest" else f"{fmt(selected['seconds'], 0)} s")] for k in names
    ], widths=[4.8, 2.9, 2.9, 2.6, 3.4], caption=f"Acierto en {fmt(rank['mlp']['decisions'])} decisiones de escenarios de prueba.", align_right=(1, 2, 3, 4))
    d.h2("7.6 Comparación: calidad de las rutas")
    keys = ["nearest", "logistic_regression", "random_forest", "mlp", "mlp_x16", "ortools"]
    labels = {**names, "mlp_x16": "Red neuronal (16 intentos)", "ortools": "OR-Tools (10 s)"}
    d.table(["Modelo", "Sobrecoste vs OR-Tools", "Desv. típica", "Viajes (media)", "Tiempo medio", "Soluciones válidas"], [
        [labels[k], ("—" if k == "ortools" else f"{down[k]['gap_mean']:+.2f} %"), ("—" if k == "ortools" else f"{down[k]['gap_std']:.2f}"),
         fmt(down[k]["trips_mean"], 1), f"{fmt(down[k]['seconds_mean'], 2)} s", pct(100 * down[k]["valid_share"], 0)] for k in keys
    ], widths=[4.6, 3.2, 2.2, 2.4, 2.2, 2.0], caption="Sobrecoste de las rutas frente a OR-Tools en escenarios no vistos.", align_right=(1, 2, 3, 4, 5), font=8.6)
    d.figure(FIG / "comparacion_modelos.png", "Acierto frente al maestro y sobrecoste de las rutas.", 16)
    d.figure(FIG / "tiempos_modelos.png", "Tiempo medio de cálculo por modelo.", 10.5)
    d.h2("7.7 Conclusiones sobre los modelos")
    best_gap = down["mlp"]["gap_mean"]
    d.bullets([
        f"La **red neuronal** es el modelo con mejor acierto ({pct(100 * rank['mlp']['top1'])}) y su sobrecoste frente a OR-Tools es de **{best_gap:+.2f} %** con una sola pasada "
        f"y **{down['mlp_x16']['gap_mean']:+.2f} %** con 16 intentos (el vecino más próximo queda a {down['nearest']['gap_mean']:+.2f} %), en {fmt(down['mlp']['seconds_mean'], 2)}–{fmt(down['mlp_x16']['seconds_mean'], 2)} s frente a {fmt(down['ortools']['seconds_mean'], 0)} s.",
        f"La **regresión logística** ({down['logistic_regression']['gap_mean']:+.2f} %) no captura las interacciones entre distancia, capacidad y caducidad; el **Random Forest** "
        f"({down['random_forest']['gap_mean']:+.2f} %) mejora pero es más lento de ejecutar paso a paso.",
        "El **vecino más próximo** ya es competitivo porque la construcción «el más lejano primero» aporta mucha estructura; la red aprende cuándo cerrar la ruta y qué pedidos agrupar.",
        "Limitación: la red imita a OR-Tools con 10 s de búsqueda y nunca será mejor que su maestro; con una sola pasada, en flotas mixtas, no mejora de forma clara al vecino más próximo (apartado 7.8). En escenarios muy distintos a los del entrenamiento (otra geografía) convendría reentrenarla.",
    ])
    d.h2("7.8 Segunda ronda de entrenamiento: cómo mejoramos la red y qué resultó")
    insts = REPORT["downstream"]["instances"]
    v1r, v1d = rank["mlp_v1"], down["mlp_v1"]
    gapd = lambda a, b: np.array([i[a]["gap_pct"] - i[b]["gap_pct"] for i in insts])  # noqa: E731
    sem = lambda v: float(v.std(ddof=1) / len(v) ** 0.5)  # noqa: E731
    d.p("**Motivación.** La primera red (versión 1) se entrenó con 600 escenarios que casi siempre tenían la misma mezcla de pedidos y flotas homogéneas. "
        "Para aumentar el acierto y la fiabilidad se repitió el entrenamiento con más datos, más variados y más cercanos al uso real de la aplicación, "
        "y se evaluó **tanto la versión nueva como la antigua con los mismos escenarios no vistos**, para que la comparación sea justa.")
    d.table(["Cambio", "Versión 1", "Versión 2", "Razón"], [
        ["Escenarios de entrenamiento", "600", fmt(rep_data["scenarios"]), "Más ejemplos reducen el sobreajuste"],
        ["Decisiones etiquetadas", "26.467", fmt(rep_data["train_decisions"] + rep_data["val_decisions"] + rep_data["test_decisions"]), "Cuatro veces más datos de aprendizaje"],
        ["Tamaño de los problemas", "30–90 pedidos", "30–120 pedidos", "Cubre el rango de la evaluación y de la aplicación"],
        ["Mezcla de pedidos", "La de la base de datos", "0–70 % de pedidos solo de ambiente", "La base de prueba mitad frío mostró que la mezcla cambia las rutas"],
        ["Flota", "Frigorífica o convencional", "Mixta (frigoríficos y convencionales)", "Es la flota que usa ahora la aplicación"],
        ["Arquitecturas probadas", "3 (hasta 128→64→32→1)", f"{len(REPORT['mlp_configs'])} (hasta 128→128→64→1)", "Más capacidad de aprendizaje"],
        ["Tasa de aprendizaje", "Fija (2·10⁻³)", "Se divide por 2 si la validación no mejora en 4 épocas", "Pasos grandes al principio y ajuste fino al final"],
        ["Épocas máximas / paciencia", "60 / 10", "120 / 15", "Más margen para converger"],
        ["Escenarios de evaluación", "20", str(len(insts)), "Medida más fiable"],
    ], widths=[3.6, 3.2, 4.4, 5.4], caption="Cambios entre la primera y la segunda ronda de entrenamiento.", font=8.6)
    d.p("**Fórmulas empleadas** (las mismas de la tabla 6.11): para cada decisión, la red da una puntuación s_j a cada candidato; el softmax p_j = e^(s_j) / Σ_k e^(s_k) las convierte en probabilidades; "
        "la pérdida es la entropía cruzada L = −log p_(j*), donde j* es el candidato que eligió OR-Tools; los pesos se actualizan por retropropagación con Adam, θ ← θ − η·∇L; "
        "y la tasa η se divide por 2 cuando la pérdida de validación se estanca. La calidad se mide con el acierto top-k, el MRR = (1/N)·Σ 1/rango_i y el sobrecoste del plan completo "
        "(coste_modelo − coste_OR-Tools) / coste_OR-Tools.")
    d.figure(FIG / "mejora_entrenamiento.png", "Versión 1 frente a versión 2 en los mismos escenarios no vistos.", 16)
    d.table(["Medida (mismos escenarios no vistos)", "Versión 1", "Versión 2"], [
        ["Acierto top-1", pct(100 * v1r["top1"]), pct(100 * rank["mlp"]["top1"])],
        ["Acierto top-3", pct(100 * v1r["top3"]), pct(100 * rank["mlp"]["top3"])],
        ["MRR", fmt(v1r["mrr"], 3), fmt(rank["mlp"]["mrr"], 3)],
        ["Sobrecoste del plan, una pasada", f"{v1d['gap_mean']:+.2f} %", f"{down['mlp']['gap_mean']:+.2f} %"],
        ["Sobrecoste del plan, 16 intentos", f"{down['mlp_v1_x16']['gap_mean']:+.2f} %", f"{down['mlp_x16']['gap_mean']:+.2f} %"],
    ], widths=[7.4, 4.6, 4.6], caption="Resultado de la segunda ronda de entrenamiento.", align_right=(1, 2))
    d.p("**Resultados e interpretación.**")
    d.bullets([
        f"El **acierto por decisión mejora claramente**: top-1 de {pct(100 * v1r['top1'])} a {pct(100 * rank['mlp']['top1'])} y top-3 de {pct(100 * v1r['top3'])} a {pct(100 * rank['mlp']['top3'])} sobre el mismo conjunto de prueba.",
        f"El **coste del plan mejora menos**: con 16 intentos pasa de {down['mlp_v1_x16']['gap_mean']:+.2f} % a {down['mlp_x16']['gap_mean']:+.2f} % sobre OR-Tools. Con una sola pasada, la diferencia "
        f"({gapd('mlp', 'mlp_v1').mean():+.2f} ± {sem(gapd('mlp', 'mlp_v1')):.2f} puntos, error estándar en {len(insts)} escenarios) está dentro del ruido estadístico.",
        f"Frente al **vecino más próximo**, con 16 intentos la red lo mejora en {int((gapd('mlp_x16', 'nearest') < 0).sum())} de {len(insts)} escenarios ({abs(gapd('mlp_x16', 'nearest').mean()):.2f} ± {sem(gapd('mlp_x16', 'nearest')):.2f} puntos); "
        f"con una sola pasada no lo supera de forma clara ({gapd('mlp', 'nearest').mean():+.2f} ± {sem(gapd('mlp', 'nearest')):.2f}).",
        "**Por qué acertar más no se traduce en proporción en coste.** Se entrena por imitación: la red solo ve situaciones que visitó OR-Tools. Al construir sus propias rutas, un error de decisión lleva a "
        "estados nuevos donde puede volver a fallar y los errores se acumulan (exposure bias o error acumulado). Además, en un escenario mixto más difícil hasta el vecino más próximo se aleja de OR-Tools "
        f"({down['nearest']['gap_mean']:+.2f} %), así que la brecha de todos los modelos sube respecto a la primera medición.",
        "**Decisión.** Se adopta la versión 2 en la aplicación, ya que acierta más y su resultado con 16 intentos es mejor; el modo Automático compara siempre los planes de los tres motores y elige el más barato, "
        "de modo que el usuario nunca recibe un plan peor que el del vecino más próximo.",
        "**Trabajo futuro**: reetiquetar con el maestro los estados que visita la propia red (DAgger), probar redes de grafos o de punteros, y ampliar los escenarios con otras geografías y capacidades.",
    ])
    d.table(["Situación", "Motor recomendado"], [
        ["Plan definitivo del día, hay tiempo de cálculo", "OR-Tools (30–60 s con 250–500 pedidos)"],
        ["Replanificar al instante, explorar variantes de flota o frescura", "Red neuronal (menos de 1 s)"],
        ["Medir el ahorro de consolidar", "Referencia «un camión por pedido»"],
    ], widths=[8.6, 8.0], caption="Cuándo usar cada motor.")

    # ---------------------------------------------------------------- 8
    d.h1("8. Pruebas")
    d.p("La estrategia sigue tres niveles. Las **unitarias** verifican cada función aislada (fechas, distancias, evaluación, constructor de rutas). "
        "Las de **integración** comprueban la base de datos y los endpoints de la API con un cliente de pruebas. Las de **aceptación** reproducen los "
        "supuestos del enunciado sobre los datos reales. Se ejecutan con python -m pytest.")
    cases = TESTS["cases"]
    levels = {"unit": "Unitarias", "integration": "Integración", "acceptance": "Aceptación"}
    rows = []
    for key, label in levels.items():
        subset = [c for c in cases if f"tests.{key}" in c["file"]]
        rows.append([label, len(subset), sum(c["status"] == "passed" for c in subset), sum(c["status"] == "failed" for c in subset),
                     sum(c["status"] == "skipped" for c in subset), f"{fmt(sum(c['time'] for c in subset), 1)} s"])
    rows.append(["**Total**", len(cases), sum(c["status"] == "passed" for c in cases), sum(c["status"] == "failed" for c in cases),
                 sum(c["status"] == "skipped" for c in cases), f"{fmt(sum(c['time'] for c in cases), 1)} s"])
    d.table(["Nivel", "Pruebas", "Superadas", "Fallidas", "Omitidas", "Duración"], rows, widths=[4.2, 2.4, 2.6, 2.4, 2.4, 2.6],
            caption="Resumen de ejecución de pruebas.", align_right=(1, 2, 3, 4, 5))
    for key, label in levels.items():
        d.h2(f"8.{list(levels).index(key) + 1} " + {"unit": "Pruebas unitarias", "integration": "Pruebas de integración", "acceptance": "Pruebas de aceptación"}[key])
        d.table(["Prueba", "Resultado", "Tiempo"], [
            [c["name"].replace("test_", "").replace("_", " "), {"passed": "✔ superada", "failed": "✘ fallida", "skipped": "omitida"}[c["status"]], f"{c['time']:.2f} s"]
            for c in cases if f"tests.{key}" in c["file"]
        ], widths=[11.0, 3.2, 2.4], font=8.4, caption=f"Detalle de las pruebas {label.lower()}.")
    d.h2("8.4 Cobertura de código")
    d.table(["Módulo", "Cobertura"], [[m, pct(v, 0)] for m, v in sorted(TESTS["coverage_modules"].items()) if "__init__" not in m] + [["**Total src/**", pct(TESTS["coverage_total"], 0)]],
            widths=[11.6, 5.0], caption="Cobertura de líneas por módulo.", align_right=(1,), font=8.6)
    d.p("Los módulos de entrenamiento (src/ml) se ejercitan mediante el script de entrenamiento y no por pytest, lo que explica su menor cobertura.")
    d.h2("8.5 Criterios de aceptación")
    d.table(["Criterio (enunciado)", "Prueba", "Resultado"], [
        ["Cada pedido llega con un único vehículo", "Cobertura única de pedidos en test_every_order_goes_in_a_single_vehicle", "Cumple"],
        ["Llega antes de que caduque el producto más perecedero", "on_time_pct = 100 % en OR-Tools, red y heurística", "Cumple"],
        ["Capacidad del camión respetada, también por compartimento", "test_refrigerated_compartments_are_never_exceeded", "Cumple"],
        ["500 pedidos simultáneos", "test_full_scale_scenario_of_500_orders", "Cumple"],
        ["Destinos solo en España, un hub por capital", "test_database_is_spain_only, test_one_hub_per_provincial_capital", "Cumple"],
        ["Fórmula literal del enunciado", "test_literal_statement_formula_exposes_infeasible_orders", "Documentado (inviable)"],
    ], widths=[6.0, 7.6, 3.0], caption="Trazabilidad de criterios de aceptación.", font=8.6)
    d.h2("8.6 Incidencias encontradas durante las pruebas")
    d.bullets([
        "La distancia Mataró–Madrid esperada en una prueba (504 km) correspondía a Barcelona; el valor correcto desde Mataró es ≈ 531 km. Se corrigió la prueba, no el código.",
        "OR-Tools trabaja en minutos enteros y el evaluador en horas reales: se añadió una tolerancia de 3 minutos para evitar falsos negativos en la validación de caducidad.",
        "Con la fórmula literal del enunciado el 100 % de los pedidos eran inviables, lo que motivó la decisión de producción just-in-time (apartado 2.2).",
    ])

    # ---------------------------------------------------------------- 9
    d.h1("9. Análisis de rendimiento de resultados")
    d.p("Todas las cifras proceden de scripts/benchmark.py y scripts/train_models.py (semillas fijas) sobre un equipo de sobremesa con CPU, sin GPU. "
        "Parámetros base: capacidad 24.000, 60 km/h, 1,15 €/km (+25 % con frío), 45 min de descarga, frescura 100 %.")
    d.h2("9.1 Escalabilidad por número de pedidos")
    labels2 = {"single": "Un camión por pedido", "nearest": "Vecino más próximo", "neural": "Red neuronal (16 intentos)", "ortools": "OR-Tools"}
    d.table(["Pedidos", "Motor", "Viajes", "Flota", "Km totales", "Coste (€)", "Ocupación", "Tiempo"], [
        [r["orders"], labels2[r["engine"]], r["trips"], r["fleet"], fmt(r["km"]), fmt(r["cost"]), pct(r["avg_load_pct"], 0), f"{fmt(r['seconds'], 2)} s"]
        for r in BENCH["scalability"]], widths=[1.6, 4.4, 1.5, 1.4, 2.2, 2.2, 1.9, 1.6], caption="Resultados por tamaño de escenario.", align_right=(0, 2, 3, 4, 5, 6, 7), font=8.2)
    d.figure(FIG / "benchmark_escalabilidad.png", "Coste, flota y tiempo de cálculo según el número de pedidos.", 16.4)
    ratio = [(bench(n, "ortools")["cost"] / bench(n, "single")["cost"]) for n in (25, 50, 100, 250, 500)]
    d.bullets([
        f"Consolidar entregas reduce el coste entre un {pct(100 * (1 - max(ratio)), 0)} y un {pct(100 * (1 - min(ratio)), 0)} respecto a enviar un camión por pedido; el ahorro crece con el número de pedidos porque hay más oportunidades de agrupar.",
        f"Con 500 pedidos la red neuronal tarda {fmt(n500['seconds'], 1)} s y OR-Tools {fmt(o500['seconds'], 0)} s; la diferencia de coste es de {pct(100 * (n500['cost'] / o500['cost'] - 1))}.",
        "El tiempo de OR-Tools lo fija el límite configurado; el de la red crece de forma casi lineal con el número de pedidos.",
        "En todos los tamaños el 100 % de las entregas llega a tiempo.",
    ])
    d.h2("9.2 Flota mínima e inversión")
    d.p(f"Con 500 pedidos, OR-Tools necesita **{o500['fleet']} camiones** (pico de {o500['peak_fleet']} circulando a la vez) y una inversión estimada de **{fmt(o500['investment'])} €** "
        f"(95.000 € por camión, +25 % si es frigorífico), con las esperas de salida elegidas por el modelo. El plan sin consolidar requeriría {s500['fleet']} camiones.")
    d.h2("9.3 Efecto del frío")
    rf = BENCH["refrigeration"]
    cold, plain = next(r for r in rf if r["refrigerated"]), next(r for r in rf if not r["refrigerated"])
    d.figure(FIG / "benchmark_refrigeracion.png", "Coste con flota frigorífica y convencional (100 pedidos, OR-Tools).", 8.5)
    d.p(f"La flota frigorífica de tres compartimentos cuesta {fmt(cold['cost'])} € frente a {fmt(plain['cost'])} € de la convencional "
        f"({pct(100 * (cold['cost'] / plain['cost'] - 1))}): el recargo del 25 % por km se combina con compartimentos que se llenan de forma menos uniforme "
        f"({pct(cold['avg_load_pct'], 0)} de ocupación frente al {pct(plain['avg_load_pct'], 0)}).")
    d.h2("9.4 Exigencia de frescura, retraso permitido y capacidad")
    d.figure(FIG / "benchmark_escenarios.png", "Frescura exigida, retraso permitido para reutilizar camiones y capacidad.", 16.4)
    fr = [r for r in BENCH["freshness"] if r["engine"] == "ortools"]
    d.table(["Frescura exigida", "Pedidos servibles", "Rechazados", "Coste (€)", "Flota", "Vida útil consumida"], [
        [pct(100 * r["freshness"], 0), r["orders"], r["rejected"], fmt(r["cost"]), r["fleet"], pct(r["avg_shelf_used_pct"], 1)] for r in fr
    ], widths=[3.0, 3.0, 2.6, 2.9, 2.0, 3.1], caption="Efecto de la frescura exigida (100 pedidos, OR-Tools).", align_right=(1, 2, 3, 4, 5))
    dl = BENCH["delay"]
    d.p(f"El modelo decide solo cuánto puede esperar cada camión en la planta (se prueban esperas de 0 a 96 h y se elige la menor que da la flota más barata, siempre dentro de la caducidad). Permitir retrasar las salidas reduce la flota de {dl[0]['fleet']} a {dl[-1]['fleet']} camiones (250 pedidos) al aceptar hasta {dl[-1]['delay_h']} h de retraso, "
        "siempre dentro de la fecha de caducidad: es la palanca más barata para reducir la inversión. Una mayor capacidad por camión reduce los viajes, "
        "con rendimientos decrecientes por encima de 32.000 unidades.")
    d.h2("9.5 Calidad del modelo de IA frente a OR-Tools")
    d.p(f"En {len(REPORT['downstream']['instances'])} escenarios no vistos, la red neuronal queda a {down['mlp']['gap_mean']:+.2f} % (una pasada) y {down['mlp_x16']['gap_mean']:+.2f} % (16 intentos) "
        f"del coste de OR-Tools con 10 s de búsqueda, y todas sus soluciones son válidas. Dado que el maestro es una heurística con límite de tiempo, "
        "la brecha puede ser negativa en escenarios donde OR-Tools no converge.")
    d.h2("9.6 Fórmula literal del enunciado")
    lit = BENCH["literal"]
    d.p(f"Con la fórmula literal, {lit['rejected']} de {lit['total']} pedidos ({pct(100 * lit['rejected'] / lit['total'], 0)}) son inviables: caducan antes de terminar de fabricarse. "
        "Es un resultado esperado de la combinación de tiempos de fabricación de hasta 15 días y productos de 7 días de caducidad, y justifica la decisión del apartado 2.2.")
    d.h2("9.7 Limitaciones y mejoras propuestas")
    d.table(["Limitación", "Mejora propuesta"], [
        ["Optimización con distancias Haversine × 1,25 (el trazado mostrado sí es real)", "Matriz de distancias con un servidor OSRM propio para optimizar con kilómetros y velocidades reales"],
        ["El maestro de la red es OR-Tools con tiempo limitado", "Etiquetar con más tiempo de búsqueda o refinar la red con aprendizaje por refuerzo"],
        ["Lote de pedidos único", "Replanificación continua con pedidos que llegan durante el día"],
        ["Un único almacén y una sola capacidad de camión", "Varias plantas y camiones de distintos tamaños (rígidos y trailers)"],
        ["Sin ventanas horarias de descarga ni descansos exactos del conductor", "Ventanas por cliente y modelo de tiempos de conducción de la normativa europea"],
        ["Mejora local de la red", "Aplicar 2-opt / reubicación tras construir las rutas"],
    ], widths=[7.0, 9.6], caption="Limitaciones y trabajo futuro.")

    # ---------------------------------------------------------------- 10
    d.h1("10. Conclusiones")
    d.bullets([
        "El prototipo **responde a las dos preguntas del cliente**: qué ruta hace cada camión y cuántos camiones mínimos necesita, con todas las entregas dentro de la caducidad.",
        f"Consolidar entregas con una flota propia ahorra **{pct(100 * (1 - o500['cost'] / s500['cost']), 0)}** de coste de transporte frente a un camión por pedido con 500 pedidos.",
        f"La **IA propia** consigue rutas a {pct(abs(down['mlp_x16']['gap_mean']))} de OR-Tools en una fracción del tiempo, lo que permite replanificar de forma interactiva.",
        "Se ha detectado y documentado que la fórmula de caducidad literal es inviable y se ha propuesto una interpretación coherente y configurable.",
        "La interfaz convierte el cálculo en una herramienta de decisión: mapa, simulación, flota e inversión en una sola pantalla.",
    ])

    # ---------------------------------------------------------------- Anexos
    d.h1("Anexo A. Guion del vídeo del prototipo")
    d.table(["Escena", "Duración", "Qué se muestra", "Mensaje"], [
        ["1. Presentación", "0:30", "Portada, problema de IA DELIVERY SL, mapa con los 100 pedidos", "Qué necesita el cliente y qué datos se usan"],
        ["2. Escenario", "0:45", "Panel: 100 pedidos, flota frigorífica, frescura 100 %", "Configuración sencilla; qué significa cada ajuste"],
        ["3. OR-Tools", "1:00", "Calcular rutas, KPIs, flota mínima, lista de rutas", "El plan completo en 10 s"],
        ["4. Ruta en detalle", "1:00", "Seleccionar una ruta, calles reales, línea de tiempo, carga por compartimento", "Horas, margen de caducidad y reparto del frío"],
        ["5. Simulación y flota", "0:45", "Reloj de simulación y diagrama de Gantt", "Cuántos camiones se necesitan y cuándo circulan"],
        ["6. Red neuronal", "1:00", "Cambiar de motor y calcular 250 pedidos", "Respuesta casi instantánea"],
        ["7. Comparar motores", "0:45", "Pulsar «Comparar motores»", "Coste, flota, tiempo y brecha lado a lado"],
        ["8. Modelo de IA", "0:45", "«Modelo IA»: curvas y comparación", "Cómo se ha entrenado y por qué es fiable"],
        ["9. Casos de uso", "1:15", "Frescura estricta, sin frío, fórmula literal", "Elegir la mejor ruta según el escenario"],
        ["10. Cierre", "0:30", "Conclusiones y repositorio", "Resultados y siguientes pasos"],
    ], widths=[3.2, 1.8, 7.0, 4.6], caption="Guion del vídeo (≈ 8 minutos).", font=8.8)
    d.h1("Anexo B. Trazabilidad con la rúbrica")
    d.table(["Evidencia de la rúbrica", "Cómo se cubre", "Dónde"], [
        ["Requisitos funcionales y no funcionales", "16 RF y 10 RNF con prioridad y verificación", "Apartado 2"],
        ["Casos de uso y escenarios de usuario", "9 casos de uso, 3 especificaciones y 5 escenarios con capturas", "Apartado 3"],
        ["Diagramas de arquitectura", "Capas, flujo, modelo de datos, pipeline y red neuronal", "Apartados 4–7"],
        ["Especificaciones técnicas y de implementación", "Formulación, motores, API, frontend, decisiones justificadas", "Apartados 5–7"],
        ["Pruebas unitarias, de integración y de aceptación", "Resultados por nivel, cobertura y criterios de aceptación", "Apartado 8"],
        ["Análisis de rendimiento", "Escalabilidad, frío, frescura, flota, comparación de modelos", "Apartados 7 y 9"],
        ["Código fuente", "Repositorio estructurado, comentado y con README", "GitHub"],
        ["Vídeo", "Guion con casos de uso", "Anexo A"],
        ["Manual de usuario", "Documento con capturas y ejemplos", "docs/Manual_Usuario.docx"],
    ], widths=[5.2, 8.0, 3.4], caption="Trazabilidad.", font=8.8)
    d.h1("Anexo C. Plan de trabajo e issues de GitHub")
    d.p("El trabajo se organiza en issues de GitHub, una por paquete de trabajo, de modo que el equipo puede repartirlas y revisarlas. El listado vigente está en la "
        "pestaña Issues del repositorio.")
    d.table(["Issue", "Paquete de trabajo"], [
        ["#2", "Base de datos solo España y 500 pedidos"], ["#3", "Modelo de dominio: caducidades, ventanas y capacidad"],
        ["#4", "Motor de rutas con Google OR-Tools"], ["#5", "Red neuronal propia: constructor y política MLP"],
        ["#6", "Entrenamiento y comparación de modelos"], ["#7", "Flota mínima y compartimentos refrigerados"],
        ["#8", "API REST con FastAPI"], ["#9", "Frontend: mapa, rutas y panel de resultados"],
        ["#10", "Simulación de camiones y diagrama de flota"], ["#11", "Comparador de motores e informe del modelo"],
        ["#12", "Pruebas unitarias, de integración y de aceptación"], ["#13", "Análisis de rendimiento y benchmark"],
        ["#14", "Memoria técnica"], ["#15", "Manual de usuario"], ["#16", "Vídeo del prototipo"], ["#17", "README y puesta en marcha"],
    ], widths=[2.4, 14.2], caption="Issues de GitHub del proyecto (repositorio Adrivzq/PORYECTO-1-IA).")
    d.h1("Anexo D. Glosario")
    d.table(["Término", "Significado"], [
        ["VRP / CVRP", "Problema de ruteo de vehículos (con capacidad)"], ["Flota mínima", "Número de camiones distintos necesarios tras reutilizar los que regresan a la planta"],
        ["Just-in-time", "Fabricar cada línea para que termine el día de la salida"], ["Brecha", "Sobrecoste de una solución frente a la de referencia"],
        ["Top-1 / Top-3", "Porcentaje de decisiones en que la opción correcta es la primera / está entre las tres primeras"],
        ["MLP", "Perceptrón multicapa, red neuronal totalmente conectada"], ["OSRM", "Motor de rutas de código abierto para dibujar el trazado por carretera"],
    ], widths=[4.0, 12.6], caption="Glosario.")
    d.save(ROOT / "docs" / "Memoria_Proyecto1.docx")
    print("memoria written")


if __name__ == "__main__":
    build()
