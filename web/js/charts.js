import { routeColor, shortDate, clockAt, fmt, eur, duration } from "./format.js";
import { ICONS } from "./icons.js";

export function renderGantt(plan, onPick) {
  const routes = plan.routes;
  const minT = Math.min(...routes.map((r) => r.depart_h));
  const maxT = Math.max(...routes.map((r) => r.depart_h + r.duration_h));
  const span = Math.max(maxT - minT, 1);
  const pct = (h) => ((h - minT) / span) * 100;
  const wrap = document.createElement("div");
  wrap.className = "gantt";

  const axis = document.createElement("div");
  axis.className = "g-axis";
  for (let day = Math.ceil(minT / 24); day * 24 <= maxT; day += 1) {
    const tick = document.createElement("div");
    tick.style.left = `${pct(day * 24)}%`;
    tick.textContent = shortDate(clockAt(plan.t0, day * 24));
    axis.appendChild(tick);
  }
  wrap.appendChild(axis);

  const trucks = new Map();
  routes.forEach((r) => {
    if (!trucks.has(r.truck)) trucks.set(r.truck, []);
    trucks.get(r.truck).push(r);
  });
  [...trucks.keys()].sort((a, b) => a - b).forEach((truck) => {
    const row = document.createElement("div");
    row.className = "g-row";
    const cold = trucks.get(truck)[0].truck_type === "refrigerated";
    row.innerHTML = `<label title="${cold ? "Frigorífico" : "Convencional"}">${cold ? "❄ " : ""}Camión ${truck}</label><div class="g-track"></div>`;
    const track = row.querySelector(".g-track");
    trucks.get(truck).forEach((r) => {
      const bar = document.createElement("div");
      bar.className = "g-bar";
      bar.style.left = `${pct(r.depart_h)}%`;
      bar.style.width = `${(r.duration_h / span) * 100}%`;
      bar.style.background = routeColor(r.id);
      bar.title = `Ruta ${r.id} · ${r.stops.length} paradas · ${fmt(r.km)} km · ${duration(r.duration_h)}`;
      bar.onclick = () => onPick(r.id);
      track.appendChild(bar);
    });
    wrap.appendChild(row);
  });
  const now = document.createElement("div");
  now.className = "g-now";
  now.style.display = "none";
  wrap.appendChild(now);
  const setNow = (h) => {
    const f = (h - minT) / span;
    now.style.display = f < 0 || f > 1 ? "none" : "block";
    now.style.left = `calc(74px + (100% - 74px) * ${f})`;
  };
  return { el: wrap, setNow };
}

export function renderCompare(data, engines) {
  const label = Object.fromEntries(engines.map((e) => [e.id, e]));
  const valid = data.rows.filter((r) => r.valid);
  const maxCost = Math.max(...data.rows.map((r) => r.cost));
  const bestCost = Math.min(...valid.map((r) => r.cost));
  const fastest = Math.min(...data.rows.map((r) => r.seconds));
  const rows = data.rows.map((r) => `
    <div class="cmp-row ${r.cost === bestCost ? "best" : ""}">
      <div><b>${label[r.engine]?.label ?? r.engine}${r.cost === bestCost ? '<span class="badge">MEJOR COSTE</span>' : ""}</b>
        <small>${label[r.engine]?.kind ?? ""}</small></div>
      <div><div class="cmp-bar"><i style="width:${(r.cost / maxCost) * 100}%"></i></div>
        <small>${eur(r.cost)} · ${fmt(r.km)} km · ocupación ${fmt(r.avg_load_pct)} %</small></div>
      <div class="num">${r.fleet}<small>camiones</small></div>
      <div class="num">${fmt(r.seconds, r.seconds < 1 ? 2 : 1)} s${r.seconds === fastest ? "<small>⚡ más rápido</small>" : ""}</div>
      <div class="num">${r.gap_pct === null ? "—" : `+${fmt(r.gap_pct, 1)} %`}<small>vs mejor</small></div>
    </div>`).join("");
  return `
    <h2>Comparativa de motores</h2>
    <p class="lead">Mismo escenario (${data.orders} pedidos servibles) resuelto con cada motor. La red neuronal busca acercarse a OR-Tools en una fracción del tiempo; las referencias muestran cuánto se gana consolidando entregas.</p>
    <div class="cmp"><div class="cmp-row head"><div>MOTOR</div><div>COSTE DE TRANSPORTE</div><div class="num">FLOTA</div><div class="num">CÁLCULO</div><div class="num">BRECHA</div></div>${rows}</div>`;
}

function lineChart(series, { yLabel }) {
  const width = 420, height = 190, pad = { l: 38, r: 10, t: 10, b: 22 };
  const n = Math.max(...series.map((s) => s.values.length));
  const all = series.flatMap((s) => s.values);
  const lo = Math.min(...all), hi = Math.max(...all);
  const x = (i) => pad.l + (i / Math.max(n - 1, 1)) * (width - pad.l - pad.r);
  const y = (v) => pad.t + (1 - (v - lo) / Math.max(hi - lo, 1e-9)) * (height - pad.t - pad.b);
  const grid = [0, 0.5, 1].map((f) => {
    const v = lo + f * (hi - lo);
    return `<line x1="${pad.l}" x2="${width - pad.r}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${pad.l - 6}" y="${y(v) + 3}" text-anchor="end">${v.toFixed(2)}</text>`;
  }).join("");
  const lines = series.map((s) => `<polyline fill="none" stroke="${s.color}" stroke-width="2.2" stroke-linejoin="round"
    points="${s.values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}"/>`).join("");
  const legend = series.map((s, i) => `<g transform="translate(${pad.l + 8 + i * 100},${height - 4})"><rect width="10" height="3" y="-6" fill="${s.color}" rx="1.5"/><text x="14">${s.name}</text></g>`).join("");
  return `<svg class="chart" viewBox="0 0 ${width} ${height + 6}">${grid}${lines}${legend}<text x="${pad.l}" y="${pad.t - 1}" font-size="9">${yLabel}</text></svg>`;
}

const MODEL_NAMES = {
  nearest: "Vecino más próximo (regla)", logistic_regression: "Regresión logística",
  random_forest: "Random Forest", mlp: "Red neuronal (MLP)",
  mlp_v1: "Red neuronal v1 (entrenamiento anterior)",
};

export function renderModels(report) {
  const d = report.dataset;
  const selected = report.mlp_configs.find((c) => JSON.stringify(c.hidden) === JSON.stringify(report.selected_hidden));
  const down = report.downstream.summary;
  const rank = report.ranking;
  const down_key = { nearest: "nearest", logistic_regression: "logistic_regression", random_forest: "random_forest", mlp: "mlp", mlp_v1: "mlp_v1" };
  const rows = Object.keys(MODEL_NAMES).filter((k) => rank[k] && down[down_key[k]]).map((k) => `
    <tr class="${k === "mlp" ? "sel" : ""}"><td>${MODEL_NAMES[k]}</td>
      <td class="r">${fmt(rank[k].top1 * 100, 1)} %</td><td class="r">${fmt(rank[k].top3 * 100, 1)} %</td>
      <td class="r">${down[down_key[k]].gap_mean >= 0 ? "+" : ""}${fmt(down[down_key[k]].gap_mean, 2)} %</td></tr>`).join("");
  const extra = `
    <tr class="sel"><td>Red neuronal ×16 intentos</td><td class="r">—</td><td class="r">—</td>
      <td class="r">${down.mlp_x16.gap_mean >= 0 ? "+" : ""}${fmt(down.mlp_x16.gap_mean, 2)} %</td></tr>`;
  return `
    <h2>Cómo aprende la IA propia</h2>
    <p class="lead">La red neuronal no resuelve el problema de cero: aprende a <b>imitar las decisiones de OR-Tools</b>. En cada paso puntúa los pedidos candidatos y elige el siguiente destino del camión (o decide volver a la planta).</p>
    <div class="stat-grid">
      <div class="stat"><b>${fmt(d.scenarios)}</b><span>escenarios resueltos con OR-Tools</span></div>
      <div class="stat"><b>${fmt(d.train_decisions + d.val_decisions + d.test_decisions)}</b><span>decisiones etiquetadas</span></div>
      <div class="stat"><b>${report.features.length}</b><span>variables por candidato</span></div>
      <div class="stat"><b>${fmt(selected.parameters)}</b><span>parámetros de la red (${report.selected_hidden.join("→")})</span></div>
    </div>
    <div class="two">
      <div>
        <p class="sec-title">COMPARACIÓN DE MODELOS</p>
        <table class="tbl"><thead><tr><th>Modelo</th><th class="r">Acierto</th><th class="r">Top-3</th><th class="r">Brecha de coste</th></tr></thead>
          <tbody>${rows}${extra}</tbody></table>
        <p class="hint" style="margin-top:10px">Acierto = el modelo elige el mismo siguiente destino que OR-Tools. Brecha = sobrecoste de las rutas frente a OR-Tools en ${report.downstream.instances.length} escenarios no vistos en el entrenamiento.</p>
      </div>
      <div>
        <p class="sec-title">CURVA DE ENTRENAMIENTO</p>
        ${lineChart([{ name: "entrenamiento", color: "var(--accent)", values: selected.history.train_loss },
                     { name: "validación", color: "var(--frozen)", values: selected.history.val_loss }], { yLabel: "pérdida" })}
        <div class="steps">
          <div><i>1</i><span>OR-Tools resuelve cientos de escenarios aleatorios.</span></div>
          <div><i>2</i><span>Cada paso de sus rutas se convierte en un ejemplo de entrenamiento.</span></div>
          <div><i>3</i><span>La red aprende a puntuar al mejor candidato y construye rutas en milisegundos.</span></div>
        </div>
      </div>
    </div>`;
}

export function playIcon(playing) {
  return ICONS[playing ? "pause" : "play"];
}
