// Taste Partner rating form: a 5-point facial hedonic scale, works on any phone.
const $ = (id) => document.getElementById(id);
const FACES = [["😖", "hate"], ["🙁", "dislike"], ["😐", "okay"], ["🙂", "like"], ["😋", "love"]];
const answers = {};
let NAMES = {}, ALLERGENS = {};
let blends = [];

document.querySelectorAll(".faces").forEach((box) => {
  const q = box.dataset.q;
  box.innerHTML = FACES.map(([f, w], i) => `<button type="button" data-v="${i + 1}">${f}<small>${w}</small></button>`).join("");
  box.querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => {
      answers[q] = Number(b.dataset.v);
      box.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
    })
  );
});

const recipeText = (shares) =>
  Object.entries(shares).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${Math.round(v * 100)}% ${NAMES[k] || k}`).join(" · ");

function selected() {
  return blends[Number($("blend").value)];
}

function showBlend() {
  const b = selected();
  if (!b) return;
  $("recipe").textContent = recipeText(b.shares);
  const allergens = [...new Set(Object.keys(b.shares).map((k) => ALLERGENS[k]).filter(Boolean))];
  $("allergy").hidden = allergens.length === 0;
  $("allergy-ok").checked = false;
  $("allergy-text").textContent = `This blend contains ${allergens.join(" and ")}. I confirmed the taster has no ${allergens.join(" or ")} allergy.`;
}

async function init() {
  const ing = await (await fetch("/api/ingredients")).json();
  ing.ingredients.forEach((i) => { NAMES[i.id] = i.name; ALLERGENS[i.id] = i.allergen; });

  const params = new URLSearchParams(location.search);
  if (params.get("b") && params.get("s")) {
    blends.push({ blend_id: params.get("b"), shares: JSON.parse(params.get("s")) });
  } else {
    // No blend in the link: offer the current next-trial suggestions.
    const res = await (await fetch("/api/optimise", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })).json();
    blends = (res.next_trials || []).map((t) => ({ blend_id: t.blend_id, shares: t.shares, role: t.role }));
  }
  $("blend").innerHTML = blends.map((b, i) => `<option value="${i}">${b.role ? b.role + ": " : ""}${b.blend_id}</option>`).join("");
  $("blend").addEventListener("change", showBlend);
  $("panel").value = localStorage.getItem("mseto-panel") || "";
  showBlend();
}

$("submit").addEventListener("click", async () => {
  const b = selected();
  const panel = $("panel").value.trim();
  if (!panel) return alert("Please enter the panel name.");
  if (!$("allergy").hidden && !$("allergy-ok").checked) return alert("Please confirm the allergy check first.");
  if (!answers.taste || !answers.texture || !answers.again) return alert("Please answer all three questions.");
  localStorage.setItem("mseto-panel", panel);
  const res = await fetch("/api/ratings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ blend_id: b.blend_id, shares: b.shares, panel, ...answers, source: "measured" }),
  });
  if (!res.ok) return alert("Could not save: " + (await res.text()));
  const data = await res.json();
  const m = data.taste_model;
  $("model-after").textContent = `The taste model now learns from ${m.n_ratings} ratings (${m.n_measured} measured).`;
  $("form").hidden = true;
  $("thanks").hidden = false;
});

$("again-btn").addEventListener("click", () => {
  Object.keys(answers).forEach((k) => delete answers[k]);
  document.querySelectorAll(".faces button").forEach((x) => x.classList.remove("on"));
  $("allergy-ok").checked = false;
  $("thanks").hidden = true;
  $("form").hidden = false;
});

init();
