const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");
const {researchRunCurrent,newsRecallStatus,IndicatorEvidence,ResearchNewsFeed}=require("./research-evidence-fixture.cjs");
const now=Date.parse("2026-10-14T12:00:00Z");
const snapshot=()=>({configVersion:4,choices:{version:3},desk:{settings:{version:2}},library:{version:6},research:{version:7,runs:[{
  id:"fictional",at:new Date(now-1000).toISOString(),expiresAt:new Date(now+600000).toISOString(),historyVersion:7,agentVersion:3,settingsVersion:2,libraryVersion:6,configVersion:4,
  candidates:[],indicatorEvidence:[],timeframe:"daily",
}]}});
function* nodes(node) {
  if(Array.isArray(node)){for(const child of node) yield* nodes(child);}else if(node?.props){yield node;yield* nodes(node.props.children);}
}
const text=tree=>[...nodes(tree)].map(node=>JSON.stringify(node.props.children)).join(" ");

test("technical evidence is current only until expiry and while every saved input version matches",()=>{
  const s=snapshot();assert.equal(researchRunCurrent(s,now),true);
  for(const key of ["historyVersion","agentVersion","settingsVersion","libraryVersion","configVersion"]) {
    const changed=snapshot();changed.research.runs[0][key]++;assert.equal(researchRunCurrent(changed,now),false,key);
  }
  for(const value of [new Date(now).toISOString(),"bad date"]) {const s=snapshot();s.research.runs[0].expiresAt=value;assert.equal(researchRunCurrent(s,now),false);}
  const future=snapshot();future.research.runs[0].at=new Date(now+1).toISOString();assert.equal(researchRunCurrent(future,now),false);
  const empty=snapshot();empty.research.runs=[];assert.equal(researchRunCurrent(empty,now),false);
});

test("news recall matches six-hour boundary, selected source and source readiness without claiming live data",()=>{
  const tools={selected:"openbb",ready:true,items:[]};
  const item={provider:"openbb",fetchedAt:new Date(now-6*3600000).toISOString()};
  assert.equal(newsRecallStatus(tools,item,now),"Available for Owl");
  assert.equal(newsRecallStatus(tools,item,now+1),"Recall expired");
  assert.equal(newsRecallStatus({...tools,selected:"finnhub"},item,now),"Other source · not used by Owl");
  assert.equal(newsRecallStatus({...tools,ready:false},item,now),"Source unavailable · not used by Owl");
  for(const fetchedAt of ["invalid",new Date(now+1).toISOString()]) assert.equal(newsRecallStatus(tools,{...item,fetchedAt},now),"Timestamp unavailable");
});

test("shared technical and news views preserve sources, missing calculations and historical retrieval labels",()=>{
  const run=snapshot().research.runs[0];
  run.indicatorEvidence=[{symbol:"AAPL",source:"Fictional CSV",at:new Date(now-1000).toISOString(),indicators:[
    {id:"sma",name:"SMA",parameters:{period:20},status:"calculated",values:{value:"42.125"},reason:""},
    {id:"atr",name:"ATR",parameters:{period:14},status:"unavailable",values:{},reason:"Requires OHLC candles"},
  ]}];
  const rendered=text(IndicatorEvidence({run}));assert.match(rendered,/Fictional CSV/);assert.match(rendered,/42.125/);assert.match(rendered,/Requires OHLC candles/);
  const tools={selected:"openbb",ready:true,items:[{symbol:"AAPL",provider:"finnhub",fetchedAt:new Date(now-1000).toISOString(),articles:[{title:"Fictional headline",summary:"Fixture excerpt",url:"https:\/\/example.com\/story",publishedAt:new Date(now-2000).toISOString()}]}]};
  const tree=ResearchNewsFeed({tools,now});const shown=text(tree);assert.match(shown,/Other source/);assert.match(shown,/Published/);assert.match(shown,/Retrieved/);assert.match(shown,/full articles, filings and prices are not verified/);
  const link=[...nodes(tree)].find(node=>node.type==="a");assert.equal(link.props.href,tools.items[0].articles[0].url);assert.equal(link.props.rel,"noopener noreferrer");
  assert.match(text(ResearchNewsFeed({tools:{...tools,items:[]},now})),/No news retrieved yet/);
});

test("Analysis navigation opens distinct read-only areas and preserves blocked or expired states",()=>{
  const slots=[];let cursor=0;const jsx=(type,props)=>({type,props});
  const react={useState(initial){const i=cursor++;if(!(i in slots))slots[i]=initial;return [slots[i],value=>{slots[i]=value;}];}};
  const performance=()=>null,rail=()=>null;
  const source=fs.readFileSync(path.join(__dirname,"../components/cosmos/PaperAnalysis.tsx"),"utf8");
  const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const loaded={exports:{}};
  new Function("exports","module","require",code)(loaded.exports,loaded,id=>{
    if(id==="react")return react;
    if(id==="react/jsx-runtime")return {jsx,jsxs:jsx};
    if(id==="./PaperConnection")return {usePaperClock:()=>now};
    if(id==="./OrbitControls")return {OrbitRail:rail};
    if(id==="./PaperMarketDesk")return {PaperPerformance:performance};
    assert.equal(id,"./ResearchEvidence");return require("./research-evidence-fixture.cjs");
  });
  let researchOpens=0;
  const c={snapshot:snapshot(),busy:false,error:"",toolAction(){throw Error("No external request allowed");}};
  const render=()=>{cursor=0;return loaded.exports.PaperAnalysis({connection:c,openResearch:()=>researchOpens++});};
  let tree=render();assert.ok([...nodes(tree)].some(n=>n.type===performance));
  const select=id=>[...nodes(tree)].find(n=>n.type===rail).props.onChange(id);
  select("technical");tree=render();assert.match(text(tree),/Technical analysis/);assert.match(text(tree),/Run current/);
  assert.equal([...nodes(tree)].some(n=>n.type===performance),false);
  [...nodes(tree)].find(n=>n.type==="button"&&n.props.children==="Open research checks").props.onClick();assert.equal(researchOpens,1);
  c.snapshot.library.version++;tree=render();assert.match(text(tree),/Historical run/);assert.match(text(tree),/saved inputs changed/);
  c.error="Cannot reach local bridge";tree=render();assert.match(text(tree),/last successful refresh/);assert.match(text(tree),/Connection needs attention/);
  c.snapshot=null;c.error="";tree=render();assert.match(text(tree),/Pair to begin/);
  select("news");tree=render();assert.match(text(tree),/Connect Owl’s research source/);assert.ok([...nodes(tree)].some(n=>n.type==="a"&&n.props.href==="#connections"));
  c.snapshot={...snapshot(),researchTools:{selected:"openbb",ready:true,items:[]}};tree=render();assert.ok([...nodes(tree)].some(n=>n.type===ResearchNewsFeed));
});
