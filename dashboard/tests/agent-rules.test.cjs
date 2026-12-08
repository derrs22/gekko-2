const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

// Invoke the shipped JSX handlers, including the version-keyed inner form.
function editor() {
  let cursor = 0, slots = [], outer = [], inner = [], formKey, active = "hawk", calls = [];
  const react = {
    useState(initial) {
      const index = cursor++, state = slots;
      if (!(index in state)) state[index] = typeof initial === "function" ? initial() : initial;
      return [state[index], value => { state[index] = typeof value === "function" ? value(state[index]) : value; }];
    },
    useRef(initial) { const index = cursor++; return slots[index] ??= { current: initial }; },
    useId() { return `rules-${cursor++}`; },
  };
  const jsx = (type, props, key) => ({ type, props, key });
  const feedback = () => null;
  const ids = ["gekko", "hawk", "owl", "beaver", "octopus"];
  const loaded = { exports: {} };
  const source = fs.readFileSync(path.join(__dirname, "../components/cosmos/AgentRules.tsx"), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2021, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText;
  const requireModule = id => {
    if (id === "react") return react;
    if (id === "react/jsx-runtime") return { jsx, jsxs: jsx };
    if (id === "./data") return { AGENTS: ids.map(id => ({ id })) };
    if (id === "./PaperConnection") return { PaperFeedback: feedback };
    assert.equal(id, "./agent-rules.css"); return {};
  };
  new Function("exports", "module", "require", code)(loaded.exports, loaded, requireModule);
  const connection = { busy: false, error: "", snapshot: { choices: { version: 1, rules: {
    owl: { notes: "Check the source", conditions: [{ metric: "volume", operator: "gte", value: "1000" }] },
  } } }, refresh() {}, saveAgentRules: async rules => { calls.push(rules); return true; } };
  function* nodes(node) {
    if (Array.isArray(node)) { for (const child of node) yield* nodes(child); }
    else if (node?.props) { yield node; yield* nodes(node.props.children); }
  }
  function controls() {
    slots = outer; cursor = 0;
    const wrapper = loaded.exports.AgentRules({ connection, agent: active });
    const nested = [...nodes(wrapper)].find(node => typeof node.type === "function" && node.type !== feedback);
    if (!nested) return { wrapper, form: undefined };
    if (formKey !== nested.key) { inner = []; formKey = nested.key; }
    slots = inner; cursor = 0;
    const form = nested.type(nested.props), fields = [...nodes(form)];
    return { wrapper, form, fields,
      notes: fields.find(node => node.type === "textarea"),
      conditions: fields.filter(node => node.type === "fieldset"),
      metrics: fields.filter(node => node.type === "select" && node.props.id.includes("-metric-")),
      operators: fields.filter(node => node.type === "select" && node.props.id.includes("-operator-")),
      values: fields.filter(node => node.type === "input"),
      add: fields.find(node => node.type === "button" && node.props.children === "Add condition"),
      save: fields.find(node => node.type === "button" && node.props.type === "submit"),
      remove: fields.filter(node => node.type === "button" && node.props.children === "Remove"),
      feedback: fields.find(node => node.type === feedback),
    };
  }
  return { connection, calls, controls,
    submit(control = controls()) { return control.form.props.onSubmit({ preventDefault() {} }); },
    add() { controls().add.props.onClick(); },
    change(field, value, index = 0) { const target = controls()[field]; (Array.isArray(target) ? target[index] : target).props.onChange({ target: { value } }); },
    setAgent(agent) { active = agent; },
  };
}

test("agent rules guard invalid drafts and save a bounded five-agent map without losing other agents", async () => {
  const h = editor();
  assert.equal(h.controls().save.props.disabled, true);
  await h.submit(); assert.equal(h.calls.length, 0);
  h.add();
  assert.equal(h.controls().conditions.length, 1);
  assert.equal(h.controls().save.props.disabled, true);
  await h.submit();
  assert.match(h.controls().feedback.props.error, /finite numeric/);
  h.change("values", "Infinity"); await h.submit(); assert.equal(h.calls.length, 0);
  h.change("values", "0x10"); await h.submit(); assert.equal(h.calls.length, 0);
  h.change("metrics", "rsi14"); h.change("values", "101");
  await h.submit(); assert.match(h.controls().feedback.props.error, /0 to 100/);
  h.change("values", "-1"); await h.submit(); assert.equal(h.calls.length, 0);
  h.change("metrics", "roc20"); h.change("values", "-101"); await h.submit();
  assert.match(h.controls().feedback.props.error, /Percentage points/);
  h.change("values", "5"); h.change("operators", "gte"); h.change("notes", "Use completed daily data.");
  assert.equal(h.controls().save.props.disabled, false);
  assert.ok(h.controls().fields.some(node => node.props.children === "20-bar return is at least 5%."));
  await h.submit();
  assert.equal(h.calls.length, 1);
  assert.deepEqual(Object.keys(h.calls[0]).sort(), ["beaver", "gekko", "hawk", "octopus", "owl"]);
  assert.deepEqual(h.calls[0].hawk, { notes: "Use completed daily data.", conditions: [{ metric: "roc20", operator: "gte", value: "5" }] });
  assert.deepEqual(h.calls[0].owl, h.connection.snapshot.choices.rules.owl);
  assert.deepEqual(h.calls[0].gekko, { notes: "", conditions: [] });
  assert.match(h.controls().feedback.props.message, /Rules saved/);
  h.setAgent("owl");
  assert.equal(h.controls().feedback.props.message, ""); // A different agent must not inherit the prior success.
  h.setAgent("hawk");
  h.change("notes", "Unsaved replacement");
  assert.equal(h.controls().feedback.props.message, "");

  h.connection.snapshot.choices = { version: 2, rules: h.calls[0] };
  assert.equal(h.controls().notes.props.value, "Use completed daily data.");
  assert.equal(h.controls().save.props.disabled, true); // The old draft cannot overwrite a refreshed version.
  await h.submit(); assert.equal(h.calls.length, 1);
  h.change("notes", "x".repeat(501)); await h.submit();
  assert.match(h.controls().feedback.props.error, /500 characters/);
  assert.equal(h.calls.length, 1);
  h.change("notes", "x".repeat(500));
  for (let n = 0; n < 4; n++) h.add();
  assert.equal(h.controls().conditions.length, 5);
  assert.equal(h.controls().add.props.disabled, true);
  h.controls().remove[4].props.onClick();
  assert.equal(h.controls().conditions.length, 4);
});

test("agent rules keep pairing, pending writes, errors and version changes separate", async () => {
  const h = editor();
  h.connection.snapshot = null;
  assert.equal(h.controls().form, undefined);
  h.connection.snapshot = { choices: { version: 1, rules: {} } };
  h.add(); h.change("values", "100");
  const old = h.controls();
  let resolve;
  h.connection.saveAgentRules = rules => { h.calls.push(rules); return new Promise(done => { resolve = done; }); };
  const pending = h.submit();
  await h.submit(old); assert.equal(h.calls.length, 1); // Same-render double submission is also blocked.
  h.connection.busy = true;
  assert.equal(h.controls().save.props.disabled, true);
  assert.equal(h.controls().conditions[0].props.disabled, true);
  assert.equal(h.controls().form.props["aria-busy"], true);
  resolve(false); await pending;
  h.connection.busy = false; h.connection.error = "Version changed. Refresh the workspace.";
  assert.equal(h.controls().notes.props.disabled, true);
  await h.submit(); assert.equal(h.calls.length, 1);
  assert.equal(h.controls().values[0].props.value, "100");
  assert.match(h.controls().feedback.props.error, /Version changed/);
  h.connection.error = "";
  h.connection.snapshot.choices = { version: 2, rules: { hawk: { notes: "A newer saved rule", conditions: [] } } };
  assert.equal(h.controls().notes.props.value, "A newer saved rule");
  assert.equal(h.controls().conditions.length, 0);
  assert.equal(h.controls().save.props.disabled, true);
  h.setAgent("owl");
  assert.equal(h.controls().notes.props.value, "");
  assert.equal(h.controls().conditions.length, 0);
});
