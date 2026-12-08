const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");
const source=fs.readFileSync(path.join(__dirname,"../components/cosmos/firstSession.ts"),"utf8");
const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021}}).outputText;
const loaded={exports:{}};
new Function("exports","module","require",code)(loaded.exports,loaded,()=>({aiConnectionReady:require("./ai-connection-fixture.cjs")}));
const {firstSessionStep:next,proposalBlocker}=loaded.exports;
const now=Date.parse("2026-10-05T14:00:00Z");
const later=new Date(now+600000).toISOString();
function snapshot(){return {
  configVersion:1,choices:{version:0,agents:{gekko:"python",hawk:"python",owl:"python",beaver:"python",octopus:"python"}},
  library:{version:1,selected:["trend"]},reviews:{items:[]},
  desk:{settings:{version:1},account:{positions:[]},blocker:"",proposals:[],quotes:[]},
  research:{version:1,windows:[],runs:[]},llm:{agents:{}},researchTools:{ready:true,revision:"tools-1"},
};}
function evidence(s){s.research.windows=[{symbol:"TESTONLY"}];s.desk.quotes=[{symbol:"TESTONLY",effectiveAt:new Date(now).toISOString()}];}
function run(s){s.research.runs=[{historyVersion:1,agentVersion:0,settingsVersion:1,libraryVersion:1,configVersion:1,expiresAt:later,stages:[],candidates:[],promoted:[]}];return s.research.runs[0];}

test("new users get pairing, their own limits and a supported strategy in order",()=>{
  assert.equal(next(null,now).target,"connections");
  const s=snapshot();s.desk.settings.version=0;assert.equal(next(s,now).id,"limits");assert.equal(next(s,now).target,"limits");
  s.desk.settings.version=1;s.library.selected=[];assert.equal(next(s,now).id,"strategy");
  s.library.selected=["trend"];assert.equal(next(s,now).id,"history");
});
test("missing, old, future or unrelated prices do not imply research readiness",()=>{
  const s=snapshot();s.research.windows=[{symbol:"TESTONLY"}];assert.equal(next(s,now).id,"quote");
  for(const [symbol,at] of [["TESTONLY",now-300001],["TESTONLY",now+1],["OTHER",now],["TESTONLY",NaN]]){
    s.desk.quotes=[{symbol,effectiveAt:Number.isFinite(at)?new Date(at).toISOString():"invalid"}];
    assert.equal(next(s,now).id,"quote");
  }
  evidence(s);assert.equal(next(s,now).id,"research");
});
test("manual stages and disconnected AI choices explain their actual next step",()=>{
  const s=snapshot();s.choices.agents.owl="manual";assert.equal(next(s,now).id,"manual");
  s.choices.agents.owl="llm";assert.equal(next(s,now).id,"engines");
  s.llm.agents.gekko={configured:true,freeConfirmed:true};assert.equal(next(s,now).id,"engines");
  s.llm.agents.owl={configured:true,freeConfirmed:false};assert.equal(next(s,now).id,"engines");
  s.llm.agents.owl.freeConfirmed=true;evidence(s);const r=run(s);r.stages=[{status:"awaiting_llm"}];
  assert.equal(next(s,now).id,"explanations");
});
test("stale run versions and invalid expiry cannot guide users to a ready draft",()=>{
  const s=snapshot();evidence(s);const r=run(s);r.candidates=[{id:"candidate",status:"ready"}];
  assert.equal(next(s,now).id,"proposal");
  for(const key of ["historyVersion","agentVersion","settingsVersion","libraryVersion","configVersion"]){
    const saved=r[key];r[key]++;assert.equal(next(s,now).id,"research");r[key]=saved;
  }
  for(const at of [new Date(now).toISOString(),"invalid"]){r.expiresAt=at;assert.equal(next(s,now).id,"research");}
});
test("approval and simulation remain separate, and outdated drafts cannot advance",()=>{
  const s=snapshot();s.desk.proposals=[{id:"draft",orderStatus:null,settingsVersion:1,libraryVersion:1,configVersion:1}];
  s.reviews.items=[{id:"draft",status:"pending",expiresAt:later}];
  assert.equal(next(s,now).id,"approval");s.reviews.items[0].status="approved";assert.equal(next(s,now).id,"simulation");
  s.desk.proposals[0].settingsVersion=0;assert.equal(next(s,now).id,"expired");
  s.desk.proposals[0].settingsVersion=1;s.reviews.items[0].expiresAt=new Date(now).toISOString();assert.equal(next(s,now).id,"expired");
});
test("position and journal continuation never hides an unknown account blocker",()=>{
  const s=snapshot();s.desk.proposals=[{orderStatus:"filled"}];s.desk.account.positions=[{symbol:"TESTONLY",quantity:"5"}];
  assert.equal(next(s,now).id,"position");s.desk.account.positions=[];assert.equal(next(s,now).target,"records");
  s.desk.account=null;s.desk.blocker="Price observation is stale";
  assert.equal(next(s,now).id,"blocked");assert.equal(next(s,now).detail,s.desk.blocker);
  assert.equal(next(s,now,"Connection failed").id,"connection");
});
test("no signal and already-promoted candidates lead to review or waiting without writes",()=>{
  const s=snapshot();evidence(s);const r=run(s);r.candidates=[{id:"candidate",status:"no_signal"}];
  const saved=JSON.stringify(s);assert.equal(next(s,now).id,"wait");assert.equal(JSON.stringify(s),saved);
  r.candidates[0].status="ready";r.promoted=["candidate"];assert.equal(next(s,now).id,"wait");
});

function proposal(s,{status="pending",generated=true}={}) {
  const p={id:"draft",strategyId:"trend",symbol:"TESTONLY",side:"buy",quantity:"1",requestedQuantity:"1",stopPrice:"95",referencePrice:"100",plannedLoss:"5",summary:"Fictional research",orderStatus:null,settingsVersion:1,libraryVersion:1,configVersion:1};
  if(generated)Object.assign(p,{researchRunId:"saved-run",historyVersion:1,agentVersion:0});
  s.desk.proposals=[p];s.reviews.items=[{id:p.id,status,expiresAt:later}];return p;
}

test("pending and approved research drafts become outdated when history or agent choices change",()=>{
  for(const status of ["pending","approved"])for(const input of ["history","agents"]) {
    const s=snapshot(),p=proposal(s,{status});assert.equal(proposalBlocker(s,p,now),"");
    if(input==="history")s.research.version++;else s.choices.version++;
    const saved=JSON.stringify(s),step=next(s,now);
    assert.equal(step.id,"expired");assert.equal(step.target,"research");assert.match(step.detail,/Research data or agent choices changed/);
    assert.equal(JSON.stringify(s),saved);
  }
});

test("manual drafts ignore unrelated agent or history changes but retain limits and expiry checks",()=>{
  const s=snapshot(),p=proposal(s,{generated:false});s.research.version++;s.choices.version++;
  s.choices.agents.owl="llm";
  assert.equal(proposalBlocker(s,p,now),"");assert.equal(next(s,now).id,"approval");
  s.reviews.items[0].status="approved";assert.equal(next(s,now).id,"simulation");
  p.libraryVersion=0;assert.match(proposalBlocker(s,p,now),/strategies or configuration changed/);p.libraryVersion=1;
  for(const expiresAt of [new Date(now).toISOString(),"invalid"]){s.reviews.items[0].expiresAt=expiresAt;assert.match(proposalBlocker(s,p,now),/expired/);}
});

test("generated drafts use their matching run's backend-derived AI completion, not another run",()=>{
  const s=snapshot(),p=proposal(s);s.choices.agents.owl="llm";
  s.llm.agents.owl={configured:true,freeConfirmed:true};
  const r=run(s);r.id=p.researchRunId;r.stages=[{agent:"owl",status:"complete"}];
  s.research.runs.unshift({...r,id:"newer-unrelated",stages:[{agent:"owl",status:"awaiting_llm"}]});
  assert.equal(proposalBlocker(s,p,now),"");
  r.stages[0].status="awaiting_llm";assert.match(proposalBlocker(s,p,now),/AI explanations are no longer current/);
  r.stages[0].status="complete";s.llm.agents.owl.configured=false;assert.match(proposalBlocker(s,p,now),/AI explanations/);
  s.llm.agents.owl.configured=true;s.research.runs=s.research.runs.slice(0,1);assert.match(proposalBlocker(s,p,now),/AI explanations/);
});

function* nodes(node){if(Array.isArray(node)){for(const child of node)yield*nodes(child);}else if(node?.props){yield node;yield*nodes(node.props.children);}}
const text=node=>Array.isArray(node)?node.map(text).join(" "):node?.props?text(node.props.children):typeof node==="string"?node:"";
const deskCode=ts.transpileModule(fs.readFileSync(path.join(__dirname,"../components/cosmos/PaperDesk.tsx"),"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
function desk({status="pending",generated=true}={}) {
  const s=snapshot();proposal(s,{status,generated});s.quoteSource={selected:"manual"};s.historySource={configured:false};
  const calls=[],slots=[];let cursor=0,effects=[];
  const react={useState(initial){const i=cursor++;if(!(i in slots))slots[i]=typeof initial==="function"?initial():initial;return [slots[i],value=>{slots[i]=typeof value==="function"?value(slots[i]):value;}];},useRef(initial){return slots[cursor++]??={current:initial};},useEffect(effect){cursor++;effects.push(effect);}};
  const jsx=(type,props)=>({type,props}),module={exports:{}};
  class Clock extends Date {static now(){return now;}}
  new Function("exports","module","require","Date",deskCode)(module.exports,module,id=>{
    if(id==="react")return react;if(id==="react/jsx-runtime")return {jsx,jsxs:jsx};
    if(id==="./PaperConnection")return {usePaperClock:()=>now,PaperFeedback:()=>null};
    assert.equal(id,"./firstSession");return loaded.exports;
  },Clock);
  const c={snapshot:s,busy:false,error:"",refresh(){},decide:async(...args)=>{calls.push(["decide",...args]);return true;},deskAction:async(...args)=>{calls.push(["desk",...args]);return true;}};
  return {c,calls,render(connection=c){cursor=0;effects=[];const tree=module.exports.PaperDesk({connection});for(const effect of effects)effect();return tree;}};
}
const button=(tree,label)=>[...nodes(tree)].find(n=>n.type==="button"&&text(n)===label);

test("desk disables outdated approval and submission with a fresh research recovery link",()=>{
  for(const status of ["pending","approved"])for(const input of ["history","agents"]) {
    const h=desk({status});if(input==="history")h.c.snapshot.research.version++;else h.c.snapshot.choices.version++;
    const tree=h.render(),review=button(tree,status==="pending"?"Review research approval":"Review paper submission");
    assert.equal(review.props.disabled,true);assert.match(text(tree),/Outdated/);assert.match(text(tree),/Research data or agent choices changed/);
    assert.ok([...nodes(tree)].some(n=>n.type==="a"&&n.props.href==="#markets"&&text(n)==="Open fresh stock research"));assert.deepEqual(h.calls,[]);
  }
});

test("already open approval and simulation confirmations cannot reuse changed history or agent inputs",async()=>{
  for(const status of ["pending","approved"])for(const input of ["history","agents"]) {
    const h=desk({status}),reviewLabel=status==="pending"?"Review research approval":"Review paper submission",confirmLabel=status==="pending"?"Confirm research approval":"Confirm local paper simulation";
    button(h.render(),reviewLabel).props.onClick();const oldConfirm=button(h.render(),confirmLabel);assert.equal(oldConfirm.props.disabled,false);
    const changed=structuredClone(h.c.snapshot);if(input==="history")changed.research.version++;else changed.choices.version++;
    const tree=h.render({...h.c,snapshot:changed});assert.equal(button(tree,confirmLabel).props.disabled,true);
    await oldConfirm.props.onClick();assert.deepEqual(h.calls,[]);
  }
});

test("captured review clicks and confirmations recheck changed state even before a rerender",async()=>{
  const h=desk(),review=button(h.render(),"Review research approval");h.c.snapshot.research.version++;
  review.props.onClick();assert.equal(button(h.render(),"Confirm research approval"),undefined);assert.deepEqual(h.calls,[]);
  const approved=desk({status:"approved"});button(approved.render(),"Review paper submission").props.onClick();
  const confirm=button(approved.render(),"Confirm local paper simulation");approved.c.snapshot.desk.blocker="Refresh stale positions";
  await confirm.props.onClick();assert.deepEqual(approved.calls,[]);
});

test("open confirmations recheck AI completion, expiry, review status and proposal removal",async()=>{
  for(const change of ["ai","expiry","review","removed"]) {
    const h=desk({status:"approved"});
    if(change==="ai"){
      const s=h.c.snapshot;s.choices.agents.owl="llm";s.llm.agents.owl={configured:true,freeConfirmed:true};
      const r=run(s);r.id="saved-run";r.stages=[{agent:"owl",status:"complete"}];
    }
    button(h.render(),"Review paper submission").props.onClick();const confirm=button(h.render(),"Confirm local paper simulation");
    if(change==="ai")h.c.snapshot.research.runs[0].stages[0].status="awaiting_llm";
    else if(change==="expiry")h.c.snapshot.reviews.items[0].expiresAt=new Date(now).toISOString();
    else if(change==="review")h.c.snapshot.reviews.items[0].status="rejected";
    else h.c.snapshot.desk.proposals=[];
    const tree=h.render();if(change!=="removed")assert.equal(button(tree,"Confirm local paper simulation").props.disabled,true);
    await confirm.props.onClick();assert.deepEqual(h.calls,[]);
  }
});

test("current generated and manual drafts preserve separate explicit approval and simulation",async()=>{
  for(const generated of [true,false]) {
    const h=desk({generated});if(!generated){h.c.snapshot.research.version++;h.c.snapshot.choices.version++;}
    let tree=h.render();assert.equal(button(tree,"Review research approval").props.disabled,false);
    button(tree,"Review research approval").props.onClick();await button(h.render(),"Confirm research approval").props.onClick();
    assert.deepEqual(h.calls,[["decide","draft","approved"]]);
    h.c.snapshot.reviews.items[0].status="approved";tree=h.render();button(tree,"Review paper submission").props.onClick();
    await button(h.render(),"Confirm local paper simulation").props.onClick();assert.deepEqual(h.calls.at(-1),["desk","execute",{id:"draft"}]);
  }
});
