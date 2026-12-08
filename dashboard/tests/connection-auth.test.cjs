const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

// Run the actual connection hook, retaining its state across requests and controlling HTTP completion order.
function connection(options={}) {
  const slots = [], answers = [], requests = [], effects = [],sessionAnswers=[],sessionRequests=[],allRequests=[];
  const replacements=[],storageAccess=[],storage=options.storage??new Map();
  let randomCalls=0;
  const timers = new Map(), listeners = new Map();
  let timerId = 0;
  const window = {setInterval(fn,ms) {assert.equal(ms,60000);timers.set(++timerId,fn);return timerId;},clearInterval(id) {timers.delete(id);}};
  if(options.hash!==undefined) {
    window.location={pathname:"/",search:options.search??"",hash:options.hash};
    window.history={replaceState(state,title,url) {replacements.push({state,title,url});window.location.hash=new URL(url,"http://127.0.0.1:3002").hash;}};
  }
  window.crypto={getRandomValues(bytes){assert.equal(bytes.length,32);randomCalls++;bytes.fill(options.randomByte??11);return bytes;}};
  if(options.cryptoUnavailable) delete window.crypto;
  Object.defineProperty(window,"localStorage",{get() {
    if(options.storageBlocked) {storageAccess.push(["blocked","localStorage"]);throw new Error("Browser storage blocked");}
    return {
      getItem(key){storageAccess.push(["get",key]);return storage.get(key)??null;},
      setItem(key,value){storageAccess.push(["set",key,value]);if(options.storageWriteBlocked) throw new Error("Browser storage write blocked");storage.set(key,value);},
      removeItem(key){storageAccess.push(["remove",key]);storage.delete(key);},
    };
  }});
  Object.defineProperty(window,"sessionStorage",{get() {throw new Error("Authentication material must never access session storage");}});
  const document = {visibilityState:"visible",addEventListener(name,fn) {listeners.set(name,fn);},removeEventListener(name,fn) {if(listeners.get(name)===fn) listeners.delete(name);}};
  let cursor = 0;
  const react = {
    useCallback(fn,deps) {const i=cursor++,old=slots[i];if(!old || deps.some((v,n)=>v!==old.deps[n])) slots[i]={deps,fn};return slots[i].fn;},
    useEffect(effect,deps) {const i=cursor++,old=slots[i];if(!old || deps.some((v,n)=>v!==old.deps[n])) effects.push(()=>{old?.cleanup?.();slots[i]={deps,cleanup:effect(),effect};});},
    useRef(initial) { const index = cursor++; return slots[index] ??= { current: initial }; },
    useState(initial) {
      const index = cursor++;
      if (!(index in slots)) slots[index] = initial;
      return [slots[index], value => { slots[index] = value; }];
    },
  };
  const source = fs.readFileSync(path.join(__dirname, "../components/cosmos/PaperConnection.tsx"), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2021, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText;
  const loaded = { exports: {} };
  const requireModule = id => {
    if (id === "react") return react;
    if (id === "react/jsx-runtime") return {};
    assert.equal(id, "./data"); return {};
  };
  const fetch = (url, init) => {
    const recorded={url,options:init,hash:window.location?.hash,replacements:replacements.length};
    allRequests.push(recorded);
    if(url.includes("/session/")) sessionRequests.push(recorded);
    // Keep existing data-request assertions focused on their routes. Cookie establishment
    // and revocation have their own controllable queue and explicit assertions below.
    if(/\/session\/(connect|end)$/.test(url)) {
      if(!options.controlSession) return Promise.resolve(response(204));
      assert.ok(sessionAnswers.length,"unexpected session mutation or automatic retry");
      return Promise.resolve(sessionAnswers.shift());
    }
    requests.push(recorded);
    assert.ok(answers.length, "unexpected request or automatic retry");
    return Promise.resolve(answers.shift());
  };
  new Function("exports", "module", "require", "fetch", "window", "document", code)(loaded.exports, loaded, requireModule, fetch, window, document);
  return { requests,allRequests,sessionRequests,timers,replacements,storageAccess,storage,get randomCalls(){return randomCalls;}, respond: answer => answers.push(answer),sessionRespond:answer=>sessionAnswers.push(answer),
    tick() {for(const fn of timers.values()) fn();},
    visibility(state) {document.visibilityState=state;listeners.get("visibilitychange")?.();},
    current() { cursor = 0; const result=loaded.exports.usePaperConnection(options.enabled);while(effects.length) effects.shift()();return result; },
    replayEffects() {for(const slot of slots) if(typeof slot?.effect==="function") {slot.cleanup?.();slot.cleanup=slot.effect();}},
    unmount() {for(const slot of slots) slot?.cleanup?.();} };
}
const proofKey="gekko2.browser-proof.v1";
const generatedProof=btoa(String.fromCharCode(...new Uint8Array(32).fill(11))).replaceAll("+","-").replaceAll("/","_").replace(/=+$/,"");
function assertProofStorage(h) {
  for(const [operation,key,value] of h.storageAccess) {
    assert.equal(key,proofKey,"Only the origin-specific random browser proof can use local storage");
    assert.ok(["get","set","remove"].includes(operation));
    if(operation==="set") assert.equal(value,generatedProof,"API keys and workspace access keys must never be persisted");
  }
  for(const [key,value] of h.storage) {assert.equal(key,proofKey);assert.match(value,/^[A-Za-z0-9_-]{43}$/);}
}
function response(status, data = { error: `HTTP ${status}` }) {
  return { status, ok: status >= 200 && status < 300, json: async () => data };
}
function workspace(name) {
  return { workspace: name, browserSessionEpoch:0, library: {}, reviews: {}, desk: {}, quoteSource: {}, research: {} };
}
function deferred() {
  let resolve;
  const promise = new Promise(yes => { resolve = yes; });
  return { promise, resolve };
}

test("public demo cannot pair, restore or send requests to a local bridge", async () => {
  const fixture = connection({enabled: false, hash: "#connections?pair=" + "a".repeat(43)});
  const demo = fixture.current();
  assert.equal(await demo.connect("test-key"), false);
  assert.equal(await demo.disconnect(), false);
  assert.equal(await demo.loadHistory("NVDA"), null);
  assert.deepEqual(fixture.allRequests, []);
  assert.deepEqual(fixture.storageAccess, []);
});

test("timeframe saves preserve selected techniques and indicators and reject obsolete chart settings", async () => {
  const h=connection(), initial=workspace("timeframe-paper-book");
  initial.library={version:7,timeframe:"daily",supportedTimeframes:["daily","weekly","monthly"],selected:["trend","breakout"],indicators:["rsi","atr"],parameters:{trend:{slow:200}}};
  h.respond(response(200,initial));await h.current().connect("timeframe-test-key");
  const stale=deferred();h.respond(stale.promise);
  const oldHistory=h.current().loadHistory("AAPL");
  const saved={...initial,library:{...initial.library,version:8,timeframe:"weekly"}};
  h.respond(response(200,saved));assert.equal(await h.current().saveTimeframe("weekly"),true);
  const request=h.requests.at(-1);
  assert.equal(request.url,"http://127.0.0.1:8766/strategies");
  assert.deepEqual(JSON.parse(request.options.body),{version:7,selected:["trend","breakout"],indicators:["rsi","atr"],timeframe:"weekly"});
  assert.equal(h.current().snapshot.library.timeframe,"weekly");
  assert.deepEqual(h.current().snapshot.library.parameters,initial.library.parameters);
  stale.resolve(response(200,{symbol:"AAPL",timeframe:"daily",libraryVersion:7,rows:[]}));
  assert.equal(await oldHistory,null);assert.equal(h.current().error,"");
  const matching={symbol:"AAPL",timeframe:"weekly",libraryVersion:8,count:0,dailyCount:20,lastBarAt:null,rows:[]};
  h.respond(response(200,matching));assert.equal(await h.current().loadHistory("AAPL"),matching);
  h.respond(response(200,{...matching,timeframe:"daily"}));assert.equal(await h.current().loadHistory("AAPL"),null);
  assert.match(h.current().error,/chart settings changed/);
  h.respond(response(200,saved));await h.current().refresh();
  h.respond(response(200,{...matching,libraryVersion:7}));assert.equal(await h.current().loadHistory("AAPL"),null);
  assert.match(h.current().error,/chart settings changed/);
  h.respond(response(200,saved));await h.current().refresh();
  h.respond(response(200,{symbol:"AAPL",rows:[]}));assert.equal(await h.current().loadHistory("AAPL"),null,"Legacy daily responses cannot be relabeled as weekly");
  h.respond(response(200,saved));await h.current().refresh();
  h.respond(response(200,{symbol:"AAPL",timeframe:"weekly",rows:[]}));assert.equal(await h.current().loadHistory("AAPL"),null,"An aggregated response must identify the saved strategy version");
  h.respond(response(200,saved));await h.current().refresh();
  h.respond(response(200,{...saved,library:{...saved.library,version:9,indicators:["macd"]}}));
  assert.equal(await h.current().saveIndicators(["macd"]),true);
  assert.equal("timeframe" in JSON.parse(h.requests.at(-1).options.body),false,"Changing an indicator leaves the saved timeframe to the backend's retain-current contract");
  assert.equal(h.current().snapshot.library.timeframe,"weekly");
});

test("current 401 clears pairing and key while other failures retain the last snapshot; stale 401 cannot unpair a newer session", async () => {
  const h = connection(), saved = workspace("original-paper-book");
  h.respond(response(200, saved));
  assert.equal(await h.current().connect("initial-test-key"), true);
  const checkedAt = h.current().checkedAt;
  assert.ok(checkedAt);
  for (const status of [400, 403, 502]) {
    const before = h.requests.length;
    h.respond(response(status));
    assert.equal(await h.current().deskAction("observations", { symbol: "TESTONLY" }), false);
    assert.equal(h.current().snapshot, saved);
    assert.equal(h.current().checkedAt, checkedAt);
    assert.equal(h.current().error, status===400 ? "" : `HTTP ${status}`);
    assert.equal(h.current().notice, status===400 ? "HTTP 400" : "");
    assert.equal(h.requests.length, before + 1);
    assert.equal(h.requests.at(-1).options.headers.Authorization, "Bearer initial-test-key");
  }
  h.respond(Promise.reject(new TypeError("offline")));
  assert.equal(await h.current().refresh(), false);
  assert.equal(h.current().snapshot, saved);
  assert.equal(h.current().checkedAt, checkedAt);
  assert.match(h.current().error, /Cannot reach the local paper bridge/);

  // Authentication status is authoritative even if its body cannot be parsed.
  h.respond({ status: 401, ok: false, json() { throw new Error("malformed auth body"); } });
  assert.equal(await h.current().refresh(), false);
  assert.equal(h.current().snapshot, null);
  assert.equal(h.current().checkedAt, "");
  assert.equal(h.current().busy, false);
  assert.match(h.current().error, /Access key was not accepted.*pair again/);
  const beforeBlocked = h.requests.length;
  assert.equal(await h.current().deskAction("execute", { id: "not-authorized" }), false);
  assert.equal(h.requests.length, beforeBlocked);
  h.respond(response(401));
  await h.current().refresh(); // Explicit request verifies the old credential was cleared.
  assert.equal(h.requests.at(-1).options.headers.Authorization, "Bearer ");

  const older = deferred(), newer = workspace("newly-paired-book");
  h.respond(older.promise);
  const oldAttempt = h.current().connect("old-rejected-key");
  h.respond(response(200, newer));
  assert.equal(await h.current().connect("replacement-test-key"), true);
  const freshCheckedAt = h.current().checkedAt;
  older.resolve(response(401));
  assert.equal(await oldAttempt, false);
  assert.equal(h.current().snapshot, newer);
  assert.equal(h.current().checkedAt, freshCheckedAt);
  assert.equal(h.current().error, "");
  assert.equal(h.current().busy, false);
  h.respond(response(200, newer));
  assert.equal(await h.current().refresh(), true);
  assert.equal(h.requests.at(-1).options.headers.Authorization, "Bearer replacement-test-key");
});

test("saved-history GET encodes its symbol, uses session authentication and ignores stale authorization responses", async () => {
  const h = connection(), saved = workspace("history-paper-book");
  assert.equal(await h.current().loadHistory("AAPL"), null);
  assert.equal(h.requests.length, 0);
  h.respond(response(200, saved)); await h.current().connect("history-test-key");
  const symbol = "BRK.B /&?=+", history = { symbol, source: "Regression fixture", provenance: "Owner import", rows: [] };
  h.respond(response(200, history));
  assert.equal(await h.current().loadHistory(symbol), history);
  const request = h.requests.at(-1);
  assert.equal(request.url, `http://127.0.0.1:8766/market/history?symbol=${encodeURIComponent(symbol)}`);
  assert.equal(request.options.headers.Authorization, "Bearer history-test-key");
  assert.equal(request.options.method, undefined); // Fetch defaults to GET; no write body is sent.
  assert.equal(request.options.body, undefined);
  assert.equal(request.options.cache, "no-store");
  assert.equal(h.current().snapshot, saved);
  for (const status of [400, 403]) {
    h.respond(response(status));
    const before = h.requests.length;
    assert.equal(await h.current().loadHistory("AAPL"), null);
    assert.equal(h.current().snapshot, saved);
    assert.equal(h.current().error, `HTTP ${status}`);
    assert.equal(h.requests.length, before + 1);
    assert.equal(await h.current().loadHistory("AAPL"), null);
    assert.equal(h.requests.length, before + 1); // No automatic or errored-session repeat.
    h.respond(response(200, saved)); await h.current().refresh();
  }
  h.respond({ status: 401, ok: false, json() { throw new Error("must not parse rejected key body"); } });
  assert.equal(await h.current().loadHistory("AAPL"), null);
  assert.equal(h.current().snapshot, null);
  assert.equal(h.current().checkedAt, "");
  assert.match(h.current().error, /Access key was not accepted/);
  const rejectedCount = h.requests.length;
  assert.equal(await h.current().loadHistory("AAPL"), null);
  assert.equal(h.requests.length, rejectedCount);
  h.respond(response(401)); await h.current().refresh();
  assert.equal(h.requests.at(-1).options.headers.Authorization, "Bearer ");

  h.respond(response(200, saved)); await h.current().connect("older-session-key");
  const older = deferred(), newer = workspace("replacement-history-book");
  h.respond(older.promise);
  const oldHistory = h.current().loadHistory("AAPL");
  h.respond(response(200, newer)); await h.current().connect("replacement-history-key");
  const freshCheckedAt = h.current().checkedAt;
  older.resolve(response(401));
  assert.equal(await oldHistory, null);
  assert.equal(h.current().snapshot, newer);
  assert.equal(h.current().checkedAt, freshCheckedAt);
  assert.equal(h.current().error, "");
  h.respond(response(200, { symbol: "AAPL", rows: [] }));
  assert.deepEqual(await h.current().loadHistory("AAPL"), { symbol: "AAPL", rows: [] });
  assert.equal(h.requests.at(-1).options.headers.Authorization, "Bearer replacement-history-key");

  const slowBody = deferred();
  h.respond({ status: 200, ok: true, json: () => slowBody.promise });
  const oldBody = h.current().loadHistory("AAPL");
  await Promise.resolve(); await Promise.resolve();
  h.respond(response(200, saved)); await h.current().connect("third-session-key");
  slowBody.resolve({ symbol: "AAPL", rows: [{ at: "obsolete-session-evidence" }] });
  assert.equal(await oldBody, null); // A response body from a prior session cannot reach the new chart.
  assert.equal(h.current().snapshot, saved);
  assert.equal(h.current().error, "");
});


const drainPolling = () => new Promise(resolve=>setImmediate(resolve));
test("daily sync polls saved workspace only when enabled and visible; overlapping requests and errors pause it", async()=>{
  const h=connection(),saved=workspace("daily-paper-book");
  h.respond(response(200,saved));await h.current().connect("daily-test-key");h.current();
  assert.equal(h.timers.size,0);
  const enabled={...saved,historySync:{version:1,enabled:true}};
  h.respond(response(200,enabled));await h.current().refresh();h.current();
  assert.equal(h.timers.size,1);
  h.visibility("hidden");h.tick();assert.equal(h.requests.length,2,"Hidden tabs make no polling requests");
  const changed={...enabled,research:{version:2,windows:[{symbol:"AAPL"}]}};
  const pending=deferred();h.respond(pending.promise);h.visibility("visible");h.tick();
  assert.equal(h.requests.length,3,"An overlapping tick must not start a second GET");
  assert.equal(h.current().busy,false,"Background refresh does not disable the user's forms");
  pending.resolve(response(200,changed));await drainPolling();assert.equal(h.current().snapshot,changed);
  const poll=h.requests.at(-1);assert.equal(poll.url,"http://127.0.0.1:8766/workspace");
  assert.equal(poll.options.method,"GET");assert.equal(poll.options.body,undefined);assert.equal(poll.options.cache,"no-store");
  h.respond(response(200,{...changed,historySync:{version:2,enabled:false}}));
  assert.equal(await h.current().saveHistorySync(false),true);
  assert.deepEqual(JSON.parse(h.requests.at(-1).options.body),{version:1,enabled:false});
  assert.match(h.requests.at(-1).url,/research\/history-sync$/);h.current();assert.equal(h.timers.size,0);
  h.respond(response(200,enabled));await h.current().refresh();h.current();
  h.respond(Promise.reject(new TypeError("offline")));h.tick();await drainPolling();
  assert.equal(h.current().snapshot,enabled);assert.match(h.current().error,/Cannot reach/);assert.equal(h.timers.size,0);
  h.respond(response(200,enabled));await h.current().refresh();h.current();assert.equal(h.timers.size,1);
  h.respond(response(401));h.tick();await drainPolling();
  assert.equal(h.current().snapshot,null);assert.equal(h.timers.size,0);
  h.unmount();
});

test("late polling results cannot undo newer settings, disconnect, or a history authentication rejection", async()=>{
  const h=connection(),saved={...workspace("daily-race-book"),historySync:{version:1,enabled:true}};
  h.respond(response(200,saved));await h.current().connect("race-test-key");h.current();
  const old=deferred();h.respond(old.promise);h.tick();
  const updated={...saved,historySync:{version:2,enabled:false}};
  h.respond(response(200,updated));await h.current().saveHistorySync(false);h.current();
  old.resolve(response(401));await drainPolling();assert.equal(h.current().snapshot,updated);assert.equal(h.current().error,"");
  h.respond(response(200,saved));await h.current().refresh();h.current();
  const afterDisconnect=deferred();h.respond(afterDisconnect.promise);h.tick();h.current().disconnect();h.current();
  afterDisconnect.resolve(response(200,saved));await drainPolling();assert.equal(h.current().snapshot,null);
  h.respond(response(200,saved));await h.current().connect("replacement-test-key");h.current();
  const afterRevoke=deferred();h.respond(afterRevoke.promise);h.tick();
  h.respond(response(401));assert.equal(await h.current().loadHistory("AAPL"),null);h.current();
  afterRevoke.resolve(response(200,saved));await drainPolling();assert.equal(h.current().snapshot,null);assert.match(h.current().error,/Access key/);
  h.unmount();
});

test("an AI validation rejection stays local to its notice and does not disable chart data actions", async()=>{
  const h=connection(),saved=workspace("independent-data-actions");
  h.respond(response(200,saved));await h.current().connect("paired-local-test-key");
  const checkedAt=h.current().checkedAt;
  h.respond(response(422,{error:"Owl needs a ready research platform"}));
  assert.equal(await h.current().researchAction("explain",{id:"explicit-ai-request",agent:"owl",consent:true}),false);
  assert.equal(h.current().snapshot,saved);assert.equal(h.current().checkedAt,checkedAt);
  assert.equal(h.current().error,"");assert.match(h.current().notice,/Owl needs/);assert.equal(h.current().busy,false);
  const history={symbol:"NVDA",rows:[]};
  h.respond(response(200,history));assert.equal(await h.current().loadHistory("NVDA"),history,"An unrelated provider form or chart must remain usable");
  h.current().clearNotice();assert.equal(h.current().notice,"");
  h.respond(response(200,saved));
  assert.equal(await h.current().researchAction("history-connection",{key:"disposable-data-key",secret:"disposable-data-secret",freeConfirmed:true,remember:true}),true);
  assert.equal(h.requests.at(-1).url,"http://127.0.0.1:8766/research/history-connection");
  assert.equal(h.current().error,"");assert.equal(h.current().notice,"");
  assertProofStorage(h);
});

test("recoverable price-input notices clear explicitly while conflict errors still require recovery", async()=>{
  const h=connection(),saved=workspace("notice-paper-book");
  h.respond(response(200,saved));await h.current().connect("paired-local-test-key");
  h.respond(response(400,{error:"Choose a valid US symbol"}));
  assert.equal(await h.current().fetchCurrentPrice("not-a-symbol?"),false);
  assert.equal(h.current().error,"");assert.equal(h.current().notice,"Choose a valid US symbol");
  h.current().clearNotice();assert.equal(h.current().notice,"");
  h.respond(response(409,{error:"Choices changed elsewhere"}));
  assert.equal(await h.current().fetchCurrentPrice("NVDA"),false);
  assert.equal(h.current().error,"Choices changed elsewhere");assert.equal(h.current().notice,"");
  assert.equal(h.current().snapshot,saved);
});

test("stock research sends one explicit symbol, frozen input versions and opt-in news only", async()=>{
  const h=connection();assert.equal(await h.current().researchStock("NVDA"),false);assert.equal(h.requests.length,0);
  const saved={...workspace("stock-journey"),configVersion:23,library:{version:19},choices:{version:11},desk:{settings:{version:13}},research:{version:17},agentMemory:{private:"not part of research request"}};
  h.respond(response(200,saved));await h.current().connect("stock-research-test-key");
  h.respond(response(200,saved));assert.equal(await h.current().researchStock(" nvda "),true);
  const first=h.requests.at(-1),body=JSON.parse(first.options.body);
  assert.equal(first.url,"http://127.0.0.1:8766/research/stock");assert.equal(first.options.method,"PUT");
  assert.equal(first.options.headers.Authorization,"Bearer stock-research-test-key");
  assert.deepEqual(Object.keys(body).sort(),["id","includeNews","symbol","versions"]);
  assert.match(body.id,/^[a-f\d]{8}-[a-f\d]{4}-4[a-f\d]{3}-[89ab][a-f\d]{3}-[a-f\d]{12}$/i);
  assert.equal(body.symbol,"NVDA");assert.equal(body.includeNews,false);
  assert.deepEqual(body.versions,{historyVersion:17,agentVersion:11,settingsVersion:13,libraryVersion:19,configVersion:23});
  assert.equal(first.options.body.includes("private"),false);assert.equal(first.options.body.includes("stock-research-test-key"),false);
  assert.equal(first.options.cache,"no-store");
  h.respond(response(200,saved));assert.equal(await h.current().researchStock(" aapl ",true),true);
  const second=JSON.parse(h.requests.at(-1).options.body);
  assert.equal(second.symbol,"AAPL");assert.equal(second.includeNews,true);assert.notEqual(second.id,body.id);
  assert.deepEqual(second.versions,body.versions);assertProofStorage(h);
});

test("current price fetch is explicit, paired, normalized and carries no invented timestamp or price", async()=>{
  const h=connection();assert.equal(await h.current().fetchCurrentPrice("NVDA"),false);assert.equal(h.requests.length,0);
  const saved=workspace("current-price-book");h.respond(response(200,saved));await h.current().connect("local-price-test-key");
  h.respond(response(200,saved));assert.equal(await h.current().fetchCurrentPrice(" nvda "),true);
  const request=h.requests.at(-1);
  assert.equal(request.url,"http://127.0.0.1:8766/paper/current-price");assert.equal(request.options.method,"PUT");
  assert.deepEqual(JSON.parse(request.options.body),{symbol:"NVDA"});
  assert.equal(request.options.headers.Authorization,"Bearer local-price-test-key");assertProofStorage(h);
});

test("remembering an existing connection sends its slot only and does not ask for the provider key again", async()=>{
  const h=connection();assert.equal(await h.current().rememberConnection("alpaca-history"),false);
  assert.equal(h.requests.length,0);
  const saved=workspace("remember-current-book");h.respond(response(200,saved));await h.current().connect("local-pairing-test-key");
  for(const slot of ["alpaca-history","ai:owl","research:finnhub"]) {
    h.respond(response(200,saved));assert.equal(await h.current().rememberConnection(slot),true);
    const request=h.requests.at(-1);
    assert.equal(request.url,"http://127.0.0.1:8766/connections/remember");assert.equal(request.options.method,"PUT");
    assert.deepEqual(JSON.parse(request.options.body),{slot});
    assert.equal(request.options.headers.Authorization,"Bearer local-pairing-test-key");
  }
  assertProofStorage(h);
});

test("starter ticket is stripped before exchange, consumed once and never persisted", async()=>{
  const ticket="t".repeat(43),key="starter-disposable-local-access-key",saved=workspace("automatic-paper-book");
  const h=connection({hash:"#markets?pair="+ticket,search:"?mode=paper"});
  h.respond(response(200,{accessKey:key}));h.respond(response(200,saved));
  h.current();h.replayEffects();
  assert.deepEqual(h.replacements,[{state:null,title:"",url:"/?mode=paper#markets"}]);
  assert.equal(h.requests.length,0,"URL removal happens before the queued network exchange");
  await drainPolling();
  assert.equal(h.requests.length,2);
  const exchange=h.requests[0],get=h.requests[1];
  assert.equal(exchange.url,"http://127.0.0.1:8766/session/pair");assert.equal(exchange.options.method,"PUT");
  assert.equal(exchange.options.credentials,"include");
  assert.deepEqual(JSON.parse(exchange.options.body),{ticket,browserProof:generatedProof});assert.equal(exchange.options.headers.Authorization,undefined);
  assert.equal(exchange.hash,"#markets");assert.equal(exchange.replacements,1);assert.equal(exchange.options.cache,"no-store");
  assert.equal(get.url,"http://127.0.0.1:8766/workspace");assert.equal(get.options.headers.Authorization,"Bearer "+key);
  assert.equal(get.options.body,undefined);assert.equal(get.hash,"#markets");
  assert.equal(h.current().snapshot,saved);assert.equal(h.current().error,"");assert.equal(h.current().busy,false);
  h.replayEffects();await drainPolling();assert.equal(h.requests.length,2,"Strict effect replay cannot redeem twice");
  assertProofStorage(h);assert.equal(JSON.stringify(h.replacements).includes(ticket),false);
});

test("invalid or rejected automatic pairing cannot mutate the workspace or send a follow-up credential", async()=>{
  for(const answer of [response(401,{accessKey:"must-not-be-used-even-if-present-123"}),response(200,{}),response(200,{accessKey:"short"})]) {
    const h=connection({hash:"#connections?pair="+"t".repeat(43)});
    h.respond(answer);h.current();await drainPolling();
    assert.equal(h.requests.length,1);assert.equal(h.current().snapshot,null);assert.equal(h.current().checkedAt,"");
    assert.equal(h.current().busy,false);assert.match(h.current().error,/Automatic pairing expired/);assertProofStorage(h);
  }
  const h=connection({hash:"#markets?pair="+"t".repeat(43)});
  h.respond(response(200,{accessKey:"rejected-starter-key-123456789012345"}));h.respond(response(401));
  h.current();await drainPolling();
  assert.equal(h.requests.length,2);assert.equal(h.current().snapshot,null);assert.equal(h.current().checkedAt,"");
  assert.match(h.current().error,/Access key was not accepted/);assert.equal(h.current().busy,false);
  h.respond(response(401));await h.current().refresh();assert.equal(h.requests.at(-1).options.headers.Authorization,"Bearer ");
});

test("late starter exchange cannot replace manual pairing or undo an explicit disconnect", async()=>{
  const h=connection({hash:"#markets?pair="+"t".repeat(43)}),older=deferred();
  h.respond(older.promise);h.current();await Promise.resolve();
  assert.equal(h.requests.length,1);
  const saved=workspace("manually-paired-newer-book");h.respond(response(200,saved));
  assert.equal(await h.current().connect("newer-manual-key"),true);
  older.resolve(response(200,{accessKey:"obsolete-starter-access-key-123456789"}));await drainPolling();
  assert.equal(h.requests.length,2);assert.equal(h.current().snapshot,saved);assert.equal(h.current().error,"");
  h.respond(response(200,saved));await h.current().refresh();assert.equal(h.requests.at(-1).options.headers.Authorization,"Bearer newer-manual-key");
  const disconnected=connection({hash:"#markets?pair="+"t".repeat(43)}),pending=deferred();
  disconnected.respond(pending.promise);disconnected.current();await Promise.resolve();disconnected.current().disconnect();
  pending.resolve(response(200,{accessKey:"obsolete-starter-access-key-123456789"}));await drainPolling();
  assert.equal(disconnected.requests.length,1);assert.equal(disconnected.current().snapshot,null);assert.equal(disconnected.current().busy,false);
});

test("reload resumes one protected browser session without persisting a workspace key", async()=>{
  const key="reload-resume-disposable-key-123456789",saved=workspace("reopened-paper-book");
  const h=connection({hash:"#markets"});
  h.respond(response(200,{accessKey:key}));h.respond(response(200,saved));
  h.current();h.replayEffects();await drainPolling();
  assert.equal(h.requests.length,2);
  const resume=h.requests[0],get=h.requests[1];
  assert.equal(resume.url,"http://127.0.0.1:8766/session/resume");assert.equal(resume.options.method,"PUT");
  assert.equal(resume.options.credentials,"include");assert.equal(resume.options.cache,"no-store");
  assert.deepEqual(JSON.parse(resume.options.body),{browserProof:generatedProof});assert.equal(resume.options.headers.Authorization,undefined);
  assert.equal(get.options.headers.Authorization,"Bearer "+key);
  assert.equal(get.options.credentials,undefined,"The cookie is restricted to session endpoints; ordinary requests still require the in-memory bearer key");
  assert.equal(h.current().snapshot,saved);assert.equal(h.current().error,"");assert.equal(h.current().notice,"");assert.equal(h.current().busy,false);
  h.replayEffects();await drainPolling();assert.equal(h.requests.length,2);assertProofStorage(h);
  h.unmount();
  const remounted=connection({hash:"#markets",storage:h.storage});
  remounted.respond(response(200,{accessKey:key}));remounted.respond(response(200,saved));
  remounted.current();await drainPolling();assert.equal(remounted.current().snapshot,saved);
  assert.equal(remounted.randomCalls,0,"A reload reuses its origin-specific proof without generating a replacement");
  assert.equal(remounted.requests[0].url,"http://127.0.0.1:8766/session/resume");assertProofStorage(remounted);
});

test("a new browser and an unavailable preview bridge stay quietly unpaired", async()=>{
  for(const answer of [()=>({status:204,ok:true,json(){throw new Error("204 has no JSON body");}}),()=>Promise.reject(new TypeError("offline"))]) {
    const h=connection({hash:"#universe"});h.respond(answer());h.current();h.replayEffects();await drainPolling();
    assert.equal(h.requests.length,1);assert.match(h.requests[0].url,/\/session\/resume$/);
    assert.equal(h.current().snapshot,null);assert.equal(h.current().error,"");assert.equal(h.current().notice,"");assert.equal(h.current().busy,false);
    assertProofStorage(h);
  }
});

test("malformed or rejected resume cannot send an unvalidated key or fabricate a connection", async()=>{
  for(const answer of [response(401,{accessKey:"rejected-resume-key-123456789012345"}),response(200,{accessKey:"short"}),response(200,{accessKey:42}),response(200,{})]) {
    const h=connection({hash:"#connections"});h.respond(answer);h.current();await drainPolling();
    assert.equal(h.requests.length,1);assert.equal(h.current().snapshot,null);assert.equal(h.current().busy,false);
    assert.equal(h.current().error,"");assert.match(h.current().notice,/browser session could not be restored/);assertProofStorage(h);
  }
});

test("manual pairing establishes a revocable browser session with its server epoch only", async()=>{
  const h=connection({controlSession:true}),saved={...workspace("manual-session-book"),browserSessionEpoch:9};
  h.respond(response(200,saved));h.sessionRespond(response(204));
  assert.equal(await h.current().connect("  manually-paired-key-123456789012345  "),true);
  assert.equal(h.current().snapshot,saved);assert.equal(h.current().error,"");assert.equal(h.current().notice,"");
  const establish=h.sessionRequests.at(-1);
  assert.equal(establish.url,"http://127.0.0.1:8766/session/connect");assert.equal(establish.options.method,"PUT");assert.equal(establish.options.credentials,"include");
  assert.equal(establish.options.headers.Authorization,"Bearer manually-paired-key-123456789012345");
  assert.deepEqual(JSON.parse(establish.options.body),{epoch:9,browserProof:generatedProof});assert.equal(establish.options.cache,"no-store");
  assertProofStorage(h);
});

test("cookie establishment failure retains a usable manual connection and explains the reload limit", async()=>{
  for(const answer of [()=>response(409),()=>Promise.reject(new TypeError("offline"))]) {
    const h=connection({controlSession:true}),saved=workspace("cookie-error-book");
    h.respond(response(200,saved));h.sessionRespond(answer());
    assert.equal(await h.current().connect("cookie-error-test-key"),true);
    assert.equal(h.current().snapshot,saved);assert.equal(h.current().error,"");assert.equal(h.current().busy,false);
    assert.match(h.current().notice,/Workspace connected.*browser session could not be remembered/);
    h.respond(response(200,saved));assert.equal(await h.current().refresh(),true);
    assert.equal(h.requests.at(-1).options.headers.Authorization,"Bearer cookie-error-test-key");
  }
  for(const epoch of [undefined,-1,1.5,"0",Number.MAX_SAFE_INTEGER+1]) {
    const h=connection(),saved={...workspace("older-bridge-book"),browserSessionEpoch:epoch};
    h.respond(response(200,saved));assert.equal(await h.current().connect("older-bridge-test-key"),true);
    assert.equal(h.sessionRequests.length,0,"Older or malformed bridges cannot receive an unscoped session-creation request");
    assert.match(h.current().notice,/latest bridge version/);assert.equal(h.current().snapshot,saved);
  }
});

test("failed disconnect retains the current connection until revocation succeeds", async()=>{
  const h=connection({controlSession:true}),saved=workspace("logout-retry-book");
  h.respond(response(200,saved));h.sessionRespond(response(204));await h.current().connect("logout-retry-test-key");
  const checkedAt=h.current().checkedAt;
  h.sessionRespond(Promise.reject(new TypeError("offline")));
  assert.equal(await h.current().disconnect(),false);
  assert.equal(h.current().snapshot,saved);assert.equal(h.current().checkedAt,checkedAt);assert.equal(h.current().busy,false);
  assert.equal(h.storage.get(proofKey),generatedProof,"Failed revocation retains the browser proof for an honest retry");
  assert.match(h.current().notice,/Could not end browser session; retry Disconnect/);assert.equal(h.current().error,"");
  h.respond(response(200,saved));assert.equal(await h.current().refresh(),true);
  assert.equal(h.requests.at(-1).options.headers.Authorization,"Bearer logout-retry-test-key");
  h.sessionRespond(response(204));assert.equal(await h.current().disconnect(),true);
  assert.equal(h.current().snapshot,null);assert.equal(h.current().checkedAt,"");assert.equal(h.current().busy,false);assert.equal(h.current().notice,"");
  assert.equal(h.storage.has(proofKey),false,"The origin proof is removed only after server revocation succeeds");
  const end=h.sessionRequests.at(-1);
  assert.equal(end.url,"http://127.0.0.1:8766/session/end");assert.equal(end.options.credentials,"include");assert.equal(end.options.method,"PUT");
  assert.deepEqual(JSON.parse(end.options.body),{});assert.equal(end.options.headers.Authorization,undefined);assertProofStorage(h);
});

test("disconnect revokes once, blocks manual reconnect while ending and ignores older resume results", async()=>{
  const h=connection({hash:"#markets",controlSession:true}),resume=deferred(),end=deferred();
  h.respond(resume.promise);h.current();await Promise.resolve();
  h.sessionRespond(end.promise);const logout=h.current().disconnect();
  assert.equal(await h.current().disconnect(),false);assert.equal(await h.current().connect("not-permitted-during-logout"),false);
  assert.equal(await h.current().refresh(),false,"An ending browser session cannot start a new authenticated request");
  assert.equal(h.sessionRequests.filter(r=>r.url.endsWith("/session/end")).length,1);
  assert.equal(h.current().busy,true);
  resume.resolve(response(200,{accessKey:"obsolete-resume-key-123456789012345"}));await drainPolling();
  assert.equal(h.requests.length,1);assert.equal(h.current().snapshot,null);assert.equal(h.current().busy,true);
  end.resolve(response(204));assert.equal(await logout,true);assert.equal(h.current().snapshot,null);assert.equal(h.current().busy,false);
});

test("late resume and cookie-establishment results cannot replace a newer manual pairing or revive logout", async()=>{
  const h=connection({hash:"#markets",controlSession:true}),resume=deferred();
  h.respond(resume.promise);h.current();await Promise.resolve();
  const saved=workspace("newer-manual-book");h.respond(response(200,saved));h.sessionRespond(response(204));
  assert.equal(await h.current().connect("newer-manual-session-test-key"),true);
  resume.resolve(response(200,{accessKey:"obsolete-resume-key-123456789012345"}));await drainPolling();
  assert.equal(h.requests.length,2);assert.equal(h.current().snapshot,saved);assert.equal(h.current().notice,"");
  const pending=deferred();h.respond(response(200,saved));h.sessionRespond(pending.promise);
  const connecting=h.current().connect("inflight-cookie-session-test-key");await drainPolling();
  const establish=h.sessionRequests.at(-1);assert.deepEqual(JSON.parse(establish.options.body),{epoch:0,browserProof:generatedProof});
  h.sessionRespond(response(204));assert.equal(await h.current().disconnect(),true);
  pending.resolve(response(204));assert.equal(await connecting,false);assert.equal(h.current().snapshot,null);assert.equal(h.current().busy,false);
  assert.equal(h.current().notice,"");assert.equal(h.current().error,"");assertProofStorage(h);
});

test("origin-specific proof uses secure randomness, repairs invalid storage and reuses a valid value", async()=>{
  for(const previous of ["short","a".repeat(42),"+".repeat(43),"a".repeat(44)," ".repeat(43)]) {
    const h=connection({hash:"#markets",storage:new Map([[proofKey,previous]])});
    h.respond(response(204));h.current();await drainPolling();
    assert.equal(h.randomCalls,1);assert.equal(h.storage.get(proofKey),generatedProof);
    assert.deepEqual(JSON.parse(h.requests[0].options.body),{browserProof:generatedProof});assertProofStorage(h);
  }
  const existing="e".repeat(43),h=connection({hash:"#markets",storage:new Map([[proofKey,existing]])});
  h.respond(response(204));h.current();await drainPolling();
  assert.equal(h.randomCalls,0);assert.equal(h.storage.get(proofKey),existing);
  assert.deepEqual(JSON.parse(h.requests[0].options.body),{browserProof:existing});assertProofStorage(h);
});

test("blocked proof storage or unavailable secure randomness skips resume without breaking preview", async()=>{
  for(const options of [{storageBlocked:true},{storageWriteBlocked:true},{cryptoUnavailable:true}]) {
    const h=connection({hash:"#universe",...options});h.current();h.replayEffects();await drainPolling();
    assert.equal(h.allRequests.length,0);assert.equal(h.current().snapshot,null);assert.equal(h.current().busy,false);
    assert.equal(h.current().error,"");assert.equal(h.current().notice,"");assert.equal(h.storage.size,0);
  }
});

test("manual and starter pairing still work without proof storage but do not claim reload restoration", async()=>{
  for(const options of [{storageBlocked:true},{storageWriteBlocked:true},{cryptoUnavailable:true}]) {
    const saved=workspace("storage-unavailable-paper-book"),manual=connection({controlSession:true,...options});
    manual.respond(response(200,saved));assert.equal(await manual.current().connect("storage-unavailable-manual-test-key"),true);
    assert.equal(manual.current().snapshot,saved);assert.equal(manual.sessionRequests.length,0);
    assert.match(manual.current().notice,/Browser storage is unavailable.*reloading will require pairing again/);assert.equal(manual.current().error,"");
    const ticket="t".repeat(43),starter=connection({hash:"#markets?pair="+ticket,...options});
    starter.respond(response(200,{accessKey:"storage-unavailable-starter-key-123456"}));starter.respond(response(200,saved));
    starter.current();await drainPolling();
    assert.deepEqual(JSON.parse(starter.requests[0].options.body),{ticket});
    assert.equal(starter.current().snapshot,saved);assert.equal(starter.current().error,"");
    assert.match(starter.current().notice,/Browser storage is unavailable.*reloading will require pairing again/);
    assert.equal(starter.storage.size,0);assert.equal(manual.storage.size,0);
  }
});
