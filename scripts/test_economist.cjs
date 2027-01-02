
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const { test } = require("node:test");
const src = fs.readFileSync("docs/ge.js", "utf8");
const a = src.indexOf("// GEI_EVIDENCE_CORE_BEGIN");
const b = src.indexOf("// GEI_EVIDENCE_CORE_END");
assert(a >= 0 && b > a);
const engine = vm.runInNewContext(src.slice(a, b) + "\nGEI");
const read = p => JSON.parse(fs.readFileSync(p, "utf8"));
const core = read("docs/data/portal_data.json");
const ext = read("docs/data/wdi_extended.json");
const merged = engine.merge(core, ext);
const plain = x => JSON.parse(JSON.stringify(x));

test("Combined catalog merges cleanly", () => {
  assert.equal(merged.indicators.length, core.indicators.length + Object.keys(ext.indicators).length);
  assert.equal(Object.keys(merged.countries).length, 217);
});
test("Nepal and India exact match", () => {
  assert.deepEqual(plain(engine.countries("What was the GDP of Nepal and India in 2025?", merged)), ["NPL", "IND"]);
});
test("Ordinary word 'and' is not Andorra", () => {
  assert.deepEqual(plain(engine.countries("Growth and investment", merged)), []);
});
test("Andorra remains valid explicit country", () => {
  assert.deepEqual(plain(engine.countries("GDP of Andorra", merged)), ["AND"]);
});
test("GDP per capita not confused with total GDP", () => {
  assert.deepEqual(plain(engine.indicators("GDP per capita in Nepal", merged)), ["NY.GDP.PCAP.CD"]);
});
test("Unsupported future year returns null, not latest", () => {
  const r = engine.answer(merged, "Nominal GDP of Nepal in 2099");
  assert.equal(r.rows[0].value, null);
});
test("Year range handling", () => {
  assert.deepEqual(plain(engine.years("2020 to 2023")), [2020, 2021, 2022, 2023]);
});
test("Missing country prompts clarification", () => {
  const r = engine.answer(merged, "GDP in 2025");
  assert.equal(r.rows.length, 0);
  assert(r.text.includes("Specify an economy"));
});
test("Quality flag attaches only to matched observation", () => {
  const r = engine.answer(merged, "GDP of Nepal in 2025", {}, [{ country_iso3: "NPL", indicator_code: "NY.GDP.MKTP.CD", year: 2025 }]);
  assert.equal(r.rows[0].flagged, true);
});
