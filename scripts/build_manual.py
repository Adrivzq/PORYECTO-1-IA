from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx_helpers import Doc  # noqa: E402

SHOT = ROOT / "docs" / "screenshots"


def build() -> None:
    d = Doc("Manual de usuario", "IA Delivery · Manual de usuario del planificador de rutas")
    d.cover("Manual de usuario · Proyecto 1", "IA Delivery · Planificador de rutas",
            "Guía paso a paso del simulador de distribución de mercancías perecederas",
            [("Destinatario", "Planificadores logísticos y responsables de flota"), ("Versión", "1.0 · diciembre de 2026"),
             ("Aplicación", "http://127.0.0.1:8000 (tras ejecutar python run.py)")])
    d.page_break()
    d.toc()

    d.h1("1. Para qué sirve")
    d.p("El planificador calcula **qué ruta debe seguir cada camión** para entregar un conjunto de pedidos de alimentos perecederos desde la planta de Mataró, "
        "y cuántos camiones se necesitan como mínimo. Cada pedido viaja completo en un único camión y llega antes de que caduque el producto más perecedero.")
    d.callout("Qué obtendrás", "Un mapa con todas las rutas, la hora de llegada a cada cliente, el margen de caducidad, el reparto de la carga en compartimentos "
              "ambiente / refrigerado / congelado, el coste de transporte, la flota mínima y la inversión estimada.")

    d.h1("2. Puesta en marcha")
    d.h2("2.1 Requisitos")
    d.bullets(["Python 3.10 o superior.", "Conexión a internet (para dibujar el mapa y, opcionalmente, las calles reales).", "Un navegador actual (Chrome, Edge o Firefox)."])
    d.h2("2.2 Instalación y arranque")
    d.bullets([
        "Abre una terminal en la carpeta del proyecto.",
        "Crea el entorno: python -m venv .venv y actívalo (.venv\\Scripts\\activate).",
        "Instala las dependencias: pip install -r requirements.txt.",
        "Arranca la aplicación: python run.py.",
        "Abre http://127.0.0.1:8000 en el navegador.",
    ], numbered=True)

    d.h1("3. Conoce la pantalla")
    d.figure(SHOT / "01_escenario.png", "Pantalla inicial: panel de configuración a la izquierda y mapa con los pedidos.", 16.4)
    d.table(["Zona", "Qué contiene"], [
        ["Panel izquierdo", "Configuración en cuatro bloques: Escenario, Flota, Caducidad y Motor de rutas. Tras calcular se convierte en el panel de resultados."],
        ["Mapa", "Planta de Mataró (punto pulsante) y un punto por pedido; al calcular, las rutas coloreadas por prioridad: rojo las más urgentes (menor margen de caducidad) y verde las que tienen más margen."],
        ["Barra superior derecha", "Calles reales · Comparar motores · Modelo IA · Cambio de tema claro / oscuro."],
        ["Barra inferior", "Reloj de simulación, velocidad y acceso al diagrama de flota (aparece tras calcular)."],
    ], widths=[4.0, 12.6], caption="Zonas de la aplicación.")

    d.h1("4. Calcular unas rutas paso a paso")
    d.h2("Paso 1 · Elige el escenario")
    d.p("En **Escenario** selecciona cuántos pedidos simultáneos quieres planificar (25, 50, 100, 250 o 500). El botón del dado cambia la muestra de pedidos. "
        "Debajo verás unidades, valor de la mercancía y provincias afectadas. Si algún pedido es inviable aparece un aviso con el motivo.")
    d.h2("Paso 2 · Configura la flota")
    d.bullets(["**Flota con frío**: activado, el modelo decide qué viajes necesitan camión frigorífico (tres compartimentos, dimensionados según la mezcla de productos) y cuáles pueden ir en un camión convencional, más barato. Si una base de datos tiene pocos productos de frío, la flota sale casi toda convencional. Desactivado, todos los camiones son convencionales.",
               "**Capacidad**: unidades por camión. **Velocidad media** (como máximo 90 km/h) y **coste por km**: valores constantes de la flota. En el mapa los camiones nunca superan 90 km/h en autovía/autopista ni 80 km/h en carretera convencional."])
    d.callout("¿Qué decide el modelo y qué decido yo?", "El modelo decide cuántos camiones hacen falta, qué pedidos lleva cada uno, el orden de las paradas y el reparto de la carga entre compartimentos y cuántos camiones son frigoríficos y cuántos convencionales. "
              "Tú solo describes cómo es un camión (capacidad y velocidad media) y si dispones de frío. El coste por km se calcula solo a partir del precio del gasóleo; "
              "puedes fijarlo a mano desactivando «Coste por km automático».")
    d.h2("Paso 3 · Define la caducidad")
    d.bullets(["**Frescura exigida**: al 100 % basta con llegar antes de la caducidad (enunciado). Con valores menores el cliente exige recibir con más vida útil.",
               "**Fórmula literal del enunciado**: aplica Fecha pedido + fabricación + caducidad. Con ella la mayoría de pedidos son inviables (sirve para demostrarlo).",
               "**Esperas de los camiones**: no se configuran; las decide el modelo. Si un pedido caduca más tarde, su camión puede salir más tarde y atender antes otra ruta, así hacen falta menos camiones. Nunca se pasa la caducidad."])
    d.h2("Paso 1b · Usa tus propios pedidos (opcional)")
    d.p("Por defecto la aplicación toma una muestra de los 500 pedidos de la base de datos. Para planificar **tus** pedidos pulsa **«Usar mis propios pedidos (CSV)»**:")
    d.bullets(["Descarga la **plantilla** y rellénala con una línea por producto de cada pedido: pedido; fecha; destino; producto; cantidad.",
               "El destino puede ser el id, el nombre o una provincia (por ejemplo «Sevilla»); el producto, su id o su nombre. Los catálogos de destinos y productos se descargan desde la misma ventana.",
               "Sube el archivo o pega el texto y pulsa **Validar y usar estos pedidos**. Si hay errores, se listan con su número de línea.",
               "Para volver a la base de datos pulsa **Volver a la base de datos**."], numbered=True)
    d.figure(SHOT / "13_pedidos_propios.png", "Ventana para cargar pedidos propios.", 14.0)
    d.h2("Paso 4 · Elige el motor de rutas")
    d.figure(SHOT / "01_escenario.png", "Los bloques de configuración (desplázate en el panel para ver «Motor de rutas»).", 12.5)
    d.table(["Motor", "Cuándo usarlo"], [
        ["Automático (recomendado)", "Prueba OR-Tools, la red neuronal y la heurística y se queda con el plan más barato. Tarda lo que indique el tiempo de OR-Tools."],
        ["Google OR-Tools", "Plan definitivo. Más calidad; tarda el tiempo máximo configurado (10 s por defecto)."],
        ["Red neuronal propia", "Respuesta casi instantánea; ideal para probar variantes. Entrenada imitando a OR-Tools."],
        ["Vecino más próximo / Un camión por pedido (Opciones avanzadas)", "Referencias para medir cuánto mejora el plan."],
    ], widths=[6.0, 10.6], caption="Motores disponibles.")
    d.h2("Paso 5 · Pulsa «Calcular rutas»")
    d.p("Aparece una animación mientras se calcula. Después el panel muestra los resultados y el mapa dibuja todas las rutas.")
    d.figure(SHOT / "02_resultados.png", "Resultados: KPI, lista de rutas y mapa con todas las rutas.", 16.4)

    d.h1("5. Interpretar los resultados")
    d.table(["Indicador", "Significado"], [
        ["Flota mínima necesaria", "Camiones distintos necesarios, reutilizando cada uno cuando vuelve a la planta. Incluye la inversión estimada."],
        ["Coste de transporte", "Kilómetros × coste por km (+25 % solo en los viajes que van en camión frigorífico) y coste por unidad."],
        ["Distancia total", "Kilómetros de todas las rutas, ida y vuelta."],
        ["Ahorro vs 1 camión/pedido", "Cuánto se ahorra por agrupar entregas frente a enviar un camión por pedido."],
        ["Entregas a tiempo", "Porcentaje de pedidos que llegan antes de caducar. Debe ser 100 %."],
        ["Vida útil consumida", "Parte de la vida útil que ha pasado hasta la entrega: menos es mejor."],
        ["Ocupación media", "Carga media respecto a la capacidad del camión."],
        ["Coste / valor mercancía", "Peso del transporte sobre el valor de lo que se reparte."],
    ], widths=[5.0, 11.6], caption="KPI del panel de resultados.")
    d.h2("5.1 Consultar una ruta")
    d.p("Pulsa una ruta de la lista (o su línea en el mapa). Se resalta con un trazo animado y se numeran las paradas. En la línea de tiempo verás, para cada cliente: "
        "hora de llegada, pedido, número de líneas, unidades por compartimento (ambiente, refrigerado, congelado), valor de la mercancía y el **anillo de vida útil** "
        "con el margen de caducidad. Con **Calles reales** activado (por defecto), todas las rutas siguen las carreteras reales y la seleccionada se colorea según la velocidad de circulación (rojo lento, verde autopista); pasa el ratón por encima para ver los km/h.")
    d.figure(SHOT / "03_ruta_calles_reales.png", "Ruta seleccionada con el trazado por carretera real.", 16.4)
    d.h2("5.2 Simulación de la circulación")
    d.p("Arrastra el reloj de la barra inferior o pulsa el botón de reproducir: los camiones circulan por las carreteras según sus horas de salida y llegada; con una ruta seleccionada, la barra muestra su velocidad en cada momento. "
        "Puedes elegir la velocidad del tiempo: 30 minutos, 1, 3, 12 o 36 horas por cada segundo real (la más lenta permite seguir a cada camión con detalle).")
    d.figure(SHOT / "05_simulacion_camiones.png", "Camiones circulando en un instante de la simulación.", 16.4)
    d.h2("5.3 Flota mínima")
    d.p("Pulsa **Flota** para abrir el diagrama de Gantt: una fila por camión y una barra por viaje. Al pulsar una barra se selecciona su ruta en el mapa.")
    d.figure(SHOT / "04_flota_gantt.png", "Diagrama de flota con la reutilización de camiones.", 16.4)

    d.h1("6. Comparar motores y entender la IA")
    d.h2("6.1 Comparar motores")
    d.p("**Comparar motores** resuelve el mismo escenario con cada motor y muestra coste, flota, tiempo y brecha. La mejor opción por coste se marca con una insignia.")
    d.figure(SHOT / "06_comparativa_motores.png", "Comparativa de motores.", 16.4)
    d.h2("6.2 Informe del modelo")
    d.p("**Modelo IA** explica cómo se ha entrenado la red neuronal: datos usados, comparación con regresión logística y Random Forest, y curva de aprendizaje.")
    d.figure(SHOT / "07_modelo_ia.png", "Informe de entrenamiento y comparación de modelos.", 16.4)

    d.h1("7. Ejemplos de uso")
    d.h2("Ejemplo 1 · Plan diario con OR-Tools")
    d.bullets(["Escenario: 100 pedidos, flota frigorífica, frescura 100 %.", "Motor: Google OR-Tools, 10 s.", "Resultado esperado: rutas de 2–4 paradas, 100 % de entregas a tiempo y la flota mínima en el recuadro destacado."], numbered=True)
    d.h2("Ejemplo 2 · Replanificar con la red neuronal")
    d.bullets(["Escenario: 250 pedidos.", "Motor: Red neuronal propia con 16 intentos.", "Resultado: plan en menos de un segundo; pulsa «Comparar motores» para ver la diferencia con OR-Tools."], numbered=True)
    d.figure(SHOT / "09_red_neuronal.png", "Resultado calculado con la red neuronal propia.", 16.4)
    d.h2("Ejemplo 3 · Cliente exigente con la frescura")
    d.bullets(["Baja «Frescura exigida» al 20 %.", "Calcula de nuevo: aumentan el coste y la flota porque las rutas deben ser más cortas y directas.", "Compara el margen de vida útil en la línea de tiempo."], numbered=True)
    d.figure(SHOT / "10_frescura_estricta.png", "Plan con frescura exigida del 20 %.", 16.4)
    d.h2("Ejemplo 4 · ¿Cuánto cuesta el frío?")
    d.bullets(["Desactiva «Camiones frigoríficos» y calcula.", "Compara coste y flota con el plan con frío."], numbered=True)
    d.figure(SHOT / "11_flota_convencional.png", "Plan con flota convencional (sin separar compartimentos).", 16.4)
    d.h2("Ejemplo 5 · Fórmula literal del enunciado")
    d.bullets(["Activa «Fórmula literal del enunciado».", "Observa el aviso de pedidos inviables: la fabricación termina después de caducar."], numbered=True)
    d.figure(SHOT / "12_formula_literal.png", "Aviso de pedidos inviables con la fórmula literal.", 12.5)
    d.h2("Ejemplo 6 · Tema oscuro")
    d.p("El botón de la luna cambia entre tema claro y oscuro (útil en pantallas de sala de control).")
    d.figure(SHOT / "08_tema_oscuro.png", "Tema oscuro con una ruta seleccionada.", 16.4)

    d.h1("8. Preguntas frecuentes")
    d.table(["Problema", "Solución"], [
        ["La opción «Red neuronal propia» aparece apagada", "Falta el archivo models/neural_policy.npz. Ejecuta python scripts/train_models.py."],
        ["El mapa aparece en blanco", "Comprueba la conexión a internet: el mapa y las carreteras se descargan de OpenFreeMap y OSRM."],
        ["«Calles reales» no dibuja nada", "El servicio público OSRM puede estar saturado: se muestran líneas rectas y se reintenta al volver a pulsar «Calles reales». Las rutas ya calculadas se guardan y cargan al instante."],
        ["OR-Tools tarda más de lo esperado", "Reduce el tiempo máximo en Opciones avanzadas o usa menos pedidos."],
        ["Hay pedidos inviables", "Con frescura muy exigida o la fórmula literal algunos pedidos no pueden servirse; se listan con su motivo."],
        ["Quiero regenerar los datos", "python scripts/build_database.py."],
    ], widths=[6.0, 10.6], caption="Resolución de problemas.")
    d.save(ROOT / "docs" / "Manual_Usuario.docx")
    print("manual written")


if __name__ == "__main__":
    build()
