const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");
const now=Date.parse("2026-10-17T12:00:00Z");
function* nodes(node){if(Array.isArray(node)){for(const child of node)yield*nodes(child);}else if(node?.props){yield node;yield*nodes(node.props.children);}}
function text(node){return Array.isArray(node)?node.map(text).join(" "):node?.props?text(node.props.children):typeof node==="string"?node:"";}
function moduleHarness(file) {
  const slots=[];let cursor=0;
  const react={useState(value){const i=cursor++;if(!(i in slots))slots[i]=value;return [slots[i],value=>{slots[i]=typeof value==="function"?value(slots[i]):value;}];},useRef(value){return slots[cursor++]??={current:value};},useEffect(){cursor++;}};
  const jsx=(type,props)=>({type,props}),loaded={exports:{}};
  const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,`../components/cosmos/${file}.tsx`),"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  class FormData {constructor(form){this.values={...form.values};}get(name){return this.values[name];}}
  new Function("exports","module","require","FormData",code)(loaded.exports,loaded,id=>{
    if(id==="react")return react;
    if(id==="react/jsx-runtime")return {jsx,jsxs:jsx};
    if(id==="./PaperConnection")return {usePaperClock:()=>now,PaperFeedback:()=>null};
    if(id==="./ResearchEvidence")return {ResearchNewsFeed:()=>null};
    assert.equal(id,"./firstSession");return {};
  },FormData);
  return {slots,render(props){cursor=0;return loaded.exports[file](props);}};
}
const privateForm=values=>({values,querySelectorAll(){return ["key","secret"].map(name=>({set value(value){values[name]=value;}}));},reset(){this.resetCalled=true;}});
const tools=()=>({selected:"openbb",ready:true,revision:"one",connections:{openbb:{configured:true},finnhub:{configured:true},alpaca:{configured:true}},items:[]});

test("news account remembering uses the selected provider and clears all entered secrets before request",async()=>{
  const h=moduleHarness("PaperResearchTools"),calls=[];
  const c={snapshot:{researchTools:tools(),credentialStorage:{available:true,rememberedSlots:["research:finnhub"],error:"",restoreError:""}},busy:false,error:"",toolAction:async(...args)=>{calls.push(args);return true;}};
  let tree=h.render({connection:c});assert.deepEqual(calls,[]);assert.match(text(tree),/saved encrypted on this computer/);
  const account=tree=>[...nodes(tree)].find(node=>node.type==="form"&&[...nodes(node)].some(field=>field.props.name==="key"));
  const draft=privateForm({key:"fictional-news-key",secret:"fictional-news-secret",confirmed:"on",remember:"on"});
  await account(tree).props.onSubmit({preventDefault(){},currentTarget:draft});
  assert.equal(draft.values.key,"");assert.equal(draft.values.secret,"");
  assert.deepEqual(calls[0],["connection",{provider:"finnhub",key:"fictional-news-key",secret:"fictional-news-secret",confirmed:true,remember:true}]);
  assert.ok(!JSON.stringify(h.slots).includes("fictional-news"));
  tree=h.render({connection:c});[...nodes(tree)].find(node=>node.type==="select").props.onChange({target:{value:"alpaca"}});
  const second=privateForm({key:"fictional-other-key",secret:"fictional-other-secret",confirmed:"on"});
  await account(h.render({connection:c})).props.onSubmit({preventDefault(){},currentTarget:second});
  assert.equal(calls[1][1].provider,"alpaca");assert.equal("remember" in calls[1][1],false);
});

test("saved news credentials can be forgotten without provider calls or secret prefills",async()=>{
  const h=moduleHarness("PaperResearchTools"),calls=[];
  const c={snapshot:{researchTools:tools(),credentialStorage:{available:true,rememberedSlots:["research:finnhub"],error:"",restoreError:""}},busy:false,error:"",toolAction:async(...args)=>{calls.push(args);return true;}};
  c.snapshot.researchTools.connections.finnhub.configured=false;
  let tree=h.render({connection:c});
  assert.ok([...nodes(tree)].filter(node=>node.props.type==="password").every(node=>node.props.defaultValue===undefined&&node.props.value===undefined));
  assert.equal([...nodes(tree)].find(node=>node.type==="button"&&text(node)==="Forget saved research connection").props.disabled,false);
  await [...nodes(tree)].find(node=>node.type==="button"&&text(node)==="Forget saved research connection").props.onClick();
  assert.deepEqual(calls,[["connection",{provider:"finnhub",key:"",secret:"",confirmed:false}]]);
  c.snapshot.credentialStorage.error="Secure store could not be read";tree=h.render({connection:c});
  assert.equal([...nodes(tree)].find(node=>node.props.name==="remember").props.disabled,true);assert.match(text(tree),/Secure store could not be read/);
});

test("paper desk fetches an IEX observation directly with normalized ticker and guards duplicate submissions",async()=>{
  const h=moduleHarness("PaperDesk"),calls=[];let resolve;
  const c={snapshot:{historySource:{configured:true,freePlanConfirmed:true},desk:{settings:{version:1},quotes:[],proposals:[],account:null,blocker:""},reviews:{items:[]},library:{selected:["trend"]},quoteSource:{selected:"manual"}},busy:false,error:"",fetchCurrentPrice:symbol=>{calls.push(symbol);return new Promise(done=>{resolve=done;});}};
  let tree=h.render({connection:c,prefill:{symbol:"NVDA",side:"buy"}});
  const currentForm=tree=>[...nodes(tree)].find(node=>node.type==="form"&&node.props["aria-label"]==="Fetch current IEX price");
  assert.ok(currentForm(tree));assert.match(text(tree),/Advanced · Enter a price manually/);assert.deepEqual(calls,[]);
  assert.equal([...nodes(currentForm(tree))].find(node=>node.type==="input").props.defaultValue,"NVDA");
  const event={preventDefault(){},currentTarget:{values:{symbol:" nvda "}}};
  const first=currentForm(tree).props.onSubmit(event);await currentForm(tree).props.onSubmit(event);assert.deepEqual(calls,["NVDA"]);
  resolve(true);await first;tree=h.render({connection:c});
  assert.ok([...nodes(tree)].some(node=>node.type!=="form"&&node.props.message?.includes("NVDA IEX observation checked")));
  c.snapshot.historySource.configured=false;assert.equal(currentForm(h.render({connection:c})),undefined);
});

test("paper observations show their actual provider and full source timestamp, never relabel IEX as Finnhub",()=>{
  const h=moduleHarness("PaperDesk");
  const at=new Date(now-1000).toISOString();
  const c={snapshot:{historySource:{configured:false},desk:{settings:{version:1},quotes:[{id:"iex",symbol:"NVDA",provider:"alpaca_iex",price:"132.75",effectiveAt:at}],proposals:[],account:null,blocker:""},reviews:{items:[]},library:{selected:["trend"]},quoteSource:{selected:"manual"}},busy:false,error:""};
  const tree=h.render({connection:c});assert.match(text(tree),/Alpaca IEX/);assert.doesNotMatch(text(tree),/Finnhub source/);assert.ok([...nodes(tree)].some(node=>node.type==="time"&&node.props.dateTime===at));
});

test("an already connected chart account can be remembered without copying either secret again",async()=>{
  const h=moduleHarness("PaperChartConnection"),calls=[];let resolve;
  const c={snapshot:{historySource:{configured:true,freePlanConfirmed:true},credentialStorage:{available:true,rememberedSlots:[],error:""}},busy:false,error:"",rememberConnection:slot=>{calls.push(slot);return new Promise(done=>{resolve=done;});},researchAction(){throw Error("Remembering an existing key must not reconnect or request provider data");}};
  const button=tree=>[...nodes(tree)].find(node=>node.type==="button"&&text(node)==="Remember this connection");
  let tree=h.render({connection:c});assert.deepEqual(calls,[]);assert.ok(button(tree));
  const pending=button(tree).props.onClick();await button(tree).props.onClick();assert.deepEqual(calls,["alpaca-history"]);
  resolve(true);await pending;tree=h.render({connection:c});assert.ok([...nodes(tree)].some(node=>node.props.message?.includes("No need to copy its key again")));
  assert.ok([...nodes(tree)].filter(node=>node.props.type==="password").every(node=>node.props.value===undefined&&node.props.defaultValue===undefined));
  c.busy=true;assert.equal(button(h.render({connection:c})).props.disabled,true);c.busy=false;
  c.snapshot.credentialStorage.rememberedSlots=["alpaca-history"];assert.equal(button(h.render({connection:c})),undefined);
  c.snapshot.credentialStorage.rememberedSlots=[];c.snapshot.credentialStorage.available=false;assert.equal(button(h.render({connection:c})),undefined);
});

test("existing news accounts remember their own slots and never offer a pointless keyless OpenBB save",async()=>{
  const h=moduleHarness("PaperResearchTools"),calls=[];
  const c={snapshot:{researchTools:tools(),credentialStorage:{available:true,rememberedSlots:[],error:""}},busy:false,error:"",rememberConnection:async slot=>{calls.push(slot);return true;},toolAction(){throw Error("Remembering must not select, reconnect or contact a provider");}};
  const buttons=tree=>[...nodes(tree)].filter(node=>node.type==="button"&&text(node)==="Remember this connection");
  let tree=h.render({connection:c});assert.equal(buttons(tree).length,2);assert.deepEqual(calls,[]);
  await buttons(tree)[0].props.onClick();await buttons(tree)[1].props.onClick();assert.deepEqual(calls,["research:finnhub","research:alpaca"]);
  c.snapshot.credentialStorage.rememberedSlots=["research:finnhub"];tree=h.render({connection:c});assert.equal(buttons(tree).length,1);
  c.busy=true;assert.equal(buttons(h.render({connection:c}))[0].props.disabled,true);c.busy=false;
  c.snapshot.researchTools.connections.alpaca.configured=false;assert.equal(buttons(h.render({connection:c})).length,0);
});
