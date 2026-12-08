const {test}=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript");
function harness() {
  const slots=[];let cursor=0;
  const react={useState(value){const i=cursor++;if(!(i in slots))slots[i]=value;return [slots[i],value=>{slots[i]=value;}];},useRef(value){return slots[cursor++]??={current:value};}};
  const jsx=(type,props)=>({type,props}),loaded={exports:{}};
  const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,"../components/cosmos/PaperChartConnection.tsx"),"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  class Data {constructor(form){this.values={...form.values};}get(name){return this.values[name];}}
  new Function("exports","require","FormData",code)(loaded.exports,id=>id==="react"?react:id==="react/jsx-runtime"?{jsx,jsxs:jsx}:{PaperFeedback:()=>null},Data);
  function* walk(node){if(Array.isArray(node)){for(const child of node)yield*walk(child);}else if(node?.props){yield node;yield*walk(node.props.children);}}
  return {slots,controls(connection){cursor=0;return [...walk(loaded.exports.PaperChartConnection({connection}))];}};
}
function form(){const values={key:"fictional-chart-key",secret:"fictional-chart-secret",freeConfirmed:"on"};return {values,querySelectorAll(){return ["key","secret"].map(name=>({set value(v){values[name]=v;}}));},reset(){this.resetCalled=true;}};}
test("chart form clears both password fields before sending, even on failure, without retaining secrets",async()=>{
  const h=harness(),draft=form();let calls=0;
  const c={snapshot:{historySource:{configured:false}},busy:false,error:"",researchAction:async(endpoint,body)=>{
    calls++;assert.equal(endpoint,"history-connection");assert.equal(draft.values.key,"");assert.equal(draft.values.secret,"");
    assert.deepEqual(body,{key:"fictional-chart-key",secret:"fictional-chart-secret",freeConfirmed:true});return false;}};
  const controls=h.controls(c);
  assert.equal(controls.filter(node=>node.props.type==="password" && node.props.autoComplete==="off").length,2);
  await controls.find(node=>node.type==="form").props.onSubmit({preventDefault(){},currentTarget:draft});
  assert.equal(calls,1);assert.ok(!JSON.stringify(h.slots).includes("fictional-chart"));
});
test("chart setup makes no request on render, blocks busy submission and removes only the chart connection",async()=>{
  const h=harness(),calls=[];
  const c={snapshot:{historySource:{configured:true,freePlanConfirmed:true}},busy:true,error:"",researchAction:async(...args)=>{calls.push(args);return true;}};
  const controls=h.controls(c);assert.equal(calls.length,0);
  await controls.find(node=>node.type==="form").props.onSubmit({preventDefault(){},currentTarget:form()});
  assert.equal(calls.length,0);c.busy=false;
  await h.controls(c).find(node=>node.props.children==="Remove chart connection").props.onClick();
  assert.deepEqual(calls,[["history-connection",{key:"",secret:"",freeConfirmed:false}]]);
});

test("remembering chart credentials is explicit, encrypted-store dependent and never prefills a password",async()=>{
  const h=harness(),calls=[];
  const c={snapshot:{historySource:{configured:true,freePlanConfirmed:true},credentialStorage:{available:true,rememberedSlots:["alpaca-history"],error:"",restoreError:""}},busy:false,error:"",researchAction:async(...args)=>{calls.push(args);return true;}};
  let controls=h.controls(c);assert.ok(controls.some(node=>node.props.children==="Forget saved chart connection"));
  assert.ok(controls.filter(node=>node.props.type==="password").every(node=>node.props.value===undefined&&node.props.defaultValue===undefined));
  const draft=form();draft.values.remember="on";await controls.find(node=>node.type==="form").props.onSubmit({preventDefault(){},currentTarget:draft});
  assert.equal(calls[0][1].remember,true);assert.ok(!JSON.stringify(h.slots).includes("fictional-chart"));
  c.snapshot.credentialStorage.available=false;controls=h.controls(c);assert.equal(controls.find(node=>node.props.name==="remember").props.disabled,true);
  const second=form();second.values.remember="on";await controls.find(node=>node.type==="form").props.onSubmit({preventDefault(){},currentTarget:second});
  assert.equal("remember" in calls[1][1],false,"Unavailable storage must not make an implicit remembering request");
  c.snapshot.historySource.configured=false;controls=h.controls(c);
  assert.equal(controls.find(node=>node.props.children==="Forget saved chart connection").props.disabled,false,"A failed restore must still allow forgetting the saved credential");
  await controls.find(node=>node.props.children==="Forget saved chart connection").props.onClick();
  assert.deepEqual(calls.at(-1),["history-connection",{key:"",secret:"",freeConfirmed:false}]);
});
