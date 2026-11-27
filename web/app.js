// Mseto Lab dashboard: vanilla JS, no external dependencies (works offline on venue Wi-Fi).
const $ = (id) => document.getElementById(id);
const AA_NAMES = { his: "His", ile: "Ile", leu: "Leu", lys: "Lys", saa: "Met+Cys", aaa: "Phe+Tyr", thr: "Thr", trp: "Trp", val: "Val" };
let NAMES = {}, INGREDIENTS = [], lastResult = null, current = null;

// ---------- tabs ----------
document.querySelectorAll("#tabs button").forEach((b) =>
  b.addEventListener("click", () => showTab(b.dataset.tab))
);
function showTab(name) {
  document.querySelectorAll("#tabs button").forEach((x) => x.classList.toggle("on", x.dataset.tab === name));
  document.querySelectorAll(".tab").forEach((t) => (t.hidden = t.id !== "tab-" + name));
  if (name === "learning") loadLearning();
  if (name === "sources") loadSources();
  if (name === "impact" && current) $("i-blend").textContent = `Blend: ${current.name} · ${recipeText(current.shares)}`;
  window.scrollTo({ top: 0 });
}

// ---------- inputs ----------
const sliders = [
  ["protein", "v-protein", (v) => `${v} g`],
  ["pdcaas", "v-pdcaas", (v) => Number(v).toFixed(2)],
  ["cost", "v-cost", (v) => `KES ${v}`],
  ["portion", "v-portion", (v) => `${v} g`],
  ["proc", "v-proc", (v) => `KES ${v}`],
  ["fuel", "v-fuel", (v) => `KES ${v}`],
];
sliders.forEach(([id, out, fmt]) => {
  const el = $(id);
  const update = () => ($(out).textContent = fmt(el.value));
  el.addEventListener("input", update);
  update();
});
let procTouched = false;
$("proc").addEventListener("input", () => (procTouched = true));
$("format").addEventListener("change", () => {
  if (!procTouched) { $("proc").value = $("format").value === "flour" ? 25 : 10; $("v-proc").textContent = `KES ${$("proc").value}`; }
});

function ingredientSettings() {
  const out = {};
  INGREDIENTS.forEach((i) => {
    const use = $(`use-${i.id}`).checked;
    const min = Number($(`min-${i.id}`).value || 0) / 100;
    const max = Number($(`max-${i.id}`).value || 0) / 100;
    const price = Number($(`price-${i.id}`).value);
    const s = {};
    if (!use) s.include = false;
    if (min > 0) s.min = min;
    if (Math.abs(max - i.max_share) > 1e-9) s.max = max;
    if (price && Math.abs(price - i.price_kes_per_kg) > 1e-9) s.price = price;
    if (Object.keys(s).length) out[i.id] = s;
  });
  return out;
}

function targets() {
  const ex = [];
  if ($("no-groundnut").checked) ex.push("groundnut");
  if ($("no-soy").checked) ex.push("soy");
  return {
    min_protein_g_per_portion: Number($("protein").value),
    min_pdcaas: Number($("pdcaas").value),
    max_cost_kes_per_portion: Number($("cost").value),
    portion_g: Number($("portion").value),
    product_format: $("format").value,
    processing_kes_per_kg: Number($("proc").value),
    fuel_kes_per_hour_per_100: Number($("fuel").value),
    exclude_allergens: ex,
    audience: $("audience").value,
    ingredient_settings: ingredientSettings(),
  };
}

const post = async (url, body) => {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
  return r.json();
};

const recipeText = (shares) =>
  Object.entries(shares).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${Math.round(v * 100)}% ${NAMES[k] || k}`).join(" · ");
const allergenPills = (list) => (list.length ? list.map((a) => `<span class="pill warn">${a}</span>`).join("") : `<span class="pill ok">none</span>`);
const flagPill = (f) => `<span class="pill ${f.startsWith("ok") ? "ok" : f === "unknown" ? "" : "warn"}">${f}</span>`;
function likingColour(mean) {
  const t = Math.max(0, Math.min(1, (mean - 1) / 4));
  return `rgb(${Math.round(200 - 150 * t)},${Math.round(70 + 100 * t)},${Math.round(60 + 20 * t)})`;
}

// ---------- design ----------
function renderModel(info, summary) {
  const err = info.cv_mae == null ? "not enough ratings yet" : `± ${info.cv_mae} liking points (cross-validated)`;
  $("model-info").innerHTML = `
    <div>${info.trained ? "Trained" : "Prior only"} on <b>${info.n_ratings}</b> ratings: <b>${summary.measured}</b> measured, <b>${summary.synthetic}</b> synthetic · ${summary.children} child, ${summary.adults} adult</div>
    <div>Prediction error: ${err}</div>
    ${info.taster_noise_sd != null ? `<div>Taster-to-taster spread: ±${info.taster_noise_sd} (cannot be learned away)</div>` : ""}
    <div class="muted" style="margin-top:6px">${info.method}</div>
    ${summary.synthetic ? '<div class="pill warn" style="margin-top:6px">Includes SYNTHETIC demo ratings</div>' : ""}`;
}

function renderKpis(res) {
  const best = res.next_trials[0] || res.blends[0], base = res.baseline;
  const pct = (a, b) => `${a >= b ? "+" : ""}${Math.round(((a - b) / b) * 100)}%`;
  $("kpis").innerHTML = `
    <div class="kpi"><div class="n">${best.quality_protein_g_per_portion} g</div><div class="l">Quality protein / portion</div><div class="d">${pct(best.quality_protein_g_per_portion, base.quality_protein_g_per_portion)} vs githeri (${base.quality_protein_g_per_portion} g)</div></div>
    <div class="kpi"><div class="n">${best.pdcaas}</div><div class="l">PDCAAS (githeri ${base.pdcaas})</div><div class="d">limiting: ${best.limiting_amino_acid}</div></div>
    <div class="kpi"><div class="n">KES ${best.cost_kes_per_portion}</div><div class="l">All-in cost / portion</div><div class="d">githeri KES ${base.cost_kes_per_portion} (fuel ${base.fuel_kes_per_portion})</div></div>
    <div class="kpi"><div class="n">${Math.round(best.cook_min)} min</div><div class="l">Cooking time</div><div class="d">githeri ${Math.round(base.cook_min)} min + ${base.soak_h} h soak</div></div>`;
}

function renderChart(res) {
  const pts = res.blends, base = res.baseline;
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
  svg += `<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle" font-size="12" fill="#1d2330">All-in cost per portion (KES)</text>`;
  svg += `<text x="14" y="${(T + H - B) / 2}" transform="rotate(-90 14 ${(T + H - B) / 2})" text-anchor="middle" font-size="12" fill="#1d2330">PDCAAS</text>`;
  const bx = X(base.cost_kes_per_portion), by = Y(base.pdcaas);
  svg += `<path d="M${bx} ${by - 8}L${bx + 8} ${by}L${bx} ${by + 8}L${bx - 8} ${by}Z" fill="#9aa1ad"/><text x="${bx + 12}" y="${by + 4}" font-size="11" fill="#5b6475">githeri today</text>`;
  pts.forEach((p, i) => {
    svg += `<circle data-i="${i}" cx="${X(p.cost_kes_per_portion)}" cy="${Y(p.pdcaas)}" r="${6 + p.protein_g_per_portion / 6}" fill="${likingColour(p.liking_mean)}" fill-opacity="0.85" stroke="#fff" style="cursor:pointer"><title>${p.name}: liking ${p.liking_mean} ± ${p.liking_std}</title></circle>`;
  });
  $("chart").innerHTML = svg + "</svg>";
  $("chart").querySelectorAll("circle").forEach((c) => c.addEventListener("click", () => openBlend(pts[Number(c.dataset.i)])));
}

function renderTrials(res) {
  $("trials").innerHTML = res.next_trials.map((t, i) => `<div class="trial ${t.role === "Learning blend" ? "learn" : ""}">
      <div class="role">${i + 1}. ${t.role}</div>
      <div class="why">${t.why}</div>
      <div style="font-size:13px"><b>${t.name}</b>: ${recipeText(t.shares)}</div>
      <div class="muted" style="margin:6px 0">${t.protein_g_per_portion} g protein · PDCAAS ${t.pdcaas} · KES ${t.cost_kes_per_portion} · liking ${t.liking_mean} ± ${t.liking_std}</div>
      ${allergenPills(t.allergens)}</div>`).join("");
  $("t-blends").innerHTML = res.next_trials.map((t) => `<span class="pill">${t.role}: ${t.name}</span>`).join(" ");
}

function renderRows(res) {
  $("rows").innerHTML = res.blends.map((b, i) => `<tr class="row" data-i="${i}">
      <td><b>${b.name}</b><br/><span class="muted">${recipeText(b.shares)}</span></td><td>${b.protein_g_per_portion}</td><td>${b.pdcaas}</td>
      <td>${b.quality_protein_g_per_portion}</td><td>${b.cost_kes_per_portion}</td><td>${b.quality_protein_g_per_kes}</td>
      <td>${Math.round(b.cook_min)} min</td><td>${b.liking_mean} ± ${b.liking_std}</td><td>${allergenPills(b.allergens)}</td></tr>`).join("");
  $("rows").querySelectorAll("tr").forEach((tr) => tr.addEventListener("click", () => openBlend(res.blends[Number(tr.dataset.i)])));
}

function openBlend(b) {
  current = b;
  $("detail").hidden = false;
  $("d-title").textContent = `${b.name} (${b.blend_id})`;
  $("d-recipe").innerHTML = Object.entries(b.shares).sort((x, y) => y[1] - x[1])
    .map(([k, v]) => `<div class="recipe-row"><span>${NAMES[k] || k}</span><b>${Math.round(v * 100)}%</b></div><div class="bar"><span style="width:${v * 100}%"></span></div>`).join("");
  const lowest = Math.min(...Object.values(b.amino_acid_scores));
  $("d-aa").innerHTML = Object.entries(b.amino_acid_scores).map(([k, v]) => {
    const lim = v === lowest;
    return `<div class="recipe-row"><span>${AA_NAMES[k]}${lim ? " (limiting)" : ""}</span><b>${v.toFixed(2)}</b></div><div class="bar ${lim ? "limit" : ""}"><span style="width:${Math.min(100, (v / 1.5) * 100)}%"></span></div>`;
  }).join("");
  $("d-label").innerHTML = `
    <div><span>Portion (dry)</span><b>${b.portion_g} g</b></div>
    <div><span>Energy</span><b>${b.energy_kcal_per_portion} kcal</b></div>
    <div><span>Protein</span><b>${b.protein_g_per_portion} g</b></div>
    <div><span>Quality protein (× PDCAAS ${b.pdcaas})</span><b>${b.quality_protein_g_per_portion} g</b></div>
    <div><span>Fat · Fibre</span><b>${b.fat_g_per_portion} g · ${b.fibre_g_per_portion} g</b></div>
    <div><span>Iron · Zinc</span><b>${b.iron_mg_per_portion} mg · ${b.zinc_mg_per_portion} mg</b></div>
    <div><span>Vitamin A</span><b>${b.vita_rae_ug_per_portion} µg RAE${b.vita_rae_ug_per_portion < 50 ? " (pair with vitamin A foods)" : ""}</b></div>
    <div><span>Allergens</span><b>${b.allergens.join(", ") || "none"}</b></div>`;
  $("d-more").innerHTML = `
    <div><span>Phytate</span><b>${b.phytate_mg_per_portion} mg${b.phytate_complete ? "" : " (lower bound: some data missing)"}</b></div>
    <div><span>Phytate : iron (want &lt; 1)</span><b>${b.phytate_iron_ratio ?? "–"} ${flagPill(b.iron_absorption_flag)}</b></div>
    <div><span>Phytate : zinc (want &lt; 15)</span><b>${b.phytate_zinc_ratio ?? "–"} ${flagPill(b.zinc_absorption_flag)}</b></div>
    <div><span>Cooking</span><b>${b.soak_h ? b.soak_h + " h soak + " : ""}${Math.round(b.cook_min)} min</b></div>
    <div><span>Cost: ingredients · processing · fuel</span><b>${b.ingredient_kes_per_portion} · ${b.processing_kes_per_portion} · ${b.fuel_kes_per_portion}</b></div>
    <div><span>All-in cost</span><b>KES ${b.cost_kes_per_portion} / portion · KES ${b.cost_kes_per_kg} / kg</b></div>`;
  const lo = Math.max(1, b.liking_mean - b.liking_std), hi = Math.min(5, b.liking_mean + b.liking_std);
  $("d-liking").innerHTML = `<svg viewBox="0 0 300 44" width="100%"><line x1="10" x2="290" y1="22" y2="22" stroke="#e3e6ec" stroke-width="6" stroke-linecap="round"/>
    <line x1="${10 + ((lo - 1) / 4) * 280}" x2="${10 + ((hi - 1) / 4) * 280}" y1="22" y2="22" stroke="${likingColour(b.liking_mean)}" stroke-width="6" stroke-linecap="round" stroke-opacity="0.5"/>
    <circle cx="${10 + ((b.liking_mean - 1) / 4) * 280}" cy="22" r="7" fill="${likingColour(b.liking_mean)}"/>
    <text x="10" y="42" font-size="7" fill="#5b6475">1 dislike</text><text x="290" y="42" font-size="7" text-anchor="end" fill="#5b6475">5 love</text></svg>
    <div class="muted">${b.audience === "adult" ? "Adults" : "Children"}: ${b.liking_mean} ± ${b.liking_std} (model uncertainty): ${b.liking_std > 0.5 ? "wide, so this needs tasting" : "fairly confident"}</div>`;
  $("d-explain").hidden = true;
  document.querySelectorAll("tr.row").forEach((tr) => tr.classList.toggle("sel", lastResult.blends[Number(tr.dataset.i)] === b));
}

$("d-spec").addEventListener("click", async () => {
  if (!current) return;
  $("d-spec").disabled = true;
  try {
    const spec = await post("/api/spec", { shares: current.shares, targets: targets() });
    $("d-explain").hidden = false;
    $("d-explain").innerHTML = `${spec.explanation}<p class="muted">Explanation: ${spec.explanation_source}</p>`;
  } finally { $("d-spec").disabled = false; }
});
$("d-tender").addEventListener("click", () => {
  if (!current) return;
  sessionStorage.setItem("mseto-tender", JSON.stringify({ shares: current.shares, targets: targets(), programme: programme() }));
  window.open("/tender", "_blank");
});
$("d-impact").addEventListener("click", () => { showTab("impact"); runImpact(); });
$("to-tasting").addEventListener("click", () => showTab("tasting"));

async function run() {
  $("run").disabled = true;
  $("run").textContent = "Optimising…";
  $("message").className = "msg";
  $("message").textContent = "Searching thousands of blends for the best trade-offs…";
  try {
    const data = await post("/api/optimise", targets());
    lastResult = data;
    renderModel(data.taste_model, data.ratings);
    $("message").textContent = data.message;
    if (!data.feasible) {
      $("message").className = "msg bad";
      ["kpis", "chart", "trials", "rows"].forEach((id) => ($(id).innerHTML = ""));
      $("detail").hidden = true;
      return;
    }
    renderKpis(data); renderChart(data); renderTrials(data); renderRows(data);
    openBlend(data.next_trials[0] || data.blends[0]);
    showTab("design");
  } catch (e) {
    $("message").className = "msg bad";
    $("message").textContent = "Something went wrong: " + e.message;
  } finally {
    $("run").disabled = false;
    $("run").textContent = "Design blends";
  }
}
$("run").addEventListener("click", run);

// ---------- tasting ----------
$("t-create").addEventListener("click", async () => {
  if (!lastResult || !lastResult.next_trials.length) return alert("Design blends first.");
  const panel = $("t-panel").value.trim();
  if (!panel) return alert("Enter a panel name.");
  const audience = $("t-audience").value;
  if (audience === "child" && !confirm("Children taste only with written consent from the school and parents. Is consent in place?")) return;
  try {
    const res = await post("/api/sessions", {
      blends: lastResult.next_trials, panel, audience,
      n_tasters: Number($("t-n").value), tasting_portion_g: Number($("t-portion").value), product_format: $("format").value,
    });
    const s = res.session;
    $("t-result").hidden = false;
    $("t-code").textContent = s.id;
    $("t-url").textContent = `${location.origin}/rate`;
    $("t-card").href = `/card?s=${s.id}`;
    $("t-rate").href = `/rate?s=${s.id}`;
    $("t-codes").innerHTML = s.samples.map((x) => `<tr><td class="code">${x.code}</td><td>${x.name}<br/><span class="muted">${recipeText(x.shares)}</span></td><td>${x.role}</td></tr>`).join("");
  } catch (e) { alert(e.message); }
});

// ---------- learning ----------
async function loadLearning() {
  const data = await (await fetch("/api/learning")).json();
  const c = data.curve;
  if (!c.length) { $("curve").innerHTML = '<p class="muted">Needs at least 16 ratings.</p>'; }
  else {
    const W = 760, H = 260, L = 56, R = 24, T = 20, B = 44;
    const xmax = Math.max(...c.map((p) => p.trained_on)), ymax = Math.max(0.8, Math.ceil(Math.max(...c.map((p) => p.mae)) * 10) / 10);
    const X = (v) => L + (v / xmax) * (W - L - R), Y = (v) => T + (1 - v / ymax) * (H - T - B);
    let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Prediction error as ratings accumulate">`;
    for (let i = 0; i <= 4; i++) { const v = (ymax * i) / 4; svg += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="#eef0f3"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end" font-size="11" fill="#5b6475">${v.toFixed(2)}</text>`; }
    svg += `<polyline fill="none" stroke="#1f7a4d" stroke-width="2" points="${c.map((p) => `${X(p.trained_on)},${Y(p.mae)}`).join(" ")}"/>`;
    c.forEach((p) => { svg += `<circle cx="${X(p.trained_on)}" cy="${Y(p.mae)}" r="4" fill="#1f7a4d"><title>trained on ${p.trained_on}, tested on ${p.tested_on}: error ${p.mae}</title></circle><text x="${X(p.trained_on)}" y="${H - B + 18}" text-anchor="middle" font-size="11" fill="#5b6475">${p.trained_on}</text>`; });
    svg += `<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle" font-size="12" fill="#1d2330">Ratings the model has learned from</text>`;
    svg += `<text x="14" y="${(T + H - B) / 2}" transform="rotate(-90 14 ${(T + H - B) / 2})" text-anchor="middle" font-size="12" fill="#1d2330">Prediction error</text></svg>`;
    $("curve").innerHTML = svg;
  }
  const s = data.summary;
  $("ratings-summary").innerHTML = `${s.total} ratings · ${s.measured} measured · ${s.synthetic} synthetic · ${s.children} children · ${s.adults} adults · rounds: ${s.rounds.join(", ") || "none"}${s.panels.length ? " · panels: " + s.panels.join(", ") : ""}`;
  const ba = lastResult && lastResult.learning;
  if (!ba || !ba.items.length) { $("ba-note").textContent = "Design blends first."; $("ba-rows").innerHTML = ""; return; }
  $("ba-note").textContent = `Latest round: ${ba.latest_round} (${ba.ratings_in_latest_round} ratings). "Before" = model trained on the ${ba.ratings_before} earlier ratings.`;
  $("ba-rows").innerHTML = ba.items.map((x) => {
    const shrink = Math.round(((x.before_std - x.after_std) / x.before_std) * 100);
    const move = x.before_rank - x.after_rank;
    return `<tr><td>${x.name}</td><td>${x.before_mean} ± ${x.before_std}</td><td>${x.before_rank}</td><td><b>${x.after_mean} ± ${x.after_std}</b></td><td>${x.after_rank}${move ? ` <span class="pill ${move > 0 ? "ok" : "warn"}">${move > 0 ? "▲" : "▼"}${Math.abs(move)}</span>` : ""}</td><td>${shrink >= 0 ? "−" : "+"}${Math.abs(shrink)}%</td></tr>`;
  }).join("");
}

// ---------- impact ----------
const programme = () => ({ learners: Number($("i-learners").value), days_per_term: Number($("i-days").value), terms_per_year: Number($("i-terms").value), age_band: $("i-age").value });
const fmt = (n) => Number(n).toLocaleString("en-KE");
async function runImpact() {
  if (!current) { $("i-blend").textContent = "Select a blend on the Design tab first."; return; }
  $("i-blend").textContent = `Blend: ${current.name} · ${recipeText(current.shares)}`;
  const { impact } = await post("/api/impact", { shares: current.shares, targets: targets(), programme: programme() });
  $("i-out").hidden = false;
  const c = impact.per_child, p = impact.programme_year, v = impact.vs_baseline, g = impact.per_portion_kgco2e;
  $("i-child").innerHTML = `
    <div class="kpi"><div class="n">${c.quality_protein_pct_of_daily_need}%</div><div class="l">of daily protein need met as quality protein (${c.daily_need_g} g/day)</div><div class="d">${c.protein_pct_of_daily_need}% as total protein</div></div>
    <div class="kpi"><div class="n">KES ${c.cost_kes_per_day}</div><div class="l">per child per day</div></div>
    <div class="kpi"><div class="n">KES ${fmt(c.cost_kes_per_term)}</div><div class="l">per child per term</div></div>
    <div class="kpi"><div class="n">KES ${fmt(c.cost_kes_per_year)}</div><div class="l">per child per year</div></div>`;
  $("i-prog").innerHTML = `
    <div class="kpi"><div class="n">${fmt(p.meals)}</div><div class="l">meals</div></div>
    <div class="kpi"><div class="n">${fmt(p.quality_protein_kg)} kg</div><div class="l">quality protein delivered</div></div>
    <div class="kpi"><div class="n">KES ${fmt(p.cost_kes)}</div><div class="l">programme cost</div></div>
    <div class="kpi"><div class="n">${fmt(p.blend_kgco2e)} kg</div><div class="l">CO₂e for this protein</div></div>`;
  $("i-vs").innerHTML = `Compared with ${v.baseline_name}: <b>${v.extra_quality_protein_g_per_child_day >= 0 ? "+" : ""}${v.extra_quality_protein_g_per_child_day} g</b> quality protein per child per day (${fmt(v.extra_quality_protein_kg_per_year)} kg a year) for <b>${v.extra_cost_kes_per_child_day >= 0 ? "+" : ""}KES ${v.extra_cost_kes_per_child_day}</b> per child per day. Cost per gram of quality protein: KES ${v.cost_per_quality_protein_g} vs ${v.baseline_cost_per_quality_protein_g}.`;
  const bars = [["This blend", p.blend_kgco2e, "#1f7a4d"], ["Same protein from poultry", p.same_protein_from_poultry_kgco2e, "#b26a00"], ["Same protein from beef (beef herd)", p.same_protein_from_beef_kgco2e, "#b3261e"]];
  const max = Math.max(...bars.map((b) => b[1]));
  $("i-ghg").innerHTML = bars.map(([name, val, col]) => `<div class="recipe-row"><span>${name}</span><b>${fmt(val)} kg CO₂e</b></div><div class="bar"><span style="width:${Math.max(0.5, (val / max) * 100)}%;background:${col}"></span></div>`).join("");
  $("i-ghg-note").textContent = `Per portion: ${g.blend} vs poultry ${g.poultry_same_protein} vs beef ${g.beef_herd_same_protein} kg CO₂e. ${impact.labels.ghg} Protein need: ${impact.labels.daily_need}. Days per term: ${impact.labels.days_per_term}.`;
}
$("i-run").addEventListener("click", runImpact);

// ---------- sources ----------
async function loadSources() {
  const d = await (await fetch("/api/sources")).json();
  $("src-list").innerHTML = Object.values(d.sources).map((s) => `<div class="src"><b>${s.url ? `<a href="${s.url}" target="_blank">${s.title}</a>` : s.title}</b><div class="muted">Used for: ${s.used_for}</div></div>`).join("");
  $("src-ing").innerHTML = `<table><thead><tr><th>Ingredient</th><th>KenFCT code</th><th>Composition</th><th>Amino acids</th><th>Phytate</th><th>Price (KES/kg)</th><th>Price label</th></tr></thead><tbody>${d.ingredients.map((i) => `<tr><td>${i.name}</td><td>${i.kenfct_code}</td><td>${i.composition_label}</td><td>${i.amino_label}</td><td>${i.phytate_label}</td><td>${i.price_kes_per_kg}${i.price_date ? " (" + i.price_date + ")" : ""}</td><td>${i.price_label}</td></tr>`).join("")}</tbody></table>`;
}

// ---------- init ----------
async function init() {
  const data = await (await fetch("/api/ingredients")).json();
  INGREDIENTS = data.ingredients;
  INGREDIENTS.forEach((i) => (NAMES[i.id] = i.name));
  $("ing-rows").innerHTML = INGREDIENTS.map((i) => `<tr>
    <td><input type="checkbox" id="use-${i.id}" checked /></td><td>${i.name.split(",")[0].split(" (")[0]}</td>
    <td><input type="number" id="min-${i.id}" value="0" min="0" max="100" step="5" /></td>
    <td><input type="number" id="max-${i.id}" value="${Math.round(i.max_share * 100)}" min="0" max="100" step="5" /></td>
    <td><input type="number" id="price-${i.id}" value="${i.price_kes_per_kg}" min="1" step="5" title="${i.price_label}" class="${i.price_label.startsWith("SOURCED") ? "sourced" : ""}" /></td></tr>`).join("");
  const r = await (await fetch("/api/ratings")).json();
  renderModel(r.taste_model, r.summary);
}
init();
