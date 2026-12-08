"use client";
import { useId, useRef, useState } from "react";
import type { AgentId } from "./Art";
import { AGENTS } from "./data";
import { PaperFeedback, type Connection } from "./PaperConnection";
import "./agent-rules.css";

type Condition = {metric:string;operator:string;value:string};
type Rule = {notes:string;conditions:Condition[]};
const METRICS = [
  {id:"close",label:"Bar close",minimum:0,maximum:100000000,help:"Price: 0 to 100,000,000."},
  {id:"sma20",label:"20-bar average",minimum:0,maximum:100000000,help:"Price: 0 to 100,000,000."},
  {id:"sma50",label:"50-bar average",minimum:0,maximum:100000000,help:"Price: 0 to 100,000,000."},
  {id:"sma200",label:"200-bar average",minimum:0,maximum:100000000,help:"Price: 0 to 100,000,000."},
  {id:"rsi14",label:"RSI (14)",minimum:0,maximum:100,help:"RSI: 0 to 100."},
  {id:"roc20",label:"20-bar return",minimum:-100,maximum:1000000,help:"Percentage points: 5 means 5%. Range: −100 to 1,000,000."},
  {id:"volume",label:"Bar volume",minimum:0,maximum:1000000000000,help:"Volume: 0 to 1,000,000,000,000."},
];
const OPERATORS = [
  {id:"gt",label:"is greater than"}, {id:"gte",label:"is at least"},
  {id:"lt",label:"is less than"}, {id:"lte",label:"is at most"},
];
function conditionError(condition:Condition) {
  const metric=METRICS.find(item=>item.id===condition.metric);
  if(!metric || !OPERATORS.some(item=>item.id===condition.operator)) return "Choose a supported metric and comparison.";
  const value=condition.value.trim();
  if(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(value) || !Number.isFinite(Number(value))) return "Enter a finite numeric threshold.";
  if(Number(value)<metric.minimum || Number(value)>metric.maximum) return metric.help;
  return "";
}
function cloneRule(rule?:Rule):Rule {
  return {notes:rule?.notes || "",conditions:(rule?.conditions || []).map(condition=>({...condition}))};
}

export function AgentRules({connection:c,agent}:{connection:Connection;agent:AgentId}) {
  const [message,setMessage]=useState<{agent:AgentId;text:string}|null>(null);
  return <details className="paper-evidence agent-rules">
    <summary>My rules</summary>
    {!c.snapshot ? <>
      <p className="context-note">Pair your local paper workspace to save rules for this agent.</p>
      <a className="text-link" href="#connections">Open Connections</a>
      <PaperFeedback message="" error={c.error}/>
    </> : <AgentRulesForm key={`${agent}:${c.snapshot.choices.version}`} connection={c} agent={agent}
      message={message?.agent===agent?message.text:""} onEdit={()=>setMessage(null)}
      onSaved={()=>setMessage({agent,text:"Rules saved. Run fresh research to apply them; existing research stays unchanged."})}/>}
  </details>;
}

function AgentRulesForm({connection:c,agent,message,onEdit,onSaved}:{connection:Connection;agent:AgentId;message:string;onEdit:()=>void;onSaved:()=>void}) {
  const prefix=useId();
  const saved=cloneRule(c.snapshot?.choices.rules?.[agent]);
  const [draft,setDraft]=useState(()=>cloneRule(saved));
  const [error,setError]=useState("");
  const saving=useRef(false);
  const dirty=JSON.stringify(draft)!==JSON.stringify(saved);
  const unavailable=c.busy || !!c.error;
  const validation=draft.notes.length>500 ? "Keep your notes within 500 characters."
    : draft.conditions.length>5 ? "Use at most five conditions per agent."
    : draft.conditions.map(conditionError).find(Boolean) || "";
  function edit(next:Rule) {setDraft(next);setError("");onEdit();}
  function update(index:number,field:keyof Condition,value:string) {
    edit({...draft,conditions:draft.conditions.map((condition,n)=>n===index?{...condition,[field]:value}:condition)});
  }
  return <form className="agent-rules-form" aria-busy={c.busy} aria-describedby={`${prefix}-help`} onSubmit={async event=>{
    event.preventDefault();
    if(unavailable || saving.current || !c.snapshot || !dirty) return;
    setError("");onEdit();
    if(validation) {setError(validation);return;}
    const rules=Object.fromEntries(AGENTS.map(item=>[item.id,item.id===agent
      ? {notes:draft.notes,conditions:draft.conditions.map(condition=>({...condition,value:condition.value.trim()}))}
      : cloneRule(c.snapshot!.choices.rules?.[item.id])])) as Record<AgentId,Rule>;
    saving.current=true;
    try {if(await c.saveAgentRules(rules)) onSaved();}
    finally {saving.current=false;}
  }}>
    <p id={`${prefix}-help`} className="context-note">Research filters on completed {c.snapshot?.library?.timeframe ?? "daily"} bars for your selected techniques. Lookbacks count bars in the <a href="#strategies">saved timeframe</a>. Every condition saved across your five agents must pass together (AND). Empty lists add no filter. Manual mode still pauses research.</p>
    <label className="agent-rule-notes" htmlFor={`${prefix}-notes`}>Notes for this agent
      <textarea id={`${prefix}-notes`} value={draft.notes} maxLength={500} rows={3} disabled={unavailable}
        aria-describedby={`${prefix}-notes-help`} onChange={event=>edit({...draft,notes:event.target.value})}/>
    </label>
    <p id={`${prefix}-notes-help`} className="context-note">A reminder or checklist, not executable code. {draft.notes.length}/500</p>
    <div className="agent-rules-heading"><h4>Entry conditions</h4><span>{draft.conditions.length}/5</span></div>
    {!draft.conditions.length && <p className="context-note">No extra conditions. The selected preset and your paper risk checks still apply.</p>}
    {draft.conditions.map((condition,index)=>{
      const metric=METRICS.find(item=>item.id===condition.metric) || METRICS[0];
      const comparison=OPERATORS.find(item=>item.id===condition.operator);
      const invalid=condition.value!=="" && !!conditionError(condition);
      return <fieldset className="agent-condition" key={index} disabled={unavailable}>
        <legend>Condition {index+1}</legend>
        <label htmlFor={`${prefix}-metric-${index}`}>Measure
          <select id={`${prefix}-metric-${index}`} value={condition.metric} onChange={event=>update(index,"metric",event.target.value)}>
            {METRICS.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label htmlFor={`${prefix}-operator-${index}`}>Comparison
          <select id={`${prefix}-operator-${index}`} value={condition.operator} onChange={event=>update(index,"operator",event.target.value)}>
            {OPERATORS.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label htmlFor={`${prefix}-value-${index}`}>Threshold
          <input id={`${prefix}-value-${index}`} type="number" inputMode="decimal" step="any" required value={condition.value}
            min={metric.minimum} max={metric.maximum} aria-invalid={invalid} aria-describedby={`${prefix}-range-${index}`}
            onChange={event=>update(index,"value",event.target.value)}/>
        </label>
        <button className="quiet-button agent-condition-remove" type="button" aria-label={`Remove condition ${index+1}`}
          onClick={()=>edit({...draft,conditions:draft.conditions.filter((_,n)=>n!==index)})}>Remove</button>
        <p id={`${prefix}-range-${index}`} className="context-note agent-condition-range">{metric.help}</p>
        <p className="agent-condition-preview">{conditionError(condition)?"Complete this condition with a valid threshold.":`${metric.label} ${comparison?.label} ${condition.value}${metric.id==="roc20"?"%":""}.`}</p>
      </fieldset>;
    })}
    <div className="agent-rules-actions">
      <button type="button" className="quiet-button" disabled={unavailable || draft.conditions.length>=5}
        onClick={()=>edit({...draft,conditions:[...draft.conditions,{metric:"close",operator:"gt",value:""}]})}>Add condition</button>
      <button className="primary-button" type="submit" disabled={unavailable || !dirty || !!validation}>{c.busy?"Working…":"Save my rules"}</button>
    </div>
    {dirty && <p className="context-note">Unsaved changes. Saving replaces this agent’s rules and invalidates earlier research for promotion.</p>}
    {c.error && <button type="button" className="quiet-button" disabled={c.busy} onClick={c.refresh}>Refresh workspace</button>}
    <PaperFeedback message={message} error={error || c.error}/>
  </form>;
}
