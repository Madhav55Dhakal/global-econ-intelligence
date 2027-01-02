"use strict";
const AI_PROXY_URL = "";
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

// HYBRID AI ECONOMIST (FIXED — NO CRASH)
function buildLocalEvidence(q) {
  const ql = q.toLowerCase(), lines = [];
  let chartSeries = null, chartUnit = "";
  const stopIso = new Set(["AND", "ARE", "CAN", "AGO", "ALL", "ARM", "EST", "FIN", "JAM", "PER", "TON"]);
  const token = t => (" " + ql.replace(/[,?!.:;]/g, " ") + " ").includes(" " + t.toLowerCase() + " ");
  const ids = data ? Object.entries(data.countries).filter(([k, c]) => q.split(/[ ,?!]+/).includes(k) || (!stopIso.has(k) && token(k)) || token(c.name)).map(([k]) => k).slice(0, 5) : [];

  if (ids.length) {
    lines.push("VERIFIED SOVEREIGN DATA (World Bank WDI):");
    for (const iso of ids) {
      const c = data.countries[iso];
      const stats = [["NY.GDP.MKTP.CD", "GDP"], ["NY.GNP.PCAP.CD", "Per Capita"], ["NY.GDP.MKTP.KD.ZG", "Growth %"], ["FP.CPI.TOTL.ZG", "Inflation %"], ["GC.DOD.TOTL.GD.ZS", "Debt % GDP"], ["IT.NET.USER.ZS", "Internet %"]].map(([cd, lbl]) => {
        const r = data.series[cd]?.[iso], meta = data.indicators.find(x => x.code === cd);
        return r ? `${lbl}: ${fmt(r.lv, meta?.unit)} (${r.ly})` : null;
      }).filter(Boolean);
      lines.push(`• ${c.name} (${c.region}): ` + stats.join(" | "));
    }
    chartUnit = "USD"; chartSeries = ids.map(k => ({ name: data.countries[k].name, hist: data.series["NY.GDP.MKTP.CD"]?.[k]?.hist || [] }));
  }
  const hfHits = highFreq.filter(h => ql.includes(h.id.toLowerCase()) || words.some(w => h.name.toLowerCase().includes(w))).slice(0, 4);
  if (hfHits.length) {
    lines.push("\nHIGH-FREQUENCY MACRO DATA (FRED — THROUGH LATE 2026):");
    for (const h of hfHits) lines.push(`• ${h.name} [${h.timing}]: ${fmt(h.latest_val)} ${h.unit} (As of ${h.latest_date}, prev ${fmt(h.prev_val)})`);
  }
  const mHits = assets.filter(a => ql.includes(a.name.toLowerCase().split(" ")[0]) || token(a.symbol)).slice(0, 5);
  if (mHits.length) {
    lines.push("\nMARKET SNAPSHOTS (Delayed Daily Feed):");
    for (const a of mHits) lines.push(`• ${a.name} (${a.symbol}): ${a.price.toLocaleString()} ${a.unit || ""} (${a.pct_change >= 0 ? "+" : ""}${a.pct_change.toFixed(2)}%, as of ${a.asof})`);
  }
  const words = ql.replace(/[^a-z0-9 ]/g, " ").split(/\s+/).filter(w => w.length > 3 && !["what", "explain", "about", "compare", "with", "between", "give", "show"].includes(w));
  const scored = catalog.map(it => ({ it, s: words.reduce((acc, w) => acc + ((it.name + " " + it.desc).toLowerCase().includes(w) ? (it.name.toLowerCase().includes(w) ? 3 : 1) : 0), 0) })).filter(x => x.s > 0).sort((a, b) => b.s - a.s).slice(0, 3);
  if (scored.length) {
    lines.push("\nECONOMICS & FRONTIER-TECH REFERENCE:");
    for (const { it } of scored) lines.push(`• ${it.name}: ${it.desc}` + (it.formula ? ` Formula: ${it.formula}.` : ""));
  }
  const dHits = dictTerms.filter(t => ql.includes(t.term.toLowerCase()) || words.some(w => t.term.toLowerCase().includes(w))).slice(0, 3);
  if (dHits.length) {
    lines.push("\nECONOMICS DICTIONARY (SCIENTIFIC DEFINITION):");
    for (const t of dHits) lines.push(`• ${t.term} [${t.cat}]: ${t.def} | Mechanism: ${t.formula} | Application: ${t.app} (Ref: ${t.ref})`);
  }
  if (["war", "conflict", "attack", "missile", "sanction", "hormuz", "geopolitic"].some(k => ql.includes(k)) && conflictAlerts.length) {
    lines.push("\nLATEST CONFLICT & GEOPOLITICAL SHOCK ALERTS:");
    for (const c of conflictAlerts.slice(0, 4)) lines.push(`• [${c.impact}] ${c.title} (${c.source})`);
  }
  if (!lines.length && aiData.executive_brief) {
    lines.push("EXECUTIVE GLOBAL BRIEF:\n" + aiData.executive_brief + "\n\nSOUTH ASIA PULSE:\n" + (aiData.south_asia_pulse || ""));
  }
  return { text: lines.join("\n") || "Try naming economies (Nepal, India, USA), markets (Gold, Crude Oil, Bitcoin), or concepts (Microeconomics, CPI, FIPS 203, 2050).", chartSeries, chartUnit };
}

function appendWelcome() {
  const t = $("aiThread");
  if (!t.childElementCount) t.append(el("div", "Hybrid AI Economist ready. Ask about any of the 217 economies, live markets, central bank policy, Digital Value Creation, or Quantum/PQC concepts.", "msg-ai"));
}
appendWelcome();

for (const s of ["Compare Nepal, India, and USA", "Gold, Crude Oil, and Bitcoin", "Explain Microeconomics and GDP", "Explain NIST PQC FIPS 203", "Executive global briefing"]) {
  $("aiSamples").append(btn(s, () => { $("aiInput").value = s; runAiQuery(); }));
}

async function runAiQuery() {
  const q = $("aiInput").value.trim(); if (!q) return;
  $("aiInput").value = "";
  const thread = $("aiThread");
  thread.append(el("div", q, "msg-user"));
  const ev = buildLocalEvidence(q);
  const aMsg = el("div", AI_PROXY_URL ? "Generating grounded Gemini analysis…" : "Compiling verified economic evidence…", "msg-ai");
  thread.append(aMsg);
  thread.scrollTop = thread.scrollHeight;

  let aiAnswer = "";
  if (AI_PROXY_URL) {
    try {
      const r = await fetch(AI_PROXY_URL, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q, mode: $("aiMode").value, evidence: ev.text })
      });
      if (r.ok) { const j = await r.json(); aiAnswer = j.answer || ""; }
    } catch {}
  }

  aMsg.replaceChildren();
  if (aiAnswer) aMsg.append(el("strong", "Hybrid AI Economist (Gemini Grounded)\n"), el("div", aiAnswer + "\n\n"));
  aMsg.append(el("strong", "Verified Platform Evidence\n"), el("div", ev.text));
  if (ev.chartSeries) graph(ev.chartSeries, aMsg, ev.chartUnit);
  aMsg.append(btn("Download Brief (.txt)", () => download("hybrid-ai-brief.txt", `Query: ${q}\n\n${aiAnswer ? aiAnswer + "\n\n" : ""}${ev.text}`, "text/plain")));
  thread.scrollTop = thread.scrollHeight;
}

function openAiWith(q = "") { switchTab("p-ai"); if (q) { $("aiInput").value = q; runAiQuery(); } else { $("aiInput").focus(); } }
$("aiSubmit").onclick = runAiQuery;
$("aiInput").onkeydown = e => { if (e.key === "Enter") runAiQuery(); };
$("aiClear").onclick = () => { $("aiThread").replaceChildren(); appendWelcome(); };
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
