import { routeColor, fmt, eur } from "./format.js";

const STYLES = {
  light: "https://tiles.openfreemap.org/styles/liberty",
  dark: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
};
const EMPTY = { type: "FeatureCollection", features: [] };
const DASH_SEQUENCE = [
  [0, 4, 3], [0.5, 4, 2.5], [1, 4, 2], [1.5, 4, 1.5], [2, 4, 1], [2.5, 4, 0.5], [3, 4, 0],
  [0, 0.5, 3, 3.5], [0, 1, 3, 3], [0, 1.5, 3, 2.5], [0, 2, 3, 2], [0, 2.5, 3, 1.5], [0, 3, 3, 1], [0, 3.5, 3, 0.5],
];

export class MapView {
  constructor(container, handlers, theme = "light") {
    this.handlers = handlers;
    this.theme = theme;
    this.depot = null;
    this.orders = [];
    this.routes = [];
    this.selected = null;
    this.real = new Map();
    this.failed = new Set();
    this.roadsOn = true;
    this.renderTimer = null;
    this.markers = [];
    this.timeline = [];
    this.flowStep = -1;
    this.serviceHours = 0.75;
    this.map = new maplibregl.Map({
      container, style: STYLES[theme], center: [-3.7, 40.2], zoom: 5.3, minZoom: 4, attributionControl: { compact: true },
    });
    this.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");
    this.map.on("style.load", () => this.installLayers());
    this.loaded = new Promise((resolve) => this.map.once("load", resolve));
    requestAnimationFrame((t) => this.animateFlow(t));
  }

  setTheme(theme) {
    this.theme = theme;
    this.map.setStyle(STYLES[theme]);
  }

  installLayers() {
    const map = this.map;
    ["orders", "routes", "selected", "speed", "stops", "trucks"].forEach((id) => {
      if (!map.getSource(id)) map.addSource(id, { type: "geojson", data: EMPTY });
    });
    const dark = this.theme === "dark";
    if (dark) {
      // Give the dark basemap a blue sea and a slate land colour
      if (map.getLayer("water")) map.setPaintProperty("water", "fill-color", "#123a5e");
      if (map.getLayer("background")) map.setPaintProperty("background", "background-color", "#1d2328");
    }
    map.addLayer({ id: "orders-dot", type: "circle", source: "orders", paint: {
      "circle-radius": ["interpolate", ["linear"], ["get", "units"], 2000, 3.2, 9000, 7],
      "circle-color": dark ? "#7fb2b8" : "#4f7a85", "circle-opacity": 0.8,
      "circle-stroke-width": 1.2, "circle-stroke-color": dark ? "#0f1a1d" : "#ffffff" } });
    map.addLayer({ id: "routes-casing", type: "line", source: "routes", layout: { "line-cap": "round", "line-join": "round" }, paint: {
      "line-color": dark ? "#0b1214" : "#ffffff", "line-width": ["case", ["==", ["get", "sel"], 1], 8, 5],
      "line-opacity": ["case", ["==", ["get", "pending"], 1], 0.0, ["==", ["get", "dim"], 1], 0.0, 0.75] } });
    map.addLayer({ id: "routes-line", type: "line", source: "routes", layout: { "line-cap": "round", "line-join": "round" }, paint: {
      "line-color": ["get", "color"], "line-width": ["case", ["==", ["get", "sel"], 1], 4.6, 2.4],
      "line-opacity": ["case", ["==", ["get", "pending"], 1], 0.12, ["==", ["get", "dim"], 1], 0.22, 0.95] } });
    map.addLayer({ id: "routes-hit", type: "line", source: "routes", paint: { "line-width": 14, "line-opacity": 0 } });
    map.addLayer({ id: "route-speed-casing", type: "line", source: "speed", layout: { "line-cap": "round", "line-join": "round" }, paint: {
      "line-color": dark ? "#0b1214" : "#ffffff", "line-width": 9, "line-opacity": 0.85 } });
    map.addLayer({ id: "route-speed", type: "line", source: "speed", layout: { "line-cap": "round", "line-join": "round" }, paint: {
      "line-color": ["step", ["get", "kmh"], "#e5484d", 40, "#f08c2e", 70, "#f2c230", 85, "#2fbf71"], "line-width": 5.5 } });
    map.addLayer({ id: "route-flow", type: "line", source: "selected", layout: { "line-cap": "butt" }, paint: {
      "line-color": "#ffffff", "line-width": 1.8, "line-opacity": 0.9, "line-dasharray": [0, 2, 2] } });
    map.addLayer({ id: "stops-dot", type: "circle", source: "stops", paint: {
      "circle-radius": ["case", ["==", ["get", "dim"], 1], 2.4, 4], "circle-color": ["get", "color"],
      "circle-stroke-width": 1.5, "circle-stroke-color": "#ffffff", "circle-opacity": ["case", ["==", ["get", "dim"], 1], 0.45, 1] } });
    map.addLayer({ id: "trucks-halo", type: "circle", source: "trucks", paint: {
      "circle-radius": 13, "circle-color": ["get", "color"], "circle-opacity": 0.22 } });
    map.addLayer({ id: "trucks-dot", type: "circle", source: "trucks", paint: {
      "circle-radius": 6.5, "circle-color": ["get", "color"], "circle-stroke-width": 2.5, "circle-stroke-color": "#ffffff" } });

    const speedPopup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12, className: "speed-popup" });
    map.on("mousemove", "route-speed", (e) => {
      map.getCanvas().style.cursor = "crosshair";
      speedPopup.setLngLat(e.lngLat).setHTML(`<b>${e.features[0].properties.kmh} km/h</b>`).addTo(map);
    });
    map.on("mouseleave", "route-speed", () => {
      map.getCanvas().style.cursor = "";
      speedPopup.remove();
    });
    map.on("click", "routes-hit", (e) => this.handlers.onSelect(e.features[0].properties.id));
    map.on("click", "stops-dot", (e) => this.handlers.onSelect(e.features[0].properties.route));
    map.on("click", "orders-dot", (e) => this.popup(e));
    ["routes-hit", "stops-dot", "orders-dot"].forEach((layer) => {
      map.on("mouseenter", layer, () => (map.getCanvas().style.cursor = "pointer"));
      map.on("mouseleave", layer, () => (map.getCanvas().style.cursor = ""));
    });
    this.render();
  }

  popup(e) {
    const p = e.features[0].properties;
    new maplibregl.Popup({ closeButton: false, offset: 10 }).setLngLat(e.lngLat)
      .setHTML(`<b>Pedido ${/^\d+$/.test(p.label) ? "#" : ""}${p.label}</b><span>${p.name}</span><br><span>${fmt(p.units)} uds · ${eur(p.value)}</span>`).addTo(this.map);
  }

  setDepot(depot) {
    this.depot = depot;
    if (this.depotMarker) this.depotMarker.remove();
    const el = document.createElement("div");
    el.className = "depot-marker";
    el.innerHTML = `<span class="depot-label">Mataró · Planta</span>`;
    this.depotMarker = new maplibregl.Marker({ element: el }).setLngLat([depot.lon, depot.lat]).addTo(this.map);
  }

  showScenario(orders) {
    this.orders = orders;
    this.render();
  }

  showPlan(routes) {
    this.routes = routes;
    this.selected = null;
    this.real.clear();
    this.failed.clear();
    this.buildTimeline();
    this.render();
  }

  clearPlan() {
    this.routes = [];
    this.selected = null;
    this.clearMarkers();
    this.setTrucks([]);
    this.render();
  }

  routeCoords(route) {
    if (this.roadsOn && this.real.has(route.id)) return this.real.get(route.id).coords;
    return [[this.depot.lon, this.depot.lat], ...route.stops.map((s) => [s.lon, s.lat]), [this.depot.lon, this.depot.lat]];
  }

  render() {
    const map = this.map;
    if (!map.getSource("orders")) return;
    const planned = this.routes.length > 0;
    map.setLayoutProperty("orders-dot", "visibility", planned ? "none" : "visible");
    map.getSource("orders").setData({ type: "FeatureCollection", features: this.orders.map((o) => ({
      type: "Feature", properties: { order_id: o.order_id, label: o.order_label, name: o.name, units: o.units, value: o.value },
      geometry: { type: "Point", coordinates: [o.lon, o.lat] } })) });
    const lines = [], stops = [];
    this.routes.forEach((route) => {
      const sel = this.selected === route.id ? 1 : 0;
      const dim = this.selected !== null && !sel ? 1 : 0;
      const color = routeColor(route.id);
      const pending = this.roadsOn && !this.real.has(route.id) && !this.failed.has(route.id) ? 1 : 0;
      lines.push({ type: "Feature", properties: { id: route.id, color, sel, dim, pending },
        geometry: { type: "LineString", coordinates: this.routeCoords(route) } });
      route.stops.forEach((s) => stops.push({ type: "Feature", properties: { color, dim, route: route.id },
        geometry: { type: "Point", coordinates: [s.lon, s.lat] } }));
    });
    const selectedRoute = this.routes.find((r) => r.id === this.selected);
    const road = selectedRoute && this.roadsOn ? this.real.get(selectedRoute.id) : null;
    map.getSource("speed").setData(road ? { type: "FeatureCollection", features: road.seg_kmh.map((kmh, i) => ({
      type: "Feature", properties: { kmh }, geometry: { type: "LineString", coordinates: [road.coords[i], road.coords[i + 1]] } })) } : EMPTY);
    map.getSource("routes").setData({ type: "FeatureCollection", features: lines });
    map.getSource("stops").setData({ type: "FeatureCollection", features: this.selected !== null ? [] : stops });
    map.getSource("selected").setData(selectedRoute ? { type: "Feature", properties: {},
      geometry: { type: "LineString", coordinates: this.routeCoords(selectedRoute) } } : EMPTY);
  }

  clearMarkers() {
    this.markers.forEach((m) => m.remove());
    this.markers = [];
  }

  select(id, fit = true) {
    this.selected = id;
    this.clearMarkers();
    const route = this.routes.find((r) => r.id === id);
    if (route) {
      const color = routeColor(route.id);
      route.stops.forEach((stop, index) => {
        const el = document.createElement("div");
        el.className = "stop-marker";
        el.style.setProperty("--mc", color);
        el.textContent = index + 1;
        const popup = new maplibregl.Popup({ closeButton: false, offset: 14 }).setHTML(
          `<b>${stop.name}</b><span>Pedido ${/^\d+$/.test(stop.order_label) ? "#" : ""}${stop.order_label} · ${fmt(stop.units)} uds</span>`);
        this.markers.push(new maplibregl.Marker({ element: el }).setLngLat([stop.lon, stop.lat]).setPopup(popup).addTo(this.map));
      });
      if (fit) this.fitRoute(route);
    }
    this.render();
  }

  setRealGeometry(routeId, data) {
    const cum = new Float64Array(data.coords.length);
    data.seg_s.forEach((s, i) => (cum[i + 1] = cum[i] + s));
    this.real.set(routeId, { ...data, cum });
    this.failed.delete(routeId);
    this.scheduleRender();
  }

  setRoadFailed(routeId) {
    this.failed.add(routeId);
    this.scheduleRender();
  }

  setRoadsOn(value) {
    this.roadsOn = value;
    this.render();
  }

  // Batch rapid updates so loading many routes does not redraw the map every time
  scheduleRender() {
    if (this.renderTimer) return;
    this.renderTimer = setTimeout(() => {
      this.renderTimer = null;
      this.render();
    }, 200);
  }

  // Position and speed of a truck on the real road for a fraction f of leg number `leg`
  alongRoad(road, leg, f) {
    const start = road.wp[leg], end = road.wp[leg + 1];
    const target = road.cum[start] + f * (road.cum[end] - road.cum[start]);
    let lo = start, hi = end;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (road.cum[mid] <= target) lo = mid; else hi = mid;
    }
    const span = road.cum[lo + 1] - road.cum[lo];
    const u = span > 0 ? (target - road.cum[lo]) / span : 0;
    const a = road.coords[lo], b = road.coords[lo + 1];
    return { coord: [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u], kmh: road.seg_kmh[lo] };
  }

  boundsOf(points) {
    const bounds = new maplibregl.LngLatBounds();
    points.forEach((p) => bounds.extend(p));
    return bounds;
  }

  padding() {
    const wide = window.innerWidth > 900;
    return wide ? { top: 90, bottom: 130, left: 450, right: 50 } : { top: 80, bottom: window.innerHeight * 0.6, left: 30, right: 30 };
  }

  fitRoute(route) {
    this.map.fitBounds(this.boundsOf(this.routeCoords(route)), { padding: this.padding(), duration: 900, maxZoom: 9 });
  }

  fitAll() {
    const points = [[this.depot.lon, this.depot.lat], ...this.orders.map((o) => [o.lon, o.lat])];
    this.routes.forEach((r) => r.stops.forEach((s) => points.push([s.lon, s.lat])));
    // Fall back to the whole country when there is nothing to show but the depot
    if (points.length === 1) points.push([-9.3, 36.0], [3.3, 43.8]);
    this.map.fitBounds(this.boundsOf(points), { padding: this.padding(), duration: 900 });
  }

  buildTimeline() {
    this.timeline = this.routes.map((route) => {
      const depot = [this.depot.lon, this.depot.lat];
      const points = [{ t: route.depart_h, p: depot }];
      route.stops.forEach((s) => {
        points.push({ t: s.arrival_h, p: [s.lon, s.lat] });
        points.push({ t: s.arrival_h + (this.serviceHours || 0.75), p: [s.lon, s.lat] });
      });
      points.push({ t: route.depart_h + route.duration_h, p: depot });
      return { id: route.id, color: routeColor(route.id), points };
    });
  }

  setTrucks(features) {
    const source = this.map.getSource("trucks");
    if (source) source.setData({ type: "FeatureCollection", features });
  }

  setClock(hours) {
    const features = [], info = [];
    this.timeline.forEach((trip) => {
      const pts = trip.points;
      if (hours < pts[0].t || hours > pts[pts.length - 1].t) return;
      let i = 0;
      while (i < pts.length - 2 && hours > pts[i + 1].t) i += 1;
      const a = pts[i], b = pts[i + 1];
      const f = b.t > a.t ? Math.min(Math.max((hours - a.t) / (b.t - a.t), 0), 1) : 1;
      const travelling = i % 2 === 0;
      const road = this.roadsOn && travelling ? this.real.get(trip.id) : null;
      let coord = [a.p[0] + (b.p[0] - a.p[0]) * f, a.p[1] + (b.p[1] - a.p[1]) * f];
      let kmh = 0;
      if (road) ({ coord, kmh } = this.alongRoad(road, i / 2, f));
      features.push({ type: "Feature", properties: { color: trip.color }, geometry: { type: "Point", coordinates: coord } });
      info.push({ id: trip.id, kmh: travelling ? kmh : 0, stopped: !travelling });
    });
    this.setTrucks(features);
    return info;
  }

  animateFlow(timestamp) {
    if (this.map.getLayer("route-flow") && this.selected !== null) {
      const step = Math.floor((timestamp / 60) % DASH_SEQUENCE.length);
      if (step !== this.flowStep) {
        this.flowStep = step;
        this.map.setPaintProperty("route-flow", "line-dasharray", DASH_SEQUENCE[step]);
      }
    }
    requestAnimationFrame((t) => this.animateFlow(t));
  }
}
