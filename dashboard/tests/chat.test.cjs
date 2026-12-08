const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

// Execute PaperChat's actual event handlers; provider requests remain a controllable boundary.
function chat() {
  const slots = [], calls = [];
  let cursor = 0, id = 0;
  const react = { useState(initial) {
    const index = cursor++;
    if (!(index in slots)) slots[index] = typeof initial === "function" ? initial() : initial;
    return [slots[index], value => { slots[index] = typeof value === "function" ? value(slots[index]) : value; }];
  }, useRef(initial) {
    const index = cursor++;
    if (!(index in slots)) slots[index] = {current:initial};
    return slots[index];
  } };
  const jsx = (type, props) => ({ type, props });
  const feedback = () => null;
  const loaded = { exports: {} };
  const source = fs.readFileSync(path.join(__dirname, "../components/cosmos/PaperChat.tsx"), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2021, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText;
  const requireModule = module => {
    if (module === "react") return react;
    if (module === "react/jsx-runtime") return { jsx, jsxs: jsx };
    if (module === "./PaperConnection") return { PaperFeedback: feedback, aiConnectionReady:require("./ai-connection-fixture.cjs") };
    assert.equal(module, "./paper-chat.css"); return {};
  };
  new Function("exports", "module", "require", "crypto", "document", code)(loaded.exports, loaded, requireModule,
    { randomUUID: () => `question-${++id}` }, { getElementById: () => ({ focus() {} }) });
  const connection = { busy: false, error: "", snapshot: {
    workspace:"test-workspace",
    researchTools:{ready:true,revision:"tools-1"},
    llm: { agents: {gekko:{configured:false,freeConfirmed:false,model:"fixture/model:free",revision:"initial"}}, dailyLimit: 40, minuteLimit: 12 },
    chat: { items: [] },
  }, sendChat: async body => { calls.push(body); return true; } };
  function* nodes(node) {
    if (Array.isArray(node)) { for (const child of node) yield* nodes(child); }
    else if (node?.props) { yield node; yield* nodes(node.props.children); }
  }
  function controls() {
    cursor = 0;
    const tree = loaded.exports.PaperChat({ connection }), fields = [...nodes(tree)];
    const selects = fields.filter(node => node.type === "select");
    return { tree, fields,
      form: fields.find(node => node.type === "form"),
      question: fields.find(node => node.type === "textarea"), engine: selects[0], agent: selects[1],
      consent: fields.find(node => node.type === "input" && node.props.type === "checkbox"),
      submit: fields.find(node => node.type === "button" && ["Ask Python guide", "Ask AI", "Asking…"].includes(node.props.children)),
      feedback: fields.find(node => node.type === feedback),
      starters: fields.filter(node => node.type === "button" && node.props.type === "button"),
    };
  }
  return { connection, calls, controls,
    change(field, value) { controls()[field].props.onChange({ target: { value } }); },
    consent(checked) { controls().consent.props.onChange({ target: { checked } }); },
    submit() { return controls().form.props.onSubmit({ preventDefault() {} }); },
  };
}

test("Python chat is explicitly submitted without consent, preserves failed questions, and blocks unavailable inputs", async () => {
  const h = chat();
  h.controls(); h.controls();
  assert.equal(h.calls.length, 0);
  assert.equal(h.controls().submit.props.disabled, true);
  await h.submit(); assert.equal(h.calls.length, 0);
  h.controls().starters[0].props.onClick();
  assert.equal(h.controls().question.props.value, "Explain my portfolio");
  assert.equal(h.calls.length, 0); // Starters fill the composer; they never send a request.
  h.change("question", "  Explain my risk limits  ");
  h.change("agent", "beaver");
  await h.submit();
  assert.deepEqual(h.calls[0], { id: "question-1", question: "Explain my risk limits", engine: "python", agent: "beaver", consent: false });
  assert.equal(h.controls().question.props.value, "");
  assert.match(h.controls().feedback.props.message, /No trade or settings change/);
  h.change("question", "Keep this question on a failed request");
  assert.equal(h.controls().feedback.props.message, "");
  h.connection.sendChat = async body => { h.calls.push(body); h.connection.error = "Refresh required."; return false; };
  await h.submit();
  assert.equal(h.calls.length, 2);
  assert.equal(h.controls().question.props.value, "Keep this question on a failed request");
  assert.equal(h.controls().feedback.props.error, "Refresh required.");
  assert.equal(h.controls().submit.props.disabled, true);
  await h.submit(); assert.equal(h.calls.length, 2);
  h.connection.error = ""; h.connection.busy = true;
  assert.equal(h.controls().question.props.disabled, true);
  assert.equal(h.controls().engine.props.disabled, true);
  await h.submit(); assert.equal(h.calls.length, 2);
  h.connection.busy = false; h.change("question", "x".repeat(1001));
  await h.submit(); assert.equal(h.calls.length, 2);
  h.connection.snapshot = null;
  assert.equal(h.controls().form, undefined);
  assert.equal(h.calls.length, 2);
});

test("AI chat requires a configured free key and per-send consent, then clears the composer and consent only on success", async () => {
  const h = chat();
  h.change("question", "Explain my latest research"); h.change("engine", "llm");
  assert.equal(h.controls().consent, undefined);
  assert.equal(h.controls().submit.props.disabled, true);
  await h.submit(); assert.equal(h.calls.length, 0);
  h.connection.snapshot.llm.agents.gekko.configured = true;
  await h.submit(); assert.equal(h.calls.length, 0); // Configured but not confirmed free is insufficient.
  h.connection.snapshot.llm.agents.gekko.freeConfirmed = true;
  assert.equal(h.controls().consent.props.checked, false);
  await h.submit(); assert.equal(h.calls.length, 0);
  h.consent(true);
  assert.equal(h.controls().submit.props.disabled, false);
  h.connection.sendChat = async body => { h.calls.push(body); return false; };
  await h.submit();
  assert.equal(h.calls.length, 1);
  assert.equal(h.controls().question.props.value, "Explain my latest research");
  assert.equal(h.controls().consent.props.checked, true);
  h.controls(); assert.equal(h.calls.length, 1); // Failure never schedules an automatic retry.
  h.connection.sendChat = async body => { h.calls.push(body); return true; };
  await h.submit();
  assert.equal(h.calls.length, 2);
  assert.equal(h.calls[1].consent, true);
  assert.equal(h.calls[1].engine, "llm");
  assert.equal(h.controls().question.props.value, "");
  assert.equal(h.controls().consent.props.checked, false);
  h.change("question", "A new question");
  await h.submit(); assert.equal(h.calls.length, 2);
  h.consent(true); h.change("engine", "python"); h.change("engine", "llm");
  assert.equal(h.controls().consent.props.checked, false);
  assert.equal(h.calls.length, 2);
});

test("AI chat uses the selected agent connection and expires consent when its recipient changes", async () => {
  const h=chat(), configs=h.connection.snapshot.llm.agents;
  configs.gekko={configured:true,freeConfirmed:true,model:"gekko/model:free",revision:"g1"};
  configs.owl={configured:true,freeConfirmed:true,model:"owl/model:free",revision:"o1"};
  h.change("question","Explain my evidence");h.change("engine","llm");h.consent(true);
  h.change("agent","hawk"); // Another agent cannot borrow Gekko's key.
  assert.equal(h.controls().consent,undefined);
  await h.submit();assert.equal(h.calls.length,0);
  h.change("agent","owl");assert.equal(h.controls().consent.props.checked,false);
  const disclosure=h.controls().fields.find(node=>node.type==="label" && Array.isArray(node.props.children) && node.props.children.includes("owl/model:free"));
  assert.ok(disclosure);
  h.consent(true);configs.owl.revision="o2";
  assert.equal(h.controls().consent.props.checked,false);
  await h.submit();assert.equal(h.calls.length,0);
  h.consent(true);configs.gekko.revision="g2"; // Unrelated agent changes do not revoke Owl's consent.
  assert.equal(h.controls().consent.props.checked,true);
  await h.submit();assert.equal(h.calls.length,1);assert.equal(h.calls[0].agent,"owl");
  h.change("question","Next question");h.consent(true);configs.owl.model="replacement/model:free";
  assert.equal(h.controls().consent.props.checked,false);
  await h.submit();assert.equal(h.calls.length,1);
});

test("rapid repeated submission reserves one chat request before React reports busy", async () => {
  const h = chat();
  h.change("question", "Explain my portfolio");
  let complete;
  h.connection.sendChat = body => {
    h.calls.push(body);
    return new Promise(resolve => {complete=resolve;});
  };
  const first=h.submit();
  await h.submit();
  assert.equal(h.calls.length,1);
  complete(false); await first;
  h.connection.sendChat = async body => {h.calls.push(body);return true;};
  await h.submit();
  assert.equal(h.calls.length,2);
});

test("paid AI accepts its own consent, and changed memory revokes transmission consent",async()=>{
  const h=chat();h.connection.snapshot.llm.agents.gekko={configured:true,freeConfirmed:false,billingMode:"paid",paidConfirmed:true,usable:true,model:"provider/paid-model",revision:"paid-1"};
  h.connection.snapshot.agentMemory={version:1};h.change("engine","llm");h.change("question","Explain my portfolio");
  h.consent(true);h.connection.snapshot.agentMemory.version=2;
  assert.equal(h.controls().consent.props.checked,false);await h.submit();assert.equal(h.calls.length,0);
  h.consent(true);await h.submit();assert.equal(h.calls[0].contextConsent,true);
});

test("Owl requires a research platform even when its AI model is connected",async()=>{
  const h=chat();h.connection.snapshot.llm.agents.owl={configured:true,freeConfirmed:true,model:"provider/owl:free",revision:"owl-1"};
  h.connection.snapshot.researchTools.ready=false;h.change("engine","llm");h.change("agent","owl");h.change("question","Explain the news");h.consent(true);
  assert.equal(h.controls().submit.props.disabled,true);await h.submit();assert.equal(h.calls.length,0);
});
