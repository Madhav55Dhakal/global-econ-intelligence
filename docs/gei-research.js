"use strict";

const $ = id => document.getElementById(id);
const nf = new Intl.NumberFormat("en", {maximumFractionDigits: 3});

const jel = {
 A:"General Economics and Teaching",
 B:"Economic Thought and Methodology",
 C:"Mathematical and Quantitative Methods",
 D:"Microeconomics",
 E:"Macroeconomics and Monetary Economics",
 F:"International Economics",
 G:"Financial Economics",
 H:"Public Economics",
 I:"Health, Education and Welfare",
 J:"Labor and Demographic Economics",
 K:"Law and Economics",
 L:"Industrial Organization",
 M:"Business and Administration Economics",
 N:"Economic History",
 O:"Economic Development, Innovation and Growth",
 P:"Political Economy and Comparative Systems",
 Q:"Agricultural and Environmental Economics",
 R:"Urban, Rural and Regional Economics",
 Y:"Miscellaneous Categories",
 Z:"Other Special Topics"
};

let portal, extended, quality, research, econometric;
let indicators = [];
let historyRows = [];
let lastBrief = "";

async function getJSON(path) {
 const response = await fetch(path, {cache:"no-cache"});
 if (!response.ok) throw new Error(path + ": HTTP " + response.status);
 return response.json();
}

function element(tag, text) {
 const item = document.createElement(tag);
 item.textContent = text;
 return item;
}

function option(select, value, label) {
 const item = element("option", label);
 item.value = value;
 select.append(item);
}

function baseMapping(code) {
 const prefix = code.split(".")[0];

 const map = {
  NY:["E","O"], SP:["J","I"], FP:["E"],
  GC:["H"], FR:["E","G"], FM:["E","G"],
  NV:["O","L"], NE:["F","E"], BN:["F"],
  FI:["F","G"], BX:["F","O"], BM:["F"],
  SL:["J"], SE:["I","O"], SI:["I","D"],
  IT:["L","O"], GB:["O"], IP:["O","L"],
  AG:["Q"], EG:["Q","O"]
 };

 return map[prefix] || [];
}

function showIndicatorOptions() {
 const chosen = $("indicator").value;
 const domain = $("domain").value;
 $("indicator").replaceChildren();

 const visible = indicators.filter(item =>
  domain === "all" || item.jel.includes(domain)
 );

 for (const item of visible) {
  option($("indicator"), item.code, item.name);
 }

 if (visible.some(item => item.code === chosen)) {
  $("indicator").value = chosen;
 }

 if (!visible.length) {
  option($("indicator"), "", "No mapped quantitative indicator");
 }

 render();
}

function series(code, country) {
 if (extended.indicators[code]) {
  return extended.indicators[code].records
   .filter(row => row.country_iso3 === country)
   .map(row => [row.year, row.value]);
 }
 return portal.series?.[code]?.[country]?.hist || [];
}

function selectedFlags(code, a, b) {
 const countries = new Set([a,b]);
 const canonical = quality.flagged_observations || [];
 const supplementary = extended.quality?.flags || [];

 return [...canonical, ...supplementary].filter(row =>
  countries.has(row.country_iso3) &&
  (row.indicator_code === code || row.indicator === code)
 );
}

function draw(rows) {
 const canvas = $("chart");
 const ctx = canvas.getContext("2d");
 if (!ctx) return;

 const w = canvas.width, h = canvas.height;
 ctx.clearRect(0,0,w,h);

 const values = rows.flatMap(row => [row.a,row.b])
  .filter(Number.isFinite);

 if (!values.length) return;

 let min = Math.min(...values), max = Math.max(...values);
 if (min === max) {min -= 1;max += 1;}

 const first = rows[0].year;
 const last = rows[rows.length-1].year;
 const x = year => 80 + (year-first)/Math.max(1,last-first)*(w-110);
 const y = value => 26 + (max-value)/(max-min)*(h-76);

 ctx.font = "14px system-ui";
 ctx.fillStyle = "#a7b9d0";
 ctx.strokeStyle = "#314159";

 for (let i=0;i<=4;i++) {
  const value = min + (max-min)*i/4;
  const yy = y(value);
  ctx.beginPath();
  ctx.moveTo(80,yy);
  ctx.lineTo(w-30,yy);
  ctx.stroke();
  ctx.fillText(nf.format(value),5,yy+4);
 }

 ctx.fillText(String(first),80,h-15);
 ctx.fillText(String(last),w-75,h-15);

 for (const [key,color] of [["a","#66c6b5"],["b","#f3c477"]]) {
  ctx.strokeStyle=color;
  ctx.fillStyle=color;
  ctx.lineWidth=2.5;

  let prior = null;

  for (const row of rows) {
   const value = row[key];

   if (!Number.isFinite(value)) {
    prior = null;
    continue;
   }

   if (prior && row.year-prior.year===1) {
    ctx.beginPath();
    ctx.moveTo(x(prior.year),y(prior.value));
    ctx.lineTo(x(row.year),y(value));
    ctx.stroke();
   }

   ctx.beginPath();
   ctx.arc(x(row.year),y(value),2.7,0,Math.PI*2);
   ctx.fill();

   prior={year:row.year,value};
  }
 }
}

function render() {
 if (!portal) return;

 const code = $("indicator").value;
 const a = $("country").value;
 const b = $("comparison").value;
 const item = indicators.find(i => i.code === code);

 $("history").replaceChildren();
 $("brief").textContent="";
 $("source").replaceChildren();
 $("warning").textContent="";
 historyRows=[];
 lastBrief="";

 if (!item) {
  $("result").textContent =
   "This discipline is catalogued but has no mapped statistical indicator.";
  draw([]);
  return;
 }

 const aMap = new Map(series(code,a));
 const bMap = new Map(b ? series(code,b) : []);

 const years=[...new Set([...aMap.keys(),...bMap.keys()])]
  .map(Number).filter(Number.isFinite).sort((x,y)=>x-y);

 historyRows=years.map(year=>({
  year,
  a:Number.isFinite(aMap.get(year))?aMap.get(year):null,
  b:Number.isFinite(bMap.get(year))?bMap.get(year):null
 }));

 const aName=portal.countries[a]?.name||a;
 const bName=portal.countries[b]?.name||b;

 $("countryTitle").textContent=aName;
 $("comparisonTitle").textContent=bName||"Not selected";

 const source=element("a","Official indicator source and metadata");
 source.href="https://data.worldbank.org/indicator/"+encodeURIComponent(code);
 $("source").append(source);

 const latestA=historyRows.filter(row=>row.a!==null).at(-1);

 const common=historyRows.filter(
  row=>row.a!==null && row.b!==null
 ).at(-1);

 if (!latestA) {
  $("result").textContent="No published observations for this selection.";
 } else if (b) {
  $("result").textContent=common?
   `${common.year}: ${aName} ${nf.format(common.a)} · ${bName} ${nf.format(common.b)}`
   :"No common observation year. A direct comparison is unavailable.";
 } else {
  $("result").textContent=
   `${aName}: ${nf.format(latestA.a)} (${latestA.year})`;
 }

 const flags=selectedFlags(code,a,b);

 const notes=[];

 if (flags.length) {
  notes.push(`${flags.length} observations for the selection require scientific review.`);
 }

 if (code==="SI.POV.NAHC") {
  notes.push("National poverty definitions may differ across economies.");
 }

 if (code.startsWith("SL.")) {
  notes.push("Check source metadata for modeled versus observed estimates.");
 }

 $("warning").textContent=notes.join(" ");

 for(const row of [...historyRows].reverse()) {
  const tr=element("tr","");
  tr.append(
   element("td",String(row.year)),
   element("td",row.a===null?"—":nf.format(row.a)),
   element("td",row.b===null?"—":nf.format(row.b))
  );
  $("history").append(tr);
 }

 draw(historyRows);

 lastBrief=[
  "EVIDENCE-BASED ECONOMIC BRIEF",
  item.name,
  $("result").textContent,
  item.unit ? "Unit: "+item.unit : "Units: see official indicator definition.",
  flags.length
   ? "Scientific warning: Selected observations contain source-quality flags."
   : "No flags found under the platform's selected screening rules.",
  "Source: World Bank WDI.",
  "Observation years are not equivalent to retrieval dates.",
  "The figures are descriptive and do not establish causal relationships.",
  "Evidence: "+source.href
 ].join("\n\n");
}

function showScientific() {
 const box=$("scientific");

 const summary=quality.summary||{};

 box.append(element("p",
  `Canonical data quality: ${summary.flagged_observations ?? "Unavailable"} flagged observations.`
 ));

 for(const control of quality.analysis_controls||[]) {
  const text=control.analysis.replaceAll("_"," ")
    +(control.year?" ("+control.year+")":"")
    +": "+control.status.replaceAll("_"," ");
  box.append(element("p",text));
 }

 box.append(element("p",
  `Supplementary quality: ${extended.quality.screening_status.replaceAll("_"," ")}.`
 ));

 box.append(element("p",
  `Experimental forecast estimates retained: ${research.summary.experimental_estimates_retained ?? "Unavailable"}.`
 ));

 box.append(element("p",
  `Exploratory econometric models estimated: ${econometric.summary.models_estimated ?? "See econometric results"}.`
 ));
}

function showJEL() {
 const box=$("jelCoverage");
 for(const [code,name] of Object.entries(jel)) {
  const count=indicators.filter(item=>item.jel.includes(code)).length;
  const card=element("article","");
  card.className="jel-item";

  card.append(
   element("strong",code+" — "+name),
   element("small",count?
    `${count} mapped quantitative indicators`
    :"Conceptual coverage; additional dedicated evidence required"
   )
  );

  box.append(card);
 }
}

async function init() {
 try {

  [portal,extended,quality,research,econometric]=await Promise.all([
   getJSON("data/portal_data.json"),
   getJSON("data/wdi_extended.json"),
   getJSON("data/scientific_quality.json"),
   getJSON("data/research_intelligence.json"),
   getJSON("data/econometric_intelligence.json")
  ]);

  indicators=[
   ...portal.indicators.map(item=>({
    code:item.code,name:item.name,unit:item.unit,jel:baseMapping(item.code)
   })),
   ...Object.values(extended.indicators).map(item=>({
    code:item.indicator_code,name:item.official_name,
    unit:item.official_unit,
    jel:item.jel_mapping||[]
   }))
  ];

  indicators.sort((a,b)=>a.name.localeCompare(b.name));

  if(new Set(indicators.map(item=>item.code)).size!==indicators.length) {
   throw new Error("Duplicate indicator catalog entries");
  }

  let baseObservations=0;

  for(const map of Object.values(portal.series)) {
   for(const item of Object.values(map)) {
    baseObservations+=(item.hist||[]).length;
   }
  }

  $("economies").textContent=Object.keys(portal.countries).length;

  $("indicators").textContent=indicators.length;

  $("observations").textContent=nf.format(
   baseObservations+extended.summary.observations
  );

  option($("domain"),"all","All quantitative indicators");

  for(const [code,name] of Object.entries(jel))
   option($("domain"),code,code+" — "+name);

  option($("comparison"),"","No comparison selected");

  const countries=Object.entries(portal.countries)
   .sort((a,b)=>a[1].name.localeCompare(b[1].name));

  for(const [iso,item] of countries) {
   option($("country"),iso,item.name);
   option($("comparison"),iso,item.name);
  }

  if(portal.countries.NPL) $("country").value="NPL";

  showIndicatorOptions();

  if(indicators.some(item=>item.code==="NY.GDP.MKTP.CD"))
   $("indicator").value="NY.GDP.MKTP.CD";

  showJEL();
  showScientific();
  render();

  $("status").textContent=
   "Validated source data loaded. Supplementary snapshot retrieved: "+
   extended.retrieved_utc+".";

 } catch(error) {
  $("status").textContent="Data unavailable: "+error.message;
  console.error(error);
 }
}

$("domain").addEventListener("change",showIndicatorOptions);

for(const id of ["indicator","country","comparison"])
 $(""+id).addEventListener("change",render);

$("briefButton").addEventListener("click",()=>{
 $("brief").textContent=lastBrief||"Select an available indicator.";
});

$("download").addEventListener("click",()=>{
 if(!historyRows.length) return;

 const lines=[
  `year,${$("country").value},${$("comparison").value||"comparison"}`,
  ...historyRows.map(row=>`${row.year},${row.a??""},${row.b??""}`)
 ];

 const blob=new Blob([lines.join("\n")+"\n"],{type:"text/csv"});
 const url=URL.createObjectURL(blob);
 const anchor=document.createElement("a");

 anchor.href=url;
 anchor.download=$("indicator").value+"-history.csv";
 anchor.click();

 setTimeout(()=>URL.revokeObjectURL(url),1000);
});

init();
