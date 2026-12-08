"use client";
import { useRef, useState, type FormEvent } from "react";
import { Connection, PaperFeedback, type ResearchTimeframe } from "./PaperConnection";
import { InstrumentRing, MarketOrbit } from "./OrbitControls";
import { Icon } from "./Art";
import { researchHistoryFit } from "./ResearchHistoryFit";

const TIMEFRAMES = {daily:"Daily",weekly:"Weekly",monthly:"Monthly"};
export function ResearchTimeframeSettings({connection:c,compact=false}:{connection:Connection;compact?:boolean}) {
  const [message,setMessage]=useState("");
  const [draft,setDraft]=useState<{version:number;value:ResearchTimeframe}|null>(null);
  const [cadenceInfo,setCadenceInfo]=useState("");
  const saving=useRef(false);
  const library=c.snapshot?.library;
  const timeframe=library?.timeframe ?? "daily";
  const supported=library?.supportedTimeframes ?? ["daily","weekly","monthly"];
  const chosen=draft?.version===(library?.version ?? 0)?draft.value:timeframe;
  const changed=chosen!==timeframe;
  const unavailable=c.busy || !!c.error;
  const available=Object.keys(TIMEFRAMES).filter(id=>supported.includes(id as ResearchTimeframe)) as ResearchTimeframe[];
  const fit=library?researchHistoryFit(library,c.snapshot?.research?.windows ?? [],chosen):[];
  const historyFit=library && <div className="timeframe-history-fit" role="status"><strong>{TIMEFRAMES[chosen]} history fit {changed?"· Draft":"· Saved"}</strong>
    {!library.selected?.length?<p>Choose a technique to compare its saved lookback.</p>:!fit.length?<p>No stock history saved. Counts will be available after you fetch or import daily history.</p>:<ul>{fit.map(stock=><li key={stock.symbol} data-blocked={stock.blocked}><strong>{stock.symbol}</strong> · {stock.available===null?"Completed bar count unavailable":`${stock.available} completed ${chosen} bars`}{stock.techniques.map(item=><span key={item.id}>{item.name}: {item.required===null?"lookback unavailable":`needs ${item.required}`} · {item.reason}.</span>)}</li>)}</ul>}
    <p>Bar counts check lookback length only. Signal, freshness and relative-strength alignment still need research.{fit.some(stock=>stock.blocked) && " Choose Daily, edit the lookback, or fetch/import more daily history (up to 400 rows). Settings will not change automatically."}</p>
  </div>;
  function choose(next:ResearchTimeframe) {
    if(unavailable || !available.includes(next)) return;
    setDraft({version:library?.version ?? 0,value:next});setMessage("");setCadenceInfo("");
  }
  function rotate(direction:number) {
    if(available.length) choose(available[(available.indexOf(chosen)+direction+available.length)%available.length]);
  }
  async function saveTimeframe(event:FormEvent<HTMLFormElement>) {
      event.preventDefault();
      const next=String(new FormData(event.currentTarget).get("timeframe")) as ResearchTimeframe;
      if(!library || c.busy || c.error || saving.current || !supported.includes(next) || next===timeframe) return;
      setMessage("");saving.current=true;
      try {if(await c.saveTimeframe(next)) setMessage(`${TIMEFRAMES[next]} timeframe saved for charts, techniques, indicators and agent conditions. Run fresh research; earlier runs and unfilled proposals are outdated.`);}
      finally {saving.current=false;}
  }
  const limits=<details className="timeframe-evidence"><summary>Data &amp; timeframe limits</summary><p>Minute and hourly charts are not available yet: the current history input is daily.</p><p>Weekly and monthly use completed UTC calendar bars built from your daily inputs. Lookbacks count bars in this timeframe; parameter values stay unchanged. Saving requires fresh research and invalidates earlier unfilled proposals.</p><p>Each symbol stores at most 400 daily inputs. A longer timeframe may not have enough completed bars for your rules. An insufficient-history result blocks the signal; it does not switch to daily or reduce your settings.</p>{!library && <p>Your choices here are a preview. In Connections, enter the temporary pairing key from your running local server to save a timeframe.</p>}</details>;
  if(compact) return <section className="timeframe-instrument timeframe-inline" aria-label="Chart and agent timeframe" aria-busy={c.busy} data-rhythm={chosen} data-draft={changed}>
    <form key={library?.version ?? "unpaired"} onSubmit={saveTimeframe}>
      <fieldset className="chart-rhythm"><legend>Chart &amp; team timeframe</legend>
        <div className="chart-rhythm-options">{Object.entries(TIMEFRAMES).map(([id,label])=><label key={id} className="chart-rhythm-option">
          <input type="radio" name="timeframe" value={id} checked={chosen===id} disabled={unavailable || !supported.includes(id as ResearchTimeframe)} onChange={()=>choose(id as ResearchTimeframe)}/>
          <span className="chart-rhythm-face"><InstrumentRing/><strong>{label}</strong></span>
        </label>)}</div>
      </fieldset>
      {historyFit}
      <div className="chart-rhythm-save">{library?<button className="primary-button" disabled={unavailable || !changed}>{c.busy?"Saving…":"Save timeframe"}<Icon name="arrow" size={16}/></button>:<a className="quiet-button" href="#connections">Pair to save</a>}
        <span role="status">{!library?`${TIMEFRAMES[chosen]} preview · pair to save`:changed?`${TIMEFRAMES[chosen]} draft · not saved`:`${TIMEFRAMES[timeframe]} saved for chart and agents`}</span>
      </div>
    </form>
    {limits}
    <PaperFeedback message={message} error={c.error}/>
  </section>;
  return <section className="timeframe-instrument" aria-label="Chart and agent timeframe" aria-busy={c.busy} data-rhythm={chosen} data-draft={changed}>
    <form key={library?.version ?? "unpaired"} onSubmit={saveTimeframe}>
      <div className="timeframe-orrery" role="group" aria-label="Research and chart timeframe">
        <svg className="orrery-paths" viewBox="0 0 600 360" preserveAspectRatio="none" fill="none" aria-hidden="true"><path className="orrery-guide" d="M75 180 C120 110 210 60 300 60 C450 60 520 100 525 180 C520 290 390 310 300 300 C210 300 120 250 75 180"/><path className="path-daily" d="M75 180 Q150 210 205 180"/><path className="path-weekly" d="M395 180 Q430 90 510 90"/><path className="path-monthly" d="M395 180 Q430 270 510 270"/></svg>
        <span className="orrery-coordinate coordinate-north" aria-hidden="true">01 / Time</span><span className="orrery-coordinate coordinate-south" aria-hidden="true">Chart ↔ Team</span>
        <button type="button" className="timeframe-core" aria-label={`Rotate timeframe dial, ${TIMEFRAMES[chosen]} selected`} aria-describedby="rhythm-dial-help" disabled={unavailable || available.length<2} onClick={()=>rotate(1)} onKeyDown={event=>{
          if(!["ArrowLeft","ArrowRight","Home","End"].includes(event.key) || unavailable || available.length<2) return;
          event.preventDefault();
          if(event.key==="Home" || event.key==="End") choose(available[event.key==="Home"?0:available.length-1]);
          else rotate(event.key==="ArrowLeft"?-1:1);
        }}><InstrumentRing turn={Object.keys(TIMEFRAMES).indexOf(chosen)*120}/><Icon name="strategies" size={23}/><strong>{TIMEFRAMES[chosen]}</strong><span>{available.length<2?"Saved rhythm":"Click to rotate"}</span></button>
        <span id="rhythm-dial-help" className="sr-only">Click to cycle supported timeframes. Left and Right arrow keys rotate the dial; Home and End select the first and last available timeframe. Choices are a draft until saved.</span>
        {Object.entries(TIMEFRAMES).map(([id,label],index)=><label key={id} className={`timeframe-planet planet-${id}`}>
          <input type="radio" name="timeframe" value={id} checked={chosen===id} disabled={unavailable || !supported.includes(id as ResearchTimeframe)} onChange={()=>choose(id as ResearchTimeframe)}/>
          <span className="planet-body"><InstrumentRing/><span className="planet-glyph" aria-hidden="true">{index===0?"D":index===1?"W":"M"}</span><strong>{label}</strong><small>{!supported.includes(id as ResearchTimeframe)?"Unavailable":index===0?"Every session":index===1?"A wider view":"The long view"}</small></span>
        </label>)}
        {["Minute","Hourly"].map(label=><button type="button" key={label} className={`cadence-moon cadence-${label.toLowerCase()}`} aria-pressed={cadenceInfo===label} aria-label={`${label} availability`} onClick={()=>setCadenceInfo(cadenceInfo===label?"":label)}><span aria-hidden="true">{label==="Minute"?"m":"h"}</span>{label}<small>Explore</small></button>)}
      </div>
      <div className="timeframe-readout">
        <span className="instrument-caption">Your universe. Your rules.</span><h2>Your rhythm.</h2><p>Choose a satellite. Set the pace for your chart and your team.</p>
        <div className="rhythm-reading"><span>Selected timeframe</span><strong>{TIMEFRAMES[chosen]}<small>{!library?"Preview":changed?"Draft":"Saved"}</small></strong></div>
        {historyFit}
        <div className="timeframe-save">{library?<button className="primary-button" disabled={unavailable || !changed}>{c.busy?"Saving…":"Save timeframe"}<Icon name="arrow" size={16}/></button>:<a className="primary-button" href="#connections">Pair workspace<Icon name="arrow" size={16}/></a>}<span role="status">{!library?`${TIMEFRAMES[chosen]} preview · pair to save`:changed?`${TIMEFRAMES[chosen]} draft · not saved`:`${TIMEFRAMES[timeframe]} saved for chart and agents`}</span></div>
        <a className="quiet-button" href="#markets">Open price chart<Icon name="arrow" size={16}/></a>
      </div>
    </form>
    {cadenceInfo && <p className="context-note timeframe-availability" role="status"><strong>{cadenceInfo} · Not available yet.</strong> Minute and hourly charts are not available yet: the current history input is daily. Your selected rhythm has not changed.</p>}
    <MarketOrbit/>
    {limits}
    <PaperFeedback message={message} error={c.error}/>
  </section>;
}

export function StrategySettings({connection:c, strategyId}:{connection:Connection;strategyId:string}) {
  const [message,setMessage] = useState("");
  const library = c.snapshot?.library;
  const limits = library?.parameterLimits?.[strategyId];
  const values = library?.parameters?.[strategyId];
  if (!limits || !values) return null;
  return <details className="paper-evidence strategy-settings">
    <summary>Customize research settings</summary>
    <form key={`${strategyId}:${library?.version}`} className="paper-desk-form" onSubmit={async event=>{
      event.preventDefault();
      const data = new FormData(event.currentTarget);
      const parameters = Object.fromEntries(Object.keys(limits).map(name=>[name,Number(data.get(name))]));
      setMessage("");
      if (await c.saveStrategyParameters({...library!.parameters!,[strategyId]:parameters})) {
        setMessage("Settings saved. Run fresh research before preparing a proposal.");
      }
    }}>
      {Object.entries(limits).map(([name,rule])=><label key={name}>{rule.label.replaceAll("sessions","bars").replaceAll("session","bar")}
        <input name={name} type="number" required min={rule.minimum} max={rule.maximum} step={rule.step}
          defaultValue={values[name]} disabled={c.busy || !!c.error}/>
      </label>)}
      <p className="context-note paper-form-wide">Lookbacks count completed {library?.timeframe ?? "daily"} bars. These settings change research rules. Your account risk limits stay in force. Saving invalidates earlier research and unfilled proposals.</p>
      <button className="quiet-button" disabled={c.busy || !!c.error}>{c.busy?"Saving…":"Save settings"}</button>
    </form>
    <AdaptationSettings connection={c} strategyId={strategyId}/>
    <PaperFeedback message={message} error={c.error}/>
  </details>;
}

function AdaptationSettings({connection:c,strategyId}:{connection:Connection;strategyId:string}) {
  const [message,setMessage] = useState("");
  const state=c.snapshot?.adaptation, library=c.snapshot?.library;
  const limits=library?.parameterLimits?.[strategyId], values=library?.parameters?.[strategyId];
  if(!state || !limits || !values) return null;
  const policy=state.policy;
  const run=c.snapshot?.research.runs[0];
  const unavailable=c.busy || !!c.error;
  return <details className="paper-evidence"><summary>Adapt within my boundaries</summary>
    <p className="context-note">Choose the ranges you permit. Automatic applies a submitted change inside these ranges; review mode waits for your decision. Nothing generates changes in the background. Signal comparisons describe the current imported history, not expected performance.</p>
    <form key={`policy:${policy.version}`} className="paper-desk-form" onSubmit={async event=>{
      event.preventDefault();const data=new FormData(event.currentTarget);
      setMessage("");
      const boundaries=Object.fromEntries(Object.keys(limits).map(name=>[name,{minimum:Number(data.get(`${name}:min`)),maximum:Number(data.get(`${name}:max`))}]));
      if(await c.adaptationAction("policy",{version:policy.version,enabled:data.get("enabled")==="on",automatic:data.get("mode")==="automatic",boundaries:{...policy.boundaries,[strategyId]:boundaries}})) setMessage("Your adaptation boundaries are saved. No parameter change has been submitted.");
    }}>
      <label className="research-attestation"><input type="checkbox" name="enabled" defaultChecked={policy.enabled} disabled={unavailable}/>Enable bounded changes</label>
      <label>Application<select name="mode" defaultValue={policy.automatic?"automatic":"review"} disabled={unavailable}><option value="automatic">Apply within boundaries</option><option value="review">Review each change</option></select></label>
      {Object.entries(limits).map(([name,rule])=><div key={name}>
        <label>{rule.label.replaceAll("sessions","bars").replaceAll("session","bar")}: minimum<input type="number" name={`${name}:min`} required min={rule.minimum} max={rule.maximum} step={rule.step} defaultValue={policy.boundaries[strategyId]?.[name]?.minimum??values[name]} disabled={unavailable}/></label>
        <label>{rule.label.replaceAll("sessions","bars").replaceAll("session","bar")}: maximum<input type="number" name={`${name}:max`} required min={rule.minimum} max={rule.maximum} step={rule.step} defaultValue={policy.boundaries[strategyId]?.[name]?.maximum??values[name]} disabled={unavailable}/></label>
      </div>)}
      <button className="quiet-button" disabled={unavailable}>{c.busy ? "Saving…" : "Save my boundaries"}</button>
    </form>
    <form key={`proposed:${library.version}`} className="paper-desk-form" onSubmit={async event=>{
      event.preventDefault();if(!run)return;const data=new FormData(event.currentTarget);
      setMessage("");
      const changes=Object.fromEntries(Object.keys(limits).map(name=>[name,Number(data.get(name))]).filter(([name,value])=>value!==values[String(name)]));
      if(await c.adaptationAction("propose",{id:crypto.randomUUID(),runId:run.id,strategy:strategyId,changes,reason:String(data.get("reason"))})) setMessage(policy.automatic ? "Bounded change recorded. Check its status below; run fresh research if it was applied." : "Change submitted for your review. No account limits or approval requirements changed.");
    }}>
      {Object.entries(limits).map(([name,rule])=><label key={name}>Proposed {rule.label.replaceAll("sessions","bars").replaceAll("session","bar")}<input name={name} type="number" required min={rule.minimum} max={rule.maximum} step={rule.step} defaultValue={values[name]} disabled={unavailable}/></label>)}
      <label className="paper-form-wide">Why change it?<input name="reason" required maxLength={500} disabled={unavailable}/></label>
      <p className="context-note paper-form-wide">Uses the latest research run. Applying saves a new strategy version and invalidates older research and unfilled proposals. Account limits and approval requirements cannot change here.</p>
      {(!run || !policy.enabled || !policy.boundaries[strategyId]) && <p className="context-note paper-form-wide">Save enabled boundaries and complete a research run before submitting a change.</p>}
      <button className="quiet-button" disabled={unavailable || !run || !policy.enabled || !policy.boundaries[strategyId]}>{c.busy ? "Working…" : "Submit bounded change"}</button>
    </form>
    {state.items.filter(item=>item.strategy===strategyId).slice().reverse().map(item=><article className="paper-review-item" key={item.id}>
      <strong>{item.status}</strong><p>{item.reason}</p>
      <p className="context-note">{Object.keys(item.after).map(name=>`${name}: ${item.before[name]} → ${item.after[name]}`).join(" · ")}</p>
      {item.evidence.map(row=><p key={row.symbol}>{row.symbol}: {row.before} → {row.after}</p>)}
      {item.status==="pending" && <div className="toolbar-buttons"><button className="quiet-button" disabled={unavailable} onClick={async()=>{setMessage("");if(await c.adaptationAction("decide",{id:item.id,decision:"apply"})) setMessage("Parameter change applied. Run fresh research before preparing another proposal.");}}>Approve parameter change</button><button className="quiet-button" disabled={unavailable} onClick={async()=>{setMessage("");if(await c.adaptationAction("decide",{id:item.id,decision:"reject"})) setMessage("Parameter change rejected.");}}>Reject change</button></div>}
    </article>)}
    <PaperFeedback message={c.error ? "" : message}/>
  </details>;
}
