const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

function loadPure(name, requireModule) {
  const source = fs.readFileSync(path.join(__dirname, `../components/cosmos/${name}.ts`), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2021,
  } }).outputText;
  const loaded = { exports: {} };
  new Function("exports", "module", "require", code)(loaded.exports, loaded, requireModule);
  return loaded.exports;
}
const data = loadPure("data");
const { paperDeskStatus, nextOrbitAgent } = loadPure("orbitalState", (id) => {
  assert.equal(id, "./data");
  return data;
});
const now = Date.parse("2026-10-05T14:00:00Z");
function snapshot() {
  return {
    configVersion: 3, library: { version: 2 }, reviews: { items: [] },
    desk: { settings: { version: 1 }, account: { positions: [] }, proposals: [] },
  };
}
function draft(s, id = "draft") {
  s.desk.proposals.push({ id, settingsVersion: 1, libraryVersion: 2, configVersion: 3, orderStatus: null });
  s.reviews.items.push({ id, status: "pending", expiresAt: new Date(now + 60000).toISOString() });
}

test("orbital desk distinguishes disconnected, unknown and failed state from an observed empty book", () => {
  assert.equal(paperDeskStatus(null, now, ""), "Workspace not paired");
  assert.equal(paperDeskStatus(null, now, "timeout"), "Refresh required");
  const s = snapshot();
  assert.equal(paperDeskStatus(s, now, ""), "No orders yet");
  s.desk.account = null; draft(s);
  assert.equal(paperDeskStatus(s, now, ""), "Account unavailable");
  assert.equal(paperDeskStatus(s, now, "refresh failed"), "Refresh required");
});

test("only a current unsubmitted draft with an unexpired pending review is counted", () => {
  const s = snapshot(); draft(s);
  assert.equal(paperDeskStatus(s, now, ""), "1 awaiting review");
  for (const expiry of [new Date(now).toISOString(), new Date(now - 1).toISOString(), "invalid"]) {
    s.reviews.items[0].expiresAt = expiry;
    assert.equal(paperDeskStatus(s, now, ""), "No orders yet");
  }
  s.reviews.items[0].expiresAt = new Date(now + 60000).toISOString();
  for (const key of ["settingsVersion", "libraryVersion", "configVersion"]) {
    const saved = s.desk.proposals[0][key]; s.desk.proposals[0][key]++;
    assert.equal(paperDeskStatus(s, now, ""), "No orders yet");
    s.desk.proposals[0][key] = saved;
  }
  for (const status of ["approved", "rejected", "expired"]) {
    s.reviews.items[0].status = status;
    assert.equal(paperDeskStatus(s, now, ""), "No orders yet");
  }
  s.reviews.items[0].status = "pending"; s.reviews.items[0].id = "unrelated";
  assert.equal(paperDeskStatus(s, now, ""), "No orders yet");
});

test("observed order lifecycle never masquerades as an empty book or fresh approval", () => {
  const s = snapshot(); draft(s);
  for (const status of ["submitted", "acknowledged", "partially_filled"]) {
    s.desk.proposals[0].orderStatus = status;
    assert.equal(paperDeskStatus(s, now, ""), "Paper order in progress");
  }
  for (const status of ["unknown", "future_unrecognized_state"]) {
    s.desk.proposals[0].orderStatus = status;
    assert.equal(paperDeskStatus(s, now, ""), "Order reconciliation required");
  }
  for (const status of ["cancelled", "rejected", "expired"]) {
    s.desk.proposals[0].orderStatus = status;
    assert.equal(paperDeskStatus(s, now, ""), "Paper decisions recorded");
  }
  s.desk.proposals[0].orderStatus = "filled";
  assert.equal(paperDeskStatus(s, now, ""), "Paper records ready");
  draft(s, "new-draft");
  assert.equal(paperDeskStatus(s, now, ""), "1 awaiting review");
  s.desk.proposals[0].orderStatus = "unknown";
  assert.equal(paperDeskStatus(s, now, ""), "Order reconciliation required");
});

test("orbital desk reflects actual positions and fills without inventing account balances", () => {
  const s = snapshot(); draft(s); draft(s, "second");
  assert.equal(paperDeskStatus(s, now, ""), "2 awaiting review");
  s.reviews.items = []; s.desk.account.positions = [{ symbol: "TESTONLY" }];
  assert.equal(paperDeskStatus(s, now, ""), "1 open paper position");
  s.desk.account.positions.push({ symbol: "SECONDTEST" });
  assert.equal(paperDeskStatus(s, now, ""), "2 open paper positions");
  s.desk.account.positions = []; s.desk.proposals[0].orderStatus = "filled";
  assert.equal(paperDeskStatus(s, now, ""), "Paper records ready");
});

test("agent keyboard selection wraps, supports Home/End and leaves ordinary keys untouched", () => {
  assert.equal(nextOrbitAgent("gekko", "ArrowLeft"), "octopus");
  assert.equal(nextOrbitAgent("octopus", "ArrowRight"), "gekko");
  assert.equal(nextOrbitAgent("hawk", "ArrowDown"), "owl");
  assert.equal(nextOrbitAgent("owl", "ArrowUp"), "hawk");
  assert.equal(nextOrbitAgent("beaver", "Home"), "gekko");
  assert.equal(nextOrbitAgent("gekko", "End"), "octopus");
  for (const key of ["Enter", " ", "Escape", "Tab"]) assert.equal(nextOrbitAgent("hawk", key), null);
  assert.equal(nextOrbitAgent("unknown", "ArrowRight"), null);
});

// Exercise the actual pointer hook with deterministic browser events, without a browser dependency.
function motion(enabled = true, restricted = false) {
  const styles = new Map(), listeners = new Map(), mediaListeners = new Map(), frames = new Map();
  let nextFrame = 1, cleanup;
  const scene = {
    style: { setProperty: (name, value) => styles.set(name, value) },
    getBoundingClientRect: () => ({ left: 100, top: 50, width: 200, height: 100 }),
    addEventListener: (name, fn) => listeners.set(name, fn),
    removeEventListener: (name) => listeners.delete(name),
  };
  const media = {
    matches: restricted,
    addEventListener: (name, fn) => mediaListeners.set(name, fn),
    removeEventListener: (name) => mediaListeners.delete(name),
  };
  const fakeRequire = (id) => id === "react" ? {
    useRef: () => ({ current: scene }),
    useEffect: (effect) => { cleanup = effect(); },
  } : {};
  const source = fs.readFileSync(path.join(__dirname, "../components/cosmos/SceneMotion.tsx"), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2021, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText;
  const loaded = { exports: {} };
  new Function("exports", "module", "require", "matchMedia", "requestAnimationFrame", "cancelAnimationFrame", code)(
    loaded.exports, loaded, fakeRequire, () => media,
    (fn) => { const id = nextFrame++; frames.set(id, fn); return id; }, (id) => frames.delete(id),
  );
  loaded.exports.useSceneMotion(enabled);
  return {
    styles, frames, listeners, mediaListeners, media,
    pointer: (x, y, pointerType = "mouse") => listeners.get("pointermove")({ clientX: x, clientY: y, pointerType }),
    flush: () => { const jobs = [...frames.values()]; frames.clear(); jobs.forEach((fn) => fn()); },
    leave: () => listeners.get("pointerleave")(),
    cleanup: () => cleanup(),
  };
}

test("orbital pointer animation coalesces frames, clamps bounds and resets on leave", () => {
  const m = motion();
  m.pointer(150, 75); m.pointer(350, 175);
  assert.equal(m.frames.size, 1);
  m.flush();
  assert.equal(m.styles.get("--scene-x"), "-5px");
  assert.equal(m.styles.get("--scene-y"), "-4px");
  assert.equal(m.styles.get("--pointer-x"), "100%");
  assert.equal(m.styles.get("--pointer-y"), "100%");
  m.pointer(50, 0); m.leave();
  assert.equal(m.frames.size, 0);
  assert.equal(m.styles.get("--pointer-light"), "0");
  assert.equal(m.styles.get("--scene-x"), "0px");
  m.cleanup();
  assert.equal(m.listeners.size, 0);
  assert.equal(m.mediaListeners.size, 0);
});

test("motion-off, reduced/coarse preference and touch cannot schedule pointer movement", () => {
  for (const m of [motion(false), motion(true, true)]) {
    m.pointer(350, 175);
    assert.equal(m.frames.size, 0);
    assert.equal(m.styles.get("--scene-y"), "0px");
    m.cleanup();
  }
  const m = motion();
  m.pointer(350, 175, "touch");
  assert.equal(m.frames.size, 0);
  m.pointer(350, 175); m.flush();
  m.media.matches = true; m.mediaListeners.get("change")();
  assert.equal(m.styles.get("--pointer-light"), "0");
  m.pointer(350, 175);
  assert.equal(m.frames.size, 0);
  m.cleanup();
});
