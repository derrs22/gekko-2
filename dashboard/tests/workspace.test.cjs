const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");
// Load pure TypeScript with the existing compiler, without a new test framework.
const source = fs.readFileSync(
  path.join(__dirname, "../components/cosmos/data.ts"),
  "utf8",
);
const compiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2021,
  },
}).outputText;
const loaded = { exports: {} };
new Function("exports", "module", compiled)(loaded.exports, loaded);
const {
  readPreferences,
  DEFAULTS,
  validTrade,
  EXAMPLE_TRADES,
  journalCsv,
  localDate,
} = loaded.exports;

test("corrupt preferences cannot activate an LLM or retain unknown settings", () => {
  const parsed = readPreferences({
    theme: "bad",
    engines: { gekko: "LLM", hawk: "Manual" },
    strategies: ["momentum", "unknown"],
    apiKey: "never-store-this",
  });
  assert.equal(parsed.engines.gekko, "Python");
  assert.equal(parsed.engines.hawk, "Manual");
  assert.deepEqual(parsed.strategies, ["momentum"]);
  assert.equal(parsed.theme, "dark");
  assert.equal("apiKey" in parsed, false);
  assert.deepEqual(readPreferences(null), DEFAULTS);
});
test("paper records reject nonfinite prices, impossible dates and unexpected sources", () => {
  const good = EXAMPLE_TRADES[0];
  assert.equal(validTrade(good), true);
  for (const patch of [
    { price: Infinity },
    { qty: -1 },
    { symbol: "=HYPERLINK()" },
    { source: "live" },
    { date: "2026-02-30" },
    { id: "" },
  ])
    assert.equal(validTrade({ ...good, ...patch }), false);
});
test("CSV preserves quotes and multiline notes while neutralizing formula prefixes", () => {
  const output = journalCsv([
    { ...EXAMPLE_TRADES[0], note: ' =HYPERLINK("example")\nsecond line' },
  ]);
  assert.ok(output.includes('"\' =HYPERLINK(""example"")\nsecond line"'));
  assert.ok(output.startsWith('"Symbol","Source"'));
});
test("date entry uses the local calendar day", () => {
  assert.equal(localDate(new Date(2026, 8, 28, 0, 5)), "2026-09-28");
});

test("old preview preferences cannot imply unsupported markets or disable approval", () => {
  const parsed = readPreferences({market:"Crypto",timeframe:"15 minutes",approval:false});
  assert.equal(parsed.market,"US equities");
  assert.equal(parsed.timeframe,"Daily");
  assert.equal(parsed.approval,true);
});
