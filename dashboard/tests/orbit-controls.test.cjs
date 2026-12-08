const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");
const jsx=(type,props)=>({type,props});
const source=fs.readFileSync(path.join(__dirname,"../components/cosmos/OrbitControls.tsx"),"utf8");
const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
const loaded={exports:{}};
const targets=[];
let selectedMarket="stocks";
new Function("exports","module","require","document",code)(loaded.exports,loaded,id=>{
  if(id==="react")return {useState:()=>[selectedMarket,value=>{selectedMarket=value;}]};
  if(id==="react/jsx-runtime")return {jsx,jsxs:jsx};
  assert.equal(id,"./Art");return {Icon:()=>null};
},{getElementById(id){return {scrollIntoView:options=>targets.push({id,options}),focus:options=>targets.push({focus:id,options})};}});

test("connected choice keyboard exploration skips disabled nodes and never selects on focus",()=>{
  const changes=[],focused=[];
  const items=[{id:"daily",label:"Daily"},{id:"intraday",label:"Intraday",disabled:true},{id:"weekly",label:"Weekly"},{id:"monthly",label:"Monthly"}];
  const node=loaded.exports.OrbitRail({label:"Choose a rhythm",items,value:"daily",onChange:id=>changes.push(id)});
  const controls=node.props.children;
  assert.equal(node.props.role,"group");assert.equal(node.props["aria-label"],"Choose a rhythm");
  assert.equal(controls[0].props["aria-pressed"],true);assert.equal(controls[1].props.disabled,true);
  const elements=["daily","weekly","monthly"].map(id=>({focus:()=>focused.push(id)}));
  const event=key=>({key,preventDefault(){},currentTarget:{parentElement:{querySelectorAll:()=>elements}}});
  controls[0].props.onKeyDown(event("ArrowRight"));
  controls[0].props.onKeyDown(event("ArrowLeft"));
  controls[2].props.onKeyDown(event("Home"));
  controls[2].props.onKeyDown(event("End"));
  controls[0].props.onKeyDown(event("Tab"));
  assert.deepEqual(focused,["weekly","monthly","daily","monthly"]);
  assert.deepEqual(changes,[]);
  controls[2].props.onClick();assert.deepEqual(changes,["weekly"]);
});

test("market satellites are an availability explorer, including honest unavailable destinations",()=>{
  let orbit=loaded.exports.MarketOrbit();
  let rail=orbit.props.children[1];
  assert.equal(rail.props.label,"Explore market availability");
  assert.equal(rail.props.items.length,6);
  assert.equal(rail.props.items.find(item=>item.id==="etfs").detail,"Supported");
  assert.equal(rail.props.items.find(item=>item.id==="crypto").detail,"Not available");
  rail.props.onChange("crypto");
  orbit=loaded.exports.MarketOrbit();
  assert.equal(orbit.props.children[1].props.value,"crypto");
  assert.match(JSON.stringify(orbit.props.children[2]),/not connected in this release/);
  assert.match(JSON.stringify(orbit.props.children[0]),/US stocks/);
  assert.equal(orbit.props.children[2].props.role,"status");
  rail.props.onChange("etfs");
  assert.match(JSON.stringify(loaded.exports.MarketOrbit().props.children[2]),/same paper workspace and saved timeframe/);
});

test("connection orbit targets the real setup headings and moves keyboard focus without changing settings",()=>{
  const orbit=loaded.exports.ConnectionOrbit({paired:true});
  const rail=orbit.props.children[1].props.children[1];
  assert.equal(rail.type,loaded.exports.OrbitRail);
  for(const item of rail.props.items) rail.props.onChange(item.id);
  assert.deepEqual(targets.filter(x=>x.focus).map(x=>x.focus),["paper-connection-title","paper-ai-connections-title","research-tools-title","paper-setup-title"]);
  assert.ok(targets.filter(x=>x.id).every(x=>x.options.behavior==="instant"));
  const disconnected=loaded.exports.ConnectionOrbit();
  const choices=disconnected.props.children[1].props.children[1].props.items;
  assert.equal(choices.find(item=>item.id==="paper-setup-title").disabled,true,"An unpaired workspace has no limit form to navigate to");
});
