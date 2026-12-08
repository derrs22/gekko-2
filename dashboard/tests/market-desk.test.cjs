const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

// Execute the shipped desk with persistent hooks and deferred saved-history reads.
function desk() {
  const slots=[],effects=[],requests=[],routes=[];
  let cursor=0;
  const react={
    useState(initial) {const i=cursor++;if(!(i in slots)) slots[i]=initial;return [slots[i],value=>{slots[i]=typeof value==="function"?value(slots[i]):value;}];},
    useRef(initial) {const i=cursor++;return slots[i]??={current:initial};},
    useMemo(compute,deps) {const i=cursor++,old=slots[i];if(!old || deps.some((v,n)=>v!==old.deps[n])) slots[i]={deps,value:compute()};return slots[i].value;},
    useEffect(effect,deps) {const i=cursor++,old=slots[i];if(!old || deps.some((v,n)=>v!==old.deps[n])) effects.push(()=>{old?.cleanup?.();slots[i]={deps,cleanup:effect()};});},
  };
  const jsx=(type,props)=>({type,props});
  const source=fs.readFileSync(path.join(__dirname,"../components/cosmos/PaperMarketDesk.tsx"),"utf8");
  const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const loaded={exports:{}};
  new Function("exports","module","require",code)(loaded.exports,loaded,id=>{
    if(id==="react") return react;
    if(id==="react/jsx-runtime") return {jsx,jsxs:jsx};
    if(id==="./StrategySettings") return {ResearchTimeframeSettings:()=>null};
    if(id==="./OrbitControls") return {InstrumentRing:()=>null};
    if(id==="./Art") return {Icon:()=>null};
    assert.equal(id,"./paper-market-desk.css");return {};
  });
  const c={busy:false,error:"",snapshot:{workspace:"fictional",research:{version:1,windows:[{symbol:"AAPL",count:80,source:"Own CSV"},{symbol:"MSFT",count:80,source:"Own CSV"}]},analytics:null},
    loadHistory(symbol) {let resolve;const promise=new Promise(yes=>{resolve=yes;});requests.push({symbol,resolve});return promise;}};
  function* walk(node) {if(Array.isArray(node)){for(const child of node) yield* walk(child);}else if(node?.props){yield node;yield* walk(node.props.children);}}
  function render() {cursor=0;const tree=loaded.exports.PaperMarketDesk({connection:c,openResearch:()=>routes.push("research"),openDesk:(symbol,side)=>routes.push({symbol,side})});while(effects.length) effects.shift()();return [...walk(tree)];}
  return {c,requests,routes,render,renderSaved(symbol="AAPL"){cursor=0;const tree=loaded.exports.SavedStockChart({connection:c,symbol});while(effects.length) effects.shift()();return [...walk(tree)];},renderPerformance:()=>[...walk(loaded.exports.PaperPerformance({connection:c}))],exports:loaded.exports};
}
const data=symbol=>({symbol,source:"Own CSV",provenance:"User import",rows:[{at:"2026-10-01T21:00:00Z",close:"100",volume:"200"}]});
const drain=()=>new Promise(resolve=>setImmediate(resolve));

test("empty chart explains pairing and history, with timeframe controls and a working import route",()=>{
  const h=desk();h.c.snapshot=null;
  let controls=h.render();
  assert.ok(controls.some(n=>typeof n.type==="function" && n.props.compact && n.props.connection===h.c));
  assert.ok(controls.some(n=>n.type==="h3" && n.props.children==="Your price chart starts here."));
  assert.ok(controls.some(n=>n.type==="a" && n.props.href==="#connections"));
  assert.equal(h.requests.length,0,"Unpaired charts do not request history");
  h.c.snapshot={workspace:"fictional",research:{version:1,windows:[]},analytics:null};
  controls=h.render();
  assert.ok(controls.some(n=>n.type==="h3" && n.props.children==="Add history to see your price chart."));
  controls.find(n=>n.type==="button" && n.props.children==="Add price history").props.onClick();
  assert.deepEqual(h.routes,["research"]);assert.equal(h.requests.length,0);
});

test("visible chart ranges retain server moving averages and the accessible table reports warmup",async()=>{
  const h=desk();h.c.snapshot.library={version:1,timeframe:"daily",indicators:["sma","ema"]};
  h.render();
  const rows=Array.from({length:80},(_,i)=>({at:new Date(Date.UTC(2026,6,i+1)).toISOString(),close:String(100+i),volume:"0"}));
  const overlays=[{id:"sma",period:20,status:"calculated",reason:"",points:rows.slice(19).map(row=>({at:row.at,value:"123.45678900"}))},
    {id:"ema",period:50,status:"unavailable",reason:"Needs 50 completed bars.",points:[]}];
  h.requests[0].resolve({...data("AAPL"),rows,overlays,timeframe:"daily",libraryVersion:1});await drain();
  let controls=h.render();
  controls.find(n=>n.type==="button" && n.props.children==="21 bars").props.onClick();
  controls=h.render();
  const chart=controls.find(n=>typeof n.type==="function" && n.props.rows);
  assert.equal(chart.props.rows.length,21);
  assert.deepEqual(chart.props.overlays[0].points,overlays[0].points.slice(-21));
  assert.equal(chart.props.overlays[1].reason,"Needs 50 completed bars.");
  assert.equal(h.requests.length,1,"Range cropping does not refetch, recalculate or consume a provider request");
  assert.ok(controls.some(n=>n.type==="td" && n.props.children==="123.45678900"));
  assert.ok(controls.some(n=>n.type==="td" && n.props.children==="Unavailable"),"Warmup is accessible as unavailable, not zero");
});

test("saved chart selection discards stale reads, avoids render reloads and clears on disconnect",async()=>{
  const h=desk();let controls=h.render();
  assert.deepEqual(h.requests.map(r=>r.symbol),["AAPL"]);
  controls.find(n=>n.type==="button" && n.props.children[0]?.props?.children==="MSFT").props.onClick();
  controls=h.render();assert.equal(h.requests[1].symbol,"MSFT");
  h.requests[1].resolve(data("MSFT"));await drain();
  controls=h.render();
  const currentChart=controls.find(n=>typeof n.type==="function" && n.props.rows);
  assert.equal(currentChart.props.symbol,"MSFT");
  assert.ok(controls.some(n=>n.type==="a" && n.props.href==="https://www.tradingview.com/"),"Visible chart creator link remains in the product");
  h.requests[0].resolve(data("AAPL"));await drain();
  controls=h.render();
  assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows).props.symbol,"MSFT");
  h.render();assert.equal(h.requests.length,2,"No request loop on an unchanged component render");
  controls.find(n=>n.type==="button" && n.props.children==="Review a paper buy").props.onClick();
  controls.find(n=>n.type==="button" && n.props.children==="Review a paper exit").props.onClick();
  assert.deepEqual(h.routes,[{symbol:"MSFT",side:"buy"},{symbol:"MSFT",side:"sell"}]);
  assert.equal(h.requests.length,2,"Trade controls only route to the existing review flow");
  h.c.snapshot=null;controls=h.render();
  assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows),undefined);
});

test("chart ranges preserve chronological sessions and candles need full OHLC; failed read can be retried",async()=>{
  const h=desk();
  const rows=Array.from({length:100},(_,index)=>({at:String(index),close:"1",volume:"1"}));
  assert.equal(h.exports.sessionsForRange(rows,"1M")[0].at,"79");
  assert.equal(h.exports.sessionsForRange(rows,"3M").length,63);
  assert.equal(h.exports.sessionsForRange(rows,"ALL").length,100);
  assert.equal(h.exports.hasCandles(rows),false);
  assert.equal(h.exports.hasCandles([{...rows[0],open:"1",high:"2",low:"0.5"}]),true);
  assert.equal(h.exports.hasCandles([{...rows[0],open:"1",high:"2",low:"NaN"}]),false);
  h.render();h.requests[0].resolve(null);await drain();
  const controls=h.render();
  assert.match(controls.find(n=>n.props.role==="alert").props.children,/could not be loaded/);
  controls.find(n=>n.type==="button" && n.props.children==="Retry saved history").props.onClick();
  h.render();assert.equal(h.requests.length,2);
});

test("blocked accounting shows its recovery reason instead of claiming a new empty account",()=>{
  const h=desk();
  h.c.snapshot.analyticsBlocker="Reconcile the unknown paper order before viewing performance.";
  let controls=h.renderPerformance();
  assert.ok(controls.some(n=>n.type==="h3" && n.props.children==="Performance unavailable."));
  assert.ok(controls.some(n=>n.props.role==="status" && n.props.children===h.c.snapshot.analyticsBlocker));
  assert.equal(controls.some(n=>n.type==="h3" && n.props.children==="Your account record starts here."),false);
  delete h.c.snapshot.analyticsBlocker;
  h.c.snapshot.desk={blocker:"Paper ledger audit failed. Restore a verified backup before continuing."};
  controls=h.renderPerformance();
  assert.ok(controls.some(n=>n.props.role==="status" && n.props.children===h.c.snapshot.desk.blocker));
});

test("chart switches clear old bars immediately and discard stale timeframe or library responses",async()=>{
  const h=desk();h.c.snapshot.library={version:1,timeframe:"daily"};
  h.render();h.requests[0].resolve({...data("AAPL"),timeframe:"daily",libraryVersion:1,count:1,dailyCount:1});await drain();
  let controls=h.render();assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows).props.timeframe,"daily");
  assert.ok(controls.some(n=>n.type==="button" && n.props.children==="21 bars"));
  assert.ok(controls.some(n=>n.type==="button" && n.props.children==="63 bars"));
  h.c.snapshot.library={version:2,timeframe:"weekly"};controls=h.render();
  assert.equal(h.requests.length,2);
  assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows),undefined,"Previous daily chart is hidden before the next response");
  h.c.snapshot.library={version:3,timeframe:"monthly"};h.render();assert.equal(h.requests.length,3);
  h.requests[2].resolve({...data("AAPL"),timeframe:"monthly",libraryVersion:3,count:1,dailyCount:60});await drain();
  controls=h.render();assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows).props.timeframe,"monthly");
  h.requests[1].resolve({...data("AAPL"),timeframe:"weekly",libraryVersion:2});await drain();
  assert.equal(h.render().find(n=>typeof n.type==="function" && n.props.rows).props.timeframe,"monthly","Slower prior timeframe cannot replace the current chart");
  h.c.snapshot.library={version:4,timeframe:"monthly"};controls=h.render();assert.equal(h.requests.length,4);
  assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows),undefined,"Library changes reload even when the timeframe stays unchanged");
  h.requests[3].resolve({...data("AAPL"),timeframe:"monthly",libraryVersion:3});await drain();
  controls=h.render();assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows),undefined);
  assert.match(controls.find(n=>n.props.role==="alert").props.children,/current timeframe and strategy version/);
  controls.find(n=>n.props.children==="Retry saved history").props.onClick();h.render();
  h.requests[4].resolve({...data("AAPL"),timeframe:"daily",libraryVersion:4});await drain();
  controls=h.render();assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows),undefined,"Wrong timeframe response is never shown");
  controls.find(n=>n.props.children==="Retry saved history").props.onClick();h.render();
  h.requests[5].resolve({...data("AAPL"),rows:[],timeframe:"monthly",libraryVersion:4,count:0,dailyCount:20,lastBarAt:null});await drain();
  controls=h.render();assert.equal(controls.find(n=>typeof n.type==="function" && n.props.rows),undefined);
  const text=controls.filter(n=>n.type==="p").map(n=>JSON.stringify(n.props.children)).join(" ");
  assert.match(text,/400 daily-input cap/);assert.match(text,/raw daily inputs/);
});

test("stock chart retains row and overlay identities across parent clock renders so zoom and hover are not reset",async()=>{
  const h=desk();h.c.snapshot.library={version:1,timeframe:"daily"};
  h.renderSaved();assert.equal(h.requests.length,1);
  const rows=Array.from({length:80},(_,i)=>({at:new Date(Date.UTC(2026,6,i+1)).toISOString(),close:String(100+i),volume:"1000"}));
  const overlays=[{id:"sma",period:20,status:"calculated",reason:"",points:rows.slice(19).map(row=>({at:row.at,value:"120"}))}];
  h.requests[0].resolve({...data("AAPL"),rows,overlays,timeframe:"daily",libraryVersion:1});await drain();
  const chart=controls=>controls.find(node=>node.type===h.exports.HistoryChart);
  const first=chart(h.renderSaved());assert.equal(first.props.rows.length,63);
  for(let tick=0;tick<20;tick++) {
    const previousLoader=h.c.loadHistory;h.c.loadHistory=symbol=>previousLoader(symbol);
    const next=chart(h.renderSaved());assert.equal(next.props.rows,first.props.rows);assert.equal(next.props.overlays,first.props.overlays,"Chart effect dependencies remain stable while the parent updates its clock");
  }
  assert.equal(h.requests.length,1,"Clock renders do not refetch saved history");
  h.c.snapshot.library={version:2,timeframe:"weekly"};assert.equal(chart(h.renderSaved()),undefined,"Changed inputs immediately hide the previous chart");assert.equal(h.requests.length,2);
  h.requests[1].resolve({...data("AAPL"),rows:rows.slice(-4),overlays:[],timeframe:"weekly",libraryVersion:2});await drain();
  const changed=chart(h.renderSaved());assert.notEqual(changed.props.rows,first.props.rows);assert.notEqual(changed.props.overlays,first.props.overlays);assert.equal(changed.props.timeframe,"weekly");
});
