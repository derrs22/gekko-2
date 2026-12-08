const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");

const agents=["gekko","hawk","owl","beaver","octopus"];
function runtime(filename) {
  let slots=[],cursor=0;
  const states=new Map();
  const react={useState(initial){const i=cursor++,state=slots;if(!(i in state)) state[i]=typeof initial==="function"?initial():initial;return [state[i],value=>{state[i]=typeof value==="function"?value(state[i]):value;}];},useRef(initial){return slots[cursor++]??={current:initial};},useEffect(){}};
  const jsx=(type,props,key)=>({type,props,key});
  const feedback=()=>null;
  const loaded={exports:{}};
  const source=fs.readFileSync(path.join(__dirname,`../components/cosmos/${filename}.tsx`),"utf8");
  const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const requireModule=id=>{
    if(id==="react") return react;
    if(id==="react/jsx-runtime") return {jsx,jsxs:jsx};
    if(id==="./data") return {AGENTS:agents.map(id=>({id,name:id[0].toUpperCase()+id.slice(1)}))};
    if(id==="./ResearchEvidence") return require("./research-evidence-fixture.cjs");
    if(id==="./ResearchAssumptions") return {ResearchAssumptions:()=>null};
    assert.equal(id,"./PaperConnection");return {PaperFeedback:feedback,usePaperClock:()=>Date.parse("2026-10-07T12:00:00Z"),aiConnectionReady:require("./ai-connection-fixture.cjs")};
  };
  class Input {constructor(value){this.value=value;}}
  class Data {constructor(form){this.form=form;}get(name){return name==="key"?this.form.keyInput.value:this.form.values[name];}}
  new Function("exports","module","require","FormData","HTMLInputElement","crypto",code)(loaded.exports,loaded,requireModule,Data,Input,{randomUUID:()=>"explanation-test"});
  function* nodes(node){if(Array.isArray(node)){for(const child of node)yield*nodes(child);}else if(node?.props){yield node;yield*nodes(node.props.children);}}
  return {exports:loaded.exports,Input,nodes,render(component,props,key="main"){cursor=0;if(!states.has(key))states.set(key,[]);slots=states.get(key);return component(props);},get slots(){return slots;}};
}
function connections() {
  const r=runtime("PaperConnection"),calls=[];
  let active="gekko";
  const connection={busy:false,error:"",snapshot:{workspace:"fixture",llm:{agents:Object.fromEntries(agents.map(agent=>[agent,{configured:false,freeConfirmed:false,model:"",revision:agent+"-1"}]))}},connectLLM:async body=>{calls.push(body);return true;}};
  function controls() {
    const wrapper=r.render(r.exports.PaperAgentAIConnection,{connection,agent:active},"wrapper");
    const outer=[...r.nodes(wrapper)],nested=outer.find(node=>typeof node.type==="function" && node.type.name==="AgentAIConnectionForm");
    const tree=r.render(nested.type,nested.props,nested.key),fields=[...r.nodes(tree)];
    return {key:nested.key,fields,billing:fields.find(node=>node.type==="select"),refresh:outer.find(node=>node.props.children==="Refresh workspace before reconnecting"),feedback:outer.find(node=>node.type?.name==="PaperFeedback"),form:fields.find(node=>node.type==="form"),password:fields.find(node=>node.props.type==="password"),model:fields.find(node=>node.props.name==="model"),remove:fields.find(node=>node.props.children==="Remove connection"),save:fields.find(node=>node.props.children==="Connect my key")};
  }
  function form(secret="test-secret-only") {return {keyInput:new r.Input(secret),values:{model:"fixture/model:free",free:"on"},elements:{namedItem(){return this.owner.keyInput;}},reset(){this.keyInput.value="";this.resetCount=(this.resetCount??0)+1;}};}
  return {r,calls,connection,controls,setAgent(agent){active=agent;},form(secret){const f=form(secret);f.elements.owner=f;return f;},submit(form,control=controls()){return control.form.props.onSubmit({preventDefault(){},currentTarget:form});}};
}

test("each inline AI form sends only its own agent and clears the secret before the request, including failure",async()=>{
  const h=connections();
  for(const agent of agents){
    h.setAgent(agent);const controls=h.controls(),form=h.form(`${agent}-private-fixture`);
    assert.equal(controls.password.props.type,"password");assert.equal(controls.password.props.autoComplete,"off");
    assert.equal(controls.password.props.id,`${agent}-ai-key`);
    h.connection.connectLLM=async body=>{assert.equal(form.keyInput.value,"");h.calls.push(body);return false;};
    await h.submit(form,controls);
    assert.deepEqual(h.calls.at(-1),{agent,key:`${agent}-private-fixture`,model:"fixture/model:free",freeConfirmed:true,billingMode:"free",paidConfirmed:false});
    assert.equal(form.keyInput.value,"");assert.equal(form.resetCount,undefined);
    assert.ok(!JSON.stringify(h.r.slots).includes("private-fixture"));
  }
});

test("paid model connection requires its own billing acknowledgement and stays scoped to the chosen agent",async()=>{
  const h=connections();h.setAgent("beaver");h.controls().billing.props.onChange({target:{value:"paid"}});
  const c=h.controls(),form=h.form("fictional-paid-key");form.values={model:"provider/paid-model",paid:"on"};
  const ack=c.fields.find(node=>node.props.name==="paid");assert.equal(ack.props.required,true);
  assert.equal(c.fields.find(node=>node.props.name==="free"),undefined);
  await h.submit(form,c);
  assert.deepEqual(h.calls[0],{agent:"beaver",key:"fictional-paid-key",model:"provider/paid-model",billingMode:"paid",freeConfirmed:false,paidConfirmed:true});
});

test("all five agents expose local memory and pending lessons require an explicit review action",async()=>{
  const r=runtime("PaperAgentMemory"),calls=[];
  const memory={version:3,learningEnabled:true,profile:{goal:"Learn",horizon:"Long term",style:"Simple"},agents:Object.fromEntries(agents.map(agent=>[agent,{items:[{id:agent,text:"Prefer uncertainty",kind:"lesson",sourceId:"feedback",at:"2026-10-07T12:00:00Z",status:"pending"}]}]))};
  const connection={busy:false,error:"",snapshot:{agentMemory:memory},memoryAction:async body=>{calls.push(body);return true;}};
  for(const agent of agents){
    const tree=r.render(r.exports.PaperAgentMemory,{connection,agent},agent),nodes=[...r.nodes(tree)];
    assert.ok(nodes.some(node=>node.props.children==="Your portfolio personality"));
    const approve=nodes.find(node=>node.props.children==="Remember lesson");assert.ok(approve);assert.equal(calls.length,agents.indexOf(agent));
    await approve.props.onClick();assert.deepEqual(calls.at(-1),{op:"approve",agent,id:agent});
  }
  connection.busy=true;const tree=r.render(r.exports.PaperAgentMemory,{connection,agent:"owl"},"owl");
  assert.ok([...r.nodes(tree)].filter(node=>node.type==="button").every(node=>node.props.disabled));
});

test("note changes preserve a personality draft; saved profile or learning changes refresh it",async()=>{
  const r=runtime("PaperAgentMemory"),calls=[];
  const memory={version:1,learningEnabled:true,profile:{goal:"Learn",horizon:"Long term",style:"Simple"},agents:{gekko:{items:[{id:"suggestion",text:"Prefer uncertainty",kind:"lesson",at:"2026-10-07T12:00:00Z",status:"pending"}]}}};
  const connection={busy:false,error:"",snapshot:{workspace:"fixture",agentMemory:memory},memoryAction:async body=>{
    calls.push(body);memory.version++;
    if(body.op==="add")memory.agents.gekko.items.push({id:"user-note",text:body.text,kind:"user",at:"2026-10-07T12:00:00Z",status:"approved"});
    if(body.op==="approve")memory.agents.gekko.items.find(item=>item.id===body.id).status="approved";
    return true;
  }};
  function controls(){
    const tree=r.render(r.exports.PaperAgentMemory,{connection,agent:"gekko"}),nodes=[...r.nodes(tree)];
    const forms=nodes.filter(node=>node.type==="form");
    return {profile:forms[0],note:forms[1],approve:nodes.find(node=>node.props.children==="Remember lesson")};
  }
  const original=controls().profile;
  // These are unsaved DOM values, independent of the server's defaultValue props.
  const draft={values:{goal:"My unsaved goal",horizon:"Five years",style:"More detail",learning:"on"}};
  await controls().note.props.onSubmit({preventDefault(){},currentTarget:{values:{note:"Show fees first."},reset(){}}});
  assert.equal(controls().profile.key,original.key,"Adding a note must retain the mounted profile form and its DOM draft");
  await controls().approve.props.onClick();
  assert.equal(controls().profile.key,original.key,"Approving a lesson must retain the mounted profile form");
  memory.version++;memory.agents.gekko.items.push({id:"new-lesson",text:"New pending feedback",kind:"lesson",at:"2026-10-07T12:00:00Z",status:"pending"});
  assert.equal(controls().profile.key,original.key,"Background learning must retain the draft too");
  await controls().profile.props.onSubmit({preventDefault(){},currentTarget:draft});
  assert.deepEqual(calls.at(-1),{op:"profile",goal:"My unsaved goal",horizon:"Five years",style:"More detail",learningEnabled:true});
  memory.profile={goal:"Saved elsewhere",horizon:"Two years",style:"Concise"};memory.version++;
  const refreshed=controls().profile;
  assert.notEqual(refreshed.key,original.key,"An actual saved profile change must refresh uncontrolled fields");
  assert.equal([...r.nodes(refreshed)].find(node=>node.props.name==="goal").props.defaultValue,"Saved elsewhere");
  memory.learningEnabled=false;memory.version++;
  const optedOut=controls().profile;
  assert.notEqual(optedOut.key,refreshed.key);
  assert.equal([...r.nodes(optedOut)].find(node=>node.props.name==="learning").props.defaultChecked,false);
});

test("switching an agent or rotating its connection remounts drafts, while removal and repeated submits stay scoped",async()=>{
  const h=connections();
  const initial=h.controls().key;
  h.setAgent("owl");h.connection.snapshot.llm.agents.owl={configured:true,freeConfirmed:true,model:"owl/model:free",revision:"o1"};
  let controls=h.controls();assert.notEqual(controls.key,initial);assert.equal(controls.model.props.defaultValue,"owl/model:free");
  const form=h.form();let finish;
  h.connection.connectLLM=body=>{h.calls.push(body);return new Promise(resolve=>{finish=resolve;});};
  const pending=h.submit(form,controls);await h.submit(form,controls);assert.equal(h.calls.length,1);
  finish(true);await pending;assert.equal(form.resetCount,1);
  const oldKey=controls.key;h.connection.snapshot.llm.agents.owl.revision="o2";assert.notEqual(h.controls().key,oldKey);
  assert.match(h.controls().feedback.props.message,/Owl’s AI connection configured/);
  h.setAgent("hawk");assert.equal(h.controls().feedback.props.message,"");h.setAgent("owl");
  h.connection.connectLLM=async body=>{h.calls.push(body);return true;};
  controls=h.controls();await controls.remove.props.onClick({currentTarget:{form}});
  assert.deepEqual(h.calls.at(-1),{agent:"owl",key:"",model:"",freeConfirmed:false});
  h.connection.error="Refresh first";assert.equal(h.controls().save.props.disabled,true);
  await h.submit(h.form());assert.equal(h.calls.length,2);
  h.connection.refresh=async()=>{h.connection.error="";};
  await h.controls().refresh.props.onClick();assert.equal(h.controls().save.props.disabled,false);
  h.connection.snapshot=null;
  const unpaired=h.r.render(h.r.exports.PaperAgentAIConnection,{connection:h.connection,agent:"hawk"},"wrapper");
  assert.ok(![...h.r.nodes(unpaired)].some(node=>node.props.type==="password"));
});

test("research explains the chosen agent only and requires renewed consent for a changed key or frozen run",async()=>{
  const r=runtime("PaperResearch"),calls=[];
  const run={id:"run-1",at:"2026-10-07T12:00:00Z",expiresAt:"2026-10-07T13:00:00Z",historyVersion:1,agentVersion:1,settingsVersion:1,libraryVersion:1,configVersion:1,stages:[],candidates:[],promoted:[]};
  const connection={busy:false,error:"",snapshot:{workspace:"fixture",configVersion:1,researchTools:{ready:true,revision:"tools-1"},research:{version:1,runs:[run],windows:[]},choices:{version:1},desk:{settings:{version:1}},library:{version:1,selected:["trend"]},llm:{agents:{gekko:{configured:true,freeConfirmed:true,model:"gekko/model:free",revision:"g1"},owl:{configured:true,freeConfirmed:true,model:"owl/model:free",revision:"o1"}},requestsToday:0,dailyLimit:40,items:[]}},researchAction:async(endpoint,body)=>{calls.push({endpoint,body});return true;}};
  function controls(){const tree=r.render(r.exports.PaperResearch,{connection,openDesk(){}});const form=[...r.nodes(tree)].find(node=>node.type==="form" && [...r.nodes(node)].some(child=>child.props.name==="agent"));const fields=[...r.nodes(form)];return {form,agent:fields.find(node=>node.props.name==="agent"),consent:fields.find(node=>node.props.type==="checkbox"),submit:fields.find(node=>node.type==="button")};}
  const submit=()=>controls().form.props.onSubmit({preventDefault(){}});
  controls().consent.props.onChange({target:{checked:true}});
  controls().agent.props.onChange({target:{value:"hawk"}});assert.equal(controls().consent,undefined);
  await submit();assert.equal(calls.length,0);
  controls().agent.props.onChange({target:{value:"owl"}});assert.equal(controls().consent.props.checked,false);
  controls().consent.props.onChange({target:{checked:true}});connection.snapshot.llm.agents.owl.revision="o2";
  assert.equal(controls().consent.props.checked,false);await submit();assert.equal(calls.length,0);
  controls().consent.props.onChange({target:{checked:true}});run.id="run-2";
  assert.equal(controls().consent.props.checked,false);await submit();assert.equal(calls.length,0);
  controls().consent.props.onChange({target:{checked:true}});await submit();
  assert.deepEqual(calls,[{endpoint:"explain",body:{id:"explanation-test",runId:"run-2",agent:"owl",consent:true,contextConsent:true}}]);
  assert.equal(controls().consent.props.checked,false);
});
