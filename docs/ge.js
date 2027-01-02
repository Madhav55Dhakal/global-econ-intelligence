"use strict";

// GEI_EVIDENCE_CORE_BEGIN
const GEI = (() => {
  const norm = v => String(v ?? "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const unique = arr => [...new Set(arr)];
  const aliases = {
    USA: ["United States of America", "United States", "USA"], GBR: ["United Kingdom", "Great Britain", "UK"],
    IND: ["India"], NPL: ["Nepal"], CHN: ["China"], RUS: ["Russia", "Russian Federation"],
    KOR: ["South Korea", "Republic of Korea"], VNM: ["Vietnam", "Viet Nam"], TUR: ["Turkey", "Türkiye", "Turkiye"],
    ARE: ["United Arab Emirates", "UAE"], CZE: ["Czech Republic", "Czechia"], SVK: ["Slovakia", "Slovak Republic"]
  };
  const econAliases = {
    "NY.GDP.MKTP.CD": ["nominal GDP", "current GDP", "GDP"],
    "NY.GDP.MKTP.KD": ["real GDP", "constant price GDP"],
    "NY.GDP.MKTP.KD.ZG": ["real GDP growth", "GDP growth", "economic growth"],
    "NY.GDP.PCAP.CD": ["GDP per capita", "nominal GDP per capita"],
    "NY.GDP.PCAP.PP.CD": ["GDP per capita PPP", "PPP GDP per capita"],
    "NY.GNP.PCAP.CD": ["GNI per capita", "per capita income"],
    "FP.CPI.TOTL.ZG": ["consumer price inflation", "inflation rate", "CPI inflation", "inflation"],
    "SP.POP.TOTL": ["total population", "population"],
    "SL.UEM.TOTL.ZS": ["unemployment rate", "unemployment"],
    "GC.DOD.TOTL.GD.ZS": ["public debt", "government debt", "central government debt"],
    "GC.TAX.TOTL.GD.ZS": ["tax revenue", "tax to GDP"],
    "SI.POV.GINI": ["gini index", "gini coefficient", "income inequality"],
    "SP.URB.TOTL.IN.ZS": ["urban population", "urbanization", "urbanisation"],
    "SP.DYN.LE00.IN": ["life expectancy"],
    "IT.NET.USER.ZS": ["internet users", "internet penetration"],
    "BX.TRF.PWKR.DT.GD.ZS": ["remittances as share of GDP", "remittance dependence"]
  };

  function phraseMatches(question, entries) {
    const q = " " + norm(question) + " ";
    const found = [];
    for (const [id, label] of entries) {
      const p = norm(label);
      if (!p) continue;
      let start = q.indexOf(" " + p + " ");
      while (start !== -1) {
        found.push({ id, start, end: start + p.length + 1, size: p.length });
        start = q.indexOf(" " + p + " ", start + 1);
      }
    }
    found.sort((a, b) => b.size - a.size || a.start - b.start);
    const selected = [];
    for (const it of found) {
      if (!selected.some(o => it.start < o.end && o.start < it.end)) selected.push(it);
    }
    selected.sort((a, b) => a.start - b.start);
    return unique(selected.map(x => x.id));
  }

  function countries(question, data) {
    const entries = [];
    for (const [iso, c] of Object.entries(data?.countries || {})) {
      entries.push([iso, c.name]);
      for (const a of aliases[iso] || []) entries.push([iso, a]);
    }
    const found = phraseMatches(question, entries);
    for (const code of (String(question).match(/\b[A-Z]{3}\b/g) || [])) {
      if (code === "AND" && !/\bISO3?\s+AND\b/i.test(question)) continue;
      if (data?.countries?.[code]) found.push(code);
    }
    return unique(found);
  }

  function indicators(question, data) {
    const entries = [];
    for (const m of data?.indicators || []) {
      entries.push([m.code, m.name]);
      for (const a of econAliases[m.code] || []) entries.push([m.code, a]);
    }
    const matches = phraseMatches(question, entries);
    const upper = String(question).toUpperCase();
    for (const m of data?.indicators || []) {
      if (upper.includes(m.code)) matches.unshift(m.code);
    }
    return unique(matches);
  }

  function years(question) {
    const range = String(question).match(/\b((?:19|20|21)\d{2})\s*(?:-|–|to|through)\s*((?:19|20|21)\d{2})\b/i);
    if (range) {
      const s = Number(range[1]), e = Number(range[2]);
      if (e >= s && e - s <= 100) return Array.from({ length: e - s + 1 }, (_, i) => s + i);
      return unique([s, e]);
    }
    return unique((String(question).match(/\b(?:19|20|21)\d{2}\b/g) || []).map(Number)).sort((a, b) => a - b);
  }

  function merge(base, extended) {
    if (!base?.countries || !Array.isArray(base.indicators) || !base.series) throw new Error("Invalid core catalog.");
    if (!extended?.indicators) throw new Error("Supplementary catalog unavailable.");
    const result = { ...base, meta: { ...base.meta }, indicators: [...base.indicators], series: { ...base.series } };
    let count = 0;
    for (const [code, item] of Object.entries(extended.indicators)) {
      if (result.series[code] || !Array.isArray(item.records)) continue;
      const grouped = {};
      for (const row of item.records) {
        if (!base.countries[row.country_iso3] || !Number.isInteger(row.year) || !Number.isFinite(row.value)) continue;
        (grouped[row.country_iso3] ||= []).push([row.year, row.value]);
        count++;
      }
      const map = {};
      for (const [iso, hist] of Object.entries(grouped)) {
        hist.sort((a, b) => a[0] - b[0]);
        const latest = hist[hist.length - 1];
        map[iso] = { hist, ly: latest[0], lv: latest[1], pv: hist.length > 1 ? hist[hist.length - 2][1] : null };
      }
      result.series[code] = map;
      result.indicators.push({ code, name: item.official_name, unit: item.official_unit || "", domain: "Supplementary WDI", source: "World Bank WDI", jel: item.jel_mapping || [] });
    }
    result.meta.total_records = Number(base.meta.total_records) + count;
    result.meta.total_indicators = result.indicators.length;
    result.meta.supplementary_retrieved_utc = extended.retrieved_utc || "";
    return result;
  }

  function commonYears(data, code, ids) {
    if (!ids.length) return [];
    const sets = ids.map(id => new Set((data.series[code]?.[id]?.hist || []).map(r => r[0])));
    return [...sets[0]].filter(y => sets.every(s => s.has(y))).sort((a, b) => a - b);
  }

  function answer(data, question, context = {}, flags = []) {
    if (!data) return null;
    let ids = countries(question, data);
    let codes = indicators(question, data);
    const requestedYears = years(question);
    const explicitCountries = ids.length > 0;
    if (!ids.length && context.country && data.countries[context.country]) ids = [context.country];
    if (!codes.length && explicitCountries && /\b(compare|profile|overview|analyze|analyse)\b/i.test(question) && data.series[context.indicator]) codes = [context.indicator];
    if (!codes.length) return null;
    if (!ids.length) {
      if (/\b(explain|define|definition|meaning)\b/i.test(question) && !requestedYears.length) return null;
      return { text: "The requested indicator was recognized. Specify an economy or select a country context. No country has been assumed.", rows: [], chartSeries: null, chartUnit: "", factual: true };
    }
    if (ids.length * codes.length * Math.max(1, requestedYears.length) > 300) {
      return { text: "Selection too broad. Narrow the indicators, economies or years.", rows: [], chartSeries: null, chartUnit: "", factual: true };
    }
    const rows = [], lines = ["VERIFIED ECONOMIC OBSERVATION LOOKUP"];
    if (!explicitCountries) lines.push("Using the selected country context.");
    for (const code of codes) {
      const meta = data.indicators.find(i => i.code === code);
      if (!meta) continue;
      lines.push("\n" + meta.name, "Unit: " + (meta.unit || "See official indicator definition."));
      const selectedYears = requestedYears.length ? requestedYears : (commonYears(data, code, ids).slice(-1));
      if (!selectedYears.length) { lines.push("No common observation year is available."); continue; }
      for (const year of selectedYears) {
        for (const iso of ids) {
          const obs = data.series[code]?.[iso]?.hist?.find(x => x[0] === year);
          const value = obs && Number.isFinite(obs[1]) ? obs[1] : null;
          const flagged = value !== null && flags.some(f => f.country_iso3 === iso && (f.indicator_code === code || f.indicator === code) && (f.year == null || Number(f.year) === year));
          rows.push({ code, iso, year, value, flagged });
          const shown = value === null ? "Not available in validated data" : value.toLocaleString("en-US", { maximumFractionDigits: 9 });
          lines.push(`${data.countries[iso].name} [${iso}] | ${year}: ${shown}${flagged ? " — Scientific review required." : ""}`);
        }
      }
      lines.push("Source: World Bank WDI\nhttps://data.worldbank.org/indicator/" + encodeURIComponent(code));
    }
    lines.push("\nObservation years are distinct from retrieval dates. Missing observations are never replaced with zero.");
    const chartSeries = (codes.length === 1 && ids.length <= 5 && !requestedYears.length)
      ? ids.map(iso => ({ name: data.countries[iso].name, hist: data.series[codes[0]]?.[iso]?.hist || [] }))
      : null;
    return { text: lines.join("\n"), rows, chartSeries, chartUnit: data.indicators.find(x => x.code === codes[0])?.unit || "", factual: true };
  }

  return { norm, countries, indicators, years, merge, answer };
})();
// GEI_EVIDENCE_CORE_END

let aiWorkerUrl = localStorage.getItem("gei_worker_url") || "";
let aiRamKey = "";
let aiController = null;
const aiSessionLog = [];
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
const btn = (t, f, cls = "btn") => { const n = el("button", t, cls); n.onclick = f; return n; };
function link(t, u, cls = "card") {
  const n = el("a", t, cls);
  try { const url = new URL(u); if (url.protocol === "https:") { n.href = url.href; n.rel = "noopener noreferrer"; n.target = "_blank"; } } catch {}
  return n;
}
function options(id, all, values) { $(id).replaceChildren(new Option(all, ""), ...[...new Set(values)].sort().map(x => new Option(x, x))); }
function fmt(v, unit = "") {
  if (!Number.isFinite(v)) return "N/A";
  const a = Math.abs(v), s = v < 0 ? "-" : "";
  if (["USD", "current USD", "$"].includes(unit)) {
    if (a >= 1e12) return `${s}$${(a / 1e12).toFixed(2)}T`;
    if (a >= 1e9)  return `${s}$${(a / 1e9).toFixed(2)}B`;
    if (a >= 1e6)  return `${s}$${(a / 1e6).toFixed(2)}M`;
    return `${s}$${a.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;
  }
  if (["People", "people"].includes(unit)) {
    if (a >= 1e9) return `${(a / 1e9).toFixed(2)}B`;
    if (a >= 1e6) return `${(a / 1e6).toFixed(2)}M`;
  }
  return v.toLocaleString("en-US", { maximumSignificantDigits: 6 });
}
const wb = c => "https://data.worldbank.org/indicator/" + encodeURIComponent(c);
const box = $("content"), panel = $("panel");
function openView(title) { box.replaceChildren(el("h2", title)); if (!panel.open) panel.showModal(); panel.scrollTop = 0; }
$("close").onclick = () => panel.close();

let data, worldData = {}, aiData = {}, dictTerms = [], conflictAlerts = [], highFreq = [], ind, rows = [], catalog = [], assets = [], articles = [], mapVersion = 0, lastTplJson = "";
let watchlist = JSON.parse(localStorage.getItem("gei_watchlist") || "[]");

// THEME & NAVIGATION
if (localStorage.getItem("gei_theme") === "light") document.body.classList.add("light");
$("themeBtn").onclick = () => {
  document.body.classList.toggle("light");
  localStorage.setItem("gei_theme", document.body.classList.contains("light") ? "light" : "dark");
};
function switchTab(id) {
  document.querySelectorAll(".nav-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === id));
  document.querySelectorAll(".page").forEach(p => p.classList.toggle("active", p.id === id));
  if (id === "p-indicators" && ind && window.Plotly) drawMap(rows.filter(r => r.v != null));
}
document.querySelectorAll(".nav-btn").forEach(b => b.onclick = () => switchTab(b.dataset.tab));
document.addEventListener("keydown", e => {
  if (e.key === "/" && !["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) { e.preventDefault(); $("search").focus(); }
  if (e.key === "Escape") $("matches").classList.remove("open");
});

// WATCHLIST
function toggleWatch(item) {
  const idx = watchlist.findIndex(x => x.id === item.id);
  if (idx >= 0) watchlist.splice(idx, 1); else watchlist.push(item);
  localStorage.setItem("gei_watchlist", JSON.stringify(watchlist));
  renderWatchlist();
}
function renderWatchlist() {
  $("watchCount").textContent = watchlist.length;
  const g = $("watchlistGrid"); g.replaceChildren();
  if (!watchlist.length) { g.append(el("p", "No pinned economies or markets yet. Open any country or market card and click 'Pin to Watchlist'.")); return; }
  for (const w of watchlist) {
    const c = el("div", null, "card"), r = el("div", null, "row");
    r.append(btn("Open", () => w.type === "Economy" ? profile(w.id) : asset(assets.find(a => a.symbol === w.id) || { name: w.label, symbol: w.id }), "btn btn-primary"), btn("Remove", () => toggleWatch(w)));
    c.append(el("strong", w.label), el("div", w.type), r);
    g.append(c);
  }
}
renderWatchlist();

// DOWNLOADS & CHARTS
function download(name, body, type) {
  const u = URL.createObjectURL(new Blob([body], { type }));
  const a = el("a"); a.href = u; a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(u), 5000);
}
function csv(values) {
  const cell = v => { let t = String(v ?? ""); if (typeof v === "string" && /^\s*[=+@-]/.test(t)) t = "'" + t; return '"' + t.replaceAll('"', '""') + '"'; };
  download("global_economic_intelligence.csv", values.map(r => r.map(cell).join(",")).join("\r\n"), "text/csv;charset=utf-8");
}
function graph(list, parent, unit = "") {
  const points = list.flatMap(x => x.hist || []);
  if (!points.length) { parent.append(el("p", "No observations for this selection.")); return; }
  const dates = [...new Set(points.map(p => p[0]))].sort(), vals = points.map(p => p[1]);
  const lo = Math.min(...vals), hi = Math.max(...vals);
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 720 245");
  const shape = (tag, attrs, text) => {
    const n = document.createElementNS(svg.namespaceURI, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text != null) n.textContent = text;
    svg.append(n); return n;
  };
  for (let i = 0; i <= 4; i++) {
    const y = 20 + i * 48;
    shape("line", { x1: 130, x2: 704, y1: y, y2: y, stroke: "#29415e" });
    shape("text", { x: 1, y: y + 4, fill: "#94a3b8", "font-size": 12 }, fmt(hi - (hi - lo) * i / 4, unit));
  }
  shape("text", { x: 130, y: 237, fill: "#94a3b8", "font-size": 12 }, dates[0]);
  shape("text", { x: 704, y: 237, fill: "#94a3b8", "font-size": 12, "text-anchor": "end" }, dates.at(-1));
  list.forEach(({ name, hist }, i) => {
    const color = ["#14b8a6", "#f59e0b", "#38bdf8", "#f43f5e", "#a3e635"][i % 5];
    const pos = d => typeof d === "number" ? d : Date.parse(d), start = pos(dates[0]), end = pos(dates.at(-1));
    let prev;
    for (const [d, v] of hist || []) {
      const x = 130 + 570 * (pos(d) - start) / (end - start || 1);
      const y = hi === lo ? 116 : 20 + 192 * (hi - v) / (hi - lo);
      if (prev && (typeof d !== "number" || prev.d + 1 === d)) shape("line", { x1: prev.x, y1: prev.y, x2: x, y2: y, stroke: color, "stroke-width": 2 });
      shape("circle", { cx: x, cy: y, r: hist.length > 80 ? 2 : 4, fill: color }).append(el("title", `${name} · ${d} · ${fmt(v, unit)}`));
      prev = { x, y, d };
    }
    const label = el("span", "● " + name + "   "); label.style.color = color; parent.append(label);
  });
  parent.append(svg);
}

const makeCard = (title, val, note, action, noteCls = "muted") => {
  const b = el("button", null, "card"); b.onclick = action;
  const t = el("div", title); t.style.fontWeight = "700"; t.style.fontSize = "13px";
  const v = el("span", val, "card-val");
  const n = el("div", note, noteCls); n.style.fontSize = "12px";
  b.append(t, v, n); return b;
};

function choose(code) { switchTab("p-indicators"); $("domain").value = ""; populate(code); }

function profile(iso, code = ind?.code || "NY.GDP.MKTP.CD") {
  const c = data.countries[iso], i = data.indicators.find(x => x.code === code) || data.indicators[0];
  openView(`${c.name} (${iso}) — Country Tear Sheet`);
  const bar = el("div", null, "row");
  bar.append(btn(watchlist.some(w => w.id === iso) ? "Unpin Watchlist" : "Pin to Watchlist", () => { toggleWatch({ id: iso, label: c.name, type: "Economy" }); profile(iso, code); }),
             btn("Compare Economies", () => compare([iso], code)),
             btn("Analyze in AI Economist", () => { panel.close(); openAiWith(`Analyze ${c.name}`); }, "btn btn-primary"));
  box.append(el("p", `${c.region} · ${c.income}`), bar, link(`${i.name} (${i.unit}) ↗`, wb(code), "btn"));
  graph([{ name: c.name, hist: data.series[code]?.[iso]?.hist || [] }], box, i.unit);
  box.append(el("h3", "All 50 Indicators — Latest Observations"));
  const g = el("div", null, "grid");
  for (const a of data.indicators) {
    const r = data.series[a.code]?.[iso];
    g.append(makeCard(a.name, r ? fmt(r.lv, a.unit) : "N/A", r ? `Year: ${r.ly}` : "No observation", () => profile(iso, a.code)));
  }
  box.append(g);
}

function compare(ids = [], code = ind.code) {
  openView("Compare 2 to 5 Economies");
  const i = data.indicators.find(x => x.code === code);
  box.append(link(`${i.name} · ${i.unit} ↗`, wb(code), "btn"));
  const controls = [], out = el("div"), row = el("div", null, "row");
  for (let j = 0; j < 5; j++) {
    const s = el("select"); s.add(new Option("Select economy", ""));
    for (const [k, c] of Object.entries(data.countries).sort((a, b) => a[1].name.localeCompare(b[1].name))) s.add(new Option(c.name, k));
    s.value = ids[j] ?? (ids.length ? "" : ["NPL", "IND", "USA"][j] || "");
    s.onchange = draw; controls.push(s); row.append(s);
  }
  box.append(row, out);
  function draw() {
    out.replaceChildren();
    const sel = [...new Set(controls.map(s => s.value).filter(Boolean))];
    if (sel.length < 2) { out.append(el("p", "Select at least two economies.")); return; }
    const series = sel.map(k => ({ name: data.countries[k].name, hist: data.series[code][k]?.hist || [] }));
    graph(series, out, i.unit);
    const common = series[0].hist.map(p => p[0]).filter(y => series.every(s => s.hist.some(p => p[0] === y)));
    if (!common.length) { out.append(el("p", "No shared year.")); return; }
    const y = common.at(-1);
    out.append(el("h3", "Latest Shared Year · " + y));
    for (const s of series) out.append(el("p", `${s.name}: ${fmt(s.hist.find(p => p[0] === y)[1], i.unit)}`));
    out.append(btn("Download Comparison CSV", () => csv([["Year", ...series.map(s => s.name), "Unit", "Source"], ...common.map(yr => [yr, ...series.map(s => s.hist.find(p => p[0] === yr)[1]), i.unit, wb(code)])])));
  }
  draw();
}

function populate(code) {
  const list = data.indicators.filter(x => !$("domain").value || x.domain === $("domain").value);
  $("indicator").replaceChildren(...list.map(x => new Option(x.name, x.code)));
  if (code) $("indicator").value = code;
  render();
}

function render() {
  ind = data.indicators.find(i => i.code === $("indicator").value);
  $("heading").textContent = ind.name;
  $("source").replaceChildren(link(`${ind.source} · ${ind.unit} ↗`, wb(ind.code), "btn"), "  Annual observations · Consecutive-year YoY only.");
  const q = $("country").value.trim().toLowerCase(), year = Number($("year").value);
  rows = [];
  for (const [k, c] of Object.entries(data.countries)) {
    if (($("income").value && $("income").value !== c.income) || ($("region").value && $("region").value !== c.region) || !(c.name + " " + k).toLowerCase().includes(q)) continue;
    const r = data.series[ind.code][k], y = year || r?.ly;
    const v = r?.hist.find(p => p[0] === y)?.[1], p = r?.hist.find(p => p[0] === y - 1)?.[1];
    rows.push({ ...c, k, y, v, p, d: v != null && p != null ? v - p : null });
  }
  const idx = $("sort").selectedIndex, key = ["v", "v", "d", "d", "name", "name", "y"][idx];
  rows.sort((a, b) => a[key] == null ? Number(b[key] != null) : b[key] == null ? -1 : idx === 4 || idx === 5 ? a.name.localeCompare(b.name) * (idx === 4 ? 1 : -1) : (a[key] - b[key]) * ([1, 3].includes(idx) ? 1 : -1));
  $("matrix").replaceChildren(...rows.map(r => {
    const tr = el("tr"), td = el("td");
    td.append(btn(r.name, () => profile(r.k)));
    tr.append(td, ...[r.region, r.income, r.y ?? "N/A", fmt(r.v, ind.unit), fmt(r.p, ind.unit), fmt(r.d, ind.unit)].map(x => el("td", x)));
    tr.onclick = e => { if (e.target.tagName !== "BUTTON") profile(r.k); };
    return tr;
  }));
  const valid = rows.filter(r => r.v != null);
  $("count").textContent = `${valid.length} of ${rows.length} economies with observations · Click any row for full tear sheet`;
  if ($("p-indicators").classList.contains("active")) drawMap(valid);
}

async function drawMap(valid) {
  const version = ++mapVersion, root = $("map"); root.replaceChildren();
  if (!valid.length || !window.Plotly) { root.textContent = "Interactive map loading…"; return; }
  const node = el("div"); root.append(node);
  try {
    await Plotly.newPlot(node, [{
      type: "choropleth", locations: valid.map(r => r.k), z: valid.map(r => r.v),
      text: valid.map(r => `${r.name} (${r.y}): ${fmt(r.v, ind.unit)}`), hoverinfo: "text",
      colorscale: [[0, "#1e3a5f"], [1, "#14b8a6"]]
    }], {
      height: 360, paper_bgcolor: "transparent", font: { color: "#94a3b8" }, margin: { t: 5, l: 0, r: 0, b: 5 },
      geo: { bgcolor: "transparent", showframe: false, projection: { type: "natural earth" } }
    }, { responsive: true, displayModeBar: false });
    node.on("plotly_click", e => profile(e.points[0].location));
  } catch { if (version === mapVersion) root.textContent = "Map unavailable. Use table below."; }
}

function renderDirectory() {
  const q = $("dirSearch").value.trim().toLowerCase(), reg = $("dirRegion").value;
  const g = $("countryGrid"); g.replaceChildren();
  Object.entries(data.countries).filter(([iso, c]) => (!reg || c.region === reg) && (c.name + " " + iso).toLowerCase().includes(q))
    .sort((a, b) => a[1].name.localeCompare(b[1].name)).slice(0, 60)
    .forEach(([iso, c]) => {
      const gdp = data.series["NY.GDP.MKTP.CD"]?.[iso];
      g.append(makeCard(`${c.name} (${iso})`, gdp ? fmt(gdp.lv, "USD") : "View Profile", `${c.region} · ${c.income}`, () => profile(iso)));
    });
}

function renderAgents(meta) {
  const agents = [
    ["1. Sovereign WDI Agent", "Active (6h)", `${meta.total_records.toLocaleString()} rows · 217 economies`],
    ["2. World Aggregates Agent", "Active (6h)", "Official World Bank WLD series"],
    ["3. Markets, FX & Crypto Agent", "Active (6h)", "Commodities, Equities, Yields & Tech"],
    ["4. Global News Wire Agent", "Active (6h)", "5-topic deduplicated RSS aggregator"],
    ["5. Gemini AI Synthesis Agent", "Active (6h)", aiData.mode || "Verified Grounding"],
    ["6. WebMCP & Machine Endpoints", "Active", "llms.txt + api/state.json + WebMCP"]
  ];
  const g = $("agentCards"); g.replaceChildren();
  for (const [name, status, desc] of agents) {
    const c = el("div", null, "card");
    c.append(el("span", status, "badge"), el("h2", name), el("p", desc, "muted"));
    g.append(c);
  }
}

function init(d) {
  data = d;
  $("status").textContent = `${d.meta.total_records.toLocaleString()} verified observations · ${Object.keys(d.countries).length} economies · ${d.indicators.length} indicators · Last sync: ${d.meta.last_updated_utc}`;
  options("domain", "All domains", d.indicators.map(x => x.domain));
  for (const k of ["income", "region"]) options(k, "All " + k + " groups", Object.values(d.countries).map(c => c[k]));
  options("dirRegion", "All Regions", Object.values(d.countries).map(c => c.region));
  options("year", "Latest available", Object.values(d.series).flatMap(s => Object.values(s).flatMap(r => r.hist.map(p => p[0]))));
  $("domain").onchange = () => populate();
  for (const id of ["indicator", "income", "region", "year", "sort"]) $(id).onchange = render;
  $("country").oninput = render;
  $("dirSearch").oninput = renderDirectory; $("dirRegion").onchange = renderDirectory;
  $("compare").onclick = () => compare();
  $("csv").onclick = () => csv([["Economy", "Code", "Region", "Income", "Indicator", "Year", "Value", "Prior", "YoY", "Unit", "Source"], ...rows.map(r => [r.name, r.k, r.region, r.income, ind.name, r.y, r.v, r.p, r.d, ind.unit, wb(ind.code)])]);

  const quick = [["Nominal GDP", "NY.GDP.MKTP.CD"], ["Per Capita Income (GNI)", "NY.GNP.PCAP.CD"], ["Real GDP Growth (%)", "NY.GDP.MKTP.KD.ZG"], ["Inflation (CPI %)", "FP.CPI.TOTL.ZG"], ["Public Debt (% GDP)", "GC.DOD.TOTL.GD.ZS"], ["Population", "SP.POP.TOTL"], ["Adult Literacy (%)", "SE.ADT.LITR.ZS"], ["Remittances (US$)", "BX.TRF.PWKR.CD.DT"]];
  for (const [label, code] of quick) $("quickIndicators").append(makeCard(label, `${Object.keys(d.series[code] || {}).length} economies`, "Open Map & Rankings →", () => choose(code)));

  const top10 = Object.entries(d.series["NY.GDP.MKTP.CD"] || {}).map(([iso, r]) => ({ iso, c: d.countries[iso], gdp: r.lv, yr: r.ly })).filter(x => x.c).sort((a, b) => b.gdp - a.gdp).slice(0, 10);
  $("overviewTopEcon").replaceChildren(...top10.map(x => {
    const tr = el("tr"), td = el("td"); td.append(btn(x.c.name, () => profile(x.iso)));
    const pc = d.series["NY.GDP.PCAP.CD"]?.[x.iso]?.lv, gr = d.series["NY.GDP.MKTP.KD.ZG"]?.[x.iso]?.lv;
    tr.append(td, el("td", x.c.region), el("td", fmt(x.gdp, "USD")), el("td", fmt(pc, "USD")), el("td", Number.isFinite(gr) ? gr.toFixed(2) + "%" : "N/A"), el("td", x.yr));
    tr.onclick = e => { if (e.target.tagName !== "BUTTON") profile(x.iso); };
    return tr;
  }));
  $("viewAllMarketsBtn").onclick = () => switchTab("p-markets");
  $("viewAllEconBtn").onclick = () => switchTab("p-indicators");

  if ($("aiCountryCtx")) {
    $("aiCountryCtx").replaceChildren(new Option("Context: All 217 Economies", ""), ...Object.entries(d.countries).sort((a, b) => a[1].name.localeCompare(b[1].name)).map(([k, c]) => new Option(`${c.name} (${k})`, k)));
  }
  if ($("aiIndicatorCtx")) {
    $("aiIndicatorCtx").replaceChildren(new Option("Context: Nominal GDP", "NY.GDP.MKTP.CD"), ...d.indicators.map(x => new Option(x.name, x.code)));
  }
  if ($("aiWorkerUrl") && aiWorkerUrl) $("aiWorkerUrl").value = aiWorkerUrl;
  updateAiStatusLine();
  populate("NY.GDP.MKTP.CD");
  renderDirectory();
  renderAgents(d.meta);
  registerWebMcpTools();
}

function world(d) {
  worldData = d;
  for (const [code, v] of Object.entries(d)) {
    const [y, n] = v.hist.at(-1);
    $("world").append(makeCard(v.name, fmt(n, v.unit), `${y} · Official World Bank WLD`, () => {
      openView(v.name); box.append(link(`World Bank WLD (${v.unit}) ↗`, wb(code) + "?locations=1W", "btn")); graph([v], box, v.unit);
    }));
  }
}

function aiInsights(d) {
  aiData = d;
  $("aiBriefMode").textContent = d.mode || "AI Synthesis";
  $("aiBriefText").textContent = d.executive_brief || "";
  $("aiSouthAsia").textContent = d.south_asia_pulse ? "South Asia Pulse: " + d.south_asia_pulse : "";
  const rBox = $("overviewRisks"); rBox.replaceChildren();
  for (const r of d.risk_alerts || []) {
    const p = el("p"); p.style.fontSize = "13px";
    p.append(el("span", r.level + " · " + r.topic, "badge " + (r.level === "High" ? "badge-high" : "badge-med")), " " + r.summary);
    rBox.append(p);
  }
}

function asset(a) {
  openView(a.name);
  const bar = el("div", null, "row");
  bar.append(btn(watchlist.some(w => w.id === a.symbol) ? "Unpin Watchlist" : "Pin to Watchlist", () => { toggleWatch({ id: a.symbol, label: a.name, type: "Market" }); asset(a); }),
             link("Yahoo Finance Reference ↗", "https://finance.yahoo.com/quote/" + encodeURIComponent(a.symbol) + "/", "btn"));
  box.append(el("p", `${a.symbol} · ${a.price ?? "N/A"} ${a.unit || ""} · As of ${a.asof || "N/A"}`), bar);
  if (a.hist) {
    const chart = el("div"), tRow = el("div", null, "row");
    for (const [label, count] of Object.entries({ "1W": 5, "1M": 21, "3M": 63, "1Y": 260 })) tRow.append(btn(label, () => { chart.replaceChildren(); graph([{ name: label, hist: a.hist.slice(-count) }], chart); }));
    box.append(tRow, chart); graph([a], chart);
  }
}

function renderAssetGrid(id, list) {
  const g = $(id); g.replaceChildren();
  for (const a of list || []) {
    if (!Number.isFinite(a.price)) continue;
    const pct = Number.isFinite(a.pct_change) ? `${a.pct_change >= 0 ? "+" : ""}${a.pct_change.toFixed(2)}%` : "N/A";
    const val = `${a.unit?.startsWith("$") ? "$" : ""}${a.price.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${a.unit && !a.unit.startsWith("$") ? a.unit : ""}`;
    g.append(makeCard(a.name, val.trim(), `${pct} · ${a.asof || ""}`, () => asset(a), (a.pct_change ?? 0) >= 0 ? "up" : "down"));
  }
}

function markets(m) {
  $("marketDate").textContent = `Last Kathmandu Sync: ${m.updated_npt || m.updated_utc} · Daily delayed snapshots.`;
  renderAssetGrid("commoditiesGrid", m.commodities);
  renderAssetGrid("indicesGrid", m.indices);
  $("indicesGrid").append(link("NEPSE (Nepal Stock Exchange) · Official Portal ↗", "https://www.nepalstock.com/"));
  renderAssetGrid("cryptoGrid", m.crypto);
  renderAssetGrid("fxGrid", m.forex_bonds);
  renderAssetGrid("techGrid", m.frontier_tech);
  renderAssetGrid("overviewMarkets", [...(m.commodities || []).slice(0, 3), ...(m.crypto || []).slice(0, 2), ...(m.indices || []).slice(0, 3)]);

  assets = [...(m.commodities || []), ...(m.indices || []), ...(m.crypto || []), ...(m.forex_bonds || []), ...(m.frontier_tech || [])].filter(a => Number.isFinite(a.price));
  for (const a of assets.slice(0, 16)) {
    const pct = Number.isFinite(a.pct_change) ? `${a.pct_change >= 0 ? "+" : ""}${a.pct_change.toFixed(2)}%` : "";
    $("tape").append(btn(`${a.name} ${a.price.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${pct}`, () => asset(a), ""));
  }
  conflictAlerts = m.geopolitics_conflicts || [];
  $("conflictSync").textContent = `Last Kathmandu Sync: ${m.updated_npt || m.updated_utc} · Automated hourly refresh for conflicts, shipping chokepoints, and shock commodities.`;
  const shockSyms = new Set(["CL=F", "BZ=F", "GC=F", "NG=F", "ZW=F", "DX-Y.NYB"]);
  renderAssetGrid("conflictMarkets", assets.filter(a => shockSyms.has(a.symbol)));
  options("conflictFilter", "All Conflict Channels", conflictAlerts.map(c => c.channel));
  $("conflictFilter").onchange = () => {
    const f = $("conflictFilter").value;
    $("conflictFeed").replaceChildren(...conflictAlerts.filter(c => !f || c.channel === f).map(c =>
      link(`[${c.impact}] ${c.title} — ${c.source} (${c.published || "Recent"})`, c.link)
    ));
  };
  $("conflictFilter").onchange();
  articles = m.news || [];
  options("topic", "All topics", articles.map(n => n.topic));
  $("topic").onchange = () => $("news").replaceChildren(...articles.filter(n => !$("topic").value || n.topic === $("topic").value).map(n => link(`[${n.topic}] ${n.title} · ${n.source || ""}`, n.link)));
  $("topic").onchange();
}

function atlas(d) {
  catalog = d.tabs.flatMap(t => t.groups.flatMap(g => g.items.map(it => ({ ...it, section: t.label, group: g.title }))));
  $("category").replaceChildren(...d.tabs.map(t => new Option(t.label, t.id)));
  const refresh = () => {
    const root = $("atlas"); root.replaceChildren();
    const q = $("atlasFilter").value.trim().toLowerCase(), tab = d.tabs[$("category").selectedIndex];
    for (const g of tab.groups) {
      const items = q ? g.items.filter(it => (it.name + " " + it.desc).toLowerCase().includes(q)) : g.items;
      if (!items.length) continue;
      root.append(el("h3", g.title));
      for (const it of items) {
        const det = el("details"); det.open = Boolean(q);
        det.append(el("summary", it.name), el("p", it.desc));
        if (it.formula) det.append(el("p", "Formula: " + it.formula));
        det.append(btn("Ask AI Economist", () => openAiWith("Explain " + it.name)));
        root.append(det);
      }
    }
  };
  $("category").onchange = refresh; $("atlasFilter").oninput = refresh; refresh();
}

function providers(d) {
  $("providers").replaceChildren(...(d.providers || []).map(p => {
    const tr = el("tr"), td = el("td"); td.append(link(p.provider, p.url, ""));
    tr.append(td, el("td", p.dataset), el("td", p.license), el("td", p.status), el("td", p.frequency));
    return tr;
  }));
}

for (const [name, url] of Object.entries({ "Nepal Rastra Bank (NRB)": "www.nrb.org.np", "Reserve Bank of India (RBI)": "www.rbi.org.in", "US Federal Reserve": "www.federalreserve.gov/monetarypolicy/fomccalendars.htm", "European Central Bank": "www.ecb.europa.eu", "Bank of Japan": "www.boj.or.jp/en/", "Bank of England": "www.bankofengland.co.uk", "BIS Policy Rates": "data.bis.org/topics/CBPOL", "IMF World Economic Outlook": "www.imf.org/en/Publications/WEO", "World Bank Prospects": "www.worldbank.org/en/publication/global-economic-prospects", "Asian Development Outlook (ADB)": "www.adb.org/outlook", "OECD Economic Outlook": "www.oecd.org/economic-outlook/", "FAOSTAT Food Prices": "www.fao.org/faostat/" })) $("banks").append(link(name + " ↗", "https://" + url));

// GOVERNANCE TOPIC BUILDER
$("tplGenBtn").onclick = () => {
  const obj = { name: $("tplTitle").value.trim() || "New Economic Topic", branch: $("tplBranch").value.trim() || "Macroeconomics", source_url: $("tplSource").value.trim() || "https://data.worldbank.org/", description: $("tplDesc").value.trim() || "Add verified mechanism.", status: "pending_human_review", created_by: "Madhav Dhakal", created_utc: new Date().toISOString() };
  lastTplJson = JSON.stringify(obj, null, 2);
  $("tplOut").textContent = lastTplJson;
};
$("tplDlBtn").onclick = () => { if (!lastTplJson) $("tplGenBtn").click(); download("new_economic_topic.json", lastTplJson, "application/json"); };


// A-Z ECONOMICS DICTIONARY (3,100+ VOCABULARY — 26-FILE LAZY-LOADED MERRIAM-WEBSTER EDITION)
let activeLetter = "ALL", activeTerm = null, dictIndex = [], dictTotal = 0, dictCache = {};

async function getLetterBucket(L) {
  const key = L.toUpperCase();
  if (dictCache[key]) return dictCache[key];
  try {
    const r = await fetch("data/dict/" + key.toLowerCase() + ".json");
    if (!r.ok) throw Error(r.status);
    const j = await r.json();
    dictCache[key] = j.terms || [];
    return dictCache[key];
  } catch { return []; }
}

async function openDictItem(letter, idx) {
  const bucket = await getLetterBucket(letter);
  if (bucket[idx]) showDictEntry(bucket[idx]);
}

function showDictEntry(t) {
  activeTerm = t;
  const root = $("dictEntry"); root.replaceChildren();
  if (!t) { root.append(el("p", "Select any term from the A–Z list to read its complete scientific entry.")); return; }

  const metaRow = el("div", null, "row");
  metaRow.append(el("span", t.cat || "Economics", "badge"));
  if (t.jel) metaRow.append(el("span", "JEL: " + t.jel, "badge"));
  if (t.ind) metaRow.append(el("span", "Code: " + t.ind, "badge"));
  if (t.reviewed) metaRow.append(el("span", "Reviewed: " + t.reviewed, "muted"));

  root.append(metaRow, el("h2", t.term));
  root.append(el("p", "Scientific Definition: " + t.def, "dict-def"));
  if (t.plain) root.append(el("div", "Plain-Language Explanation: " + t.plain, "dict-box"));
  if (t.formula) root.append(el("div", "Core Formula / Mechanism: " + t.formula + (t.vars ? "  |  Variables: " + t.vars : ""), "dict-box"));
  if (t.example) root.append(el("div", "Worked Numerical Example: " + t.example, "dict-box"));
  if (t.app) root.append(el("div", "Real-World Policy & Market Application: " + t.app, "dict-box"));
  if (t.limits) root.append(el("div", "Assumptions & Limitations: " + t.limits, "dict-box"));
  if (t.misconception) root.append(el("div", "Common Misconception: " + t.misconception, "dict-box"));
  root.append(el("p", "Authoritative Source / Citation: " + (t.ref || "Global Economic Intelligence"), "muted"));

  const act = el("div", null, "row");
  act.append(btn("Ask Hybrid AI Economist to Explain Deeper", () => openAiWith("Explain " + t.term), "btn btn-primary"));
  if (t.ind && data?.series?.[t.ind]) act.append(btn("Open Live 217-Economy Data on Map →", () => choose(t.ind)));
  else if (t.ind) act.append(link("Official World Bank Series ↗", wb(t.ind), "btn"));
  act.append(btn("Copy Citation", () => {
    navigator.clipboard?.writeText(`${t.term} (${t.cat}). Global Economic Intelligence Dictionary, Madhav Dhakal (${t.reviewed || "2027"}). Source: ${t.ref}.`);
    alert("Citation copied.");
  }));
  root.append(act);
}

function renderDictionary() {
  const q = $("dictSearch").value.trim().toLowerCase();
  const cat = $("dictCat") ? $("dictCat").value : "";
  const matched = dictIndex.filter(r => {
    const matchL = q ? true : (activeLetter === "ALL" || r[2] === activeLetter);
    const matchC = !cat || r[1] === cat;
    const matchQ = !q || r[0].toLowerCase().includes(q) || r[1].toLowerCase().includes(q);
    return matchL && matchC && matchQ;
  });
  matched.sort((a, b) => (b[4] - a[4]) || a[0].localeCompare(b[0]));

  $("dictCount").textContent = `${matched.length.toLocaleString()} of ${dictTotal.toLocaleString()} vocabulary terms`;
  const idxEl = $("dictIndex"); idxEl.replaceChildren();
  const slice = matched.slice(0, 250);
  for (const r of slice) {
    const b = el("button", r[0] + (r[4] === 2 ? " ★" : ""), "dict-item" + (activeTerm && activeTerm.term === r[0] ? " active" : ""));
    b.onclick = async () => { await openDictItem(r[2], r[3]); renderDictionary(); };
    idxEl.append(b);
  }
  if (matched.length > 250) idxEl.append(el("p", `Showing top 250 of ${matched.length.toLocaleString()} matches. Click a letter (A–Z) or type to filter.`, "muted"));
  if (!matched.length) $("dictEntry").replaceChildren(el("p", `No exact match for "${q}".`), btn(`Ask Hybrid AI Economist about "${q}"`, () => openAiWith(q), "btn btn-primary"));
  else if (!activeTerm || !matched.some(r => r[0] === activeTerm.term)) openDictItem(slice[0][2], slice[0][3]);
}

async function loadDictionary(d) {
  dictTerms = d.terms || [];
  try {
    const r = await fetch("data/dict/index.json");
    if (r.ok) { const idx = await r.json(); dictIndex = idx.items || []; dictTotal = idx.total || dictIndex.length; }
  } catch {}
  if (!dictIndex.length) { dictIndex = dictTerms.map((t, i) => [t.term, t.cat, t.term[0].toUpperCase(), i, 2]); dictTotal = dictIndex.length; }
  if ($("dictTotalBadge")) $("dictTotalBadge").textContent = `${dictTotal.toLocaleString()} Vocabulary Terms (A–Z)`;
  if ($("dictCat")) { options("dictCat", `All Economic Branches (${dictTotal.toLocaleString()} terms)`, dictIndex.map(r => r[1])); $("dictCat").onchange = renderDictionary; }
  const allLetters = ["ALL", ..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"], alpha = $("dictAlpha");
  function drawAlpha() { alpha.replaceChildren(...allLetters.map(L => btn(L, () => { activeLetter = L; $("dictSearch").value = ""; drawAlpha(); renderDictionary(); }, "btn" + (activeLetter === L ? " active" : "")))); }
  drawAlpha();
  if (dictTerms.length) {
    const wotd = dictTerms[new Date().getDate() % dictTerms.length];
    $("dictWotd").replaceChildren(`Total Vocabulary: ${dictTotal.toLocaleString()} terms (A–Z) · Featured Term of the Day: `, btn(wotd.term, () => showDictEntry(wotd)));
  }
  $("dictSearch").oninput = renderDictionary;
  renderDictionary();
}

function loadHighFreq(d) {
  highFreq = d.indicators || [];
  $("hfSync").textContent = `Updated ${d.updated_npt || ""} · Official FRED Series`;
  const g = $("hfGrid"); g.replaceChildren();
  for (const x of highFreq) {
    const chgStr = `${x.change >= 0 ? "+" : ""}${x.change.toFixed(2)} · As of ${x.latest_date}`;
    g.append(makeCard(`${x.name} [${x.timing}]`, `${fmt(x.latest_val)} ${x.unit === "%" ? "%" : ""}`, chgStr, () => {
      openView(`${x.name} (${x.id})`);
      box.append(el("p", `${x.cat} · Timing: ${x.timing} · Unit: ${x.unit} · Latest: ${x.latest_date}`), link("Official FRED Series ↗", x.source, "btn"));
      graph([{ name: x.name, hist: x.hist }], box);
    }));
  }
}

// HYBRID AI ECONOMIST (DEEP MULTI-LAYER SEARCH + DETERMINISTIC ENGINE + SESSION BRIDGE)
function updateAiStatusLine() {
  if (!$("aiStatusLine")) return;
  const bridge = aiRamKey
    ? "Live Gemini (Browser RAM Key — not persisted)"
    : aiWorkerUrl
      ? `Live Worker Bridge (${aiWorkerUrl})`
      : "Deterministic Local Engine (no API key required; grounded in WDI, FRED, markets, conflicts & 3,100+ dictionary shards)";
  $("aiStatusLine").textContent = `Active Engine: ${bridge}`;
}

function safeWorkerUrl(raw) {
  try {
    const u = new URL((raw || "").trim());
    if (u.protocol === "https:" && (u.hostname.endsWith(".workers.dev") || u.hostname === "localhost")) return u.toString();
  } catch {}
  return "";
}

async function searchAllLayers(query) {
  const q = (query || "").trim().toLowerCase();
  if (!q) return { countries: [], indicators: [], markets: [], conflicts: [], dict: [], atlas: [] };
  const terms = q.split(/[^a-z0-9.]+/).filter(Boolean);

  const countries = Object.entries(data?.countries || {})
    .filter(([k, c]) => terms.some(t => k.toLowerCase() === t || c.name.toLowerCase().includes(t)))
    .slice(0, 6).map(([iso, c]) => ({ iso, ...c }));

  const indicators = (data?.indicators || [])
    .filter(i => terms.some(t => i.name.toLowerCase().includes(t) || i.code.toLowerCase().includes(t)))
    .slice(0, 5);

  const marketsFound = assets
    .filter(a => terms.some(t => a.name.toLowerCase().includes(t) || (a.symbol || "").toLowerCase().includes(t)))
    .slice(0, 6);

  const conflictsFound = conflictAlerts
    .filter(c => terms.some(t => (c.title + " " + c.impact + " " + c.channel).toLowerCase().includes(t)))
    .slice(0, 5);

  // Search loaded index across all 3,100+ dictionary terms and fetch matching letter shard for definitions
  const idxHits = (typeof dictIndex !== "undefined" ? dictIndex : [])
    .filter(r => terms.some(t => r[0].toLowerCase().includes(t) || r[1].toLowerCase().includes(t)))
    .sort((a, b) => (b[4] - a[4]) || a[0].localeCompare(b[0]))
    .slice(0, 4);

  const dictHits = [];
  for (const r of idxHits) {
    const bucket = typeof getLetterBucket === "function" ? await getLetterBucket(r[2]) : [];
    const entry = bucket[r[3]];
    if (entry) dictHits.push(entry);
  }

  const atlasHits = catalog
    .filter(it => terms.some(t => (it.name + " " + it.desc).toLowerCase().includes(t)))
    .slice(0, 4);

  return { countries, indicators, markets: marketsFound, conflicts: conflictsFound, dict: dictHits, atlas: atlasHits };
}

function buildScenarioNote(q) {
  const ql = q.toLowerCase();
  if (!ql.includes("oil") && !ql.includes("rate") && !ql.includes("bps") && !ql.includes("shock") && !ql.includes("2050")) return "";
  if (ql.includes("2050")) {
    return "2050 SCENARIO FRAMING (CONDITIONAL): Nominal vs. PPP rankings diverge by cost-of-living; compute gigawatts, grid storage, demographic dependency ratios, and PQC migration readiness govern tail risks.";
  }
  return "SHOCK TRANSMISSION MODEL: A +50 bps policy rate hike during an oil supply shock tightens credit and can temper second-round demand inflation, but cannot directly expand crude supply—raising short-term stagflation risk (slower growth + sticky headline CPI) and flattening/inverting rate spreads.";
}

async function buildLocalEvidence(q) {
  const ctxIso = $("aiCountryCtx")?.value || "";
  const ctxInd = $("aiIndicatorCtx")?.value || "NY.GDP.MKTP.CD";
  const hits = await searchAllLayers(q + (ctxIso ? " " + ctxIso : ""));
  const lines = [];
  let chartSeries = null, chartUnit = "";

  const ids = [...new Set([...(ctxIso ? [ctxIso] : []), ...hits.countries.map(c => c.iso)])].slice(0, 5);
  if (ids.length && data) {
    lines.push("VERIFIED SOVEREIGN OBSERVATIONS (World Bank WDI):");
    for (const iso of ids) {
      const c = data.countries[iso];
      if (!c) continue;
      const stats = [["NY.GDP.MKTP.CD", "GDP"], ["NY.GNP.PCAP.CD", "GNI/Cap"], ["NY.GDP.MKTP.KD.ZG", "Growth%"], ["FP.CPI.TOTL.ZG", "CPI%"], ["GC.DOD.TOTL.GD.ZS", "Debt%GDP"], ["IT.NET.USER.ZS", "Net%"]].map(([cd, lbl]) => {
        const r = data.series[cd]?.[iso], meta = data.indicators.find(x => x.code === cd);
        return r ? `${lbl}: ${fmt(r.lv, meta?.unit)} (${r.ly})` : null;
      }).filter(Boolean);
      lines.push(`• ${c.name} [${iso}] (${c.region}): ` + stats.join(" | "));
    }
    const meta = data.indicators.find(x => x.code === ctxInd) || data.indicators[0];
    chartUnit = meta?.unit || "USD";
    chartSeries = ids.map(iso => ({ name: data.countries[iso].name, hist: data.series[ctxInd]?.[iso]?.hist || [] }));
  }

  const hfHits = highFreq.filter(h => q.toLowerCase().includes(h.id.toLowerCase()) || q.toLowerCase().split(/\W+/).some(w => w.length > 2 && h.name.toLowerCase().includes(w))).slice(0, 5);
  if (hfHits.length) {
    lines.push("\nHIGH-FREQUENCY MACRO (FRED):");
    for (const h of hfHits) lines.push(`• ${h.name} [${h.timing}]: ${fmt(h.latest_val)} ${h.unit} (as of ${h.latest_date}, prev ${fmt(h.prev_val)})`);
  }

  if (hits.markets.length) {
    lines.push("\nMARKET SNAPSHOTS (Delayed Daily Feed):");
    for (const a of hits.markets) lines.push(`• ${a.name} (${a.symbol}): ${a.price.toLocaleString()} ${a.unit || ""} (${(a.pct_change ?? 0) >= 0 ? "+" : ""}${(a.pct_change ?? 0).toFixed(2)}%, as of ${a.asof || "N/A"})`);
  }

  if (hits.conflicts.length) {
    lines.push("\nCONFLICT & SHOCK WIRE:");
    for (const c of hits.conflicts) lines.push(`• [${c.impact}] ${c.title} (${c.source})`);
  }

  if (hits.dict.length) {
    lines.push("\nDICTIONARY & TERMINOLOGY MATCHES (3,100+ A–Z Corpus):");
    for (const t of hits.dict) lines.push(`• ${t.term} [${t.cat}${t.jel ? ", JEL " + t.jel : ""}]: ${t.def}${t.formula ? " | Formula: " + t.formula : ""} (Ref: ${t.ref})`);
  }

  if (hits.atlas.length) {
    lines.push("\nATLAS & POLICY PLAYBOOK:");
    for (const it of hits.atlas) lines.push(`• ${it.name}: ${it.desc}`);
  }

  const scen = buildScenarioNote(q);
  if (scen) lines.push("\n" + scen);

  if (!lines.length && aiData.executive_brief) {
    lines.push("EXECUTIVE BRIEF:\n" + aiData.executive_brief + (aiData.south_asia_pulse ? "\n\nSOUTH ASIA PULSE:\n" + aiData.south_asia_pulse : ""));
  }
  return { text: lines.join("\n") || "No direct record match. Try a country name, ISO3 code, FRED series (CPIAUCSL, UNRATE, T10Y2Y), ticker, or dictionary term.", chartSeries, chartUnit, hits };
}

function appendWelcome() {
  const t = $("aiThread");
  if (!t.childElementCount) t.append(el("div", "Ask any question about economies, indicators, markets, or economic concepts.", "msg-ai"));
}
appendWelcome();

for (const s of ["Compare Nepal, India, and USA", "50 bps rate hike during oil shock", "Gold, Crude Oil, and Bitcoin", "Explain Stagflation and JEL E31", "2050 scenarios and energy bottlenecks"]) {
  $("aiSamples").append(btn(s, () => { $("aiInput").value = s; runAiQuery(); }));
}

if ($("aiSaveBridge")) {
  $("aiSaveBridge").onclick = () => {
    const rawUrl = $("aiWorkerUrl")?.value || "";
    const valid = safeWorkerUrl(rawUrl);
    if (rawUrl.trim() && !valid) {
      alert("Enter a valid https://*.workers.dev URL (or leave blank for RAM-key / local mode).");
      return;
    }
    aiWorkerUrl = valid;
    localStorage.setItem("gei_worker_url", aiWorkerUrl);
    aiRamKey = ($("aiRamKey")?.value || "").trim();
    updateAiStatusLine();
  };
}
if ($("aiForgetBridge")) {
  $("aiForgetBridge").onclick = () => {
    aiRamKey = "";
    if ($("aiRamKey")) $("aiRamKey").value = "";
    updateAiStatusLine();
  };
}
if ($("aiRunCorpusSearch")) {
  $("aiRunCorpusSearch").onclick = async () => {
    const q = ($("aiCorpusSearch")?.value || $("aiInput")?.value || "").trim();
    if (!q) return;
    const h = await searchAllLayers(q);
    const out = $("aiCorpusHits");
    out.replaceChildren();
    const pills = [
      ...h.countries.map(c => btn(`Economy: ${c.name}`, () => profile(c.iso))),
      ...h.markets.map(a => btn(`Market: ${a.symbol}`, () => asset(a))),
      ...h.dict.map(t => btn(`Dict: ${t.term}`, () => { switchTab("p-dictionary"); showDictEntry(t); }))
    ];
    if (!pills.length) { out.textContent = `No matches for "${q}".`; return; }
    out.append(el("span", `Matches (${h.countries.length} economies, ${h.markets.length} markets, ${h.dict.length} dictionary, ${h.conflicts.length} conflicts): `), ...pills);
  };
}

async function callGenerativeBridge(question, mode, evidence) {
  if (aiRamKey) {
    const res = await fetch("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent", {
      method: "POST",
      signal: aiController.signal,
      headers: { "Content-Type": "application/json", "x-goog-api-key": aiRamKey },
      body: JSON.stringify({
        contents: [{ parts: [{ text: `You are the Hybrid AI Economist for Global Economic Intelligence (Madhav Dhakal). Mode: ${mode}. Use the verified evidence below without inventing statistics; explicitly flag any gaps.\n\nEVIDENCE:\n${evidence}\n\nQUESTION:\n${question}` }] }]
      })
    });
    if (!res.ok) throw Error("Gemini HTTP " + res.status);
    const j = await res.json();
    return { text: j?.candidates?.[0]?.content?.parts?.[0]?.text || "", engine: "Gemini API (Session RAM Key)" };
  }
  if (aiWorkerUrl) {
    const res = await fetch(aiWorkerUrl, {
      method: "POST",
      signal: aiController.signal,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, mode, evidence })
    });
    if (!res.ok) throw Error("Worker HTTP " + res.status);
    const j = await res.json();
    return { text: j?.answer || "", engine: "Cloudflare Worker Bridge" };
  }
  return null;
}

async function runAiQuery() {
  const q = $("aiInput").value.trim(); if (!q) return;
  $("aiInput").value = "";
  const thread = $("aiThread");
  thread.append(el("div", q, "msg-user"));

  if (aiController) aiController.abort();
  aiController = new AbortController();

  const ev = await buildLocalEvidence(q);
  const mode = $("aiMode").value;
  const aMsg = el("div", (aiRamKey || aiWorkerUrl) ? "Synthesizing grounded answer & verifying evidence…" : "Compiling deterministic evidence across all layers…", "msg-ai");
  thread.append(aMsg);
  thread.scrollTop = thread.scrollHeight;

  let aiAnswer = "", engineLabel = "Deterministic Local Fallback";
  try {
    const gen = await callGenerativeBridge(q, mode, ev.text);
    if (gen && gen.text) { aiAnswer = gen.text; engineLabel = gen.engine; }
  } catch (err) {
    if (err.name === "AbortError") { aMsg.textContent = "Generation stopped by user."; return; }
    aiAnswer = `[Bridge unavailable: ${err.message}. Showing deterministic grounded evidence below.]`;
  }

  aMsg.replaceChildren();
  aMsg.append(el("strong", `Hybrid AI Economist · ${mode.toUpperCase()} (${engineLabel})\n`));
  if (aiAnswer) aMsg.append(el("div", aiAnswer + "\n\n"));
  aMsg.append(el("strong", "Grounded Platform Evidence\n"), el("div", ev.text));
  if (ev.chartSeries) graph(ev.chartSeries, aMsg, ev.chartUnit);

  const actions = el("div", null, "row");
  actions.append(btn("Copy Answer", () => navigator.clipboard?.writeText(`${aiAnswer || ev.text}`)));
  actions.append(btn("Download Brief (.txt)", () => download("hybrid-ai-brief.txt", `Query: ${q}\nEngine: ${engineLabel}\n\n${aiAnswer ? aiAnswer + "\n\n" : ""}${ev.text}`, "text/plain")));
  aMsg.append(actions);

  aiSessionLog.push({ q, mode, engineLabel, aiAnswer, evidence: ev.text });
  thread.scrollTop = thread.scrollHeight;
}

function openAiWith(q = "") { switchTab("p-ai"); if (q) { $("aiInput").value = q; runAiQuery(); } else { $("aiInput").focus(); } }
$("aiSubmit").onclick = runAiQuery;
if ($("aiStop")) $("aiStop").onclick = () => { if (aiController) aiController.abort(); };
if ($("aiExportMd")) {
  $("aiExportMd").onclick = () => {
    const md = aiSessionLog.map((x, i) => `## ${i + 1}. ${x.q}\n- Mode: ${x.mode} | Engine: ${x.engineLabel}\n\n${x.aiAnswer || ""}\n\n### Evidence\n${x.evidence}`).join("\n\n---\n\n");
    download("hybrid-ai-session.md", md || "# Empty Session", "text/markdown");
  };
}
$("aiInput").onkeydown = e => { if (e.key === "Enter") runAiQuery(); };
$("aiClear").onclick = () => { $("aiThread").replaceChildren(); aiSessionLog.length = 0; appendWelcome(); };
$("launch").onclick = () => openAiWith();
$("askBriefBtn").onclick = () => openAiWith("Executive global briefing");

// UNIVERSAL COMMAND SEARCH
$("search").oninput = () => {
  const q = $("search").value.trim().toLowerCase(), out = $("matches"); out.replaceChildren();
  if (!q) { out.classList.remove("open"); return; }
  out.classList.add("open");
  const m = t => t.toLowerCase().includes(q);
  for (const [k, c] of Object.entries(data?.countries || {}).filter(([k, c]) => m(k + " " + c.name)).slice(0, 4)) out.append(btn(`Country: ${c.name}`, () => { out.classList.remove("open"); profile(k); }));
  for (const i of (data?.indicators || []).filter(i => m(i.name + " " + i.code)).slice(0, 4)) out.append(btn(`Indicator: ${i.name}`, () => { out.classList.remove("open"); choose(i.code); }));
  for (const a of assets.filter(a => m(a.name + " " + a.symbol)).slice(0, 3)) out.append(btn(`Market: ${a.name}`, () => { out.classList.remove("open"); asset(a); }));
  out.append(btn(`Ask AI Economist: “${q}”`, () => { out.classList.remove("open"); openAiWith(q); }, "btn btn-primary"));
};
document.addEventListener("click", e => { if (!e.target.closest(".search-wrap")) $("matches").classList.remove("open"); });

// WEBMCP BROWSER AGENT TOOL REGISTRATION (FEATURE-DETECTED, READ-ONLY)
function registerWebMcpTools() {
  const mc = document.modelContext || navigator.modelContext;
  if (!mc || typeof mc.registerTool !== "function") return;
  try {
    mc.registerTool({
      name: "get_live_metrics",
      description: "Get latest World Bank WLD aggregates and top market benchmarks.",
      annotations: { readOnlyHint: true },
      execute: async () => JSON.stringify({ world: worldData, markets: assets.slice(0, 10) })
    });
    mc.registerTool({
      name: "compare_economies",
      description: "Compare 2 to 5 economies by ISO3 code on a World Bank indicator.",
      annotations: { readOnlyHint: true },
      inputSchema: { type: "object", properties: { iso3_list: { type: "array", items: { type: "string" } }, indicator_code: { type: "string" } }, required: ["iso3_list"] },
      execute: async ({ iso3_list, indicator_code = "NY.GDP.MKTP.CD" }) => JSON.stringify(iso3_list.map(iso => ({ iso, country: data.countries[iso]?.name, latest: data.series[indicator_code]?.[iso] })))
    });
  } catch {}
}

async function load(name, fn, target) {
  const ac = new AbortController(), t = setTimeout(() => ac.abort(), 12000);
  try { const r = await fetch("data/" + name + ".json", { signal: ac.signal }); if (!r.ok) throw Error(r.status); fn(await r.json()); }
  catch { if ($(target)) $(target).textContent = "Data unavailable: " + name; }
  finally { clearTimeout(t); }
}
load("portal_data", init, "status");
load("world", world, "world");
load("ai_insights", aiInsights, "aiBriefText");
load("markets_news", markets, "marketDate");
load("knowledge_atlas", atlas, "atlas");
load("provider_register", providers, "providers");

load("economics_dictionary", loadDictionary, "dictCount");

load("highfreq_macro", loadHighFreq, "hfSync");
setInterval(() => { load("markets_news", markets, "marketDate"); load("highfreq_macro", loadHighFreq, "hfSync"); load("ai_insights", aiInsights, "aiBriefText"); }, 300000);

if ($("heroLaunchAi")) $("heroLaunchAi").onclick = () => openAiWith();
if ($("heroOpenMap")) $("heroOpenMap").onclick = () => switchTab("p-indicators");
if ($("heroOpenConflicts")) $("heroOpenConflicts").onclick = () => switchTab("p-conflicts");
if ($("heroOpenDict")) $("heroOpenDict").onclick = () => switchTab("p-dictionary");

// GEI_PROVENANCE_GATE_V1
function geiVerifyAnswerCitations(answerText, evidenceText) {
  const ev = String(evidenceText || "");
  const years = [...new Set((String(answerText || "").match(/\b(19|20)\d{2}\b/g) || []))];
  const ungroundedYears = years.filter(y => !ev.includes(y));
  return {
    grounded: ungroundedYears.length <= 1,
    ungroundedYears,
    disclosure: "Descriptive/cached evidence only; cross-check source URLs and third-party license terms before commercial use."
  };
}

// GEI_AUTO_REFRESH_V1
(() => {
  const STALE_AFTER_MS = 24 * 3600 * 1000;
  const POLL_MS = 5 * 60 * 1000;
  let timer = null;

  async function geiPollState() {
    if (document.hidden) return;
    try {
      const res = await fetch("./api/state.json?t=" + Date.now(), { cache: "no-store" });
      if (!res.ok) return;
      const state = await res.json();
      const stamp = state?.generated_utc || state?.updated_utc || state?.meta?.generated_utc || "";
      const ageMs = stamp ? (Date.now() - Date.parse(stamp)) : NaN;
      const badge = document.getElementById("telemetryBadge");
      if (badge && Number.isFinite(ageMs)) {
        const hrs = Math.max(0, Math.round(ageMs / 3600000));
        badge.textContent = ageMs > STALE_AFTER_MS ? `STALE · ${hrs}H` : `CACHED · ${hrs}H`;
      }
    } catch (_) {
      // Keep last known snapshot without failing UI interactions.
    }
  }

  function start() {
    geiPollState();
    if (timer) clearInterval(timer);
    timer = setInterval(geiPollState, POLL_MS);
  }

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) geiPollState();
  });
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start, { once: true });
  } else {
    start();
  }
})();

// GEI_LLM_SYNTHESIS_V1
window.geiSynthesizeAnswer = async function geiSynthesizeAnswer(opts) {
  const {
    workerUrl = (window.__GEI_WORKER_URL__ || ""),
    question = "",
    mode = "auto",
    evidence = [],
    fallbackText = "",
    signal = null,
  } = opts || {};

  if (!workerUrl) {
    return { text: fallbackText, engine: "deterministic-local", grounded: true };
  }

  try {
    const endpoint = workerUrl.replace(/\/+$/, "") + "/v1/ask";
    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, mode, evidence }),
      signal,
    });
    if (!res.ok) throw new Error("Worker HTTP " + res.status);
    const data = await res.json();
    if (!data || !data.ok || !data.answer) throw new Error("Empty LLM response");

    const evStr = JSON.stringify(evidence || []);
    const gate = typeof geiVerifyAnswerCitations === "function"
      ? geiVerifyAnswerCitations(data.answer, evStr)
      : { grounded: true, disclosure: "" };

    return {
      text: data.answer,
      engine: data.engine || "worker-llm",
      grounded: gate.grounded,
      disclosure: gate.disclosure || "",
    };
  } catch (_) {
    return {
      text: fallbackText,
      engine: "deterministic-fallback",
      grounded: true,
      disclosure: "LLM endpoint unavailable; showing deterministic snapshot evidence.",
    };
  }
};
