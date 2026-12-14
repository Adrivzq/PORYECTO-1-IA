# IA Delivery · Planificador de rutas para mercancías perecederas

Prototipo del **Proyecto 1** del Máster en Inteligencia Artificial y Big Data (Stucom).

**IA DELIVERY SL** (Mataró, Barcelona) fabrica alimentos perecederos a corto plazo y reparte hoy a través de
distribuidores externos. Esta herramienta responde a sus dos preguntas:

1. **¿Qué ruta debe hacer cada camión?** Dado un conjunto de pedidos (productos, cantidades, destino y caducidad),
   calcula los viajes que entregan cada pedido completo, con **un único vehículo**, **antes de que caduque** el
   producto más perecedero y al menor coste.
2. **¿Cuántos camiones hay que comprar?** Con los viajes calculados obtiene la **flota mínima** y la inversión
   estimada, teniendo en cuenta que un camión se reutiliza al volver a la planta.

Funciona como un "Google Maps de la distribución": se configura el escenario, se pulsa **Calcular rutas** y el mapa
muestra cada ruta, sus paradas, la hora de llegada, el margen de caducidad, la carga por compartimento y una
simulación de los camiones en circulación.

> El reparto es solo **España peninsular** (47 provincias). Andorra y Portugal quedan fuera del alcance.

## Qué incluye

| Área | Contenido |
|---|---|
| Datos | Base SQLite con 500 pedidos (~100 líneas cada uno), 10.000 productos y 1.547 destinos (1.500 centros logísticos + 1 hub por capital de provincia) |
| Motores de rutas | **Automático** (prueba todos y elige el plan más barato) · **Google OR-Tools** · **red neuronal propia** (MLP entrenada por imitación) · vecino más próximo · un camión por pedido (referencia) |
| Pedidos propios | Carga de un CSV con tus pedidos (plantilla y catálogos descargables); el sistema decide camiones, rutas y reparto del frío |
| Flota | El modelo decide cuántos camiones hacen falta y cómo repartir la carga; el coste por km se calcula solo con el precio del gasóleo (Ministerio para la Transición Ecológica); capacidad y velocidad media constantes, límites de circulación de 90 km/h (autovía y autopista) y 80 km/h (convencional), **flota mixta decidida por el modelo**: camiones frigoríficos de 3 compartimentos (ambiente / refrigerado / congelado, dimensionados según la mezcla de productos) solo para los viajes con frío y camiones convencionales para el resto |
| Caducidad | Fecha de caducidad del pedido = la del producto que antes caduca. Exigencia de frescura configurable |
| Interfaz | Mapa a pantalla completa, rutas sobre carreteras reales (OSRM) coloreadas por velocidad de circulación, mapa realista (OpenStreetMap), simulación de los camiones sobre la carretera, simulación temporal, diagrama de flota, comparador de motores e informe del modelo |
| Calidad | 72 pruebas automáticas (unitarias, integración y aceptación) |
| Documentación (en inglés) | Informe técnico `docs/Project_Report.docx` · manual de usuario `docs/User_Manual.docx` · guía de instalación y despliegue `docs/Installation_and_Deployment_Guide.docx` |
| Vídeo | `docs/video/`: demo de unos 3,5 min (recorrido comercial, casos de uso, pruebas y funcionamiento interno), en inglés y en español con subtítulos `.srt` |

## Puesta en marcha

Requisitos: Python 3.12 (3.10+ funciona) y conexión a internet para los mapas.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Abre <http://127.0.0.1:8000>. La base de datos (`data/clean/ia_delivery.db`) y los pesos de la red neuronal
(`models/neural_policy.npz`) ya están en el repositorio.

### Regenerar la base de datos

```powershell
python scripts/build_database.py
```

Convierte el volcado MySQL original (`data/raw/BDIADelivery_MySQL.sql`) a SQLite, deja solo España, añade un hub
por capital de provincia, la clase térmica de cada producto y completa hasta los 500 pedidos simultáneos del enunciado.

La clase térmica (ambiente / refrigerado / congelado) **no existe en la base original**: se deduce de la familia del
producto (`PRODUCT_FAMILY_CLASS` en `src/config.py`).

### Base de prueba con la mitad de pedidos de frío

```powershell
python scripts/make_test_database.py
python scripts/build_database.py data/clean/BDIADelivery_prueba_500_mitad_frio.sql data/clean/prueba.db
$env:DB_PATH = "data/clean/prueba.db"; python run.py
```

Genera un volcado con el mismo esquema que el de los profesores: 500 pedidos, 250 solo con producto ambiente y 250 solo con frío.
También deja un CSV plano con todos los campos (coordenadas incluidas) que se puede subir con «Usar mis pedidos».

### Reentrenar la red neuronal y regenerar los resultados

```powershell
pip install -r requirements-dev.txt
python scripts/train_models.py            # 1.800 escenarios, 3 arquitecturas, 40 escenarios de evaluación
python scripts/train_models.py --reuse-labels   # repite solo el entrenamiento con los escenarios ya etiquetados
python scripts/benchmark.py
python scripts/make_figures.py             # figuras en español; con --lang en, en inglés
python scripts/capture_screenshots.py http://127.0.0.1:8000   # capturas de la interfaz (con el servidor en marcha)
```

El etiquetado con OR-Tools es lo más lento (unos 35 minutos con 6 procesos) y necesita unos 6 GB de RAM libres.
Se guarda por tandas en `models/labelled_partial.pkl` y se puede reanudar; cada red entrenada se guarda en
`models/mlp_checkpoints.pkl`. Los pesos anteriores se conservan en `models/neural_policy_v1.npz` para comparar la
versión 1 con la 2 sobre los mismos escenarios (ver el informe técnico).

**Qué hace el entrenamiento:** la red imita a OR-Tools. Los escenarios mezclan pedidos de ambiente y de frío, flota
mixta, 30–120 pedidos, 3 capacidades y 4 niveles de frescura. Se entrena con entropía cruzada sobre un softmax entre
candidatos, optimizador Adam, tasa de aprendizaje adaptativa y parada temprana, y se evalúa por escenarios completos.

### Pruebas

```powershell
pip install -r requirements-dev.txt
python -m pytest                      # 72 pruebas: unitarias, integración y aceptación
python scripts/run_tests_report.py    # además guarda docs/test_results.json con resultados y cobertura
```

### Configuración y despliegue

La aplicación lee variables de entorno (o un fichero `.env`, ver `.env.example`): `HOST`, `PORT`, `DB_PATH`,
`CACHE_DIR` (cachés de carreteras y precio del gasóleo) y `OSRM_URL` (servidor de rutas propio en lugar del público).
Para varios usuarios: `uvicorn src.api:app --host 0.0.0.0 --port 8000 --workers 4`. Hay un `Dockerfile` y un
`docker-compose.yml` (`docker compose up --build`), **no probados** porque en la máquina de desarrollo no hay Docker.
La guía completa (servicio systemd/Windows, nginx con HTTPS, solución de problemas) está en
`docs/Installation_and_Deployment_Guide.docx`.


## Cómo funciona

```
pedidos ──► fechas de fabricación y caducidad ──► matriz de distancias ──► filtro de pedidos inviables
        ──► motor de rutas (OR-Tools | red neuronal) ──► validación ──► flota mínima ──► KPIs + mapa
```

* **Modelo del problema**: ruteo de vehículos con capacidad (por compartimento) y fecha límite de entrega por pedido,
  desde un único almacén (Mataró). Un pedido nunca se divide entre camiones.
* **Fechas**: la fabricación empieza el día siguiente al pedido y dura el tiempo de su producto más lento; el camión
  sale cuando todo el pedido está listo. La vida útil se cuenta desde la fabricación *just-in-time* de cada línea
  (ver el informe técnico: aplicar la fórmula literal del enunciado deja el 100 % de los pedidos inviables).
* **Flota mínima**: los viajes se asignan a camiones reutilizando cada camión cuando regresa a la planta
  (opcionalmente se permite retrasar una salida dentro de su margen de caducidad).
* **Red neuronal**: en cada paso puntúa a los pedidos candidatos y elige el siguiente destino del camión (o volver a la
  planta). Se entrena imitando las rutas que calcula OR-Tools sobre cientos de escenarios aleatorios y se ejecuta en
  NumPy, sin necesidad de PyTorch.

## Estructura del repositorio

```
src/                 Núcleo de la aplicación
  api.py             API FastAPI y servidor del frontend
  service.py         Casos de uso: planificar, comparar, previsualizar
  instance.py        Construcción del problema (fechas, distancias, compartimentos)
  evaluation.py      Validación de rutas, KPIs y asignación de flota
  repository.py      Acceso a la base de datos
  roads.py, fuel.py  Rutas por carretera (OSRM) y precio del gasóleo, con caché local
  solvers/           OR-Tools, constructor de rutas, red neuronal y heurísticas
  ml/                Generación de escenarios y entrenamiento
web/                 Frontend (HTML, CSS y JavaScript sin build)
tests/               Pruebas unitarias, de integración y de aceptación
scripts/             Base de datos, entrenamiento, benchmark, figuras, capturas e informe de pruebas
data/
  raw/               Volcado MySQL original
  clean/             Base SQLite de trabajo y escenario de prueba de 500 pedidos (SQL, CSV y base)
models/              Pesos entrenados (v1 y v2) e informe de entrenamiento
docs/                Informe técnico, manual de usuario, guía de instalación, benchmark, resultados de
                     pruebas, figuras (`figures/` en español, `figures_en/` en inglés), capturas y vídeo
Dockerfile, docker-compose.yml, .env.example, run.py, requirements*.txt
```

## API

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/meta` | Planta, motores disponibles, valores por defecto y resumen de datos |
| POST | `/api/scenario` | Pedidos del escenario y pedidos inviables |
| POST | `/api/plan` | Calcula rutas, flota y KPIs con el motor elegido |
| POST | `/api/roads` | Trazado por carretera, tiempos y velocidades de una ruta (OSRM con caché local) |
| POST | `/api/import` | Valida un CSV de pedidos propios y lo convierte en pedidos |
| GET | `/api/orders/template.csv` | Plantilla de pedidos |
| GET | `/api/catalog/destinos.csv` · `/api/catalog/productos.csv` | Catálogos de destinos y productos |
| POST | `/api/compare` | Resuelve el mismo escenario con varios motores |
| GET | `/api/model-report` | Informe de entrenamiento y comparación de modelos |

## Equipo y gestión

El trabajo se organiza con *issues* de GitHub por entregable (datos, motores, IA, interfaz, pruebas y documentación).

## Licencia

Proyecto académico del Máster de FP en Inteligencia Artificial y Big Data (Stucom).
