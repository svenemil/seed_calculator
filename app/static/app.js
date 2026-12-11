"use strict";

const FACTORS = [1, 16.25, 32.5, 65, 130];

const I18N = {
  no: {
    title: "Seed calculator",
    subtitle: "Inspirert av «The Karma of Love», Geshe Michael Roach – Q42, s. 244–250",
    resultLabel: "dager med frø du vil høste",
    n: "nye frø per sekund",
    i: "varighet av hendelsen (sekunder)",
    d: "dager til høsting",
    f: "Four powers-faktor (deler resultatet)",
    fNote: "f = 1 betyr at Four powers ikke er brukt. Gjør du de fire stegene for å stoppe gamle, dårlige frø, reduseres høsten.",
    s: "sekunder i et døgn",
    days: "dager",
    years: "≈ {v} år",
    chartTitle: "Vekst dag for dag",
    chartNote: "Loddrett akse er logaritmisk (10ˣ), ellers ville kurven gått rett opp.",
    day: "Dag",
    savedTitle: "Lagrede input",
    namePh: "Navn, f.eks. «Sint i trafikken»",
    notePh: "Notat (valgfritt)",
    save: "Lagre",
    load: "Last inn",
    del: "Slett",
    confirmDelete: "Slette «{v}»?",
    empty: "Ingen lagrede input ennå.",
    disclaimer: "Ikke eksakt vitenskap. Faktisk ikke vitenskap i det hele tatt …",
    error: "Noe gikk galt: {v}",
  },
  en: {
    title: "Seed calculator",
    subtitle: "Inspired by “The Karma of Love”, Geshe Michael Roach – Q42, pp. 244–250",
    resultLabel: "days worth of seeds you will harvest",
    n: "new seeds per second",
    i: "duration of incident (seconds)",
    d: "days until harvest",
    f: "Four powers factor (divides the result)",
    fNote: "f = 1 means Four powers not applied. Doing the four steps for stopping bad old seeds reduces the harvest.",
    s: "seconds in 24h",
    days: "days",
    years: "≈ {v} years",
    chartTitle: "Growth day by day",
    chartNote: "Vertical axis is logarithmic (10ˣ), otherwise the curve would shoot straight up.",
    day: "Day",
    savedTitle: "Saved inputs",
    namePh: "Name, e.g. “Angry in traffic”",
    notePh: "Note (optional)",
    save: "Save",
    load: "Load",
    del: "Delete",
    confirmDelete: "Delete “{v}”?",
    empty: "No saved inputs yet.",
    disclaimer: "Not an exact science. In fact, not science at all…",
    error: "Something went wrong: {v}",
  },
};

let lang = localStorage.getItem("lang") || "no";
let factor = 1;
let last = null;

const $ = (sel) => document.querySelector(sel);
const t = (key, v) => (I18N[lang][key] || key).replace("{v}", v ?? "");
const locale = () => (lang === "no" ? "nb-NO" : "en-GB");

// ---------- number formatting ----------

const SUP = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
const sup = (n) => String(n).split("").map((c) => SUP[c] ?? c).join("");

function fmtPlain(x, maxFrac = 3) {
  return Number(x).toLocaleString(locale(), { maximumFractionDigits: maxFrac });
}

function fmtSci(mantissa, exponent) {
  return `${fmtPlain(mantissa, 3)} × 10${sup(exponent)}`;
}

/** Format a number given only its log10 (works for astronomically big values). */
function fmtFromLog(log10) {
  if (!isFinite(log10)) return "0";
  if (Math.abs(log10) < 15) return fmtPlain(Math.pow(10, log10), 3);
  const e = Math.floor(log10);
  const m = Math.pow(10, log10 - e);
  return fmtSci(m, e);
}

function fmtResult(r) {
  if (r.value !== null) return fmtPlain(r.value, 3);
  return fmtSci(r.mantissa, r.exponent);
}

// ---------- i18n ----------

function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => (el.placeholder = t(el.dataset.i18nPlaceholder)));
  document.querySelectorAll("[data-lang]").forEach((b) => b.classList.toggle("active", b.dataset.lang === lang));
  renderFactors();
  if (last) renderResult(last);
  loadSaved();
}

// ---------- factor chips ----------

function renderFactors() {
  const box = $("#f-chips");
  box.innerHTML = "";
  FACTORS.forEach((f) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = fmtPlain(f, 2);
    b.classList.toggle("active", f === factor);
    b.addEventListener("click", () => {
      factor = f;
      renderFactors();
      calculate();
    });
    box.appendChild(b);
  });
}

// ---------- calculation ----------

function readForm() {
  const fd = new FormData($("#calc-form"));
  return { n: Number(fd.get("n")), i: Number(fd.get("i")), d: Number(fd.get("d")), f: factor };
}

async function api(path, opts = {}) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = await res.json();
      msg = Array.isArray(body.detail) ? body.detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join(", ") : body.detail;
    } catch (_) { /* ignore */ }
    throw new Error(msg);
  }
  return res.status === 204 ? null : res.json();
}

let timer;
function calculate() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    $("#error").textContent = "";
    try {
      last = await api("/api/calculate", { method: "POST", body: JSON.stringify(readForm()) });
      renderResult(last);
    } catch (e) {
      $("#error").textContent = t("error", e.message);
    }
  }, 150);
}

function renderResult(data) {
  const r = data.result;
  $("#result-value").textContent = `${fmtResult(r)} ${t("days")}`;
  $("#result-years").textContent = t("years", fmtFromLog(r.log10 - Math.log10(365.25)));
  renderChart(data.series);
}

// ---------- chart (plain SVG, log10 y-axis) ----------

function renderChart(points) {
  const W = 700, H = 360, L = 110, R = 20, T = 20, B = 64;
  const xs = points.map((p) => p.day);
  const ys = points.map((p) => p.log10);
  const xMax = Math.max(1, ...xs);
  let yMin = Math.floor(Math.min(...ys));
  let yMax = Math.ceil(Math.max(...ys));
  if (yMax === yMin) yMax = yMin + 1;

  const sx = (x) => L + (x / xMax) * (W - L - R);
  const sy = (y) => T + (1 - (y - yMin) / (yMax - yMin)) * (H - T - B);

  const ticks = (min, max, n) => {
    const step = Math.max(1, Math.ceil((max - min) / n));
    const out = [];
    for (let v = Math.ceil(min / step) * step; v <= max; v += step) out.push(v);
    return out;
  };

  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${t("chartTitle")}">`;
  for (const y of ticks(yMin, yMax, 6)) {
    svg += `<line class="grid" x1="${L}" x2="${W - R}" y1="${sy(y)}" y2="${sy(y)}"/>`;
    svg += `<text x="${L - 8}" y="${sy(y) + 7}" text-anchor="end">10${sup(y)}</text>`;
  }
  for (const x of ticks(0, xMax, 5)) {
    svg += `<text x="${sx(x)}" y="${H - B + 28}" text-anchor="middle">${fmtPlain(x, 0)}</text>`;
  }
  svg += `<text x="${(L + W - R) / 2}" y="${H - 4}" text-anchor="middle">${t("day")}</text>`;
  svg += `<line class="axis" x1="${L}" x2="${L}" y1="${T}" y2="${H - B}"/>`;
  svg += `<line class="axis" x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}"/>`;

  const path = points.map((p, k) => `${k ? "L" : "M"}${sx(p.day).toFixed(1)},${sy(p.log10).toFixed(1)}`).join(" ");
  svg += `<path class="area" d="${path} L${sx(xs.at(-1))},${H - B} L${sx(xs[0])},${H - B} Z"/>`;
  svg += `<path class="line" d="${path}"/>`;
  const lp = points.at(-1);
  svg += `<circle class="dot" cx="${sx(lp.day)}" cy="${sy(lp.log10)}" r="7"><title>${t("day")} ${lp.day}: ${fmtFromLog(lp.log10)}</title></circle>`;
  svg += "</svg>";
  $("#chart").innerHTML = svg;
}

// ---------- saved inputs ----------

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function loadSaved() {
  const list = $("#saved");
  try {
    const items = await api("/api/inputs");
    if (!items.length) {
      list.innerHTML = `<li class="muted">${t("empty")}</li>`;
      return;
    }
    list.innerHTML = items.map((it) => `
      <li>
        <div>
          <div><b>${esc(it.name)}</b></div>
          <div class="meta">n=${fmtPlain(it.n)} · i=${fmtPlain(it.i)} · d=${it.d} · f=${fmtPlain(it.f, 2)}${it.note ? " · " + esc(it.note) : ""}</div>
        </div>
        <div class="actions">
          <button type="button" data-load="${it.id}">${t("load")}</button>
          <button type="button" class="ghost" data-del="${it.id}">${t("del")}</button>
        </div>
      </li>`).join("");
    list.querySelectorAll("[data-load]").forEach((b) => b.addEventListener("click", () => {
      const it = items.find((x) => x.id === Number(b.dataset.load));
      const form = $("#calc-form");
      form.n.value = it.n;
      form.i.value = it.i;
      form.d.value = it.d;
      factor = it.f;
      renderFactors();
      calculate();
      window.scrollTo({ top: 0, behavior: "smooth" });
    }));
    list.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
      const it = items.find((x) => x.id === Number(b.dataset.del));
      if (!confirm(t("confirmDelete", it.name))) return;
      await api(`/api/inputs/${it.id}`, { method: "DELETE" });
      loadSaved();
    }));
  } catch (e) {
    list.innerHTML = `<li class="error">${esc(t("error", e.message))}</li>`;
  }
}

$("#save-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const fd = new FormData(ev.target);
  try {
    await api("/api/inputs", {
      method: "POST",
      body: JSON.stringify({ ...readForm(), name: fd.get("name"), note: fd.get("note") || "" }),
    });
    ev.target.reset();
    loadSaved();
  } catch (e) {
    $("#error").textContent = t("error", e.message);
  }
});

// ---------- boot ----------

$("#calc-form").addEventListener("input", calculate);
$("#calc-form").addEventListener("submit", (e) => e.preventDefault());
document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", () => {
  lang = b.dataset.lang;
  localStorage.setItem("lang", lang);
  applyLang();
}));

applyLang();
calculate();
api("/api/config").then((c) => { $("#versjon").textContent = `v0.1.0-alpha · ${c.versjon.replace("Seed calculator ", "")}`; }).catch(() => {});
