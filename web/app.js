// Mseto Lab dashboard: vanilla JS, no external dependencies (works offline on venue Wi-Fi).
const $ = (id) => document.getElementById(id);
const AA_NAMES = { his: "His", ile: "Ile", leu: "Leu", lys: "Lys", saa: "Met+Cys", aaa: "Phe+Tyr", thr: "Thr", trp: "Trp", val: "Val" };
let NAMES = {};
let lastResult = null;

const sliders = [
  ["protein", "v-protein", (v) => `${v} g`],
  ["pdcaas", "v-pdcaas", (v) => Number(v).toFixed(2)],
  ["cost", "v-cost", (v) => `KES ${v}`],
  ["portion", "v-portion", (v) => `${v} g`],
  ["proc", "v-proc", (v) => `KES ${v}`],
];
sliders.forEach(([id, out, fmt]) => {
  const el = $(id);
  const update = () => ($(out).textContent = fmt(el.value));
  el.addEventListener("input", update);
  update();
});

function targets() {
  const ex = [];
  if ($("no-groundnut").checked) ex.push("groundnut");
  if ($("no-soy").checked) ex.push("soy");
  return {
    min_protein_g_per_portion: Number($("protein").value),
    min_pdcaas: Number($("pdcaas").value),
    max_cost_kes_per_portion: Number($("cost").value),
    portion_g: Number($("portion").value),
    processing_kes_per_kg: Number($("proc").value),
    exclude_allergens: ex,
  };
}

const recipeText = (shares) =>
  Object.entries(shares)
    .sort((a, b) => b[1] - a[1])
    .map(([k, v]) => `${Math.round(v * 100)}% ${NAMES[k] || k}`)
    .join(" · ");

const allergenPills = (list) =>
  list.length ? list.map((a) => `<span class="pill warn">${a}</span>`).join("") : `<span class="pill ok">none</span>`;

function likingColour(mean) {
  // 1 (red) → 5 (green)
  const t = Math.max(0, Math.min(1, (mean - 1) / 4));
  const r = Math.round(200 - 150 * t), g = Math.round(70 + 100 * t), b = Math.round(60 + 20 * t);
  return `rgb(${r},${g},${b})`;
}

function renderModel(info, summary) {
  const err = info.cv_mae == null ? "not enough ratings yet" : `± ${info.cv_mae} (cross-validated MAE, 1–5 scale)`;
  $("model-info").innerHTML = `
    <div>${info.trained ? "Trained" : "Prior only"} on <b>${info.n_ratings}</b> ratings
    (<b>${info.n_measured}</b> measured, <b>${summary.synthetic}</b> synthetic)</div>
    <div>Error: ${err}</div>
    <div class="muted" style="margin-top:6px">${info.method}</div>
    ${summary.synthetic ? '<div class="pill warn" style="margin-top:6px">Includes SYNTHETIC demo ratings</div>' : ""}
    ${summary.panels.length ? `<div class="muted">Panels: ${summary.panels.join(", ")}</div>` : ""}`;
  $("lab-ratings").textContent = summary.measured
    ? `MEASURED (${summary.measured})${summary.synthetic ? " + SYNTHETIC" : ""}`
    : "SYNTHETIC (demo)";
}

function renderKpis(res) {
  const best = res.next_trials[0] || res.blends[0];
  const base = res.baseline;
  const delta = (a, b) => `${a >= b ? "+" : ""}${Math.round(((a - b) / b) * 100)}% vs githeri`;
  $("kpis").innerHTML = `
    <div class="kpi"><div class="n">${best.quality_protein_g_per_portion} g</div><div class="l">Quality protein per portion</div><div class="d">${delta(best.quality_protein_g_per_portion, base.quality_protein_g_per_portion)}</div></div>
    <div class="kpi"><div class="n">${best.pdcaas}</div><div class="l">PDCAAS (githeri ${base.pdcaas})</div><div class="d">limiting: ${best.limiting_amino_acid}</div></div>
    <div class="kpi"><div class="n">KES ${best.cost_kes_per_portion}</div><div class="l">Cost per portion</div><div class="d">githeri KES ${base.cost_kes_per_portion}</div></div>
    <div class="kpi"><div class="n">${best.quality_protein_g_per_kes} g</div><div class="l">Quality protein per KES</div><div class="d">${delta(best.quality_protein_g_per_kes, base.quality_protein_g_per_kes)}</div></div>`;
}

function renderChart(res) {
  const pts = res.blends;
  const base = res.baseline;
  const W = 760, H = 320, L = 56, R = 20, T = 16, B = 44;
  const xs = pts.map((p) => p.cost_kes_per_portion).concat(base.cost_kes_per_portion);
  const ys = pts.map((p) => p.pdcaas).concat(base.pdcaas);
  const xmin = Math.floor(Math.min(...xs) - 1), xmax = Math.ceil(Math.max(...xs) + 1);
  const ymin = Math.max(0, Math.floor((Math.min(...ys) - 0.03) * 20) / 20), ymax = Math.min(1, Math.ceil((Math.max(...ys) + 0.02) * 20) / 20);
  const X = (v) => L + ((v - xmin) / (xmax - xmin)) * (W - L - R);
  const Y = (v) => T + (1 - (v - ymin) / (ymax - ymin)) * (H - T - B);
  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Protein quality versus cost">`;
  for (let i = 0; i <= 5; i++) {
    const yv = ymin + ((ymax - ymin) * i) / 5, xv = xmin + ((xmax - xmin) * i) / 5;
    svg += `<line x1="${L}" x2="${W - R}" y1="${Y(yv)}" y2="${Y(yv)}" stroke="#eef0f3"/>`;
    svg += `<text x="${L - 8}" y="${Y(yv) + 4}" text-anchor="end" font-size="11" fill="#5b6475">${yv.toFixed(2)}</text>`;
    svg += `<text x="${X(xv)}" y="${H - B + 18}" text-anchor="middle" font-size="11" fill="#5b6475">${xv.toFixed(1)}</text>`;
  }
  svg += `<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle" font-size="12" fill="#1d2330">Cost per portion (KES)</text>`;
  svg += `<text x="14" y="${(T + H - B) / 2}" transform="rotate(-90 14 ${(T + H - B) / 2})" text-anchor="middle" font-size="12" fill="#1d2330">PDCAAS</text>`;
  const bx = X(base.cost_kes_per_portion), by = Y(base.pdcaas);
  svg += `<path d="M${bx} ${by - 8}L${bx + 8} ${by}L${bx} ${by + 8}L${bx - 8} ${by}Z" fill="#9aa1ad"/><text x="${bx + 12}" y="${by + 4}" font-size="11" fill="#5b6475">githeri 50/50</text>`;
  pts.forEach((p, i) => {
    svg += `<circle data-i="${i}" cx="${X(p.cost_kes_per_portion)}" cy="${Y(p.pdcaas)}" r="${6 + p.protein_g_per_portion / 6}" fill="${likingColour(p.liking_mean)}" fill-opacity="0.8" stroke="#fff" style="cursor:pointer"><title>${p.blend_id}: liking ${p.liking_mean} ± ${p.liking_std}</title></circle>`;
  });
  svg += `</svg>`;
  $("chart").innerHTML = svg;
  $("chart").querySelectorAll("circle").forEach((c) => c.addEventListener("click", () => openBlend(pts[Number(c.dataset.i)])));
}

function rateLink(b) {
  const q = new URLSearchParams({ b: b.blend_id, s: JSON.stringify(b.shares) });
  return `/rate?${q.toString()}`;
}

function renderTrials(res) {
  $("trials").innerHTML = res.next_trials
    .map(
      (t, i) => `<div class="trial ${t.role === "Learning blend" ? "learn" : ""}">
        <div class="role">${i + 1}. ${t.role}</div>
        <div class="why">${t.why}</div>
        <div style="font-size:13px">${recipeText(t.shares)}</div>
        <div class="muted" style="margin:6px 0">${t.protein_g_per_portion} g protein · PDCAAS ${t.pdcaas} · KES ${t.cost_kes_per_portion} · liking ${t.liking_mean} ± ${t.liking_std}</div>
        ${allergenPills(t.allergens)}
        <div style="margin-top:8px"><a href="${rateLink(t)}" target="_blank">Open rating form for this blend →</a></div>
      </div>`
    )
    .join("");
}

function renderRows(res) {
  $("rows").innerHTML = res.blends
    .map(
      (b, i) => `<tr class="row" data-i="${i}">
        <td>${recipeText(b.shares)}</td><td>${b.protein_g_per_portion}</td><td>${b.pdcaas}</td>
        <td>${b.quality_protein_g_per_portion}</td><td>${b.cost_kes_per_portion}</td><td>${b.quality_protein_g_per_kes}</td>
        <td>${b.liking_mean} ± ${b.liking_std}</td><td>${allergenPills(b.allergens)}</td></tr>`
    )
    .join("");
  $("rows").querySelectorAll("tr").forEach((tr) => tr.addEventListener("click", () => openBlend(res.blends[Number(tr.dataset.i)])));
}

let current = null;
function openBlend(b) {
  current = b;
  $("detail").hidden = false;
  $("d-title").textContent = `Blend ${b.blend_id}`;
  $("d-recipe").innerHTML = Object.entries(b.shares)
    .sort((x, y) => y[1] - x[1])
    .map(([k, v]) => `<div class="recipe-row"><span>${NAMES[k] || k}</span><b>${Math.round(v * 100)}%</b></div><div class="bar"><span style="width:${v * 100}%"></span></div>`)
    .join("");
  $("d-aa").innerHTML = Object.entries(b.amino_acid_scores)
    .map(([k, v]) => {
      const limiting = v === Math.min(...Object.values(b.amino_acid_scores));
      return `<div class="recipe-row"><span>${AA_NAMES[k]}${limiting ? " (limiting)" : ""}</span><b>${v.toFixed(2)}</b></div><div class="bar ${limiting ? "limit" : ""}"><span style="width:${Math.min(100, (v / 1.5) * 100)}%"></span></div>`;
    })
    .join("");
  $("d-label").innerHTML = `
    <div><span>Portion (dry)</span><b>${b.portion_g} g</b></div>
    <div><span>Energy</span><b>${b.energy_kcal_per_portion} kcal</b></div>
    <div><span>Protein</span><b>${b.protein_g_per_portion} g</b></div>
    <div><span>Quality protein (× PDCAAS)</span><b>${b.quality_protein_g_per_portion} g</b></div>
    <div><span>Iron</span><b>${b.iron_mg_per_portion} mg</b></div>
    <div><span>Zinc</span><b>${b.zinc_mg_per_portion} mg</b></div>
    <div><span>PDCAAS · digestibility</span><b>${b.pdcaas} · ${b.digestibility}</b></div>
    <div><span>Cost</span><b>KES ${b.cost_kes_per_portion} (KES ${b.cost_kes_per_kg}/kg)</b></div>
    <div><span>Allergens</span><b>${b.allergens.join(", ") || "none"}</b></div>`;
  const lo = Math.max(1, b.liking_mean - b.liking_std), hi = Math.min(5, b.liking_mean + b.liking_std);
  $("d-liking").innerHTML = `
    <svg viewBox="0 0 300 44" width="100%"><line x1="10" x2="290" y1="22" y2="22" stroke="#e3e6ec" stroke-width="6" stroke-linecap="round"/>
    <line x1="${10 + ((lo - 1) / 4) * 280}" x2="${10 + ((hi - 1) / 4) * 280}" y1="22" y2="22" stroke="${likingColour(b.liking_mean)}" stroke-width="6" stroke-linecap="round" stroke-opacity="0.5"/>
    <circle cx="${10 + ((b.liking_mean - 1) / 4) * 280}" cy="22" r="7" fill="${likingColour(b.liking_mean)}"/>
    <text x="10" y="42" font-size="7" fill="#5b6475">1 dislike</text><text x="290" y="42" font-size="7" text-anchor="end" fill="#5b6475">5 love</text></svg>
    <div class="muted">${b.liking_mean} ± ${b.liking_std}: ${b.liking_std > 0.6 ? "wide range, so this needs tasting" : "fairly confident"}</div>
    <div style="margin-top:6px"><a href="${rateLink(b)}" target="_blank">Rate this blend →</a></div>`;
  $("d-explain").hidden = true;
  document.querySelectorAll("tr.row").forEach((tr) => tr.classList.toggle("sel", lastResult.blends[Number(tr.dataset.i)] === b));
  $("detail").scrollIntoView({ behavior: "smooth", block: "start" });
}

$("d-spec").addEventListener("click", async () => {
  if (!current) return;
  $("d-spec").disabled = true;
  const res = await fetch("/api/spec", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ shares: current.shares, targets: targets() }) });
  const spec = await res.json();
  $("d-spec").disabled = false;
  $("d-explain").hidden = false;
  $("d-explain").innerHTML = `
    <b>Spec sheet ${spec.blend_id}</b><br/>${spec.explanation}
    <p class="muted">Explanation: ${spec.explanation_source}</p>
    <table><tr><th>Ingredient</th><th>%</th><th>g / portion</th><th>g / 10 kg batch</th><th>Data</th></tr>
    ${spec.recipe.map((r) => `<tr><td>${r.ingredient}</td><td>${r.share_pct}</td><td>${r.grams_per_portion}</td><td>${r.grams_per_10kg_batch}</td><td><span class="pill">${r.data_label}</span></td></tr>`).join("")}</table>
    <p class="muted">Limits: ${spec.limits.join(" ")}</p>`;
});

async function run() {
  $("run").disabled = true;
  $("run").textContent = "Optimising…";
  $("message").className = "msg";
  $("message").textContent = "Searching thousands of blends for the best trade-offs…";
  try {
    const res = await fetch("/api/optimise", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(targets()) });
    const data = await res.json();
    lastResult = data;
    renderModel(data.taste_model, data.ratings);
    $("message").textContent = data.message;
    if (!data.feasible) {
      $("message").className = "msg bad";
      ["kpis", "chart", "trials", "rows"].forEach((id) => ($(id).innerHTML = ""));
      $("detail").hidden = true;
      return;
    }
    renderKpis(data);
    renderChart(data);
    renderTrials(data);
    renderRows(data);
    openBlend(data.next_trials[0] || data.blends[0]);
    window.scrollTo({ top: 0 });
  } catch (e) {
    $("message").className = "msg bad";
    $("message").textContent = "Something went wrong: " + e;
  } finally {
    $("run").disabled = false;
    $("run").textContent = "Design blends";
  }
}

async function init() {
  const data = await (await fetch("/api/ingredients")).json();
  data.ingredients.forEach((i) => (NAMES[i.id] = i.name));
  const first = data.ingredients[0];
  $("lab-comp").textContent = first.composition_label;
  $("lab-aa").textContent = first.amino_label;
  $("lab-price").textContent = first.price_label;
  $("lab-ref").textContent = data.reference_pattern.label;
  const r = await (await fetch("/api/ratings")).json();
  renderModel(r.taste_model, r.summary);
}

$("run").addEventListener("click", run);
init();
