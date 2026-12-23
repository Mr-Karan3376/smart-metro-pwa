const I18N = {
  en: { title: "Smart Metro Mobility PWA", sub: "Adaptive Passenger Flow Prediction & Hybrid AI Commuter Assistant" },
  te: { title: "స్మార్ట్ మెట్రో మొబిలిటీ PWA", sub: "ప్రయాణికుల రద్దీ అంచనా & హైబ్రిడ్ AI మెట్రో సహాయకుడు" },
  hi: { title: "स्मार्ट मेट्रो मोबिलिटी PWA", sub: "यात्री भीड़ पूर्वानुमान और हाइब्रिड AI मेट्रो सहायक" },
};

let currentLang = "en";
let stationsList = [];
let flowChart = null;
let expChart = null;
const chatHistory = [];

function esc(s) { return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const txt = await res.text();
  let data = {};
  try { data = JSON.parse(txt); } catch (_) { data = { detail: txt }; }
  if (!res.ok) throw new Error(data.detail || `Error ${res.status}`);
  return data;
}

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").then(() => {
    document.getElementById("pwa-status").textContent = "⚡ PWA Offline Ready";
  }).catch(() => {});
}

document.getElementById("toggle-guide-btn").addEventListener("click", () => {
  const g = document.getElementById("guide-card");
  g.style.display = g.style.display === "none" ? "block" : "none";
});
document.getElementById("hide-guide-btn").addEventListener("click", () => {
  document.getElementById("guide-card").style.display = "none";
});

async function refreshAIStatus() {
  try {
    const st = await api("/api/ai-config");
    document.getElementById("nav-ai-mode").textContent = st.active_mode === "gemini" ? `Gemini (${st.gemini_model})` : "Offline Engine";
    const sel = document.getElementById("cfg-model");
    if (sel && st.gemini_model) sel.value = st.gemini_model;
  } catch (_) {}
}
const aiModal = document.getElementById("ai-modal");
document.getElementById("open-ai-modal").addEventListener("click", () => aiModal.classList.add("open"));
document.getElementById("close-ai-modal").addEventListener("click", () => aiModal.classList.remove("open"));
document.getElementById("ai-config-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const stEl = document.getElementById("ai-cfg-status");
  try {
    const st = await api("/api/ai-config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        gemini_api_key: document.getElementById("cfg-key").value,
        gemini_model: document.getElementById("cfg-model").value,
      }),
    });
    stEl.style.display = "block";
    stEl.className = "banner banner-ok";
    stEl.textContent = `Saved! Active Mode: ${st.active_mode === "gemini" ? `Gemini (${st.gemini_model})` : "Offline Engine"}`;
    refreshAIStatus();
  } catch (err) {
    stEl.style.display = "block";
    stEl.className = "banner banner-danger";
    stEl.textContent = err.message;
  }
});

document.querySelectorAll(".lang-btn").forEach((b) => {
  b.addEventListener("click", () => {
    currentLang = b.dataset.lang;
    document.querySelectorAll(".lang-btn").forEach((x) => x.classList.toggle("active", x === b));
    document.getElementById("ui-title").textContent = I18N[currentLang].title;
    document.getElementById("ui-sub").textContent = I18N[currentLang].sub;
  });
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "lostfound") loadLostFound();
    if (btn.dataset.tab === "expenses") loadExpenses();
    if (btn.dataset.tab === "feedback") loadFeedback();
  });
});

function renderMetrics(m) {
  if (!m) return;
  document.getElementById("metrics-strip").innerHTML = `
    <span><strong>Dataset:</strong> ${esc(m.dataset_source)} (${m.total_rows} rows)</span>
    <span><strong>Hold-out R²:</strong> ${m.holdout_r2}</span>
    <span><strong>Hold-out MAE:</strong> ±${m.holdout_mae} pax/hr</span>
    <span><strong>RMSE:</strong> ${m.holdout_rmse}</span>
  `;
}

async function initApp() {
  await refreshAIStatus();
  const data = await api("/api/stations");
  stationsList = data.stations;
  const optsId = stationsList.map((s) => `<option value="${esc(s.id)}">${esc(s.name)} (${esc(s.line)})</option>`).join("");
  const optsName = stationsList.map((s) => `<option value="${esc(s.name)}">${esc(s.name)}</option>`).join("");

  ["p-station", "r-orig", "r-dest", "nav-station"].forEach((id) => (document.getElementById(id).innerHTML = optsId));
  ["lf-station", "exp-orig", "exp-dest", "fb-station"].forEach((id) => (document.getElementById(id).innerHTML = optsName));
  document.getElementById("r-dest").selectedIndex = 2;
  document.getElementById("exp-dest").selectedIndex = 2;

  renderStationGuide(stationsList[0].id);
  runPrediction();
}

function renderStationGuide(sid) {
  const st = stationsList.find((s) => s.id === sid);
  if (!st) return;
  document.getElementById("station-guide-out").innerHTML = `
    <div class="banner banner-info"><strong>${esc(st.name)}</strong> — ${esc(st.line)}</div>
    <p style="font-size:0.87rem; margin-bottom:6px;"><strong>Concourse:</strong> ${esc(st.indoor_guide.concourse)}</p>
    <p style="font-size:0.87rem; margin-bottom:6px;"><strong>Platform 1:</strong> ${esc(st.indoor_guide.platform_1)}</p>
    <p style="font-size:0.87rem; margin-bottom:6px;"><strong>Platform 2:</strong> ${esc(st.indoor_guide.platform_2)}</p>
    <p style="font-size:0.87rem; margin-bottom:6px;"><strong>Exits:</strong> ${st.indoor_guide.exits.map(esc).join(" | ")}</p>
    <div class="chip-wrap">${st.facilities.map((f) => `<span class="chip">${esc(f)}</span>`).join("")}</div>
  `;
}
document.getElementById("nav-station").addEventListener("change", (e) => renderStationGuide(e.target.value));

async function runPrediction() {
  const res = await api("/api/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      station_id: document.getElementById("p-station").value,
      hour: parseInt(document.getElementById("p-hour").value, 10),
      day_of_week: parseInt(document.getElementById("p-dow").value, 10),
      weather: document.getElementById("p-weather").value,
      is_event: document.getElementById("p-event").value === "true",
    }),
  });
  renderMetrics(res.model_metrics);
  const out = document.getElementById("predict-result");
  out.className = `banner banner-${res.badge}`;
  out.innerHTML = `${esc(res.station_name)} at ${res.hour}:00 → <strong>${res.predicted_passengers} passengers/hr (${esc(res.crowd_level)})</strong> | Est. Queue: ~${res.est_queue_minutes} mins<br/><span style="font-weight:500;">${esc(res.travel_advice)}</span>`;

  if (typeof Chart !== "undefined") {
    const ctx = document.getElementById("flow-chart").getContext("2d");
    if (flowChart) flowChart.destroy();
    flowChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: res.hourly_curve.map((c) => c.hour),
        datasets: [{ label: "Predicted Passengers / Hr", data: res.hourly_curve.map((c) => c.passengers), borderColor: "#1d4ed8", backgroundColor: "rgba(29,78,216,0.14)", fill: true, tension: 0.3 }],
      },
      options: { responsive: true, maintainAspectRatio: false },
    });
  }
}
document.getElementById("predict-form").addEventListener("submit", (e) => { e.preventDefault(); runPrediction(); });

document.getElementById("retrain-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const out = document.getElementById("retrain-out");
  const file = document.getElementById("retrain-file").files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append("file", file);
  try {
    const res = await api("/api/dataset/retrain", { method: "POST", body: fd });
    renderMetrics(res.metrics);
    out.innerHTML = `<div class="banner banner-ok">Model retrained on ${res.metrics.total_rows} rows (R²=${res.metrics.holdout_r2}, MAE=±${res.metrics.holdout_mae})!</div>`;
    runPrediction();
  } catch (err) {
    out.innerHTML = `<div class="banner banner-danger">${esc(err.message)}</div>`;
  }
});

document.getElementById("route-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const out = document.getElementById("route-out");
  try {
    const r = await api("/api/route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ origin_id: document.getElementById("r-orig").value, dest_id: document.getElementById("r-dest").value }),
    });
    out.innerHTML = `<div class="banner banner-ok"><strong>${esc(r.origin)} → ${esc(r.destination)}</strong><br/>Distance: ${r.distance_km} km • Time: ~${r.estimated_minutes} mins • Token: ₹${r.fare_inr} (Smart Card: ₹${r.smart_card_fare_inr})<br/>Interchange: ${esc(r.interchange_station)}</div>`;
  } catch (err) {
    out.innerHTML = `<div class="banner banner-danger">${esc(err.message)}</div>`;
  }
});

async function sendChat(q) {
  const box = document.getElementById("chat-box");
  const btn = document.getElementById("chat-btn");
  const inp = document.getElementById("chat-input");
  box.innerHTML += `<div class="msg msg-user">${esc(q)}</div>`;
  const tid = `t-${Date.now()}`;
  box.innerHTML += `<div class="msg msg-ai" id="${tid}" style="opacity:0.7;">⏳ Thinking...</div>`;
  box.scrollTop = box.scrollHeight;
  btn.disabled = true; inp.disabled = true;
  try {
    const res = await api("/api/assistant", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: q, language: currentLang, history: chatHistory.slice(-4) }),
    });
    document.getElementById(tid)?.remove();
    chatHistory.push({ role: "user", text: q }, { role: "assistant", text: res.reply });
    box.innerHTML += `<div class="msg msg-ai">${esc(res.reply)}<div style="font-size:0.71rem; color:var(--muted); margin-top:4px;">via ${esc(res.provider)}</div></div>`;
  } catch (err) {
    document.getElementById(tid)?.remove();
    box.innerHTML += `<div class="msg msg-ai" style="color:var(--danger);">Error: ${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false; inp.disabled = false; inp.focus();
    box.scrollTop = box.scrollHeight;
  }
}

document.getElementById("chat-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const inp = document.getElementById("chat-input");
  const q = inp.value.trim();
  if (!q) return;
  inp.value = "";
  sendChat(q);
});
document.querySelectorAll(".chat-quick").forEach((c) => c.addEventListener("click", () => sendChat(c.dataset.q)));
document.getElementById("clear-chat-btn").addEventListener("click", () => {
  chatHistory.length = 0;
  document.getElementById("chat-box").innerHTML = `<div class="msg msg-ai">Chat cleared! Ask about routes, fares, facilities, or crowd timings.</div>`;
});
document.getElementById("voice-btn").addEventListener("click", () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return alert("Voice recognition works best in Chrome/Edge.");
  const rec = new SR();
  rec.lang = "en-IN";
  rec.onresult = (ev) => { document.getElementById("chat-input").value = ev.results[0][0].transcript; };
  rec.start();
});

async function loadLostFound() {
  const q = document.getElementById("lf-search").value;
  const data = await api(`/api/lost-found?q=${encodeURIComponent(q)}`);
  document.getElementById("lf-list").innerHTML = data.items.map((i) => `
    <div style="border:1px solid var(--border); border-radius:10px; padding:10px; margin-bottom:8px; background:var(--surface-alt);">
      <strong>[${esc(i.report_type.toUpperCase())}] ${esc(i.item_name)}</strong> — ${esc(i.station_name)}
      <div style="font-size:0.83rem; color:var(--muted);">${esc(i.description)} • Contact: ${esc(i.contact_info)}</div>
      ${i.resolved ? `<span style="color:var(--success); font-weight:700; font-size:0.8rem;">✅ Resolved</span>` : `<button class="btn btn-secondary btn-sm" style="margin-top:6px;" onclick="resolveLF(${i.id})">Mark Resolved</button>`}
    </div>`).join("") || `<p style="color:var(--muted);">No items found.</p>`;
}
async function resolveLF(id) { await api(`/api/lost-found/${id}/resolve`, { method: "POST" }); loadLostFound(); }
document.getElementById("lf-search").addEventListener("input", loadLostFound);
document.getElementById("lf-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/lost-found", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      report_type: document.getElementById("lf-type").value,
      item_name: document.getElementById("lf-name").value,
      station_name: document.getElementById("lf-station").value,
      description: document.getElementById("lf-desc").value,
      contact_info: document.getElementById("lf-contact").value,
    }),
  });
  document.getElementById("lf-form").reset();
  loadLostFound();
});

async function loadExpenses() {
  const data = await api("/api/expenses");
  document.getElementById("exp-total").textContent = `₹${data.total_inr}`;
  document.getElementById("exp-tbody").innerHTML = data.expenses.map((e) => `<tr><td>${esc(e.trip_date)}</td><td>${esc(e.origin)} → ${esc(e.destination)}</td><td>${esc(e.payment_mode)}</td><td>₹${e.fare_inr}</td></tr>`).join("");
  if (typeof Chart !== "undefined") {
    const ctx = document.getElementById("exp-chart").getContext("2d");
    if (expChart) expChart.destroy();
    expChart = new Chart(ctx, {
      type: "doughnut",
      data: { labels: Object.keys(data.by_mode), datasets: [{ data: Object.values(data.by_mode), backgroundColor: ["#1d4ed8", "#0f766e", "#f59e0b"] }] },
      options: { responsive: true, maintainAspectRatio: false },
    });
  }
}
document.getElementById("exp-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/expenses", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      origin: document.getElementById("exp-orig").value,
      destination: document.getElementById("exp-dest").value,
      fare_inr: parseFloat(document.getElementById("exp-fare").value),
      payment_mode: document.getElementById("exp-mode").value,
    }),
  });
  loadExpenses();
});

async function loadFeedback() {
  const data = await api("/api/feedback");
  document.getElementById("fb-list").innerHTML = data.tickets.map((t) => `
    <div style="border:1px solid var(--border); border-radius:10px; padding:10px; margin-bottom:8px;">
      <strong>${esc(t.station_name)} • ${esc(t.category)} (${t.rating}/5 ★)</strong>
      <div style="font-size:0.86rem;">${esc(t.message)}</div>
    </div>`).join("");
}
document.getElementById("fb-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      station_name: document.getElementById("fb-station").value,
      category: document.getElementById("fb-cat").value,
      rating: parseInt(document.getElementById("fb-rating").value, 10),
      message: document.getElementById("fb-msg").value,
    }),
  });
  document.getElementById("fb-msg").value = "";
  loadFeedback();
});

document.addEventListener("DOMContentLoaded", initApp);
