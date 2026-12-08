const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

test("market handoff only prefills a paper draft and cannot submit without a selected strategy", async () => {
  const slots = [], calls = [];
  let cursor = 0;
  const react = {
    useState(initial) {
      const index = cursor++;
      if (!(index in slots)) slots[index] = typeof initial === "function" ? initial() : initial;
      return [slots[index], value => { slots[index] = typeof value === "function" ? value(slots[index]) : value; }];
    },
    useRef(initial) { const index = cursor++; return slots[index] ??= { current: initial }; },
    useEffect() { cursor++; },
  };
  const jsx = (type, props) => ({ type, props });
  const loaded = { exports: {} };
  const source = fs.readFileSync(path.join(__dirname, "../components/cosmos/PaperDesk.tsx"), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2021, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText;
  const requireModule = id => {
    if (id === "react") return react;
    if (id === "react/jsx-runtime") return { jsx, jsxs: jsx };
    if (id === "./PaperConnection") return { usePaperClock: () => Date.parse("2026-10-06T12:00:00Z"), PaperFeedback: () => null };
    assert.equal(id, "./firstSession"); return {};
  };
  class FormData { constructor(form) { this.values = form.values; } get(name) { return this.values[name]; } }
  new Function("exports", "module", "require", "FormData", code)(loaded.exports, loaded, requireModule, FormData);
  const connection = { busy: false, error: "", snapshot: {
    desk: { settings: { version: 2 }, account: null, blocker: "", quotes: [], proposals: [] },
    reviews: { items: [] }, library: { version: 3, selected: [] }, quoteSource: { selected: "manual" },
  }, refresh() {}, deskAction: async (endpoint, body) => { calls.push({ endpoint, body }); return true; } };
  function* nodes(node) {
    if (Array.isArray(node)) { for (const child of node) yield* nodes(child); }
    else if (node?.props) { yield node; yield* nodes(node.props.children); }
  }
  function controls() {
    cursor = 0;
    const tree = loaded.exports.PaperDesk({ connection, prefill: { symbol: "AAPL", side: "buy" } });
    const fields = [...nodes(tree)];
    const form = fields.find(node => node.type === "form" && [...nodes(node)].some(field => field.props.name === "strategyId"));
    const formFields = form ? [...nodes(form)] : [];
    return { form,
      symbol: formFields.find(node => node.type === "input" && node.props.name === "symbol"),
      side: formFields.find(node => node.type === "select" && node.props.name === "side"),
      submit: formFields.find(node => node.type === "button" && ["Prepare paper proposal", "Preparing…"].includes(node.props.children)),
    };
  }
  const values = { strategyId: "trend", symbol: " aapl ", side: "buy", quantity: "1", stopPrice: "95", summary: "User-written decision" };
  const submit = () => controls().form.props.onSubmit({ preventDefault() {}, currentTarget: { values } });
  assert.equal(controls().symbol.props.defaultValue, "AAPL");
  assert.equal(controls().side.props.defaultValue, "buy");
  assert.equal(calls.length, 0);
  assert.equal(controls().submit.props.disabled, true);
  await submit(); assert.equal(calls.length, 0);
  connection.snapshot.library.selected = ["trend"];
  assert.equal(controls().submit.props.disabled, false);
  connection.busy = true; await submit(); assert.equal(calls.length, 0);
  connection.busy = false; connection.error = "Refresh required";
  await submit(); assert.equal(calls.length, 0);
  connection.error = "";
  await submit();
  assert.deepEqual(calls, [{ endpoint: "proposals", body: { ...values, symbol: "AAPL", settingsVersion: 2, libraryVersion: 3 } }]);
  assert.equal(controls().form, undefined); // Draft creation closes the composer; it never approves or executes.
});
