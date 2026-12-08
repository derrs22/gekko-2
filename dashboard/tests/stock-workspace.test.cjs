const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");
const evidence=require("./research-evidence-fixture.cjs");
const now=Date.parse("2026-10-17T15:00:00Z");
const at=offset=>new Date(now+offset).toISOString();
const fixture=()=>({workspace:"fictional",configVersion:1,choices:{version:1,agents:{gekko:"python",hawk:"python",owl:"python",beaver:"python",octopus:"python"}},library:{version:1,timeframe:"daily",selected:["trend"]},historySource:{configured:true,freePlanConfirmed:true},desk:{settings:{version:1},quotes:[]},research:{version:1,windows:[{symbol:"NVDA",source:"fictional IEX",count:200}],runs:[]}});
function* nodes(node) {if(Array.isArray(node)){for(const child of node)yield* nodes(child);}else if(node?.props){yield node;yield* nodes(node.props.children);}}
function text(node) {return Array.isArray(node)?node.map(text).join(" "):node?.props?text(node.props.children):typeof node==="string"||typeof node==="number"?String(node):"";}
function harness() {
  const slots=[],calls=[],charts=[];let cursor=0;
  const jsx=(type,props)=>({type,props});
  const react={useState(initial){const i=cursor++;if(!(i in slots))slots[i]=initial;return [slots[i],value=>{slots[i]=typeof value==="function"?value(slots[i]):value;}];},useRef(initial){const i=cursor++;return slots[i]??={current:initial};},useEffect(){cursor++;}};
  const source=fs.readFileSync(path.join(__dirname,"../components/cosmos/StockResearchWorkspace.tsx"),"utf8");
  const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const loaded={exports:{}};
  new Function("exports","module","require",code)(loaded.exports,loaded,id=>{
    if(id==="react")return react;
    if(id==="react/jsx-runtime")return {jsx,jsxs:jsx};
    if(id==="./PaperConnection")return {usePaperClock:()=>now};
    if(id==="./ResearchEvidence")return evidence;
    if(id==="./ResearchAssumptions")return {ResearchAssumptions:()=>null};
    if(id==="./data")return {AGENTS:["gekko","hawk","owl","beaver","octopus"].map(id=>({id,name:id[0].toUpperCase()+id.slice(1)}))};
    if(id==="./ResearchHistoryFit") {
      const helper={exports:{}};
      const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,"../components/cosmos/ResearchHistoryFit.ts"),"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021}}).outputText;
      new Function("exports","module",code)(helper.exports,helper);return helper.exports;
    }
    assert.equal(id,"./stock-research-workspace.css");return {};
  });
  const c={snapshot:fixture(),busy:false,error:"",refresh:async()=>{calls.push(["refresh"]);return true;},researchStock:async symbol=>{calls.push(["research",symbol]);return true;},fetchCurrentPrice:async symbol=>{calls.push(["price",symbol]);return true;}};
  const props={connection:c,renderChart:symbol=>{charts.push(symbol);return jsx("div",{"data-chart":symbol});},openDesk:symbol=>calls.push(["desk",symbol]),openSetup:()=>calls.push(["setup"]),openResearch:()=>calls.push(["details"])};
  const render=()=>{cursor=0;return loaded.exports.StockResearchWorkspace(props);};
  const find=(tree,kind,match)=>[...nodes(tree)].find(node=>node.type===kind&&match(node));
  const button=(tree,label)=>find(tree,"button",node=>text(node).replace(/\s+/g," ").trim()===label);
  const submit=tree=>find(tree,"form",()=>true).props.onSubmit({preventDefault(){}});
  const input=(tree,value)=>find(tree,"input",node=>node.props.id==="stock-research-symbol").props.onChange({target:{value}});
  return {c,props,calls,charts,render,find,button,submit,input};
}
function recordedRun(symbol="NVDA") {return {id:"fictional-run",at:at(-1000),expiresAt:at(600000),historyVersion:1,agentVersion:1,settingsVersion:1,libraryVersion:1,configVersion:1,stages:[{agent:"hawk",status:"complete",summary:"Checked the saved watchlist."},{agent:"beaver",status:"complete",summary:"Applied saved risk limits."}],candidates:[{id:"candidate",symbol,strategyId:"trend",source:"fictional IEX",status:"ready",explanation:`${symbol} fictional technical evidence`,reason:"Within saved limits",plannedLoss:"2",quantity:"1",referencePrice:"132.75",stopPrice:"130.75"}],indicatorEvidence:[],promoted:[]};}

test("stock workspace opens without provider or model calls and normalizes an explicit research request",async()=>{
  const h=harness();let tree=h.render();
  assert.deepEqual(h.calls,[]);assert.deepEqual(h.charts,["NVDA"]);
  h.input(tree," aapl ");tree=h.render();
  assert.equal(h.button(tree,"Research AAPL").props.disabled,false);
  await h.submit(tree);await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(h.calls,[["research","AAPL"]]);assert.match(text(h.render()),/Checks recorded for AAPL/);
  assert.ok([...nodes(tree)].some(node=>node.props["data-chart"]==="AAPL"));
  assert.match(text(tree),/Python checks work without an AI key/);
});

test("one research action cannot duplicate pending requests and a failed action can be retried",async()=>{
  const h=harness();let resolve;
  h.c.researchStock=symbol=>{h.calls.push(["research",symbol]);return new Promise(done=>{resolve=done;});};
  const tree=h.render();h.submit(tree);h.submit(tree);
  assert.deepEqual(h.calls,[["research","NVDA"]]);assert.equal(h.button(h.render(),"Researching NVDA…").props.disabled,true);
  resolve(false);await new Promise(done=>setImmediate(done));
  assert.match(text(h.render()),/Could not finish NVDA research/);
  h.c.error="Provider unavailable";h.c.researchStock=async symbol=>{h.calls.push(["research",symbol]);return true;};
  h.submit(h.render());await new Promise(done=>setImmediate(done));
  assert.equal(h.calls.length,2,"A past operation error must not permanently lock retries");
  assert.ok([...nodes(h.render())].some(node=>node.props.role==="alert"));
});

test("setup blockers give one useful next action instead of saving hidden defaults",()=>{
  const h=harness();h.c.snapshot=null;let tree=h.render();
  assert.match(text(tree),/Connect your local workspace/);assert.equal(h.button(tree,"Research a stock").props.disabled,true);
  h.c.snapshot=fixture();h.c.snapshot.desk.settings.version=0;
  assert.match(text(h.render()),/Set your practice balance & limits/);
  h.c.snapshot=fixture();h.c.snapshot.library.selected=[];
  assert.match(text(h.render()),/Choose a technique/);
  h.c.snapshot=fixture();h.c.snapshot.historySource.configured=false;h.c.snapshot.research.windows=[];
  h.input(h.render(),"nvda");tree=h.render();assert.match(text(tree),/Connect chart data/);assert.equal(h.button(tree,"Research NVDA").props.disabled,true);
  h.c.snapshot.historySource.configured=true;h.input(tree,"NVDA/USD");tree=h.render();assert.equal(h.button(tree,"Research a stock").props.disabled,true);
  h.submit(tree);assert.deepEqual(h.calls,[]);
});

test("findings stay attached to the chosen stock and outdated or unfinished AI checks cannot offer a proposal",()=>{
  const h=harness();h.c.snapshot.research.runs=[recordedRun("AAPL")];let tree=h.render();
  assert.match(text(tree),/Start with Research\s+NVDA/);assert.doesNotMatch(text(tree),/AAPL fictional technical evidence/);
  h.c.snapshot.research.runs=[recordedRun()];tree=h.render();
  assert.match(text(tree),/NVDA fictional technical evidence/);assert.ok(h.button(tree,"Review Momentum draft"));
  h.c.snapshot.research.runs[0].expiresAt=at(0);tree=h.render();assert.match(text(tree),/expired or their inputs changed/);assert.equal(h.button(tree,"Review Momentum draft"),undefined);
  h.c.snapshot.research.runs=[recordedRun()];h.c.snapshot.research.runs[0].stages[0].status="awaiting_llm";tree=h.render();assert.match(text(tree),/explanation still needs your consent/);assert.equal(h.button(tree,"Review Momentum draft"),undefined);
  h.c.snapshot.research.runs=[recordedRun()];h.c.error="Cannot reach bridge";tree=h.render();assert.equal(h.button(tree,"Review Momentum draft"),undefined);
});

test("latest-trade source times, news recall and reviewed memory remain explicit without claiming self-learning",async()=>{
  const h=harness();h.c.snapshot.desk.quotes=[{symbol:"NVDA",price:"132.75",provider:"Alpaca IEX",effectiveAt:at(-6*60000)}];
  h.c.snapshot.researchTools={selected:"openbb",ready:true,items:[{symbol:"AAPL",provider:"openbb",fetchedAt:at(-1000),articles:[{title:"Other stock story",url:"https://example.com/other",publishedAt:at(-2000)}]},{symbol:"NVDA",provider:"finnhub",fetchedAt:at(-1000),articles:[{title:"Relevant fixture story",url:"https://example.com/nvda",publishedAt:at(-2000)}]}]};
  h.c.snapshot.agentMemory={profile:{goal:"Practise patiently",horizon:"Long term"},agents:{gekko:{items:[{id:"approved",text:"Keep explanations short",status:"approved"},{id:"pending",text:"Unreviewed advice",status:"pending"}]}}};
  let tree=h.render();assert.match(text(tree),/Too old for a proposal/);assert.match(text(tree),/Alpaca IEX/);assert.match(text(tree),/Other source · not used by Owl/);assert.match(text(tree),/Relevant fixture story/);assert.doesNotMatch(text(tree),/Other stock story/);
  assert.match(text(tree),/Keep explanations short/);assert.doesNotMatch(text(tree),/Unreviewed advice/);assert.match(text(tree),/does not identify which notes were used/);
  const story=[...nodes(tree)].find(node=>node.type==="a"&&node.props.href==="https://example.com/nvda");assert.equal(story.props.rel,"noopener noreferrer");
  await h.button(tree,"Refresh price").props.onClick();await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls,[["price","NVDA"]]);
  h.c.snapshot.desk.quotes[0].effectiveAt=at(-1000);tree=h.render();assert.match(text(tree),/Within 5 minutes/);
  h.c.snapshot.desk.quotes[0].effectiveAt=at(1000);assert.match(text(h.render()),/Too old for a proposal/);
});

test("news retrieval is off by default and consent is scoped to stock and selected source",async()=>{
  const h=harness();h.c.snapshot.researchTools={selected:"openbb",ready:true,revision:"one",items:[]};
  h.c.researchStock=async (symbol,includeNews)=>{h.calls.push([symbol,includeNews]);return true;};
  const checkbox=tree=>h.find(tree,"input",node=>node.props.type==="checkbox");
  let tree=h.render();assert.equal(checkbox(tree).props.checked,false);
  h.submit(tree);await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls,[["NVDA",false]]);
  checkbox(h.render()).props.onChange({target:{checked:true}});tree=h.render();assert.equal(checkbox(tree).props.checked,true);
  h.submit(tree);await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls.at(-1),["NVDA",true]);
  h.c.snapshot.researchTools.selected="finnhub";tree=h.render();assert.equal(checkbox(tree).props.checked,false);
  checkbox(tree).props.onChange({target:{checked:true}});h.input(h.render(),"AAPL");tree=h.render();assert.equal(checkbox(tree).props.checked,false);
  h.c.snapshot.researchTools.ready=false;assert.equal(checkbox(h.render()).props.disabled,true);
});

test("first technique selection saves only an explicit preset and prevents duplicate pending choices",async()=>{
  const h=harness();h.c.snapshot.library.selected=[];
  let resolve;
  h.c.saveStrategies=selected=>{h.calls.push(["strategies",selected]);return new Promise(done=>{resolve=done;});};
  const choice=(tree,name)=>h.find(tree,"button",node=>node.props["aria-label"]===`Use ${name}`);
  let tree=h.render();const saved=JSON.stringify(h.c.snapshot);
  assert.deepEqual(h.calls,[]);assert.equal([...nodes(tree)].filter(node=>node.type==="button"&&node.props["aria-label"]?.startsWith("Use ")).length,4);
  choice(tree,"Momentum").props.onClick();choice(tree,"Breakout").props.onClick();
  assert.deepEqual(h.calls,[["strategies",["trend"]]]);assert.equal(JSON.stringify(h.c.snapshot),saved,"Choosing a preset must not mutate risk limits or unrelated preferences");
  tree=h.render();assert.equal(choice(tree,"Momentum").props.disabled,true);
  resolve(true);await new Promise(done=>setImmediate(done));h.c.snapshot.library.selected=["trend"];tree=h.render();
  assert.match(text(tree),/Selected: Momentum/);assert.equal(choice(tree,"Momentum"),undefined);assert.equal(h.button(tree,"Research NVDA").props.disabled,false);
  for(const [name,id] of [["Mean reversion","mean_reversion"],["Breakout","breakout"],["Relative strength","rotation"]]) {
    const other=harness();other.c.snapshot.library.selected=[];other.c.saveStrategies=async selected=>{other.calls.push(selected);return true;};
    choice(other.render(),name).props.onClick();await new Promise(done=>setImmediate(done));assert.deepEqual(other.calls,[[id]]);
  }
});

test("recoverable notices offer recovery without disabling research or first-technique controls",async()=>{
  const h=harness();h.c.notice="An earlier news request failed";h.c.clearNotice=()=>{h.calls.push(["dismiss"]);h.c.notice="";};
  let tree=h.render();assert.match(text(tree),/An earlier news request failed/);assert.match(text(tree),/other controls remain available/);assert.equal(h.button(tree,"Research NVDA").props.disabled,false);
  h.button(tree,"Dismiss message").props.onClick();assert.deepEqual(h.calls,[["dismiss"]]);
  h.c.snapshot.library.selected=[];h.c.notice="Previous request failed";h.c.saveStrategies=async selected=>{h.calls.push(["strategies",selected]);return true;};
  tree=h.render();const choice=h.find(tree,"button",node=>node.props["aria-label"]==="Use Momentum");assert.equal(choice.props.disabled,false);choice.props.onClick();await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls.at(-1),["strategies",["trend"]]);
  h.c.busy=true;tree=h.render();assert.equal(h.find(tree,"button",node=>node.props["aria-label"]==="Use Momentum").props.disabled,true);
});

test("a ready candidate needs explicit inspection and confirmation, then opens the prepared draft without blank prefills",async()=>{
  const h=harness();h.c.snapshot.research.runs=[recordedRun()];h.c.snapshot.desk.settings.feeBps="10";let resolve;
  h.c.researchAction=(endpoint,body)=>{h.calls.push([endpoint,body]);return new Promise(done=>{resolve=done;});};
  h.props.openDesk=(...args)=>h.calls.push(["desk",...args]);
  let tree=h.render();assert.deepEqual(h.calls,[]);assert.equal(h.button(tree,"Prepare paper draft"),undefined);
  h.button(tree,"Review Momentum draft").props.onClick({currentTarget:{focus(){}}});tree=h.render();
  assert.deepEqual(h.calls,[],"Inspecting a ready draft must not prepare, approve or execute anything");
  assert.match(text(tree),/132\.75/);assert.match(text(tree),/130\.75/);assert.match(text(tree),/10 basis points per simulated fill/);
  const confirm=h.button(tree,"Prepare paper draft");confirm.props.onClick();confirm.props.onClick();
  assert.deepEqual(h.calls,[["proposal",{runId:"fictional-run",candidateId:"candidate"}]]);
  assert.equal(h.button(h.render(),"Preparing draft…").props.disabled,true);
  resolve(true);await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls.at(-1),["desk"],"Prepared candidates open the paper desk without a symbol that would create an empty manual draft");
  assert.match(text(h.render()),/Approval and simulation are separate/);
  assert.equal(h.calls.some(call=>["execute","approved","decide"].includes(call[0])),false);
});

test("candidate confirmation rechecks latest run versions, expiry, AI completion and previous promotion",async()=>{
  for(const change of [s=>{s.research.runs[0].expiresAt=at(0);},s=>{s.library.version++;},s=>{s.research.runs[0].stages[0].status="awaiting_llm";},s=>{s.research.runs[0].promoted=["candidate"];}]) {
    const h=harness();h.c.snapshot.research.runs=[recordedRun()];h.c.researchAction=async(...args)=>{h.calls.push(args);return true;};
    h.button(h.render(),"Review Momentum draft").props.onClick({currentTarget:{focus(){}}});const confirm=h.button(h.render(),"Prepare paper draft");
    change(h.c.snapshot);confirm.props.onClick();await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls,[]);
  }
  const h=harness();h.c.snapshot.research.runs=[recordedRun()];h.c.notice="Price is too old. Refresh its source.";h.c.researchAction=async(...args)=>{h.calls.push(args);return false;};
  h.button(h.render(),"Review Momentum draft").props.onClick({currentTarget:{focus(){}}});h.button(h.render(),"Prepare paper draft").props.onClick();await new Promise(done=>setImmediate(done));
  const tree=h.render();assert.match(text(tree),/Price is too old/);assert.match(text(tree),/could not be prepared/);assert.equal(h.calls.length,1);assert.ok(h.button(tree,"Prepare paper draft"),"Failed preparation keeps the reviewed candidate available for retry");
});

test("a symbol-scoped run never attaches another stock’s manual pause or indicator context to the current stock",()=>{
  const h=harness();const run=recordedRun("AAPL");run.requestedSymbol="AAPL";run.stages=[{agent:"owl",status:"waiting",summary:"Manual pause applies to AAPL"}];
  run.indicatorEvidence=[{symbol:"NVDA",source:"Comparison context only",at:at(-1000),indicators:[]}];
  h.c.snapshot.research.runs=[run];let tree=h.render();assert.match(text(tree),/Start with Research\s+NVDA/);assert.doesNotMatch(text(tree),/Manual pause applies to AAPL/);assert.doesNotMatch(text(tree),/Comparison context only/);
  run.requestedSymbol="NVDA";tree=h.render();assert.match(text(tree),/Manual pause applies to AAPL/);assert.doesNotMatch(text(tree),/Start with Research\s+NVDA/);
  delete run.requestedSymbol;assert.doesNotMatch(text(h.render()),/Start with Research\s+NVDA/,"Older watchlist runs remain visible when they contain the selected symbol’s evidence");
});

test("symbol selection reports a normalized session preference that survives returning from another view",()=>{
  const h=harness();let selected="AAPL";const selectionCalls=[];
  h.c.snapshot.research.windows=[{symbol:"AAPL",count:200},{symbol:"NVDA",count:200}];
  h.props.initialSymbol=selected;h.props.onSelectSymbol=value=>{selectionCalls.push(value);selected=value;};
  h.input(h.render()," nvda ");assert.deepEqual(selectionCalls,["NVDA"]);assert.deepEqual(h.calls,[],"Choosing a stock must not write preferences or request data");
  const returned=harness();returned.c.snapshot=h.c.snapshot;returned.props.initialSymbol=selected;
  let tree=returned.render();assert.equal(returned.find(tree,"input",node=>node.props.id==="stock-research-symbol").props.value,"NVDA");assert.deepEqual(returned.charts,["NVDA"]);
  returned.props.onSelectSymbol=value=>selectionCalls.push(value);tree=returned.render();returned.button(tree,"AAPL").props.onClick();
  assert.deepEqual(selectionCalls,["NVDA","AAPL"],"Watchlist buttons use the same selection handoff as the ticker input");
});

test("stock research explains saved lookback deficits and blocks only when every selected technique is short",async()=>{
  const h=harness();h.c.snapshot.library={version:1,timeframe:"weekly",selected:["trend"],parameters:{trend:{slow:200},mean_reversion:{lookback:20}}};
  h.c.snapshot.research.windows=[{symbol:"NVDA",count:330,timeframe:"weekly",barCount:65,barCounts:{daily:330,weekly:65,monthly:14}}];
  let tree=h.render();assert.match(text(tree),/65 completed weekly bars/);assert.match(text(tree),/Momentum\s*:\s*needs 200\s*·\s*135 more needed/);
  assert.match(text(tree),/Choose Daily or edit your lookback/);assert.equal(h.button(tree,"Research NVDA").props.disabled,true);
  await h.submit(tree);await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls,[],"Insufficient bars do not waste a research or provider request");
  h.c.snapshot.library.selected.push("mean_reversion");tree=h.render();assert.equal(h.button(tree,"Research NVDA").props.disabled,false);assert.match(text(tree),/Mean reversion\s*:\s*needs 20/);
  h.c.snapshot.library.selected=["trend"];h.c.snapshot.library.parameters.trend.slow=30;
  assert.equal(h.button(h.render(),"Research NVDA").props.disabled,false,"Custom settings use their actual saved lookback");
  h.c.snapshot.library.timeframe="monthly";tree=h.render();assert.match(text(tree),/14 completed monthly bars/);assert.match(text(tree),/16 more needed/);assert.equal(h.button(tree,"Research NVDA").props.disabled,true);
  h.c.snapshot.library.timeframe="daily";tree=h.render();assert.match(text(tree),/330 completed daily bars/);assert.equal(h.button(tree,"Research NVDA").props.disabled,false);
});

test("unknown or absent stock history permits the explicit Alpaca fetch without invented bar counts",async()=>{
  const h=harness();h.c.snapshot.library={version:1,timeframe:"monthly",selected:["trend"],parameters:{trend:{slow:200}}};
  h.c.snapshot.research.windows=[];h.props.initialSymbol="NVDA";
  let tree=h.render();assert.match(text(tree),/Completed bar count unavailable/);assert.doesNotMatch(text(tree),/Enough bars/);assert.equal(h.button(tree,"Research NVDA").props.disabled,false);
  await h.submit(tree);await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls,[["research","NVDA"]]);
  h.c.snapshot.research.windows=[{symbol:"NVDA",count:400,timeframe:"daily",barCount:400}];tree=h.render();
  assert.equal(h.button(tree,"Research NVDA").props.disabled,false,"An old snapshot without monthly counts cannot prove a deficit");assert.doesNotMatch(text(tree),/400 completed monthly/);
});

test("short IEX history can recover through the same explicit research action while CSV is never replaced",async()=>{
  const h=harness();h.c.snapshot.library={version:1,timeframe:"daily",selected:["trend"],parameters:{trend:{slow:200}}};
  h.c.snapshot.research.windows=[{symbol:"NVDA",source:"Fictional IEX",provenance:"alpaca:iex",count:199,lastAt:at(-86400000),barCounts:{daily:199,weekly:39,monthly:8}}];
  let tree=h.render();assert.match(text(tree),/199 completed daily bars/);assert.match(text(tree),/1 more needed/);assert.match(text(tree),/counts may still be insufficient/);assert.match(text(tree),/once per UTC day/);
  assert.equal(h.button(tree,"Refresh history & research NVDA").props.disabled,false);
  await h.submit(tree);await new Promise(done=>setImmediate(done));assert.deepEqual(h.calls,[["research","NVDA"]]);assert.equal(h.c.snapshot.library.parameters.trend.slow,200);
  h.c.snapshot.research.windows[0].provenance="manual_csv";tree=h.render();assert.equal(h.button(tree,"Research NVDA").props.disabled,true);
  await h.submit(tree);await new Promise(done=>setImmediate(done));assert.equal(h.calls.length,1,"Short CSV data requires explicit import instead of a provider replacement");
  h.c.snapshot.research.windows[0].provenance="alpaca:iex";h.c.snapshot.historySource.configured=false;tree=h.render();assert.equal(h.button(tree,"Research NVDA").props.disabled,true);
});
