const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");

// Execute the shipped native form handlers with persistent hooks; no browser or provider calls.
function settings() {
  const slots=[],calls=[];let cursor=0;
  const react={
    useState(initial) {const i=cursor++;if(!(i in slots))slots[i]=initial;return [slots[i],value=>{slots[i]=value;}];},
    useRef(initial) {const i=cursor++;return slots[i]??={current:initial};},
  };
  const jsx=(type,props,key)=>({type,props,key}),feedback=()=>null;
  const source=fs.readFileSync(path.join(__dirname,"../components/cosmos/StrategySettings.tsx"),"utf8");
  const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const loaded={exports:{}};
  new Function("exports","module","require","FormData",code)(loaded.exports,loaded,id=>{
    if(id==="react")return react;
    if(id==="react/jsx-runtime")return {jsx,jsxs:jsx};
    if(id==="./OrbitControls")return {InstrumentRing:()=>null,MarketOrbit:()=>null};
    if(id==="./Art")return {Icon:()=>null};
    if(id==="./ResearchHistoryFit") {
      const helper={exports:{}};
      const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,"../components/cosmos/ResearchHistoryFit.ts"),"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021}}).outputText;
      new Function("exports","module",code)(helper.exports,helper);return helper.exports;
    }
    assert.equal(id,"./PaperConnection");return {PaperFeedback:feedback};
  },class {constructor(form){this.form=form;}get(name){return this.form[name];}});
  const c={busy:false,error:"",snapshot:{library:{version:1,timeframe:"daily",supportedTimeframes:["daily","weekly","monthly"]}},saveTimeframe:async value=>{calls.push(value);return true;}};
  function* walk(node){if(Array.isArray(node)){for(const child of node)yield* walk(child);}else if(node?.props){yield node;yield* walk(node.props.children);}}
  function render(compact=false){cursor=0;return [...walk(loaded.exports.ResearchTimeframeSettings({connection:c,compact}))];}
  const submit=(value,controls=render())=>controls.find(n=>n.type==="form").props.onSubmit({preventDefault(){},currentTarget:{timeframe:value}});
  return {c,calls,render,submit,feedback};
}

test("saved timeframe form respects pairing, capabilities, errors and pending saves",async()=>{
  const h=settings();
  h.c.snapshot=null;
  const unpaired=h.render();
  assert.equal(unpaired.filter(n=>n.type==="input").length,3,"Supported choices stay discoverable before pairing");
  assert.ok(unpaired.filter(n=>n.type==="input").every(n=>!n.props.disabled));
  assert.equal(unpaired.find(n=>n.type==="input" && n.props.value==="daily").props.checked,true);
  unpaired.find(n=>n.type==="input" && n.props.value==="weekly").props.onChange();
  assert.equal(h.render().find(n=>n.type==="input" && n.props.value==="weekly").props.checked,true,"Unpaired visitors can explore the dial without saving");
  assert.ok(unpaired.some(n=>n.type==="a" && n.props.href==="#connections"));
  await h.submit("weekly",unpaired);assert.deepEqual(h.calls,[],"An unpaired form cannot save settings");
  h.c.snapshot={library:{version:1,timeframe:"daily",supportedTimeframes:["daily","weekly"]}};
  let controls=h.render();assert.equal(controls.find(n=>n.type==="input" && n.props.value==="daily").props.checked,true);
  assert.equal(controls.find(n=>n.type==="input" && n.props.value==="monthly").props.disabled,true);
  await h.submit("daily");await h.submit("monthly");await h.submit("hourly");assert.deepEqual(h.calls,[]);
  h.c.busy=true;await h.submit("weekly");assert.equal(h.render().find(n=>n.type==="input").props.disabled,true);
  h.c.busy=false;h.c.error="Refresh the workspace.";await h.submit("weekly");assert.deepEqual(h.calls,[]);
  h.c.error="";let resolve;
  h.c.saveTimeframe=value=>{h.calls.push(value);return new Promise(yes=>{resolve=yes;});};
  controls=h.render();const pending=h.submit("weekly",controls);await h.submit("weekly",controls);
  assert.deepEqual(h.calls,["weekly"],"Same-render duplicate submit makes only one versioned save");
  resolve(true);await pending;
  h.c.snapshot.library={version:2,timeframe:"weekly",supportedTimeframes:["daily","weekly","monthly"]};
  controls=h.render();assert.equal(controls.find(n=>n.type==="form").key,2);
  assert.equal(controls.find(n=>n.type==="input" && n.props.value==="weekly").props.checked,true,"Fresh snapshot is the saved selection authority");
  assert.match(controls.find(n=>n.type===h.feedback).props.message,/Weekly timeframe saved/);
  controls.find(n=>n.type==="input" && n.props.value==="daily").props.onChange();
  assert.equal(h.render().find(n=>n.type===h.feedback).props.message,"");
  assert.match(JSON.stringify(controls.map(n=>n.props.children)),/400 daily inputs/);
});

test("chart instrument uses the same explicit save and backend capability guards",async()=>{
  const h=settings();let controls=h.render(true);
  assert.ok(controls.some(n=>n.props.className==="timeframe-instrument timeframe-inline"));
  assert.equal(controls.some(n=>n.props.className==="timeframe-orrery"),false,"Chart does not render the large dial");
  assert.equal(controls.some(n=>n.props.className==="timeframe-readout"),false,"Chart does not repeat the strategy introduction");
  assert.equal(controls.some(n=>typeof n.type==="function" && n.type.name==="MarketOrbit"),false,"Chart does not repeat market exploration");
  assert.equal(controls.filter(n=>n.type==="input" && n.props.type==="radio").length,3);
  assert.ok(controls.some(n=>n.type==="legend"));
  controls.find(n=>n.type==="input" && n.props.value==="weekly").props.onChange();
  controls=h.render(true);
  assert.deepEqual(h.calls,[],"Chart controls are drafts until saved");
  await h.submit("weekly",controls);assert.deepEqual(h.calls,["weekly"]);
  h.c.snapshot.library={version:2,timeframe:"weekly",supportedTimeframes:["daily","weekly","monthly"]};
  controls=h.render(true);
  assert.equal(controls.find(n=>n.type==="input" && n.props.value==="weekly").props.checked,true);
  assert.match(JSON.stringify(controls.map(n=>n.props.children)),/Weekly saved for chart and agents/);
  controls.find(n=>n.type==="input" && n.props.value==="monthly").props.onChange();
  await h.submit("monthly",h.render(true));assert.deepEqual(h.calls,["weekly","monthly"]);
  await h.submit("minute",h.render(true));assert.deepEqual(h.calls,["weekly","monthly"]);
  assert.match(JSON.stringify(controls.map(n=>n.props.children)),/Minute and hourly charts are not available yet/);
});

test("unavailable cadence moons explain availability without changing a draft or saving",()=>{
  const h=settings();
  let controls=h.render();
  controls.find(n=>n.type==="input" && n.props.value==="monthly").props.onChange();
  controls=h.render();
  controls.find(n=>n.type==="button" && n.props["aria-label"]==="Minute availability").props.onClick();
  controls=h.render();
  assert.equal(controls.find(n=>n.type==="input" && n.props.value==="monthly").props.checked,true);
  assert.ok(controls.some(n=>n.props.role==="status" && n.props.className==="context-note timeframe-availability"));
  assert.deepEqual(h.calls,[],"Exploring a capability cannot configure an unsupported timeframe");
  controls.find(n=>n.type==="input" && n.props.value==="daily").props.onChange();
  assert.equal(h.render().some(n=>n.props.className==="context-note timeframe-availability"),false);
});

test("central rotary control wraps supported periods, works by keyboard and never saves on exploration",()=>{
  const h=settings();h.c.snapshot=null;
  const dial=()=>h.render().find(n=>n.props.className==="timeframe-core");
  const selected=()=>h.render().find(n=>n.type==="input" && n.props.checked).props.value;
  dial().props.onClick();assert.equal(selected(),"weekly");
  dial().props.onClick();assert.equal(selected(),"monthly");
  dial().props.onClick();assert.equal(selected(),"daily");
  function key(value){let prevented=false;dial().props.onKeyDown({key:value,preventDefault(){prevented=true;}});return prevented;}
  assert.equal(key("ArrowLeft"),true);assert.equal(selected(),"monthly");
  key("Home");assert.equal(selected(),"daily");key("End");assert.equal(selected(),"monthly");
  assert.equal(key("Tab"),false);
  assert.deepEqual(h.calls,[],"Rotating an unpaired dial has no server side effect");
  h.c.snapshot={library:{version:5,timeframe:"daily",supportedTimeframes:["daily","monthly"]}};
  key("ArrowRight");assert.equal(selected(),"monthly","The dial skips unsupported weekly periods");
  h.c.busy=true;assert.equal(dial().props.disabled,true);dial().props.onClick();assert.equal(selected(),"monthly");
  h.c.busy=false;h.c.error="Refresh first";dial().props.onClick();assert.equal(selected(),"monthly");
  h.c.error="";h.c.snapshot.library={version:6,timeframe:"daily",supportedTimeframes:["daily"]};
  assert.equal(dial().props.disabled,true);assert.deepEqual(h.calls,[]);
});

test("the orbital choice is a draft until explicit save and resets on a new workspace version",async()=>{
  const h=settings();let controls=h.render();
  controls.find(n=>n.type==="input" && n.props.value==="monthly").props.onChange();
  controls=h.render();
  assert.equal(controls.find(n=>n.type==="input" && n.props.value==="monthly").props.checked,true);
  assert.deepEqual(h.calls,[],"Exploring a timeframe does not save or request research");
  assert.match(JSON.stringify(controls.map(n=>n.props.children)),/Monthly draft/);
  h.c.saveTimeframe=async value=>{h.calls.push(value);return false;};
  await h.submit("monthly",controls);
  assert.equal(h.render().find(n=>n.type==="input" && n.props.value==="monthly").props.checked,true,"Failed saves keep the draft");
  assert.equal(h.render().find(n=>n.type===h.feedback).props.message,"");
  h.c.snapshot.library={...h.c.snapshot.library,version:2,timeframe:"weekly"};
  controls=h.render();
  assert.equal(controls.find(n=>n.type==="input" && n.props.value==="weekly").props.checked,true,"A fresh version cannot inherit an older draft");
});

test("a draft shows exact per-stock history fit before saving without retuning the user's rules",async()=>{
  const h=settings();
  h.c.snapshot.library={version:1,timeframe:"daily",selected:["trend"],supportedTimeframes:["daily","weekly","monthly"],parameters:{trend:{fast:50,slow:200}}};
  h.c.snapshot.research={windows:[{symbol:"NVDA",count:330,barCounts:{daily:330,weekly:65,monthly:14}},{symbol:"AAPL",count:120,barCounts:{daily:120,weekly:23,monthly:5}}]};
  const copy=()=>JSON.stringify(h.render().filter(n=>n.props.className==="timeframe-history-fit").map(n=>n.props.children));
  let controls=h.render();assert.match(copy(),/330 completed daily bars/);assert.match(copy(),/80 more needed/);
  controls.find(n=>n.type==="input" && n.props.value==="weekly").props.onChange();controls=h.render();
  assert.match(copy(),/Weekly.*history fit/);assert.match(copy(),/65 completed weekly bars/);assert.match(copy(),/135 more needed/);assert.match(copy(),/177 more needed/);
  assert.deepEqual(h.calls,[]);assert.equal(h.c.snapshot.library.timeframe,"daily");assert.equal(h.c.snapshot.library.parameters.trend.slow,200);
  assert.equal(controls.find(n=>n.type==="button" && !n.props.type).props.disabled,false,"An informed user can still save a chart timeframe");
  const fitIndex=controls.findIndex(n=>n.props.className==="timeframe-history-fit"),saveIndex=controls.findIndex(n=>n.props.className==="timeframe-save");assert.ok(fitIndex<saveIndex,"History fit is visible before Save");
  await h.submit("weekly",controls);assert.deepEqual(h.calls,["weekly"]);
});

test("compact chart draft distinguishes monthly history from daily input count and preserves custom lookbacks",()=>{
  const h=settings();h.c.snapshot.library={version:1,timeframe:"daily",selected:["mean_reversion"],parameters:{mean_reversion:{lookback:10}},supportedTimeframes:["daily","weekly","monthly"]};
  h.c.snapshot.research={windows:[{symbol:"NVDA",count:330,barCounts:{daily:330,weekly:65,monthly:14}}]};
  h.render(true).find(n=>n.type==="input"&&n.props.value==="monthly").props.onChange();
  let controls=h.render(true);let fit=JSON.stringify(controls.find(n=>n.props.className==="timeframe-history-fit").props.children);
  assert.match(fit,/14 completed monthly bars/);assert.match(fit,/needs 10/);assert.match(fit,/Enough bars for this lookback/);assert.doesNotMatch(fit,/330 completed monthly/);
  delete h.c.snapshot.research.windows[0].barCounts;
  controls=h.render(true);fit=JSON.stringify(controls.find(n=>n.props.className==="timeframe-history-fit").props.children);
  assert.match(fit,/Completed bar count unavailable/);assert.doesNotMatch(fit,/Enough bars/);assert.deepEqual(h.calls,[]);
});
