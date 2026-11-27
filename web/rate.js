// Taste Partner rating form: blind codes, per-taster serving order, English/Swahili,
// and an offline queue (ratings are kept on the phone and synced when the network returns).
const $ = (id) => document.getElementById(id);
const QUEUE_KEY = "mseto-queue";
const T = {
  en: {
    title: "Taste Partner rating", enterCode: "Session code (from the organiser)", start: "Start",
    tasterNo: "Taster number", ageGroup: "Taster is", adult: "An adult", child: "A child",
    consent: "Written consent from the school and parents is in place for this child.",
    begin: "Begin tasting", order: "Serving order for this taster:", sample: "Sample",
    q1: "1. How does it taste?", q2: "2. How is the texture?", q3: "3. Would you eat it again?",
    save: "Save and go to next sample", thanks: "Asante! All samples rated. 🎉", nextTaster: "Next taster",
    faces: ["hate", "dislike", "okay", "like", "love"],
    allergy: (a) => `These samples may contain ${a}. I asked the taster: no ${a} allergy.`,
    noAllergy: "I asked the taster about food allergies.",
    offline: (n) => `Offline: ${n} rating(s) saved on this phone. They will sync automatically.`,
    synced: "All ratings synced.", unknown: "Session code not found.", answerAll: "Please answer all three questions.",
    needAllergy: "Please confirm the allergy check.", needConsent: "Children can only taste with written consent.",
    panel: (p, n) => `Panel: ${p} · ${n} tasters`,
  },
  sw: {
    title: "Fomu ya kuonja", enterCode: "Namba ya kikao (kutoka kwa mratibu)", start: "Anza",
    tasterNo: "Namba ya anayeonja", ageGroup: "Anayeonja ni", adult: "Mtu mzima", child: "Mtoto",
    consent: "Idhini ya maandishi kutoka shule na wazazi ipo kwa mtoto huyu.",
    begin: "Anza kuonja", order: "Mpangilio wa sampuli kwa mtu huyu:", sample: "Sampuli",
    q1: "1. Ladha ikoje?", q2: "2. Ulaini/ugumu ukoje?", q3: "3. Ungekula tena?",
    save: "Hifadhi, endelea sampuli inayofuata", thanks: "Asante! Sampuli zote zimeonjwa. 🎉", nextTaster: "Anayefuata",
    faces: ["sipendi kabisa", "sipendi", "sawa", "napenda", "napenda sana"],
    allergy: (a) => `Sampuli hizi zinaweza kuwa na ${a}. Nimemuuliza: hana mzio wa ${a}.`,
    noAllergy: "Nimemuuliza anayeonja kuhusu mzio wa chakula.",
    offline: (n) => `Hakuna mtandao: tathmini ${n} zimehifadhiwa kwenye simu. Zitatumwa zenyewe.`,
    synced: "Tathmini zote zimetumwa.", unknown: "Namba ya kikao haijapatikana.", answerAll: "Tafadhali jibu maswali yote matatu.",
    needAllergy: "Tafadhali thibitisha swali la mzio.", needConsent: "Watoto wanaonja tu kwa idhini ya maandishi.",
    panel: (p, n) => `Kundi: ${p} · watu ${n}`,
  },
};
const ALLERGEN_SW = { groundnut: "njugu karanga", soy: "soya" };
const FACES = ["😖", "🙁", "😐", "🙂", "😋"];
let lang = localStorage.getItem("mseto-lang") || "en";
let session = null, order = [], step = 0;
const answers = {};

function t(key, ...args) { const v = T[lang][key]; return typeof v === "function" ? v(...args) : v; }
function applyLang() {
  document.querySelectorAll("[data-t]").forEach((el) => (el.textContent = t(el.dataset.t)));
  document.querySelectorAll(".lang button").forEach((b) => b.classList.toggle("on", b.dataset.lang === lang));
  document.querySelectorAll(".faces").forEach(renderFaces);
  if (session) { $("panel-info").textContent = t("panel", session.panel, session.n_tasters); setAllergyText(); }
  showQueue();
}
document.querySelectorAll(".lang button").forEach((b) => b.addEventListener("click", () => { lang = b.dataset.lang; localStorage.setItem("mseto-lang", lang); applyLang(); }));

function renderFaces(box) {
  const q = box.dataset.q;
  box.innerHTML = FACES.map((f, i) => `<button type="button" data-v="${i + 1}" class="${answers[q] === i + 1 ? "on" : ""}">${f}<small>${t("faces")[i]}</small></button>`).join("");
  box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { answers[q] = Number(b.dataset.v); renderFaces(box); }));
}

function setAllergyText() {
  const a = session.allergens.map((x) => (lang === "sw" ? ALLERGEN_SW[x] || x : x)).join(lang === "sw" ? " au " : " or ");
  $("allergy-text").textContent = a ? t("allergy", a) : t("noAllergy");
}

// ---------- offline queue ----------
const queue = () => JSON.parse(localStorage.getItem(QUEUE_KEY) || "[]");
const setQueue = (q) => localStorage.setItem(QUEUE_KEY, JSON.stringify(q));
function showQueue() {
  const n = queue().length;
  $("net").hidden = n === 0 && navigator.onLine;
  $("net").className = "banner " + (n ? "offline" : "ok");
  $("net").textContent = n ? t("offline", n) : t("synced");
}
async function flush() {
  let q = queue();
  const remaining = [];
  for (const item of q) {
    try {
      const r = await fetch("/api/ratings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(item) });
      if (!r.ok && r.status >= 500) remaining.push(item);
    } catch { remaining.push(item); }
  }
  setQueue(remaining);
  showQueue();
}
window.addEventListener("online", flush);
setInterval(flush, 20000);

// ---------- flow ----------
async function loadSession(sid) {
  try {
    const r = await fetch(`/api/sessions/${encodeURIComponent(sid)}`);
    if (!r.ok) throw new Error(t("unknown"));
    session = await r.json();
    localStorage.setItem("mseto-session-" + session.id, JSON.stringify(session));
  } catch (e) {
    const cached = localStorage.getItem("mseto-session-" + sid.toUpperCase());
    if (!cached) return alert(e.message || t("unknown"));
    session = JSON.parse(cached);
  }
  localStorage.setItem("mseto-last-session", session.id);
  $("panel-info").textContent = t("panel", session.panel, session.n_tasters);
  $("age").value = session.audience;
  $("consent-row").hidden = session.audience !== "child";
  setAllergyText();
  $("step-session").hidden = true;
  $("step-taster").hidden = false;
}
$("load").addEventListener("click", () => { const v = $("sid").value.trim().toUpperCase(); if (v) loadSession(v); });
$("age").addEventListener("change", () => ($("consent-row").hidden = $("age").value !== "child"));

$("begin").addEventListener("click", () => {
  if (!$("allergy-ok").checked) return alert(t("needAllergy"));
  if ($("age").value === "child" && !$("consent-ok").checked) return alert(t("needConsent"));
  const n = Math.max(1, Number($("taster").value) || 1);
  order = session.orders[(n - 1) % session.orders.length];
  step = 0;
  $("step-taster").hidden = true;
  $("step-rate").hidden = false;
  showSample();
});

function showSample() {
  Object.keys(answers).forEach((k) => delete answers[k]);
  document.querySelectorAll(".faces").forEach(renderFaces);
  $("order").innerHTML = order.map((c, i) => `<span class="${i < step ? "done" : i === step ? "now" : ""}">${c}</span>`).join("");
  $("cur-code").textContent = order[step];
  window.scrollTo({ top: 0 });
}

$("save").addEventListener("click", async () => {
  if (!answers.taste || !answers.texture || !answers.again) return alert(t("answerAll"));
  const item = {
    session_id: session.id, sample_code: order[step], panel: session.panel,
    age_group: $("age").value, consent: $("age").value === "child" ? $("consent-ok").checked : true,
    taste: answers.taste, texture: answers.texture, again: answers.again, source: "measured",
    client_id: `${session.id}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
  };
  setQueue([...queue(), item]);
  await flush();
  step += 1;
  if (step < order.length) return showSample();
  $("step-rate").hidden = true;
  $("step-done").hidden = false;
  $("sync-info").textContent = queue().length ? t("offline", queue().length) : t("synced");
});

$("next-taster").addEventListener("click", () => {
  $("taster").value = Number($("taster").value) + 1;
  $("allergy-ok").checked = false;
  $("consent-ok").checked = false;
  $("step-done").hidden = true;
  $("step-taster").hidden = false;
});

// ---------- start ----------
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
applyLang();
flush();
const params = new URLSearchParams(location.search);
const startId = params.get("s") || "";
if (startId) { $("sid").value = startId; loadSession(startId.toUpperCase()); }
else if (localStorage.getItem("mseto-last-session")) $("sid").value = localStorage.getItem("mseto-last-session");
