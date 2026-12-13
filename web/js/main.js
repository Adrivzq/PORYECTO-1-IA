import { api } from "./api.js";
import { MapView } from "./map.js";
import { renderGantt, renderCompare, renderModels, playIcon } from "./charts.js";
import { ICONS, hydrateIcons } from "./icons.js";
import { fmt, eur, eurShort, dateTime, duration, routeColor, setPriorityColors, clockAt, paintRange } from "./format.js";

const $ = (id) => document.getElementById(id);
const S = {
  meta: null, scenario: null, plan: null, selected: null, engine: "auto", custom: null, costAuto: true, autoCost: 1.15, orders: 100, seed: 1,
  roads: true, playing: false, speed: 3, clock: 0, range: [0, 1], gantt: null, theme: "light",
};

const CLASS_LABEL = { ambient: "Ambiente", chilled: "Refrigerado", frozen: "Congelado", all: "Carga" };
const CLASS_ICON = { ambient: "sunSmall", chilled: "box", frozen: "snow" };
const fleetBreakdown = (k) => k.fleet_refrigerated && k.fleet_conventional
  ? `${k.fleet_refrigerated} frigoríficos + ${k.fleet_conventional} convencionales`
  : k.fleet_refrigerated ? "todos frigoríficos" : "todos convencionales";
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const labelOf = (stop) => (/^\d+$/.test(stop.order_label) ? `#${stop.order_label}` : stop.order_label);
const ENGINE_ICON = { auto: "route", ortools: "cpu", neural: "net" };
const ENGINE_COPY = {
  auto: "Prueba OR-Tools, la red neuronal y la heurística, y se queda con el plan más barato. Recomendado.",
  ortools: "Optimizador de Google con búsqueda local guiada. Máxima calidad, tarda unos segundos.",
  neural: "Política aprendida que imita a OR-Tools. Respuesta casi instantánea.",
};

let map;
let scenarioTimer;

function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (el.hidden = true), 3200);
}

function requestBody() {
  return {
    engine: S.engine, n_orders: S.orders, seed: S.seed,
    time_limit_s: Number($("limit").value), samples: Number($("samples").value),
    capacity_units: Number($("capacity").value), cost_per_km: S.costAuto ? null : Number($("cost").value),
    speed_kmh: Number($("speed").value), refrigerated: $("refrigerated").checked,
    freshness: Number($("fresh").value) / 100, expiry_mode: $("literal").checked ? "literal" : "jit",
    ...(S.custom ? { orders: S.custom } : {}),
  };
}

/* ---------- Setup panel ---------- */
function syncLabels() {
  $("v-capacity").textContent = `${fmt(Number($("capacity").value))} uds`;
  $("v-speed").textContent = `${$("speed").value} km/h`;
  const cost = $("cost");
  cost.disabled = S.costAuto;
  if (S.costAuto) cost.value = Math.min(Math.max(S.autoCost, Number(cost.min)), Number(cost.max));
  const costValue = S.costAuto ? S.autoCost : Number(cost.value);
  $("v-cost").textContent = `${fmt(costValue, 2)} €/km${S.costAuto ? " · auto" : ""}`;
  $("truck-summary").textContent = `Características del camión · ${fmt(Number($("capacity").value))} uds · ${$("speed").value} km/h · ${fmt(costValue, 2)} €/km`;
  const fuel = S.meta.fuel;
  $("fuel-text").textContent = !S.costAuto ? "Fijado a mano en las características del camión"
    : fuel.live ? `Gasóleo ${fmt(fuel.price, 3)} €/l (media en España, ${fuel.date}) → ${fmt(S.autoCost, 2)} €/km`
      : `Gasóleo ${fmt(fuel.price, 3)} €/l (precio de referencia; el Ministerio no responde ahora) → ${fmt(S.autoCost, 2)} €/km`;
  const fresh = Number($("fresh").value);
  $("v-fresh").textContent = fresh === 100 ? "100 % · enunciado" : `${fresh} %`;
  $("fresh-hint").textContent = fresh === 100
    ? "Basta con llegar antes de la fecha de caducidad del producto más perecedero."
    : `El pedido debe llegar habiendo consumido como máximo el ${fresh} % de su vida útil restante.`;
  $("v-limit").textContent = `${$("limit").value} s`;
  $("v-samples").textContent = $("samples").value;
  document.querySelectorAll("input[type=range]").forEach(paintRange);
  renderCompartments();
}

function renderCompartments() {
  const el = $("compartments");
  const refrigerated = $("refrigerated").checked;
  el.classList.toggle("single", !refrigerated);
  if (!refrigerated) {
    el.innerHTML = `<div style="flex:1">Solo convencionales · carga única</div>`;
    return;
  }
  const shares = S.scenario?.layout ?? S.meta.compartments;
  el.innerHTML = Object.entries(shares).map(([key, share]) =>
    `<div class="c-${key}" style="flex:${share}" title="${CLASS_LABEL[key]}">${share >= 0.15 ? CLASS_LABEL[key] + " " : ""}${Math.round(share * 100)}%</div>`).join("");
}

function renderEngines() {
  const main = S.meta.engines.filter((e) => ENGINE_COPY[e.id]);
  $("engines").innerHTML = main.map((e) => `
    <button class="engine ${e.id === "auto" ? "wide" : ""} ${S.engine === e.id ? "on" : ""} ${e.available ? "" : "off"}" data-engine="${e.id}">
      <span class="e-ic">${ICONS[ENGINE_ICON[e.id]]}</span><b>${e.label}</b>
      <small>${e.available ? ENGINE_COPY[e.id] : "Modelo sin entrenar"}</small></button>`).join("");
  const rest = S.meta.engines.filter((e) => !ENGINE_COPY[e.id]);
  $("mini-engines").innerHTML = rest.map((e) =>
    `<button class="${S.engine === e.id ? "on" : ""}" data-engine="${e.id}">${e.label}</button>`).join("");
  document.querySelectorAll("[data-engine]").forEach((b) => (b.onclick = () => {
    S.engine = b.dataset.engine;
    renderEngines();
  }));
  $("row-limit").hidden = S.engine !== "ortools" && S.engine !== "auto";
  $("row-samples").hidden = S.engine !== "neural";
}

async function refreshScenario() {
  try {
    const data = await api.scenario(requestBody());
    S.scenario = data;
    const provinces = new Set(data.orders.map((o) => o.province)).size;
    $("scenario-chips").innerHTML = [
      [fmt(data.orders.length), "pedidos servibles"], [fmt(data.totals.units), "unidades"],
      [eurShort(data.totals.value), "valor mercancía"], [fmt(provinces), "provincias"],
    ].map(([v, l]) => `<div class="chip"><b>${v}</b><span>${l}</span></div>`).join("");
    const note = $("rejected-note");
    note.hidden = data.rejected.length === 0;
    if (data.rejected.length) {
      const reasons = [...new Set(data.rejected.map((r) => r.reason))].join(" · ");
      note.innerHTML = `<details><summary>${data.rejected.length} pedidos inviables</summary>${reasons}</details>`;
    }
    renderCompartments();
    if (!S.plan) {
      map.showScenario(data.orders);
      map.fitAll();
    }
  } catch (error) {
    toast(error.message);
  }
}

const queueScenario = () => {
  clearTimeout(scenarioTimer);
  scenarioTimer = setTimeout(refreshScenario, 250);
};

/* ---------- Run ---------- */
async function run() {
  const body = requestBody();
  const overlay = $("loading");
  $("loading-title").textContent = S.engine === "auto" ? "Buscando el plan más rentable…" : S.engine === "ortools" ? "Optimizando con OR-Tools…" :
    S.engine === "neural" ? "Construyendo rutas con la red neuronal…" : "Calculando rutas…";
  $("loading-sub").textContent = `${body.n_orders} pedidos · ${body.refrigerated ? "flota frigorífica" : "flota convencional"}`;
  const bar = $("loading-bar");
  bar.style.width = "4%";
  overlay.hidden = false;
  const expected = S.engine === "ortools" ? body.time_limit_s * 1000 + 800 : S.engine === "auto" ? body.time_limit_s * 1000 + 2500 : 1500;
  const started = performance.now();
  const ticker = setInterval(() => (bar.style.width = `${Math.min(92, ((performance.now() - started) / expected) * 100)}%`), 200);
  try {
    const plan = await api.plan(body);
    S.plan = plan;
    showResults();
    startRoadLoading();
  } catch (error) {
    toast(error.message);
  } finally {
    clearInterval(ticker);
    overlay.hidden = true;
  }
}

/* ---------- Results ---------- */
function kpi(label, value, sub = "", extra = "", cls = "") {
  return `<div class="kpi ${cls}"><div class="k-label">${label}</div><div class="k-value">${value}</div>${sub ? `<div class="k-sub">${sub}</div>` : ""}${extra}</div>`;
}

function showResults() {
  const { kpis, routes, rejected } = S.plan;
  const engine = S.meta.engines.find((e) => e.id === kpis.engine);
  $("view-setup").hidden = true;
  $("view-results").hidden = false;
  $("res-title").textContent = `${kpis.orders} pedidos · ${kpis.trips} rutas`;
  const chosen = S.meta.engines.find((e) => e.id === kpis.engine_chosen);
  const engineText = kpis.engine === "auto" ? `Automático · mejor plan: ${chosen.label}` : engine.label;
  $("res-sub").textContent = `${engineText} · calculado en ${fmt(kpis.seconds, kpis.seconds < 1 ? 2 : 1)} s${kpis.valid ? "" : " · ⚠ solución no válida"}`;
  $("kpis").innerHTML = `
    <div class="kpi hero"><div><div class="k-label">FLOTA MÍNIMA NECESARIA</div><div class="k-value">${plural(kpis.fleet, "camión", "camiones")}</div>
      <div class="k-sub">${fleetBreakdown(kpis)} · ${kpis.trips} viajes · inversión ≈ ${eurShort(kpis.investment)}</div></div>
      <span class="hero-art" style="width:54px">${ICONS.truck.replace('stroke-width="2"', 'stroke-width="1.4"')}</span></div>
    ${kpi("COSTE DE TRANSPORTE", eur(kpis.cost), `${fmt(kpis.cost_per_unit, 3)} € por unidad`)}
    ${kpi("DISTANCIA TOTAL", `${fmt(kpis.km)} km`, `${fmt(kpis.km / kpis.trips)} km por ruta`)}
    ${kpi("AHORRO vs 1 CAMIÓN/PEDIDO", `${fmt(kpis.saving_vs_single_pct, 1)} %`, "por consolidar entregas", "", "good")}
    ${kpi("ENTREGAS A TIEMPO", `${fmt(kpis.on_time_pct, 1)} %`, `vida útil consumida ${fmt(kpis.avg_shelf_used_pct, 1)} %`, "", kpis.on_time_pct < 100 ? "bad" : "good")}
    ${kpi("OCUPACIÓN MEDIA", `${fmt(kpis.avg_load_pct, 0)} %`, "de la capacidad", `<div class="meter"><i style="width:${kpis.avg_load_pct}%"></i></div>`)}
    ${kpi("COSTE / VALOR MERCANCÍA", `${fmt(kpis.logistics_pct_of_value, 2)} %`, eurShort(kpis.goods_value))}`;
  const note = $("res-rejected");
  note.hidden = rejected.length === 0;
  note.innerHTML = rejected.length ? `<details><summary>${rejected.length} pedidos no se pueden servir</summary>${[...new Set(rejected.map((r) => r.reason))].join(" · ")}</details>` : "";
  $("routes-count").textContent = `${plural(routes.length, "viaje", "viajes")} · ${plural(kpis.fleet, "camión", "camiones")}`;
  setPriorityColors(routes);
  renderRouteList();
  map.serviceHours = S.meta.fleet.service_hours;
  map.showPlan(routes);
  map.fitAll();
  S.range = [Math.min(...routes.map((r) => r.depart_h)), Math.max(...routes.map((r) => r.depart_h + r.duration_h))];
  S.clock = S.range[0];
  $("dock").hidden = false;
  $("clock").value = 0;
  paintRange($("clock"));
  updateClock();
  selectRoute(null);
}

function loadBar(route) {
  const total = Object.values(route.capacity).reduce((a, b) => a + b, 0);
  return Object.entries(route.load).map(([k, v]) =>
    `<i style="width:${(v / total) * 100}%;background:${k === "all" ? "var(--accent)" : `var(--${k})`}" title="${CLASS_LABEL[k]}: ${fmt(v)} uds"></i>`).join("");
}

function renderRouteList() {
  $("routes").innerHTML = S.plan.routes.map((r) => `
    <div class="route" data-id="${r.id}" style="--rc:${routeColor(r.id)}">
      <button class="route-top">
        <span class="dot"></span><span><b>Ruta ${r.id}</b> <small>· Camión ${r.truck} · ${r.truck_type === "refrigerated" ? "frigorífico" : "convencional"}</small></span>
        <small>${dateTime(r.depart)}</small>
        <div class="r-meta"><span>${plural(r.stops.length, "parada", "paradas")}</span><span>${fmt(r.km)} km</span><span>${eur(r.cost)}</span><span>${duration(r.duration_h)}</span></div>
        <div class="loadbar">${loadBar(r)}</div>
      </button>
      <div class="route-detail" hidden></div>
    </div>`).join("");
  document.querySelectorAll(".route-top").forEach((b) => (b.onclick = () => {
    const id = Number(b.parentElement.dataset.id);
    selectRoute(S.selected === id ? null : id);
  }));
}

function ring(pct) {
  const used = Math.min(Math.max(pct, 0), 100);
  const color = used < 40 ? "var(--good)" : used < 75 ? "var(--warn)" : "var(--bad)";
  return `<span class="ring" style="--p:${used};--c:${color}" title="Vida útil consumida al llegar"><span>${Math.round(used)}</span></span>`;
}

function detailHtml(route) {
  const refrigerated = S.plan.compartments.length > 1;
  const stops = route.stops.map((s, i) => {
    const tags = refrigerated
      ? ["ambient", "chilled", "frozen"].filter((k) => s[k] > 0).map((k) => `<span class="tag ${k}">${fmt(s[k])}</span>`).join("")
      : `<span class="tag plain">${fmt(s.units)} uds</span>`;
    return `<div class="t-item">
      <div class="t-title"><span>${i + 1}. ${s.name}</span><small>${dateTime(s.arrival)}</small></div>
      <div class="t-sub">Pedido ${labelOf(s)} · ${s.province} · ${s.lines} líneas</div>
      <div class="t-cargo">${tags}<span class="tag plain">${eur(s.value)}</span>
        <span class="fresh">${ring(s.shelf_used_pct)} margen ${duration(Math.max(s.margin_h, 0))}</span></div></div>`;
  }).join("");
  return `<div class="road-stats" id="road-stats-${route.id}"></div><div class="timeline">
    <div class="t-item depot"><div class="t-title"><span>Salida de Mataró</span><small>${dateTime(route.depart)}</small></div>
      <div class="t-sub">${fmt(route.units)} uds cargadas · ${eur(route.value)} de mercancía · ${fmt(route.load_pct)} % de ocupación</div></div>
    ${stops}
    <div class="t-item depot"><div class="t-title"><span>Regreso a la planta</span><small>${dateTime(route.return)}</small></div>
      <div class="t-sub">${fmt(route.km)} km · ${eur(route.cost)} · ${duration(route.duration_h)}</div></div></div>`;
}

async function selectRoute(id, fit = true) {
  S.selected = id;
  document.querySelectorAll(".route").forEach((el) => {
    const on = Number(el.dataset.id) === id;
    el.classList.toggle("on", on);
    const detail = el.querySelector(".route-detail");
    detail.hidden = !on;
    if (on) {
      if (!detail.innerHTML) detail.innerHTML = detailHtml(S.plan.routes.find((r) => r.id === id));
      el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  });
  map.select(id, fit);
  updateRoadStats(id);
  updateLegend();
}

/* ---------- Real roads ---------- */
const roadJob = { token: 0, queue: [], done: 0, total: 0, warned: false };

function updateRoadProgress() {
  const label = $("roads-label");
  const loading = S.roads && roadJob.done < roadJob.total;
  label.textContent = loading ? `Calles reales ${roadJob.done}/${roadJob.total}` : "Calles reales";
}

function startRoadLoading() {
  roadJob.token += 1;
  roadJob.warned = false;
  const routes = S.plan.routes;
  roadJob.queue = routes.filter((r) => !map.real.has(r.id)).map((r) => r.id);
  roadJob.total = routes.length;
  roadJob.done = routes.length - roadJob.queue.length;
  updateRoadProgress();
  if (!S.roads) return;
  for (let i = 0; i < 3; i += 1) roadWorker(roadJob.token);
}

function nextRoadId() {
  const first = roadJob.queue.indexOf(S.selected);
  return first >= 0 ? roadJob.queue.splice(first, 1)[0] : roadJob.queue.shift();
}

async function roadWorker(token) {
  while (token === roadJob.token) {
    const id = nextRoadId();
    if (id === undefined) return;
    await loadRoad(id, token);
  }
}

async function loadRoad(id, token) {
  const route = S.plan.routes.find((r) => r.id === id);
  const depot = [S.plan.depot.lon, S.plan.depot.lat];
  const points = [depot, ...route.stops.map((s) => [s.lon, s.lat]), depot];
  try {
    const data = await api.roads(points);
    if (token !== roadJob.token) return;
    map.setRealGeometry(id, data);
    updateRoadStats(id);
    updateLegend();
  } catch (error) {
    if (token !== roadJob.token) return;
    map.setRoadFailed(id);
    if (!roadJob.warned) {
      roadJob.warned = true;
      toast("Servicio de carreteras no disponible: se muestra el trazado directo");
    }
  }
  if (token === roadJob.token) {
    roadJob.done += 1;
    updateRoadProgress();
  }
}

function updateRoadStats(id) {
  const box = document.getElementById(`road-stats-${id}`);
  if (!box) return;
  const data = map.real.get(id);
  const route = S.plan.routes.find((r) => r.id === id);
  if (!data || !S.roads) {
    box.innerHTML = S.roads ? "Calculando el trazado por carretera…" : "Activa «Calles reales» para ver el trazado por carretera.";
    return;
  }
  const avg = data.km / data.hours;
  box.innerHTML = `Por carretera: <b>${fmt(data.km)} km</b> · <b>${duration(data.hours)}</b> al volante · media <b>${fmt(avg)} km/h</b> · máx. <b>${Math.max(...data.seg_kmh)} km/h</b><br>
    Estimado en el plan: ${fmt(route.km)} km`;
}

function updateLegend() {
  $("speed-legend").hidden = !(S.roads && S.selected !== null && map.real.has(S.selected));
}

/* ---------- Simulation clock ---------- */
function updateClock() {
  const label = clockAt(S.plan.t0, S.clock);
  $("clock-label").textContent = `${new Intl.DateTimeFormat("es-ES", { weekday: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(label).replace(".", "")}`;
  const info = map.setClock(S.clock).find((t) => t.id === S.selected);
  const badge = $("speed-now");
  badge.hidden = !info;
  if (info) badge.textContent = info.stopped ? "Entregando…" : S.roads ? `${info.kmh} km/h` : "";
  S.gantt?.setNow(S.clock);
}

function setPlaying(value) {
  S.playing = value;
  $("play").innerHTML = playIcon(value);
  if (value) {
    S.last = performance.now();
    requestAnimationFrame(tick);
  }
}

function tick(now) {
  if (!S.playing) return;
  const dt = (now - S.last) / 1000;
  S.last = now;
  S.clock += dt * S.speed;
  if (S.clock > S.range[1]) S.clock = S.range[0];
  $("clock").value = ((S.clock - S.range[0]) / (S.range[1] - S.range[0])) * 1000;
  paintRange($("clock"));
  updateClock();
  requestAnimationFrame(tick);
}

/* ---------- Sheets and modals ---------- */
function openFleet() {
  const { kpis, routes } = S.plan;
  $("sheet-title").textContent = `Flota mínima: ${plural(kpis.fleet, "camión", "camiones")}`;
  $("sheet-sub").textContent = `${fleetBreakdown(kpis)} · ${kpis.trips} viajes planificados · pico de ${kpis.peak_fleet} camiones circulando a la vez · inversión estimada ${eurShort(kpis.investment)}${kpis.delay_h ? ` · espera máxima elegida: ${kpis.delay_h} h` : ""}`;
  S.gantt = renderGantt(S.plan, (id) => { selectRoute(id); });
  $("sheet-body").replaceChildren(S.gantt.el);
  $("sheet").hidden = false;
  S.gantt.setNow(S.clock);
}

/* ---------- Own orders ---------- */
function updateCustomUi() {
  const active = Boolean(S.custom);
  $("btn-custom").hidden = active;
  $("custom-note").hidden = !active;
  $("seg-orders").classList.toggle("disabled", active);
  $("shuffle").disabled = active;
  if (active) $("custom-count").textContent = `Usando ${fmt(S.custom.length)} pedidos propios`;
}

function clearCustom() {
  S.custom = null;
  updateCustomUi();
  refreshScenario();
}

function openCustom() {
  openModal(`
    <h2>Usar mis propios pedidos</h2>
    <p class="lead">Sube un CSV con una línea por cada producto de cada pedido. El sistema calcula las caducidades, reparte la carga en los compartimentos y decide los camiones y las rutas.</p>
    <div class="import-grid">
      <div class="import-step"><b>1 · Descarga la plantilla</b>
        <p>Columnas: <code>pedido; fecha; destino; producto; cantidad</code></p>
        <a class="pill" href="/api/orders/template.csv" download>Plantilla de pedidos</a>
        <p class="small">Destino: id, nombre o provincia (por ejemplo «Sevilla»). Producto: id o nombre. Fecha: AAAA-MM-DD o DD/MM/AAAA. Consulta los catálogos:
          <a href="/api/catalog/destinos.csv" download>destinos</a> · <a href="/api/catalog/productos.csv" download>productos</a></p></div>
      <div class="import-step"><b>2 · Sube o pega tus pedidos</b>
        <input type="file" id="import-file" accept=".csv,.txt">
        <textarea id="import-text" rows="9" placeholder="pedido;fecha;destino;producto;cantidad"></textarea></div>
    </div>
    <div id="import-result" class="import-result"></div>
    <button class="primary import-go" id="import-go"><span class="run-label">Validar y usar estos pedidos</span></button>`);
  $("import-file").onchange = async (e) => {
    if (e.target.files[0]) $("import-text").value = await e.target.files[0].text();
  };
  $("import-go").onclick = async () => {
    const text = $("import-text").value.trim();
    const box = $("import-result");
    if (!text) { box.innerHTML = `<p class="err">Sube un archivo o pega los pedidos.</p>`; return; }
    try {
      const data = await api.importOrders(text);
      if (data.errors.length) {
        box.innerHTML = `<p class="err"><b>Hay que corregir ${data.errors.length} problemas:</b></p><ul class="err">${data.errors.map((m) => `<li>${m}</li>`).join("")}</ul>`;
        return;
      }
      S.custom = data.orders;
      $("modal").hidden = true;
      updateCustomUi();
      toast(`${data.orders.length} pedidos cargados (${fmt(data.lines)} líneas)`);
      refreshScenario();
    } catch (error) {
      box.innerHTML = `<p class="err">${error.message}</p>`;
    }
  };
}

function openModal(html) {
  $("modal-body").innerHTML = html;
  $("modal").hidden = false;
}

async function openCompare() {
  const overlay = $("loading");
  $("loading-title").textContent = "Comparando motores…";
  $("loading-sub").textContent = "Se resuelve el mismo escenario con cada motor";
  $("loading-bar").style.width = "30%";
  overlay.hidden = false;
  try {
    const data = await api.compare({ ...requestBody(), time_limit_s: Math.min(Number($("limit").value), 20) });
    openModal(renderCompare(data, S.meta.engines));
  } catch (error) {
    toast(error.message);
  } finally {
    overlay.hidden = true;
  }
}

async function openModels() {
  try {
    openModal(renderModels(await api.modelReport()));
  } catch (error) {
    toast("Entrena el modelo con scripts/train_models.py para ver su informe");
  }
}

function setTheme(theme) {
  S.theme = theme;
  document.documentElement.dataset.theme = theme;
  $("btn-theme").querySelector(".ic").innerHTML = ICONS[theme === "dark" ? "sun" : "moon"];
  localStorage.setItem("theme", theme);
  map?.setTheme(theme);
}

/* ---------- Boot ---------- */
async function boot() {
  hydrateIcons();
  $("logo").innerHTML = ICONS.logo;
  $("shuffle").innerHTML = ICONS.dice;
  $("back").innerHTML = ICONS.back;
  $("play").innerHTML = playIcon(false);
  S.meta = await api.meta();
  S.autoCost = S.meta.fleet.cost_per_km;
  if (!S.meta.engines.find((e) => e.id === "neural").available && S.engine === "neural") S.engine = "ortools";
  const stored = localStorage.getItem("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  S.theme = stored;
  document.documentElement.dataset.theme = stored;
  $("btn-theme").querySelector(".ic").innerHTML = ICONS[stored === "dark" ? "sun" : "moon"];
  map = new MapView("map", { onSelect: (id) => selectRoute(id) }, stored);
  await map.loaded;
  map.setDepot(S.meta.depot);
  renderEngines();
  syncLabels();
  await refreshScenario();

  document.querySelectorAll("#view-setup input[type=range]").forEach((el) => el.addEventListener("input", () => { syncLabels(); queueScenario(); }));
  ["refrigerated", "literal"].forEach((id) => $(id).addEventListener("change", () => { syncLabels(); queueScenario(); }));
  $("cost-auto").addEventListener("change", (e) => { S.costAuto = e.target.checked; syncLabels(); queueScenario(); });
  $("seg-orders").onclick = (e) => {
    if (!e.target.dataset.v) return;
    S.orders = Number(e.target.dataset.v);
    [...$("seg-orders").children].forEach((b) => b.classList.toggle("on", b === e.target));
    queueScenario();
  };
  $("shuffle").onclick = () => { S.seed += 1; queueScenario(); };
  $("btn-custom").onclick = openCustom;
  $("custom-clear").onclick = clearCustom;
  $("run").onclick = run;
  $("back").onclick = () => {
    roadJob.token += 1;
    $("speed-legend").hidden = true;
    $("speed-now").hidden = true;
    setPlaying(false);
    S.plan = null;
    S.gantt = null;
    $("view-results").hidden = true;
    $("view-setup").hidden = false;
    $("dock").hidden = true;
    $("sheet").hidden = true;
    map.clearPlan();
    refreshScenario();
  };
  $("btn-theme").onclick = () => setTheme(S.theme === "dark" ? "light" : "dark");
  $("btn-roads").classList.add("on");
  $("btn-roads").onclick = () => {
    S.roads = !S.roads;
    $("btn-roads").classList.toggle("on", S.roads);
    map.setRoadsOn(S.roads);
    if (S.plan) {
      if (S.roads) startRoadLoading(); else roadJob.token += 1;
      updateRoadProgress();
      updateRoadStats(S.selected);
      updateLegend();
    }
  };
  $("btn-compare").onclick = openCompare;
  $("btn-models").onclick = openModels;
  $("btn-fleet").onclick = () => ($("sheet").hidden ? openFleet() : ($("sheet").hidden = true));
  $("sheet-close").onclick = () => ($("sheet").hidden = true);
  $("modal-close").onclick = () => ($("modal").hidden = true);
  $("modal").onclick = (e) => { if (e.target.id === "modal") $("modal").hidden = true; };
  $("play").onclick = () => setPlaying(!S.playing);
  $("clock").oninput = (e) => {
    S.clock = S.range[0] + (e.target.value / 1000) * (S.range[1] - S.range[0]);
    paintRange(e.target);
    updateClock();
  };
  $("seg-speed").onclick = (e) => {
    if (!e.target.dataset.v) return;
    S.speed = Number(e.target.dataset.v);
    [...$("seg-speed").children].forEach((b) => b.classList.toggle("on", b === e.target));
  };
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { $("modal").hidden = true; $("sheet").hidden = true; selectRoute(null); }
  });
}

boot().catch((error) => toast(error.message));
