"use client";
import {useState} from "react";
import type {AgentId} from "./Art";
import {Connection,PaperFeedback} from "./PaperConnection";

export function PaperAgentMemory({connection:c,agent}:{connection:Connection;agent:AgentId}) {
  const [message,setMessage]=useState("");
  const memory=c.snapshot?.agentMemory;
  if(!memory) return <p className="context-note">Pair your workspace to save this agent’s memory.</p>;
  const disabled=c.busy || !!c.error;
  const items=memory.agents[agent]?.items ?? [];
  async function act(body:object,text:string) {setMessage("");if(await c.memoryAction(body)) setMessage(text);}
  return <section className="paper-connection" aria-labelledby={`${agent}-memory-title`}>
    <div className="section-heading"><h3 id={`${agent}-memory-title`}>Memory & learning</h3><span>{items.filter(item=>item.status==="approved").length} remembered</span></div>
    <p className="context-note">Your preferences travel with all five agents. Lessons belong to this agent and survive restart. They guide explanations; your risk rules still apply.</p>
    <details className="paper-evidence"><summary>Your portfolio personality</summary>
      <form key={JSON.stringify([c.snapshot?.workspace,memory.profile.goal,memory.profile.horizon,memory.profile.style,memory.learningEnabled])} className="paper-desk-form" onSubmit={async event=>{event.preventDefault();const data=new FormData(event.currentTarget);await act({op:"profile",goal:String(data.get("goal")??""),horizon:String(data.get("horizon")??""),style:String(data.get("style")??""),learningEnabled:data.get("learning")==="on"},"Personality saved for your team.");}}>
        <label>My goal<input name="goal" maxLength={180} defaultValue={memory.profile.goal} placeholder="Learn patiently before using real money" disabled={disabled}/></label>
        <label>My time horizon<input name="horizon" maxLength={120} defaultValue={memory.profile.horizon} placeholder="Long term · low turnover" disabled={disabled}/></label>
        <label className="paper-form-wide">How I want my team to help<textarea name="style" maxLength={300} rows={2} defaultValue={memory.profile.style} placeholder="Explain simply, show uncertainty, avoid hype" disabled={disabled}/></label>
        <label className="research-attestation paper-form-wide"><input type="checkbox" name="learning" defaultChecked={memory.learningEnabled} disabled={disabled}/>Let AI suggest lessons from my feedback. I review them before they enter memory.</label>
        <button className="quiet-button" disabled={disabled}>Save personality</button>
      </form>
    </details>
    <form className="paper-desk-form" onSubmit={async event=>{
      event.preventDefault();const form=event.currentTarget;const data=new FormData(form);setMessage("");
      if(await c.memoryAction({op:"add",agent,text:String(data.get("note")??"")})) {
        form.reset();setMessage("Note remembered by this agent.");
      }
    }}>
      <label className="paper-form-wide">Remember this<textarea name="note" rows={2} required maxLength={500} placeholder="A preference or lesson for this agent" disabled={disabled}/></label><button className="quiet-button" disabled={disabled}>Add memory</button>
    </form>
    <div className="paper-event-list">{items.map(item=><article key={item.id}><strong>{item.status==="pending"?"Suggested lesson":"Remembered"}</strong><p>{item.text}</p><small>{item.kind==="user"?"You wrote this":"From recorded feedback"} · {new Date(item.at).toLocaleDateString()}</small><div className="toolbar-buttons">{item.status==="pending" && <button className="primary-button" disabled={disabled} onClick={()=>act({op:"approve",agent,id:item.id},"Lesson approved. Future answers can use it.")}>Remember lesson</button>}<button className="quiet-button" disabled={disabled} onClick={()=>act({op:"remove",agent,id:item.id},"Removed from active memory.")}>{item.status==="pending"?"Dismiss":"Forget"}</button></div></article>)}</div>
    {!items.length && <p className="context-note">No notes yet. Python and Manual can use the preferences you save here too.</p>}
    {memory.learningEnabled && <p className="context-note">With the Python guide, start your feedback with “Lesson:” to suggest a local lesson for review.</p>}
    <details className="paper-evidence"><summary>What learning means</summary><p className="context-note">Approved notes and your profile are recalled in future answers. This does not retrain the model or prove a strategy. Forget removes a note from active context; its history remains in your local audit ledger. Do not enter secrets. AI consent includes sending the selected memories to your model provider.</p></details>
    <PaperFeedback message={message} error={c.error}/>
  </section>;
}
