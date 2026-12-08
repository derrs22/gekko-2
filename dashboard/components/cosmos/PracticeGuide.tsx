"use client";
import { useRef, useState } from "react";
import { PRACTICE_CASES, practicePlan, type PracticeCase } from "./practice";

const STEPS = ["Your exercise", "Read the evidence", "Understand the size", "Make a decision", "Reflect"];
const money = (n: number) => n.toLocaleString("en-US", {style:"currency",currency:"USD"});
export default function PracticeGuide({openWorkspace,hostedDemo=false}:{openWorkspace:()=>void;hostedDemo?:boolean}) {
  const [step,setStep] = useState(0);
  const [budget,setBudget] = useState("500");
  const [risk,setRisk] = useState("1");
  const [scenario,setScenario] = useState<PracticeCase>("qualifies");
  const [decision,setDecision] = useState<"wait"|"review"|null>(null);
  const [reason,setReason] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const valid = Number.isFinite(Number(budget)) && Number(budget)>=10 && Number(budget)<=1000000 && Number(risk)>=0.1 && Number(risk)<=5;
  const plan = valid ? practicePlan(Number(budget),Number(risk),scenario) : null;
  const evidence = PRACTICE_CASES[scenario];
  const decisionValid = decision==="wait" || (decision==="review" && !!plan?.qualifies && plan.quantity>0);
  function move(next:number) { setStep(next); requestAnimationFrame(()=>heading.current?.focus()); }
  return <div className="practice-guide">
    <p className="context-note">Fictional lesson · No account, API key or deposit needed. Nothing here enters research, account records or orders. Progress lasts only while this panel is open.</p>
    <div className="practice-step-marker"><p className="context-note" aria-live="polite">Step {step+1} of {STEPS.length}</p><progress value={step+1} max={STEPS.length} aria-label="Lesson progress"/></div>
    <h3 ref={heading} tabIndex={-1}>{STEPS[step]}</h3>
    {step===0 && <>
      <p>Learn how to inspect a rule, plan a size and choose to wait or request further review. This exercise does not choose a real stock or assess your financial needs.</p>
      <div className="paper-desk-form">
        <label>Fictional budget (USD)<input type="number" min="10" max="1000000" step="0.01" value={budget} onChange={e=>{setBudget(e.target.value);setDecision(null);setReason("");}}/></label>
        <label>Example planned-risk budget (%)<input type="number" min="0.1" max="5" step="0.1" value={risk} onChange={e=>{setRisk(e.target.value);setDecision(null);setReason("");}}/></label>
      </div>
      <p className="context-note">The example starts at $500 and 1% to explain arithmetic, not to recommend a risk limit. Money needed for essential expenses or near-term goals is not assessed here.</p>
      {!valid && <p role="alert">Enter a budget from $10 to $1,000,000 and example risk from 0.1% to 5%.</p>}
    </>}
    {step===1 && <>
      <label>Example situation<select value={scenario} onChange={e=>{setScenario(e.target.value as PracticeCase);setDecision(null);setReason("");}}>{Object.entries(PRACTICE_CASES).map(([id,c])=><option key={id} value={id}>{c.name}</option>)}</select></label>
      <p>Trend continuation asks whether the daily close is above the 50-session average and that average is above the 200-session average.</p>
      <dl className="paper-account-grid"><div><dt>Fictional close</dt><dd>{money(evidence.close)}</dd></div><div><dt>50-session average</dt><dd>{evidence.mean50===null?"Unavailable":money(evidence.mean50)}</dd></div><div><dt>200-session average</dt><dd>{evidence.mean200===null?"Unavailable":money(evidence.mean200)}</dd></div></dl>
      <p>{evidence.reason}</p><p className="context-note">These are labelled teaching values, not imported candles or a market-data feed. No real company or ticker is recommended.</p>
    </>}
    {step===2 && plan && <>
      <dl className="paper-account-grid"><div><dt>Example risk budget</dt><dd>{money(plan.riskBudget)}</dd></div><div><dt>Illustrative whole shares</dt><dd>{plan.quantity}</dd></div><div><dt>Planned risk incl. entry fee</dt><dd>{money(plan.plannedLoss)}</dd></div><div><dt>Example entry fee</dt><dd>{money(plan.fee)}</dd></div><div><dt>Cash after example entry</dt><dd>{money(plan.cashAfter)}</dd></div></dl>
      <p>{plan.qualifies?`Each illustrative share costs ${money(plan.price)} with a ${money(plan.stop)} stop reference: a $1 planned distance. Sizing includes that distance and the example entry fee within the risk budget.`:"No entry is sized because the rule did not qualify or evidence is missing."}</p>
      <p className="inline-notice">Planned risk includes the 10 bps example entry fee; it excludes exit fees, gaps and slippage. This lesson uses whole shares; the simulator may approve fractional shares. Neither automatically places a stop order or establishes real-broker eligibility.</p>
    </>}
    {step===3 && plan && <>
      <p>{plan.qualifies&&plan.quantity>0?"The example rule qualifies and the illustrative size fits. You can still wait. Further review would need trustworthy data, fresh prices and your explicit approval.":"The example has no qualifying, affordable entry. Wait rather than manufacture a trade."}</p>
      <div className="toolbar-buttons"><button className="quiet-button" aria-pressed={decision==="wait"} onClick={()=>setDecision("wait")}>Choose to wait</button><button className="quiet-button" aria-pressed={decision==="review"} disabled={!plan.qualifies||!plan.quantity} onClick={()=>setDecision("review")}>Choose further review</button></div>
      <label>What evidence supports your choice, and what could go wrong?<textarea rows={3} minLength={10} maxLength={500} aria-describedby="practice-decision-help" value={reason} onChange={e=>setReason(e.target.value)}/></label>
      <p id="practice-decision-help" className="context-note">{!decisionValid ? "Choose to wait or request further review, then explain your decision." : reason.trim().length<10 ? "Write at least 10 characters so you can reflect on this decision later." : "Your decision and explanation are ready to reflect on."}</p>
      <p className="context-note">A rule match does not establish suitability, diversification or future returns. Five agent stages do not mean five independent forecasts.</p>
    </>}
    {step===4 && <>
      <p role="status">Exercise complete. You chose {decision==="wait"?"to wait":"further review"}.</p>
      <blockquote>{reason}</blockquote>
      <p>No trade was placed and no return was predicted. The useful outcome is explaining your decision and its limits.</p>
      <details className="paper-evidence"><summary>Move to your local paper workspace</summary><ol><li>{hostedDemo ? "Download, extract and start the paper workspace." : "Start and pair the local bridge in Connections."}</li><li>Set your own paper account limits and choose a supported preset.</li><li>Supply completed daily data for your own watchlist; Python agents do not supply data automatically.</li><li>Run checks, inspect source/freshness and separately approve any simulation. Waiting is valid.</li></ol></details>
      <button className="primary-button" onClick={openWorkspace}>{hostedDemo ? "Get the paper workspace" : "Open Connections"}</button>
    </>}
    <div className="toolbar-buttons practice-actions">
      {step>0 && <button className="quiet-button" onClick={()=>move(step-1)}>Back</button>}
      {step<4 && <button className="primary-button" disabled={!valid||(step===3&&(!decisionValid||reason.trim().length<10))} onClick={()=>move(step+1)}>{step===3?"Finish exercise":"Continue lesson"}</button>}
      {step===4 && <button className="quiet-button" onClick={()=>{setDecision(null);setReason("");move(0);}}>Start again</button>}
    </div>
  </div>;
}
