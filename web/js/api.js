async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch (_) { /* keep status text */ }
    throw new Error(detail);
  }
  return response.json();
}

const post = (path, body) =>
  request(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  meta: () => request("/api/meta"),
  scenario: (body) => post("/api/scenario", body),
  plan: (body) => post("/api/plan", body),
  compare: (body) => post("/api/compare", body),
  modelReport: () => request("/api/model-report"),
  roads: (points) => post("/api/roads", { points }),
  importOrders: (csv) => post("/api/import", { csv }),
};
