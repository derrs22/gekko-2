"use client";
import { useRef, useState } from "react";
import type { AgentId } from "./Art";
import { aiConnectionReady, Connection, PaperFeedback } from "./PaperConnection";
import "./paper-chat.css";

const NAMES: Record<AgentId,string> = {gekko:"Gekko",hawk:"Hawk",owl:"Owl",beaver:"Beaver",octopus:"Octopus"};
const PROMPTS = ["Explain my portfolio", "What are my risk limits?", "How do I add my own rules?", "What should I review before a paper trade?"];

export function PaperChat({connection:c}:{connection:Connection}) {
  const [question,setQuestion] = useState("");
  const [engine,setEngine] = useState<"python"|"llm">("python");
  const [agent,setAgent] = useState<AgentId>("gekko");
  const [consentFor,setConsentFor] = useState("");
  const [message,setMessage] = useState("");
  const sending = useRef(false);
  const state = c.snapshot;
  const unavailable = c.busy || !!c.error;
  const config=state?.llm?.agents?.[agent];
  const modelReady = aiConnectionReady(config);
  const toolReady = agent!=="owl" || state?.researchTools?.ready===true;
  const consentScope=`${state?.workspace ?? ""}:${agent}:${config?.revision ?? ""}:${config?.model ?? ""}:${state?.agentMemory?.version ?? 0}:${state?.researchTools?.revision ?? ""}:${state?.llm?.budgetVersion ?? 0}`;
  const consent=consentFor===consentScope;
  if (!state) return <section className="paper-connection"><h2>Ask your team</h2><p>Pair your workspace in Connections to discuss your own paper records.</p><a href="#connections" className="quiet-button">Open Connections</a><PaperFeedback message="" error={c.error}/></section>;
  const items = state.chat?.items ?? [];
  return <section className="paper-connection paper-chat" aria-labelledby="paper-chat-title" aria-busy={c.busy}>
    <div className="section-heading"><h2 id="paper-chat-title" tabIndex={-1}>Ask your team</h2><span>{engine==="python" ? "Python guide" : "User-key AI"}</span></div>
    <p className="context-note">Talk about your saved evidence, rules and paper records. Answers create no orders or settings changes.</p>
    <div className="chat-prompts" aria-label="Question starters">{PROMPTS.map(prompt=><button key={prompt} type="button" className="quiet-button" disabled={c.busy} onClick={()=>{setQuestion(prompt);setMessage("");document.getElementById("paper-chat-question")?.focus();}}>{prompt}</button>)}</div>
    <form className="paper-desk-form" onSubmit={async event=>{
      event.preventDefault();
      if(sending.current || unavailable || !question.trim() || question.trim().length>1000 || (engine==="llm" && (!modelReady || !toolReady || !consent))) return;
      setMessage("");
      sending.current=true;
      try {
        if(await c.sendChat({id:crypto.randomUUID(),question:question.trim(),engine,agent,consent:engine==="llm" && consent,...(engine==="llm"?{contextConsent:consent}:{})})) {
          setQuestion("");setConsentFor("");setMessage("Answer recorded below. No trade or settings change was made.");
        }
      } finally {sending.current=false;}
    }}>
      <label>Brain<select value={engine} onChange={event=>{setEngine(event.target.value as "python"|"llm");setConsentFor("");setMessage("");}} disabled={c.busy}><option value="python">Python guide · no API</option><option value="llm">AI · this agent’s key</option></select></label>
      <label>Perspective<select value={agent} onChange={event=>{setAgent(event.target.value as AgentId);setConsentFor("");setMessage("");}} disabled={c.busy}>{Object.entries(NAMES).map(([id,name])=><option value={id} key={id}>{name}</option>)}</select></label>
      <label className="paper-form-wide" htmlFor="paper-chat-question">Your question<textarea id="paper-chat-question" value={question} onChange={event=>{setQuestion(event.target.value);setMessage("");}} required maxLength={1000} rows={3} disabled={c.busy} placeholder="What does my latest research show?" aria-describedby="paper-chat-privacy"/></label>
      <p id="paper-chat-privacy" className="context-note paper-form-wide">Questions and answers stay in your local conversation journal. Do not paste keys or account secrets. Python uses fixed explanations with your approved preferences and notes; it is not a language model.</p>
      {engine==="llm" && <>
        {!modelReady ? <p className="inline-notice paper-form-wide">Open {NAMES[agent]} in My team, choose AI and add its own key and free or paid model first. Python guide works without a key.</p>
          : <label className="research-attestation paper-form-wide"><input type="checkbox" checked={consent} onChange={event=>setConsentFor(event.target.checked?consentScope:"")} disabled={c.busy || !toolReady}/>Use {NAMES[agent]}’s connection to send this question, recent conversation, portfolio evidence, profile, reviewed memory and retrieved research sources to {config!.model} through OpenRouter.</label>}
        {!toolReady && <p className="inline-notice paper-form-wide">Owl needs a research source. Open Connections and enable key-free OpenBB or connect your Finnhub or Alpaca account.</p>}
        <p className="context-note paper-form-wide">Your team shares your configured {state.llm?.dailyLimit ?? 40}/day and {state.llm?.minuteLimit ?? 12}/minute request limits. Paid models use your provider billing. No automatic retry or provider fallback.</p>
      </>}
      <button className="primary-button" disabled={unavailable || !question.trim() || (engine==="llm" && (!modelReady || !toolReady || !consent))}>{c.busy ? "Asking…" : engine==="python" ? "Ask Python guide" : "Ask AI"}</button>
    </form>
    <PaperFeedback message={message} error={c.error}/>
    <div className="chat-transcript" aria-label="Recorded conversation">
      {!items.length && <p className="context-note">Your conversation starts here. Ask about your portfolio or choose a question above.</p>}
      {items.slice().reverse().map(item=><article className="chat-exchange" key={item.id}>
        <p className="chat-question"><span>You</span>{item.question}</p>
        <div className="chat-answer"><strong>{NAMES[item.agent]} <small>{item.engine==="python" ? "Python guide" : item.model}</small></strong>
          <p>{item.summary}</p>{item.concerns.length>0 && <ul>{item.concerns.map((concern,i)=><li key={i}>{concern}</li>)}</ul>}
          <time dateTime={item.at}>{new Date(item.at).toLocaleString()} · Evidence as recorded then</time>
        </div>
      </article>)}
    </div>
  </section>;
}
