export const fmt = (value, digits = 0) =>
  Number(value).toLocaleString("es-ES", { maximumFractionDigits: digits, minimumFractionDigits: digits });

export const eur = (value, digits = 0) => `${fmt(value, digits)} €`;

export function eurShort(value) {
  if (value >= 1e6) return `${fmt(value / 1e6, 2)} M€`;
  if (value >= 1e4) return `${fmt(value / 1e3, 0)} k€`;
  return eur(value);
}

const dateFmt = new Intl.DateTimeFormat("es-ES", { weekday: "short", day: "numeric", month: "short" });
const timeFmt = new Intl.DateTimeFormat("es-ES", { hour: "2-digit", minute: "2-digit" });

export const dateTime = (iso) => {
  const d = new Date(iso);
  return `${dateFmt.format(d).replace(".", "")} · ${timeFmt.format(d)}`;
};

export const shortDate = (iso) => dateFmt.format(new Date(iso)).replace(".", "");

export function duration(hours) {
  const total = Math.round(hours * 60);
  const d = Math.floor(total / 1440);
  const h = Math.floor((total % 1440) / 60);
  const m = total % 60;
  if (d) return `${d} d ${h} h`;
  return h ? `${h} h ${String(m).padStart(2, "0")} min` : `${m} min`;
}

// Route colour by urgency: red = tightest expiry margin, green = most slack (rank-based so the whole range is used)
const priorityColors = new Map();

export function setPriorityColors(routes) {
  priorityColors.clear();
  const margin = (r) => Math.min(...r.stops.map((s) => s.margin_h));
  const ranked = [...routes].sort((a, b) => margin(a) - margin(b));
  ranked.forEach((r, i) => {
    const p = ranked.length > 1 ? i / (ranked.length - 1) : 0.5;
    priorityColors.set(r.id, `hsl(${Math.round(p * 125)} 78% ${p > 0.3 && p < 0.7 ? 44 : 46}%)`);
  });
}

export const routeColor = (id) => priorityColors.get(id) ?? "hsl(200 66% 48%)";

export function clockAt(t0, hours) {
  return new Date(new Date(t0).getTime() + hours * 3600e3);
}

export function paintRange(input) {
  const pct = ((input.value - input.min) / (input.max - input.min)) * 100;
  input.style.setProperty("--p", `${pct}%`);
}
