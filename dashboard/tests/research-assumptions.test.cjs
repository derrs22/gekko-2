const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");

function* nodes(node){if(Array.isArray(node)){for(const child of node)yield* nodes(child);}else if(node?.props){yield node;yield* nodes(node.props.children);}}
function text(node){return Array.isArray(node)?node.map(text).join(" "):node?.props?text(node.props.children):typeof node==="string"||typeof node==="number"?String(node):"";}
function runtime(filename){
  const slots=[];let cursor=0;
  const react={useState(initial){const i=cursor++;if(!(i in slots))slots[i]=initial;return[slots[i],value=>slots[i]=value];},useRef(initial){return slots[cursor++]??={current:initial};},useEffect(){cursor++;}};
  const jsx=(type,props,key)=>({type,props,key}),feedback=()=>null,assumptions=()=>null;
  const loaded={exports:{}};
  const source=fs.readFileSync(path.join(__dirname,`../components/cosmos/${filename}.tsx`),"utf8");
  const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const requireModule=id=>{
    if(id==="react")return react;
    if(id==="react/jsx-runtime")return{jsx,jsxs:jsx};
    if(id==="./PaperConnection")return{PaperFeedback:feedback,usePaperClock:()=>Date.parse("2026-10-19T12:00:00Z"),aiConnectionReady:()=>false};
    if(id==="./ResearchEvidence")return require("./research-evidence-fixture.cjs");
    if(id==="./ResearchAssumptions")return{ResearchAssumptions:assumptions};
    if(id==="./ResearchHistoryFit")return{researchHistoryFit:()=>[]};
    if(id==="./data")return{AGENTS:[]};
    if(id.endsWith(".css"))return{};
    assert.fail(`Unexpected import ${id}`);
  };
  class Data{constructor(form){this.values=form.values;}get(name){return this.values[name];}}
  new Function("exports","module","require","FormData","crypto",code)(loaded.exports,loaded,requireModule,Data,{randomUUID:()=>"shared-assumptions-run"});
  const c={busy:false,error:"",notice:"",snapshot:{workspace:"fictional",configVersion:1,scanner:{version:3,enabled:false,intervalMinutes:45,quantity:"1",stopPercent:"2",latest:null},research:{version:1,windows:[{symbol:"NVDA",count:200}],runs:[]},desk:{settings:{version:1},quotes:[]},choices:{version:1,agents:{}},library:{version:1,selected:["trend"]},historySource:{configured:true,freePlanConfirmed:true}}};
  const render=(props={})=>{cursor=0;return loaded.exports[filename]({connection:c,openDesk(){},renderChart:()=>null,...props});};
  return{c,render,feedback,assumptions};
}
const form=tree=>[...nodes(tree)].find(n=>n.type==="form"&&n.props["aria-label"]==="Saved research assumptions");
const submit=(target,values={quantity:"5",stopPercent:"5"})=>target.props.onSubmit({preventDefault(){},currentTarget:{values}});

test("saving shared assumptions preserves scanner authority and schedule, guards duplicates and updates summary",async()=>{
  for(const enabled of [false,true]){
    const h=runtime("ResearchAssumptions"),calls=[];let finish;
    h.c.snapshot.scanner.enabled=enabled;
    h.c.saveScanner=body=>{calls.push(body);return new Promise(resolve=>finish=resolve);};
    const before=form(h.render()),pending=submit(before);
    await submit(before);
    assert.deepEqual(calls,[{enabled,intervalMinutes:45,quantity:"5",stopPercent:"5"}]);
    assert.equal(form(h.render()).props["aria-busy"],true);
    assert.ok([...nodes(form(h.render()))].filter(n=>n.type==="input"||n.type==="button").every(n=>n.props.disabled));
    finish(true);await pending;
    h.c.snapshot.scanner={...h.c.snapshot.scanner,version:4,quantity:"5",stopPercent:"5"};
    const tree=h.render();
    assert.match(text(tree),/Research assumptions ·\s+5\s+shares\s+·\s+5\s*% planned stop/);
    assert.match(text(tree),/Saving does not turn automatic research on or off/);
    assert.match(text(tree),enabled?/Automatic research is on and uses these values too/:/Automatic research is off/);
    assert.equal(form(tree).key,4);
    assert.match([...nodes(tree)].find(n=>n.type===h.feedback).props.message,/assumptions saved/);
  }
});

test("failed or thrown saves leave the same draft form and saved values, then allow retry",async()=>{
  const h=runtime("ResearchAssumptions"),calls=[];
  let attempt=0;
  h.c.saveScanner=async body=>{calls.push(body);attempt++;if(attempt===1)return false;if(attempt===2)throw Error("offline");return true;};
  for(let n=0;n<2;n++){
    await submit(form(h.render()));
    const tree=h.render();
    assert.equal(form(tree).key,3,"A failed request must not remount/reset the user's uncontrolled inputs");
    assert.equal(h.c.snapshot.scanner.quantity,"1");
    assert.match([...nodes(tree)].find(n=>n.type===h.feedback).props.error,/not saved.*entered values remain/);
    assert.equal([...nodes(form(tree))].find(n=>n.type==="button").props.disabled,false);
  }
  await submit(form(h.render()));assert.equal(calls.length,3);
  assert.equal([...nodes(h.render())].find(n=>n.type===h.feedback).props.error,"");
  h.c.busy=true;await submit(form(h.render()));assert.equal(calls.length,3);
  h.c.busy=false;h.c.error="Refresh first";await submit(form(h.render()));assert.equal(calls.length,3);
});

test("detailed research uses the same newly saved values as Markets, and schedule changes preserve them",async()=>{
  const h=runtime("PaperResearch"),calls=[];
  h.c.snapshot.scanner={...h.c.snapshot.scanner,version:4,quantity:"5",stopPercent:"5"};
  h.c.researchAction=async(endpoint,body)=>{calls.push([endpoint,body]);return true;};
  h.c.saveScanner=async body=>{calls.push(["scanner",body]);return true;};
  let tree=h.render(),all=[...nodes(tree)];
  assert.ok(all.some(n=>n.type===h.assumptions&&n.props.connection===h.c));
  assert.equal(all.filter(n=>n.type==="input"&&["quantity","stopPercent"].includes(n.props.name)).length,0,"No competing one-run or automation quantity fields");
  const runForm=all.find(n=>n.type==="form"&&n.props["aria-label"]==="Run saved research checks");
  await submit(runForm,{});
  assert.equal(calls[0][0],"run");assert.equal(calls[0][1].quantity,"5");assert.equal(calls[0][1].stopPercent,"5");
  const schedule=all.find(n=>n.type==="form"&&[...nodes(n)].some(child=>child.props.name==="interval"));
  await submit(schedule,{interval:"60",enabled:"on"});
  assert.deepEqual(calls[1],["scanner",{enabled:true,intervalMinutes:60,quantity:"5",stopPercent:"5"}]);
  h.c.busy=true;await submit([...nodes(h.render())].find(n=>n.type==="form"&&n.props["aria-label"]==="Run saved research checks"),{});assert.equal(calls.length,2);

  const market=runtime("StockResearchWorkspace");market.c=h.c;
  // The component receives the exact shared connection, rather than separate draft assumptions.
  const stockTree=market.render({connection:h.c});
  assert.ok([...nodes(stockTree)].some(n=>n.type===market.assumptions&&n.props.connection===h.c));
  assert.doesNotMatch(text(stockTree),/Change research assumptions/);
});
