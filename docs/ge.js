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
  if (unit === "USD" || unit === "current USD") {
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

let data, ind, rows = [], catalog = [], assets = [], articles = [], mapVersion = 0;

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

function profile(iso, code = ind.code) {
  const c = data.countries[iso], i = data.indicators.find(x => x.code === code);
  openView(c.name);
  box.append(el("p", `${c.region} · ${c.income}`), link(`${i.name} · ${i.unit}`, wb(code)));
  const rec = data.series[code][iso];
  graph([{ name: c.name, hist: rec?.hist || [] }], box, i.unit);
  box.append(btn("Compare", () => compare([iso], code)), btn("Ask AI Economist", () => ask(`${iso} ${code}`)), el("h3", "Latest observations"));
  for (const a of data.indicators) {
    const r = data.series[a.code][iso];
    box.append(btn(`${a.name} · ${r ? fmt(r.lv, a.unit) + " (" + r.ly + ")" : "No data"}`, () => profile(iso, a.code)));
  }
}

function compare(ids = [], code = ind.code) {
  openView("Compare economies");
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
    out.append(el("h3", "Latest shared year · " + y));
    for (const s of series) out.append(el("p", `${s.name} · ${fmt(s.hist.find(p => p[0] === y)[1], i.unit)}`));
    out.append(btn("Download comparison CSV", () => csv([["Year", ...series.map(s => s.name), "Unit", "Source"], ...common.map(yr => [yr, ...series.map(s => s.hist.find(p => p[0] === yr)[1]), i.unit, wb(code)])])));
  }
  draw();
}

function choose(code) { $("domain").value = ""; populate(code); $("explore").scrollIntoView(); }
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
  $("count").textContent = `${valid.length} of ${rows.length} economies with observations · ${year || "Latest available years vary"} · Click any row for history`;
  drawMap(valid);
}

async function drawMap(valid) {
  const version = ++mapVersion, root = $("map"); root.replaceChildren();
  if (!valid.length || !window.Plotly) { root.textContent = "Map unavailable. Use the table below."; return; }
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

function init(d) {
  data = d;
  $("status").textContent = `${d.meta.total_records.toLocaleString()} verified observations · ${Object.keys(d.countries).length} economies · ${d.indicators.length} indicators · Sync ${d.meta.last_updated_utc}`;
  options("domain", "All domains", d.indicators.map(x => x.domain));
  for (const k of ["income", "region"]) options(k, "All " + k + " groups", Object.values(d.countries).map(c => c[k]));
  options("year", "Latest available", Object.values(d.series).flatMap(s => Object.values(s).flatMap(r => r.hist.map(p => p[0]))));
  $("domain").onchange = () => populate();
  for (const id of ["indicator", "income", "region", "year", "sort"]) $(id).onchange = render;
  $("country").oninput = render;
  $("compare").onclick = () => compare();
  $("csv").onclick = () => csv([["Economy", "Code", "Region", "Income", "Indicator", "Year", "Value", "Prior year", "YoY difference", "Unit", "Source"], ...rows.map(r => [r.name, r.k, r.region, r.income, ind.name, r.y, r.v, r.p, r.d, ind.unit, wb(ind.code)])]);
  for (const [name, code] of Object.entries({ "1. Connectivity · Internet users": "IT.NET.USER.ZS", "2. Human capital · Adult literacy": "SE.ADT.LITR.ZS", "3. Innovation · R&D spending": "GB.XPD.RSDV.GD.ZS", "4. Value · ICT service exports": "BX.GSR.CCIS.ZS" })) $("pillars").append(btn(name, () => choose(code)));
  populate("NY.GDP.MKTP.CD");
}

function ask(initial = "") {
  openView("What would you like to ask the Hybrid AI Economist?");
  box.append(el("p", "Ask any question about economics worldwide."), el("p", "Deterministic local verification mode · Queries verified World Bank series and the Economics Atlas (no client-side API key exposed)."));
  const samples = el("div");
  for (const s of ["Compare Nepal and India GDP", "NPL IND USA NY.GDP.PCAP.CD", "Explain Tokenomics"]) samples.append(btn(s, () => { field.value = s; run(); }));
  const field = el("input"), answer = el("div");
  answer.id = "answer"; field.id = "ask"; field.placeholder = "Compare Nepal and India GDP"; field.value = initial;
  function run() {
    const q = field.value.trim().toLowerCase(); answer.replaceChildren(); if (!q) return;
    const term = catalog.find(t => t.name.toLowerCase() === q.replace(/^explain /, "").replace(/\?$/, ""));
    if (term) { answer.append(el("h3", term.name), el("p", term.desc), el("p", "Source: Curated Knowledge Atlas.")); return; }
    if (!data) { answer.textContent = "Economy data unavailable."; return; }
    const token = t => (" " + q.replace(/[,?!]/g, " ") + " ").includes(" " + t.toLowerCase() + " ");
    const ids = Object.entries(data.countries).filter(([k, c]) => field.value.split(/[ ,?!]+/).includes(k) || (!["AND", "ARE", "CAN", "AGO", "ALL"].includes(k) && token(k)) || token(c.name)).map(([k]) => k);
    const aliases = { "gdp per capita": "NY.GDP.PCAP.CD", "gdp growth": "NY.GDP.MKTP.KD.ZG", "gdp": "NY.GDP.MKTP.CD", "inflation": "FP.CPI.TOTL.ZG", "unemployment": "SL.UEM.TOTL.ZS", "literacy": "SE.ADT.LITR.ZS", "internet": "IT.NET.USER.ZS", "population": "SP.POP.TOTL", "remittances": "BX.TRF.PWKR.CD.DT" };
    const explicit = data.indicators.find(x => token(x.code) || token(x.name));
    let matches = Object.keys(aliases).filter(token);
    if (matches.some(t => t.startsWith("gdp "))) matches = matches.filter(t => t !== "gdp");
    const code = explicit?.code || (matches.length === 1 ? aliases[matches[0]] : null);
    if (!ids.length || ids.length > 5 || !code || !data.series[code]) { answer.textContent = "Insufficient local structured evidence. Try naming 1–5 economies and an indicator (e.g., 'Compare Nepal and India GDP') or an Atlas concept."; return; }
    const m = data.indicators.find(i => i.code === code), series = ids.map(k => ({ name: data.countries[k].name, hist: data.series[code][k]?.hist || [] }));
    const y = Number(q.match(/\b(?:19|20)\d{2}\b/)?.[0]) || series[0].hist.map(p => p[0]).filter(yr => series.every(s => s.hist.some(p => p[0] === yr))).at(-1);
    answer.append(link("World Bank · " + m.name, wb(code)));
    if (!y) { answer.append(el("p", "No shared observation year.")); return; }
    const text = `${m.name} (${y})\n` + series.map(s => `${s.name}: ${fmt(s.hist.find(p => p[0] === y)[1], m.unit)}`).join("\n");
    answer.append(el("p", text)); graph(series, answer, m.unit);
    answer.append(btn("Download brief", () => download("economic-brief.txt", text + "\n" + wb(code), "text/plain")));
  }
  field.onkeydown = e => { if (e.key === "Enter") run(); };
  box.append(samples, field, btn("Check with Hybrid AI Economist", run), btn("Clear", () => { field.value = ""; answer.replaceChildren(); }), answer);
  field.focus(); if (initial) run();
}
$("launch").onclick = () => ask();

const card = (name, value, note, action) => { const b = btn(name, action); b.append(el("strong", value), el("span", note)); return b; };
function world(d) {
  for (const [code, v] of Object.entries(d)) {
    const [y, n] = v.hist.at(-1);
    $("world").append(card(v.name, fmt(n, v.unit), `${y}${v.stale ? " · Cached" : ""} · World Bank WLD`, () => {
      openView(v.name); box.append(link(`World Bank · ${v.unit} · edition ${v.edition}`, wb(code) + "?locations=1W")); graph([v], box, v.unit);
    }));
  }
}
function asset(a) {
  openView(a.name);
  box.append(el("p", `${a.symbol} · ${fmt(a.price, a.unit?.startsWith("$") ? "USD" : "")} ${a.unit || "pts"} · As of ${a.asof || "N/A"}`));
  if (a.hist) {
    const chart = el("div");
    for (const [label, count] of Object.entries({ "1W": 5, "1M": 21, "3M": 63, "1Y": 260 })) box.append(btn(label, () => { chart.replaceChildren(); graph([{ name: label, hist: a.hist.slice(-count) }], chart); }));
    box.append(chart); graph([a], chart);
  }
  box.append(link("Provider reference", "https://finance.yahoo.com/quote/" + encodeURIComponent(a.symbol) + "/"));
}
function markets(m) {
  $("marketDate").textContent = `Last sync: ${m.updated_npt || m.updated_utc} · Daily delayed snapshots via yfinance.`;
  assets = [...(m.indices || []), ...(m.commodities || []), ...(m.crypto || [])].filter(a => Number.isFinite(a.price));
  for (const a of assets) {
    const pct = Number.isFinite(a.pct_change) ? `${a.pct_change >= 0 ? "+" : ""}${a.pct_change.toFixed(2)}%` : "N/A";
    $("assets").append(card(a.name, `${a.unit?.startsWith("$") ? "$" : ""}${a.price.toLocaleString()}`, `${pct} · ${a.asof || "Undated"}${a.stale ? " · Cached" : ""}`, () => asset(a)));
    $("tape").append(btn(`${a.symbol} ${pct}`, () => asset(a)));
  }
  $("assets").append(link("NEPSE (Nepal) · Official exchange ↗", "https://www.nepalstock.com/"));
  articles = m.news || [];
  options("topic", "All topics", articles.map(n => n.topic));
  $("topic").onchange = () => $("news").replaceChildren(...articles.filter(n => !$("topic").value || n.topic === $("topic").value).map(n => link(`${n.title} · ${n.source || ""}`, n.link)));
  $("topic").onchange();
}
function atlas(d) {
  catalog = d.tabs.flatMap(t => t.groups.flatMap(g => g.items));
  $("category").replaceChildren(...d.tabs.map(t => new Option(t.label, t.id)));
  $("category").onchange = () => {
    const root = $("atlas"); root.replaceChildren();
    for (const group of d.tabs[$("category").selectedIndex].groups) {
      root.append(el("h3", group.title));
      for (const item of group.items) { const a = el("details"); a.append(el("summary", item.name), el("p", item.desc)); root.append(a); }
    }
  };
  $("category").onchange();
}
function providers(d) {
  $("providers").replaceChildren(...(d.providers || []).map(p => {
    const tr = el("tr"), td = el("td"); td.append(link(p.provider, p.url));
    tr.append(td, el("td", p.dataset), el("td", p.license), el("td", p.status), el("td", p.frequency));
    return tr;
  }));
}
for (const [name, url] of Object.entries({ "Nepal Rastra Bank": "www.nrb.org.np", "Reserve Bank of India": "www.rbi.org.in", "Federal Reserve": "www.federalreserve.gov/monetarypolicy/fomccalendars.htm", "ECB": "www.ecb.europa.eu", "Bank of Japan": "www.boj.or.jp/en/", "Bank of England": "www.bankofengland.co.uk", "PBoC": "www.pbc.gov.cn/en/", "BIS Policy Rates": "data.bis.org/topics/CBPOL", "IMF Data": "data.imf.org", "ADB Data": "data.adb.org", "FAOSTAT": "www.fao.org/faostat/", "UN SDGs": "unstats.un.org/sdgs/indicators/en/" })) $("banks").append(link(name + " ↗", "https://" + url));

$("search").oninput = () => {
  const q = $("search").value.trim().toLowerCase(), out = $("matches"); out.replaceChildren(); if (!q) return;
  const match = t => t.toLowerCase().includes(q);
  for (const [k, c] of Object.entries(data?.countries || {}).filter(([k, c]) => match(k + " " + c.name)).slice(0, 6)) out.append(btn(c.name, () => profile(k)));
  for (const i of (data?.indicators || []).filter(i => match(i.name + " " + i.code)).slice(0, 6)) out.append(btn(i.name, () => choose(i.code)));
  for (const a of assets.filter(a => match(a.name + " " + a.symbol)).slice(0, 4)) out.append(btn(a.name, () => asset(a)));
  for (const t of catalog.filter(t => match(t.name)).slice(0, 5)) out.append(btn(t.name, () => ask(t.name)));
  for (const n of articles.filter(n => match(n.title)).slice(0, 3)) out.append(link(n.title, n.link));
  if (!out.childElementCount) out.append(btn(`Ask Hybrid AI Economist about “${q}”`, () => ask(q)));
};
async function load(name, fn, target) {
  const ac = new AbortController(), t = setTimeout(() => ac.abort(), 12000);
  try { const r = await fetch("data/" + name + ".json", { signal: ac.signal }); if (!r.ok) throw Error(r.status); fn(await r.json()); $("search").oninput(); }
  catch { $(target).replaceChildren("Data unavailable · " + name + " ", btn("Retry", () => location.reload())); }
  finally { clearTimeout(t); }
}
load("portal_data", init, "status"); load("world", world, "world"); load("markets_news", markets, "marketDate"); load("knowledge_atlas", atlas, "atlas"); load("provider_register", providers, "providers");
window.addEventListener("load", () => { if (ind && window.Plotly) drawMap(rows.filter(r => r.v != null)); });
