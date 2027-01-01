"use strict";
const $ = id => document.getElementById(id);
const el = (tag, text) => { const n = document.createElement(tag); if (text != null) n.textContent = text; return n; };
const btn = (t, f) => { const n = el("button", t); n.onclick = f; return n; };
function link(t, u) {
  const n = el("a", t);
  try { const url = new URL(u); if (url.protocol === "https:") { n.href = url.href; n.rel = "noopener noreferrer"; n.target = "_blank"; } } catch {}
  return n;
}
function options(id, all, values) { $(id).replaceChildren(new Option(all, ""), ...[...new Set(values)].sort().map(x => new Option(x, x))); }
function fmt(v, unit = "") {
  if (!Number.isFinite(v)) return "N/A";
  const a = Math.abs(v), s = v < 0 ? "-" : "";
  if (unit === "USD" || unit === "current USD" || unit === "$") {
    if (a >= 1e12) return `${s}$${(a / 1e12).toFixed(2)}T`;
    if (a >= 1e9)  return `${s}$${(a / 1e9).toFixed(2)}B`;
    if (a >= 1e6)  return `${s}$${(a / 1e6).toFixed(2)}M`;
    return `${s}$${a.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;
  }
  if (unit === "People" || unit === "people") {
    if (a >= 1e9) return `${(a / 1e9).toFixed(2)}B`;
    if (a >= 1e6) return `${(a / 1e6).toFixed(2)}M`;
  }
  return v.toLocaleString("en-US", { maximumSignificantDigits: 6 });
}
const wb = c => "https://data.worldbank.org/indicator/" + encodeURIComponent(c);
const box = $("content"), panel = $("panel");
function openView(title) { box.replaceChildren(el("h2", title)); if (!panel.open) panel.showModal(); panel.scrollTop = 0; }
$("close").onclick = () => panel.close();

let data, worldData = {}, mktData = {}, atlasData = null, ind, rows = [], catalog = [], assets = [], articles = [], mapVersion = 0;
let sessionGeminiKey = "";

// TAB NAVIGATION
function switchTab(tabId) {
  document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tabId));
  document.querySelectorAll(".page").forEach(p => p.classList.toggle("active", p.id === tabId));
  if (tabId === "page-economies" && ind && window.Plotly) drawMap(rows.filter(r => r.v != null));
}
document.querySelectorAll(".tab-btn").forEach(b => b.onclick = () => switchTab(b.dataset.tab));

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
  const points = list.flatMap(x => x.hist);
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
    shape("text", { x: 1, y: y + 4, fill: "#cfdeef", "font-size": 12 }, fmt(hi - (hi - lo) * i / 4, unit));
  }
  shape("text", { x: 130, y: 237, fill: "white", "font-size": 12 }, dates[0]);
  shape("text", { x: 704, y: 237, fill: "white", "font-size": 12, "text-anchor": "end" }, dates.at(-1));
  list.forEach(({ name, hist }, i) => {
    const color = ["#5eead4", "#fbbf24", "#60a5fa", "#f472b6", "#a3e635"][i % 5];
    const pos = d => typeof d === "number" ? d : Date.parse(d), start = pos(dates[0]), end = pos(dates.at(-1));
    let prev;
    for (const [d, v] of hist) {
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

function choose(code) {
  switchTab("page-economies");
  $("domain").value = "";
  populate(code);
}

function profile(iso, code = ind.code) {
  const c = data.countries[iso], i = data.indicators.find(x => x.code === code);
  openView(`${c.name} (${iso}) — Country Tear Sheet`);
  box.append(el("p", `${c.region} · ${c.income}`), link(`${i.name} · ${i.unit}`, wb(code)));
  const rec = data.series[code][iso];
  graph([{ name: c.name, hist: rec?.hist || [] }], box, i.unit);
  box.append(btn("Compare with Other Economies", () => compare([iso], code)), btn("Analyze in Hybrid AI Economist", () => ask(`Analyze ${c.name}`)), el("h3", "All 50 Indicators — Latest Observations"));
  for (const a of data.indicators) {
    const r = data.series[a.code][iso];
    box.append(btn(`${a.name}: ${r ? fmt(r.lv, a.unit) + " (" + r.ly + ")" : "N/A"}`, () => profile(iso, a.code)));
  }
}

function compare(ids = [], code = ind.code) {
  openView("Compare 2 to 5 Economies");
  const i = data.indicators.find(x => x.code === code);
  box.append(link(`${i.name} · ${i.unit}`, wb(code)));
  const controls = [], out = el("div");
  for (let j = 0; j < 5; j++) {
    const s = el("select"); s.setAttribute("aria-label", "Economy " + (j + 1)); s.add(new Option("Select economy", ""));
    for (const [k, c] of Object.entries(data.countries).sort((a, b) => a[1].name.localeCompare(b[1].name))) s.add(new Option(c.name, k));
    s.value = ids[j] ?? (ids.length ? "" : ["NPL", "IND", "USA"][j] || "");
    s.onchange = draw; controls.push(s); box.append(s);
  }
  box.append(out);
  function draw() {
    out.replaceChildren();
    const selected = [...new Set(controls.map(s => s.value).filter(Boolean))];
    if (selected.length < 2) { out.append(el("p", "Select at least two different economies.")); return; }
    const series = selected.map(k => ({ name: data.countries[k].name, hist: data.series[code][k]?.hist || [] }));
    graph(series, out, i.unit);
    const common = series[0].hist.map(p => p[0]).filter(y => series.every(s => s.hist.some(p => p[0] === y)));
    if (!common.length) { out.append(el("p", "No common observation year.")); return; }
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
  $("source").replaceChildren(link(`${ind.source} · ${ind.unit}`, wb(ind.code)), " · Annual observations. YoY difference uses consecutive years only.");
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
  $("count").textContent = `${valid.length} of ${rows.length} economies with observations · ${year || "Latest available years vary"} · Click any row for full 50-indicator tear sheet`;
  if ($("page-economies").classList.contains("active")) drawMap(valid);
}

async function drawMap(valid) {
  const version = ++mapVersion, root = $("map"); root.replaceChildren();
  if (!valid.length || !window.Plotly) { root.textContent = "Map loading or unavailable. Use the sortable table below."; return; }
  const node = el("div"); root.append(node);
  try {
    await Plotly.newPlot(node, [{
      type: "choropleth", locations: valid.map(r => r.k), z: valid.map(r => r.v),
      text: valid.map(r => `${r.name} (${r.y}): ${fmt(r.v, ind.unit)}`), hoverinfo: "text",
      colorscale: [[0, "#1e3a5f"], [1, "#5eead4"]]
    }], {
      height: 360, paper_bgcolor: "transparent", font: { color: "#deefff" }, margin: { t: 5, l: 0, r: 0, b: 5 },
      geo: { bgcolor: "transparent", showframe: false, projection: { type: "natural earth" } }
    }, { responsive: true, displayModeBar: false });
    node.on("plotly_click", e => profile(e.points[0].location));
  } catch { if (version === mapVersion) root.textContent = "Map unavailable. Use the table below."; }
}

const card = (name, value, note, action, deltaClass = "") => {
  const b = btn(name, action);
  const st = el("strong", value);
  const sp = el("span", note);
  if (deltaClass) sp.className = deltaClass;
  b.append(st, sp);
  return b;
};

function init(d) {
  data = d;
  $("status").textContent = `${d.meta.total_records.toLocaleString()} verified observations · ${Object.keys(d.countries).length} economies · ${d.indicators.length} indicators · Last sync ${d.meta.last_updated_utc}`;
  options("domain", "All domains", d.indicators.map(x => x.domain));
  for (const k of ["income", "region"]) options(k, "All " + k + " groups", Object.values(d.countries).map(c => c[k]));
  options("year", "Latest available", Object.values(d.series).flatMap(s => Object.values(s).flatMap(r => r.hist.map(p => p[0]))));
  $("domain").onchange = () => populate();
  for (const id of ["indicator", "income", "region", "year", "sort"]) $(id).onchange = render;
  $("country").oninput = render;
  $("compare").onclick = () => compare();
  $("csv").onclick = () => csv([["Economy", "Code", "Region", "Income", "Indicator", "Year", "Value", "Prior year", "YoY difference", "Unit", "Source"], ...rows.map(r => [r.name, r.k, r.region, r.income, ind.name, r.y, r.v, r.p, r.d, ind.unit, wb(ind.code)])]);

  const quick = [
    ["Nominal GDP (US$)", "NY.GDP.MKTP.CD"],
    ["Per Capita Income (GNI)", "NY.GNP.PCAP.CD"],
    ["GDP per Capita (US$)", "NY.GDP.PCAP.CD"],
    ["Real GDP Growth (%)", "NY.GDP.MKTP.KD.ZG"],
    ["Inflation (CPI %)", "FP.CPI.TOTL.ZG"],
    ["Central Govt Debt (% GDP)", "GC.DOD.TOTL.GD.ZS"],
    ["Total Population", "SP.POP.TOTL"],
    ["Adult Literacy Rate (%)", "SE.ADT.LITR.ZS"],
    ["Remittance Inflows (US$)", "BX.TRF.PWKR.CD.DT"],
    ["FDI Net Inflows (US$)", "BX.KLT.DINV.CD.WD"]
  ];
  for (const [label, code] of quick) {
    const count = Object.keys(d.series[code] || {}).length;
    $("quickIndicators").append(card(label, `${count} economies`, "Click to open World Map & Table →", () => choose(code)));
    $("topIndPills").append(btn(label, () => choose(code)));
  }
  for (const [name, code] of Object.entries({ "1. Connectivity · Internet Users": "IT.NET.USER.ZS", "2. Human Capital · Adult Literacy": "SE.ADT.LITR.ZS", "3. Innovation · R&D Spending": "GB.XPD.RSDV.GD.ZS", "4. Sovereign Value · ICT Exports": "BX.GSR.CCIS.ZS" })) {
    $("pillars").append(card(name, "Explore Rankings", "World Bank Empirical Driver →", () => choose(code)));
  }
  populate("NY.GDP.MKTP.CD");
}

function world(d) {
  worldData = d;
  for (const [code, v] of Object.entries(d)) {
    const [y, n] = v.hist.at(-1);
    $("world").append(card(v.name, fmt(n, v.unit), `${y}${v.stale ? " · Cached" : ""} · Official World Bank WLD`, () => {
      openView(v.name); box.append(link(`World Bank · ${v.unit} · edition ${v.edition}`, wb(code) + "?locations=1W")); graph([v], box, v.unit);
    }));
  }
}

function asset(a) {
  openView(a.name);
  box.append(el("p", `${a.symbol} · ${fmt(a.price, a.unit?.startsWith("$") ? "USD" : "")} ${a.unit || "pts"} · As of ${a.asof || "N/A"} (${a.provider || "Delayed"})`));
  if (a.hist) {
    const chart = el("div");
    for (const [label, count] of Object.entries({ "1W": 5, "1M": 21, "3M": 63, "1Y": 260 })) box.append(btn(label, () => { chart.replaceChildren(); graph([{ name: label, hist: a.hist.slice(-count) }], chart); }));
    box.append(chart); graph([a], chart);
  }
  box.append(link("Official Market Reference ↗", "https://finance.yahoo.com/quote/" + encodeURIComponent(a.symbol) + "/"));
}

function renderAssetGrid(targetId, list) {
  const g = $(targetId);
  g.replaceChildren();
  for (const a of list || []) {
    if (!Number.isFinite(a.price)) continue;
    const pct = Number.isFinite(a.pct_change) ? `${a.pct_change >= 0 ? "+" : ""}${a.pct_change.toFixed(2)}%` : "N/A";
    const cls = (a.pct_change ?? 0) >= 0 ? "up" : "down";
    const valStr = `${a.unit?.startsWith("$") ? "$" : ""}${a.price.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${a.unit && !a.unit.startsWith("$") ? a.unit : ""}`;
    g.append(card(a.name, valStr.trim(), `${pct} · ${a.asof || ""}${a.stale ? " · Cached" : ""}`, () => asset(a), cls));
  }
}

function markets(m) {
  mktData = m;
  $("marketDate").textContent = `Last Kathmandu Sync: ${m.updated_npt || m.updated_utc} · Daily delayed snapshots (click any asset for 1W–1Y interactive chart).`;
  renderAssetGrid("commoditiesGrid", m.commodities);
  renderAssetGrid("indicesGrid", m.indices);
  $("indicesGrid").append(link("NEPSE (Nepal Stock Exchange) · Official Portal ↗", "https://www.nepalstock.com/"));
  renderAssetGrid("cryptoGrid", m.crypto);
  renderAssetGrid("fxGrid", m.forex_bonds);
  renderAssetGrid("techGrid", m.frontier_tech);

  assets = [...(m.commodities || []), ...(m.indices || []), ...(m.crypto || []), ...(m.forex_bonds || []), ...(m.frontier_tech || [])].filter(a => Number.isFinite(a.price));
  for (const a of assets.slice(0, 18)) {
    const pct = Number.isFinite(a.pct_change) ? `${a.pct_change >= 0 ? "+" : ""}${a.pct_change.toFixed(2)}%` : "";
    $("tape").append(btn(`${a.name} ${a.price.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${pct}`, () => asset(a)));
  }
  articles = m.news || [];
  options("topic", "All topics", articles.map(n => n.topic));
  $("topic").onchange = () => $("news").replaceChildren(...articles.filter(n => !$("topic").value || n.topic === $("topic").value).map(n => link(`[${n.topic}] ${n.title} · ${n.source || ""}`, n.link)));
  $("topic").onchange();
}

function renderAtlasList(tabObj, filterText = "") {
  const root = $("atlas"); root.replaceChildren();
  const q = filterText.trim().toLowerCase();
  for (const group of tabObj.groups) {
    const items = q ? group.items.filter(it => (it.name + " " + it.desc + " " + (it.formula || "") + " " + (it.app || "")).toLowerCase().includes(q)) : group.items;
    if (!items.length) continue;
    root.append(el("h3", group.title));
    for (const item of items) {
      const d = el("details");
      d.open = Boolean(q);
      d.append(el("summary", item.name), el("p", item.desc));
      if (item.formula) d.append(el("p", "Core Formula / Mechanism: " + item.formula));
      if (item.app) d.append(el("p", "Policy & Market Application: " + item.app));
      d.append(btn("Ask Hybrid AI Economist about this", () => ask("Explain " + item.name)));
      root.append(d);
    }
  }
}

function renderFrontierTab(tabId) {
  const tab = atlasData.tabs.find(t => t.id === tabId);
  if (!tab) return;
  const root = $("frontierContent"); root.replaceChildren();
  for (const g of tab.groups) {
    root.append(el("h3", g.title));
    const grid = el("div"); grid.className = "grid";
    for (const it of g.items) {
      const c = el("div"); c.className = "card-static";
      c.append(el("strong", it.name), el("p", it.desc));
      if (it.formula) c.append(el("p", "Mechanism: " + it.formula));
      c.append(btn("Deep Dive in AI Economist", () => ask("Explain " + it.name)));
      grid.append(c);
    }
    root.append(grid);
  }
}

function atlas(d) {
  atlasData = d;
  catalog = d.tabs.flatMap(t => t.groups.flatMap(g => g.items.map(it => ({ ...it, section: t.label, group: g.title }))));
  $("category").replaceChildren(...d.tabs.map(t => new Option(t.label, t.id)));
  const refresh = () => renderAtlasList(d.tabs[$("category").selectedIndex], $("atlasFilter").value);
  $("category").onchange = refresh;
  $("atlasFilter").oninput = refresh;
  refresh();

  // Populate Frontier Tech & 2050 Dedicated Page
  const fTabs = d.tabs.filter(t => ["frontier_2050", "digital_ai_value"].includes(t.id));
  for (const t of fTabs) $("frontierSubTabs").append(btn(t.label, () => renderFrontierTab(t.id)));
  renderFrontierTab("frontier_2050");
}

function providers(d) {
  $("providers").replaceChildren(...(d.providers || []).map(p => {
    const tr = el("tr"), td = el("td"); td.append(link(p.provider, p.url));
    tr.append(td, el("td", p.dataset), el("td", p.license), el("td", p.status), el("td", p.frequency));
    return tr;
  }));
}

for (const [name, url] of Object.entries({
  "Nepal Rastra Bank (NRB)": "www.nrb.org.np", "Reserve Bank of India (RBI)": "www.rbi.org.in",
  "US Federal Reserve (FOMC)": "www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
  "European Central Bank (ECB)": "www.ecb.europa.eu", "Bank of Japan (BoJ)": "www.boj.or.jp/en/",
  "Bank of England (BoE)": "www.bankofengland.co.uk", "People's Bank of China (PBoC)": "www.pbc.gov.cn/en/",
  "BIS Central Bank Policy Rates": "data.bis.org/topics/CBPOL", "World Bank Open Data": "data.worldbank.org",
  "IMF Data Portal": "data.imf.org", "Asian Development Bank (ADB)": "data.adb.org",
  "FAOSTAT (Global Agriculture)": "www.fao.org/faostat/", "OECD Data Explorer": "data-explorer.oecd.org",
  "FRED (Federal Reserve Data)": "fred.stlouisfed.org", "UN SDG Indicators": "unstats.un.org/sdgs/indicators/en/"
})) $("banks").append(link(name + " ↗", "https://" + url));

// INTELLIGENT HYBRID AI ECONOMIST (MULTI-INDICATOR + FUZZY ENCYCLOPEDIA + OPTIONAL SESSION GEMINI)
function buildLocalEvidence(q) {
  const ql = q.toLowerCase();
  const lines = [];
  let chartSeries = null, chartUnit = "";

  // 1. Check for Countries (up to 5)
  const stopIso = new Set(["AND", "ARE", "CAN", "AGO", "ALL", "ARM", "EST", "FIN", "JAM", "PER", "TON"]);
  const token = t => (" " + ql.replace(/[,?!.:;]/g, " ") + " ").includes(" " + t.toLowerCase() + " ");
  const ids = data ? Object.entries(data.countries).filter(([k, c]) => q.split(/[ ,?!]+/).includes(k) || (!stopIso.has(k) && token(k)) || token(c.name)).map(([k]) => k).slice(0, 5) : [];

  if (ids.length) {
    lines.push("VERIFIED SOVEREIGN DATA (World Bank WDI):");
    const keyInds = [
      ["NY.GDP.MKTP.CD", "GDP"], ["NY.GNP.PCAP.CD", "Per Capita Income"],
      ["NY.GDP.MKTP.KD.ZG", "GDP Growth %"], ["FP.CPI.TOTL.ZG", "Inflation %"],
      ["GC.DOD.TOTL.GD.ZS", "Debt % GDP"], ["IT.NET.USER.ZS", "Internet %"],
      ["SE.ADT.LITR.ZS", "Literacy %"], ["BX.TRF.PWKR.CD.DT", "Remittances"]
    ];
    for (const iso of ids) {
      const c = data.countries[iso];
      const stats = keyInds.map(([code, lbl]) => {
        const r = data.series[code]?.[iso], meta = data.indicators.find(x => x.code === code);
        return r ? `${lbl}: ${fmt(r.lv, meta?.unit)} (${r.ly})` : null;
      }).filter(Boolean);
      lines.push(`• ${c.name} (${c.region}, ${c.income}): ` + stats.join(" | "));
    }
    const targetCode = ql.includes("per capita") ? "NY.GNP.PCAP.CD" : ql.includes("growth") ? "NY.GDP.MKTP.KD.ZG" : ql.includes("inflation") ? "FP.CPI.TOTL.ZG" : ql.includes("internet") ? "IT.NET.USER.ZS" : ql.includes("literacy") ? "SE.ADT.LITR.ZS" : "NY.GDP.MKTP.CD";
    chartUnit = data.indicators.find(x => x.code === targetCode)?.unit || "";
    chartSeries = ids.map(k => ({ name: data.countries[k].name, hist: data.series[targetCode]?.[k]?.hist || [] }));
  }

  // 2. Check for Markets / Commodities / Crypto / Frontier Tech
  const mHits = assets.filter(a => ql.includes(a.name.toLowerCase().split(" ")[0]) || token(a.symbol)).slice(0, 5);
  if (mHits.length) {
    lines.push("\nLIVE MARKET SNAPSHOTS (Delayed Daily Feed):");
    for (const a of mHits) lines.push(`• ${a.name} (${a.symbol}): ${a.price.toLocaleString()} ${a.unit || ""} (${a.pct_change >= 0 ? "+" : ""}${a.pct_change.toFixed(2)}%, as of ${a.asof})`);
  }

  // 3. Check for Policy Simulation keywords
  if (ql.includes("rate hike") || ql.includes("50 bps") || ql.includes("oil shock")) {
    lines.push("\nPOLICY TRANSMISSION MECHANISM (Macroeconomic Theory):");
    lines.push("• A 50 bps central bank rate hike raises short-term borrowing costs, cools credit demand, strengthens the domestic currency, and anchors inflation expectations—at the cost of slower near-term GDP growth.");
    lines.push("• During a supply-side oil shock, monetary tightening curbs second-round wage-price spirals but cannot directly fix physical energy supply bottlenecks.");
  }

  // 4. Fuzzy search across Complete Encyclopedia
  const words = ql.replace(/[^a-z0-9 ]/g, " ").split(/\s+/).filter(w => w.length > 3 && !["what", "explain", "about", "things", "tell", "give", "show", "compare", "with", "between"].includes(w));
  const scored = catalog.map(it => {
    const hay = (it.name + " " + it.desc + " " + (it.group || "")).toLowerCase();
    let score = hay.includes(ql) ? 10 : 0;
    for (const w of words) if (hay.includes(w)) score += (it.name.toLowerCase().includes(w) ? 3 : 1);
    return { it, score };
  }).filter(x => x.score > 0).sort((a, b) => b.score - a.score).slice(0, 4);

  if (scored.length) {
    lines.push("\nECONOMICS & FRONTIER-TECH REFERENCE:");
    for (const { it } of scored) {
      lines.push(`• ${it.name} [${it.section}]: ${it.desc}` + (it.formula ? ` Formula: ${it.formula}.` : "") + (it.app ? ` Application: ${it.app}` : ""));
    }
  }

  // 5. Broad / Exploratory Fallback (Never Returns a Blank Dead End)
  if (!lines.length) {
    const wg = worldData["NY.GDP.MKTP.CD"]?.hist?.at(-1);
    const wp = worldData["SP.POP.TOTL"]?.hist?.at(-1);
    lines.push("GLOBAL ECONOMIC INTELLIGENCE BRIEFING (Verified Overview):");
    if (wg) lines.push(`• World Nominal GDP: ${fmt(wg[1], "USD")} (${wg[0]}, World Bank WLD)`);
    if (wp) lines.push(`• World Population: ${fmt(wp[1], "People")} (${wp[0]}, World Bank WLD)`);
    lines.push("• Core Coverage: Microeconomics, Macroeconomics, Econometrics, Monetary Policy, Digital Value Creation, AgTech, Quantum/NIST PQC, and 2050 Scenarios.");
    lines.push("• Tip: Name specific economies (e.g., 'Compare Nepal, India, and USA'), commodities ('Gold and Crude Oil'), or concepts ('Explain CPI, Gini, or FIPS 203') for a deep numerical report.");
  }

  return { text: lines.join("\n"), chartSeries, chartUnit };
}

function ask(initial = "") {
  openView("What would you like to ask the Hybrid AI Economist?");
  box.append(el("p", "Ask any question about economics worldwide. Combines deterministic verified World Bank & Market data with optional session-only Gemini generative synthesis."));

  const samples = el("div");
  for (const s of ["Compare Nepal and India", "Gold, Crude Oil, and Bitcoin", "Explain Microeconomics and GDP", "Explain NIST PQC FIPS 203", "2050 Global Economy shifts"]) {
    samples.append(btn(s, () => { field.value = s; run(); }));
  }

  const keyRow = el("details");
  keyRow.append(el("summary", "Optional: Connect Your Own Gemini API Key for Generative Synthesis (Browser RAM Only — Never Saved to GitHub)"));
  const keyInp = el("input"); keyInp.type = "password"; keyInp.placeholder = "Paste Gemini API key (optional)..."; keyInp.value = sessionGeminiKey;
  keyInp.oninput = () => { sessionGeminiKey = keyInp.value.trim(); };
  keyRow.append(keyInp);

  const field = el("input"), answer = el("div");
  answer.id = "answer"; field.id = "ask"; field.placeholder = "e.g., Compare Nepal and India, Explain Inflation, Gold price, or 2050 Economy..."; field.value = initial;

  async function run() {
    const q = field.value.trim(); if (!q) return;
    answer.replaceChildren(el("p", "Analyzing verified datasets and economic knowledge base..."));
    const ev = buildLocalEvidence(q);
    answer.replaceChildren();

    if (sessionGeminiKey) {
      answer.append(el("p", "Synthesizing grounded response with Gemini AI..."));
      try {
        const resp = await fetch("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent", {
          method: "POST",
          headers: { "Content-Type": "application/json", "x-goog-api-key": sessionGeminiKey },
          body: JSON.stringify({
            contents: [{ parts: [{ text: `You are the Hybrid AI Economist for Global Economic Intelligence (created by Madhav Dhakal). Answer the user's question rigorously using the verified evidence below. Never invent statistics.\n\nVERIFIED DATA:\n${ev.text}\n\nUSER QUESTION: ${q}` }] }]
          })
        });
        const j = await resp.json();
        const gen = j?.candidates?.[0]?.content?.parts?.[0]?.text;
        answer.replaceChildren();
        if (gen) {
          answer.append(el("h3", "Gemini Grounded Synthesis"), el("p", gen));
        } else {
          answer.append(el("p", "Gemini API returned an error; showing verified local synthesis below."));
        }
      } catch {
        answer.replaceChildren(el("p", "Could not reach Gemini API; showing verified local synthesis below."));
      }
    }

    answer.append(el("h3", "Verified Platform Evidence"), el("p", ev.text));
    if (ev.chartSeries) graph(ev.chartSeries, answer, ev.chartUnit);
    answer.append(btn("Download Report (.txt)", () => download("hybrid-ai-economist-brief.txt", `Query: ${q}\n\n${ev.text}\n\nSource: Global Economic Intelligence (Madhav Dhakal)`, "text/plain")));
  }

  field.onkeydown = e => { if (e.key === "Enter") run(); };
  box.append(samples, keyRow, field, btn("Check with Hybrid AI Economist", run), btn("Clear", () => { field.value = ""; answer.replaceChildren(); }), answer);
  field.focus();
  if (initial) run();
}
$("launch").onclick = () => ask();

// GLOBAL SEARCH
$("search").oninput = () => {
  const q = $("search").value.trim().toLowerCase(), out = $("matches"); out.replaceChildren(); if (!q) return;
  const match = t => t.toLowerCase().includes(q);
  for (const [k, c] of Object.entries(data?.countries || {}).filter(([k, c]) => match(k + " " + c.name)).slice(0, 5)) out.append(btn(`Economy: ${c.name}`, () => profile(k)));
  for (const i of (data?.indicators || []).filter(i => match(i.name + " " + i.code)).slice(0, 5)) out.append(btn(`Indicator: ${i.name}`, () => choose(i.code)));
  for (const a of assets.filter(a => match(a.name + " " + a.symbol)).slice(0, 4)) out.append(btn(`Market: ${a.name}`, () => asset(a)));
  for (const t of catalog.filter(t => match(t.name)).slice(0, 4)) out.append(btn(`Concept: ${t.name}`, () => ask("Explain " + t.name)));
  out.append(btn(`Ask Hybrid AI Economist: “${q}”`, () => ask(q)));
};

async function load(name, fn, target) {
  const ac = new AbortController(), t = setTimeout(() => ac.abort(), 12000);
  try { const r = await fetch("data/" + name + ".json", { signal: ac.signal }); if (!r.ok) throw Error(r.status); fn(await r.json()); $("search").oninput(); }
  catch { $(target).replaceChildren("Data unavailable · " + name + " ", btn("Retry", () => location.reload())); }
  finally { clearTimeout(t); }
}
load("portal_data", init, "status");
load("world", world, "world");
load("markets_news", markets, "marketDate");
load("knowledge_atlas", atlas, "atlas");
load("provider_register", providers, "providers");
