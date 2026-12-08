const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

// Execute the shipped component's handlers with persistent hook state and controllable file reads.
function importer() {
  const slots = [], actions = [];
  let cursor = 0, writes = 0;
  const react = {
    useState(initial) {
      const index = cursor++;
      if (!(index in slots)) slots[index] = initial;
      return [slots[index], value => { slots[index] = value; writes++; }];
    },
    useRef(initial) { const index = cursor++; return slots[index] ??= { current: initial }; },
    useEffect(effect, dependencies) {
      const index = cursor++, previous = slots[index];
      if (!previous || dependencies.some((value, n) => value !== previous.dependencies[n])) {
        previous?.cleanup?.();
        slots[index] = { dependencies, cleanup: effect() };
      }
    },
  };
  const jsx = (type, props) => ({ type, props });
  const loaded = { exports: {} };
  const source = fs.readFileSync(path.join(__dirname, "../components/cosmos/PaperResearch.tsx"), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2021, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText;
  const requireModule = id => {
    if (id === "react") return react;
    if (id === "react/jsx-runtime") return { jsx, jsxs: jsx };
    if (id === "./ResearchEvidence") return require("./research-evidence-fixture.cjs");
    if (id === "./ResearchAssumptions") return {ResearchAssumptions:()=>null};
    assert.equal(id, "./PaperConnection");
    return { usePaperClock: () => Date.parse("2026-10-06T12:00:00Z"), PaperFeedback: () => null, aiConnectionReady:require("./ai-connection-fixture.cjs") };
  };
  class FormData {
    constructor(form) { this.values = form.values; }
    get(name) { return this.values[name]; }
  }
  new Function("exports", "module", "require", "FormData", code)(loaded.exports, loaded, requireModule, FormData);
  const connection = { busy: false, error: "", snapshot: {
    configVersion: 1, research: { version: 1, runs: [], windows: [] }, choices: { version: 1 },
    desk: { settings: { version: 1 } }, library: { version: 1, selected: ["trend"] },
  }, researchAction: async (endpoint, body) => { actions.push({ endpoint, body }); return true; } };
  function* nodes(node) {
    if (Array.isArray(node)) { for (const child of node) yield* nodes(child); }
    else if (node?.props) { yield node; yield* nodes(node.props.children); }
  }
  function controls() {
    cursor = 0;
    const tree = loaded.exports.PaperResearch({ connection, openDesk() {} });
    const all = [...nodes(tree)];
    const form = all.find(node => node.type === "form" && node.props.onReset);
    const fields = [...nodes(form)];
    return {
      all, form, file: fields.find(node => node.props.type === "file"),
      csv: fields.find(node => node.type === "textarea" && node.props.name === "csv"),
      save: fields.find(node => node.type === "button" && node.props.children === "Save daily history"),
      error: fields.find(node => node.props.id === "research-file-error"),
    };
  }
  function submit(control = controls()) {
    const form = { values: { symbol: "TESTONLY", source: "Regression fixture", completed: "on" },
      reset() { control.form.props.onReset(); } };
    return control.form.props.onSubmit({ preventDefault() {}, currentTarget: form });
  }
  return { connection, controls, submit, actions, get writes() { return writes; },
    paste: value => controls().csv.props.onChange({ target: { value } }),
    select(file) {
      const input = { files: file ? [file] : [], value: file ? "fixture.csv" : "" };
      return controls().file.props.onChange({ currentTarget: input, target: input });
    },
    unmount() { for (const slot of slots) slot?.cleanup?.(); },
  };
}
function deferredFile(size = 100) {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { size, text: () => promise, resolve, reject };
}

test("CSV import rejects failed/stale reads and blocks pending submission without losing pasted replacements", async () => {
  const h = importer();
  h.paste("prior CSV");
  const earlierControls = h.controls(), failed = deferredFile();
  const failedRead = h.select(failed);
  assert.equal(h.controls().csv.props.value, "");
  assert.equal(h.controls().save.props.disabled, true);
  assert.equal(h.controls().form.props["aria-busy"], true);
  await h.submit(earlierControls); // Even the pre-render submit closure cannot send the prior CSV.
  assert.equal(h.actions.length, 0);
  failed.reject(new Error("unreadable")); await failedRead;
  assert.match(h.controls().error.props.children, /could not be read/);
  assert.equal(h.controls().csv.props.value, "");
  await h.submit(); assert.equal(h.actions.length, 0);

  const first = deferredFile(), second = deferredFile();
  const firstRead = h.select(first), secondRead = h.select(second);
  first.resolve("older file"); await firstRead;
  assert.equal(h.controls().csv.props.value, "");
  assert.equal(h.controls().save.props.disabled, true); // Old finally must not unlock the newer read.
  second.resolve("newer file"); await secondRead;
  assert.equal(h.controls().csv.props.value, "newer file");
  assert.equal(h.controls().save.props.disabled, false);

  const slow = deferredFile(), fast = deferredFile();
  const slowRead = h.select(slow), fastRead = h.select(fast);
  fast.resolve("latest selection"); await fastRead;
  slow.resolve("late obsolete selection"); await slowRead;
  assert.equal(h.controls().csv.props.value, "latest selection");

  const overwritten = deferredFile(), overwriteRead = h.select(overwritten);
  h.paste("manual replacement");
  overwritten.resolve("discarded file contents"); await overwriteRead;
  assert.equal(h.controls().csv.props.value, "manual replacement");
  assert.equal(h.controls().save.props.disabled, false);
  const obsoleteFailure = deferredFile(), obsoleteRead = h.select(obsoleteFailure);
  h.paste("manual replacement");
  obsoleteFailure.reject(new Error("outdated failure")); await obsoleteRead;
  assert.equal(h.controls().error, undefined);
  await h.submit();
  assert.equal(h.actions.length, 1);
  assert.equal(h.actions[0].endpoint, "history");
  assert.equal(h.actions[0].body.csv, "manual replacement");
  assert.equal(h.controls().csv.props.value, "");

  let oversizedRead = false;
  await h.select({ size: 64001, text() { oversizedRead = true; } });
  assert.equal(oversizedRead, false);
  assert.match(h.controls().error.props.children, /64 KB/);
  assert.equal(h.controls().save.props.disabled, true);
  const boundary = deferredFile(64000), boundaryRead = h.select(boundary);
  boundary.resolve("boundary file"); await boundaryRead;
  assert.equal(h.controls().csv.props.value, "boundary file");

  const cancelled = deferredFile(), cancelledRead = h.select(cancelled);
  const cancelledInput = {};
  h.controls().file.props.ref(cancelledInput); cancelledInput.oncancel();
  cancelled.resolve("cancelled contents"); await cancelledRead;
  assert.equal(h.controls().csv.props.value, "");
  h.paste("before empty selection"); await h.select(null);
  assert.equal(h.controls().csv.props.value, "");
  const reset = deferredFile(), resetRead = h.select(reset);
  h.controls().form.props.onReset();
  reset.resolve("reset contents"); await resetRead;
  assert.equal(h.controls().csv.props.value, "");

  const unmounted = deferredFile(), unmountedRead = h.select(unmounted);
  h.unmount(); const writesBeforeCompletion = h.writes;
  unmounted.resolve("after unmount"); await unmountedRead;
  assert.equal(h.writes, writesBeforeCompletion);
  assert.equal(h.actions.length, 1);
});


test("daily updates use native opt-in controls, show failures and preserve CSV import alongside stopping", async()=>{
  const h=importer(),calls=[];
  h.connection.snapshot.historySync={version:1,enabled:false,eligibleSymbols:[],latest:[]};
  h.connection.saveHistorySync=async enabled=>{calls.push(enabled);return true;};
  const daily=()=>{
    const all=h.controls().all;
    const form=all.find(n=>n.type==="form" && n.props.children.some?.(child=>child?.type==="button" && child.props.children==="Save daily updates"));
    return {all,form,checkbox:form.props.children[0].props.children[0]};
  };
  assert.equal(daily().checkbox.props.disabled,true,"CSV or missing provider setup cannot enable requests");
  h.connection.snapshot.historySource={configured:true,freePlanConfirmed:true,requestsToday:0,dailyLimit:40,minuteLimit:12,feed:"iex"};
  h.connection.snapshot.historySync.eligibleSymbols=["AAPL"];
  assert.equal(daily().checkbox.props.disabled,false);
  await daily().form.props.onSubmit({preventDefault(){},currentTarget:{values:{enabled:"on"}}});
  assert.deepEqual(calls,[true]);
  h.connection.snapshot.historySync={version:2,enabled:true,eligibleSymbols:["AAPL"],latest:[{symbol:"AAPL",at:"2026-10-06T01:00:00Z",status:"blocked",reason:"History budget exhausted"}]};
  h.connection.snapshot.historySource.configured=false;
  assert.equal(daily().checkbox.props.disabled,false,"Users may stop daily updates when keys are missing");
  const stop=daily().all.find(n=>n.type==="button" && n.props.children==="Stop daily updates");
  await stop.props.onClick();assert.deepEqual(calls,[true,false]);
  const status=daily().all.find(n=>n.props["aria-label"]==="Daily update status");assert.ok(status);
  assert.ok(h.controls().csv,"CSV import remains available");
  h.connection.busy=true;
  await daily().form.props.onSubmit({preventDefault(){},currentTarget:{values:{enabled:"on"}}});
  assert.deepEqual(calls,[true,false],"Busy forms cannot submit a second settings change");
  h.unmount();
});
