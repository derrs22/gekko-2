"use client";
import { useEffect, useRef, useState } from "react";
import { aiConnectionReady, Connection, PaperFeedback, usePaperClock } from "./PaperConnection";
import type { AgentId } from "./Art";
import {IndicatorEvidence,researchRunCurrent} from "./ResearchEvidence";
import {ResearchAssumptions} from "./ResearchAssumptions";

const NAMES = {gekko:"Gekko",hawk:"Hawk",owl:"Owl",beaver:"Beaver",octopus:"Octopus"};
export function PaperResearch({connection:c,openDesk}:{connection:Connection;openDesk:()=>void}) {
  const now = usePaperClock();
  const [csv, setCsv] = useState("");
  const [message,setMessage] = useState("");
  const [removeSymbol,setRemoveSymbol] = useState<string|null>(null);
  const [candidateId,setCandidateId] = useState<string|null>(null);
  const [fileError,setFileError] = useState("");
  const [filePending,setFilePending] = useState(false);
  const [explanationAgent,setExplanationAgent] = useState<AgentId>("gekko");
  const [consentFor,setConsentFor] = useState("");
  const explaining=useRef(false);
  const csvRead = useRef({generation:0,pending:false});
  const confirmation = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const selection = csvRead.current;
    return () => {selection.generation++;selection.pending=false;};
  }, []);
  useEffect(() => {
    if (removeSymbol || candidateId) confirmation.current?.focus();
  }, [removeSymbol,candidateId]);
  function replaceCsv(value = "") {
    csvRead.current.generation++;csvRead.current.pending=false;
    setFilePending(false);setCsv(value);setFileError("");setMessage("");
  }
  if (!c.snapshot) return <section className="paper-connection"><h2>Your research desk</h2><p>Pair your paper workspace in Connections to use your research team.</p><a className="quiet-button" href="#connections">Open Connections</a></section>;
  const {research,desk,choices,library,configVersion} = c.snapshot;
  const timeframe=library.timeframe ?? "daily";
  const historySource = c.snapshot.historySource ?? {configured:false,freePlanConfirmed:false,requestsToday:0,dailyLimit:40,minuteLimit:12,feed:"iex"};
  const run = research.runs[0];
  const versions = {historyVersion:research.version,agentVersion:choices.version,settingsVersion:desk.settings.version,libraryVersion:library.version,configVersion};
  const expired = !!run && !researchRunCurrent(c.snapshot,now);
  const unavailable = c.busy || !!c.error;
  const aiConfig=c.snapshot.llm?.agents?.[explanationAgent];
  const aiReady=aiConnectionReady(aiConfig);
  const toolReady=explanationAgent!=="owl" || c.snapshot.researchTools?.ready===true;
  const consentScope=`${c.snapshot.workspace}:${explanationAgent}:${aiConfig?.revision ?? ""}:${aiConfig?.model ?? ""}:${run?.id ?? ""}:${c.snapshot.agentMemory?.version ?? 0}:${c.snapshot.researchTools?.revision ?? ""}:${c.snapshot.llm?.budgetVersion ?? 0}`;
  const consent=consentFor===consentScope;
  const awaitingLLM = !!run?.stages.some(stage=>stage.status==="awaiting_llm");
  const prerequisite = desk.settings.version===0 ? "First save your paper limits in Connections."
    : !library.selected.length ? "First choose a preset in Strategies."
    : !research.windows.length ? "First import completed daily sessions or fetch your own Alpaca history."
    : "Ready to check your saved rules. A result may ask you to wait.";
  return <section className="paper-connection research-desk" aria-labelledby="research-desk-title" aria-busy={c.busy}>
    <div className="section-heading"><h2 id="research-desk-title" tabIndex={-1}>Your research desk</h2><button className="quiet-button" disabled={c.busy} onClick={c.refresh}>Refresh research</button></div>
    <p className="context-note">US equity research on completed {timeframe} bars, on your computer. <a href="#strategies">Change the saved timeframe in Strategies</a>. Your saved rules and account risk limits apply. A run makes no orders. Selected AI stages require explicit explanations below before you prepare a proposal.</p>
    <p className="context-note">Weekly and monthly bars are built from completed daily inputs; incomplete UTC calendar buckets are omitted. Lookbacks count {timeframe} bars and keep their saved values. The 400 daily-input cap can leave insufficient history, especially for monthly rules. Affected signals and indicators report the missing bars; there is no daily fallback.</p>
    <ol className="paper-workflow" aria-label="Research workflow"><li>Supply daily evidence</li><li>Check your rules</li><li>Review or wait</li></ol>
    {c.snapshot.llm && <details className="paper-evidence"><summary>Optional AI explanation</summary>
      <p className="context-note">Explains a frozen research run. It cannot change signals, risk limits or orders. Your selected research evidence is sent to OpenRouter only when you submit this form.</p>
      <p className="context-note">Each agent uses its own free or paid model, configured under AI in My team. {c.snapshot.llm.requestsToday}/{c.snapshot.llm.dailyLimit} requests today across the team. Paid requests use your provider billing.</p>
      <form className="paper-desk-form" onSubmit={async event=>{
        event.preventDefault();
        if(explaining.current || unavailable || expired || !run || !aiReady || !toolReady || !consent) return;
        setMessage("");explaining.current=true;
        try {if(await c.researchAction("explain",{id:crypto.randomUUID(),runId:run.id,agent:explanationAgent,consent:true,contextConsent:true})) {setConsentFor("");setMessage("AI explanation recorded. Read it alongside the frozen rule checks; no order was submitted.");}}
        finally {explaining.current=false;}
      }}>
        <label>Perspective<select name="agent" value={explanationAgent} onChange={event=>{setExplanationAgent(event.target.value as AgentId);setConsentFor("");}} disabled={unavailable}>{Object.entries(NAMES).map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label>
        {!aiReady ? <p className="inline-notice paper-form-wide">Open {NAMES[explanationAgent]} in My team and connect its own free or paid model under AI.</p>
          : <label className="paper-form-wide research-attestation"><input type="checkbox" required checked={consent} onChange={event=>setConsentFor(event.target.checked?consentScope:"")} disabled={unavailable || !toolReady}/>Use {NAMES[explanationAgent]}’s connection to send this research evidence, portfolio context, profile, reviewed memory and retrieved sources to {aiConfig!.model} through OpenRouter.</label>}
        {!toolReady && <p className="inline-notice paper-form-wide">Owl needs a connected research source. Enable key-free OpenBB or connect Finnhub or Alpaca in Connections.</p>}
        <button className="quiet-button" disabled={unavailable || expired || !run || !aiReady || !toolReady || !consent}>{c.busy ? "Working…" : "Explain research"}</button>
      </form>
      {c.snapshot.llm.items.filter(item=>item.runId===run?.id).map(item=><div key={item.id}><strong>{item.agent} · {item.model}</strong><p>{item.summary}</p>{item.concerns.map((concern,index)=><p key={index}>{concern}</p>)}</div>)}
    </details>}
    <details className="paper-evidence"><summary>Fetch daily history from Alpaca</summary>
      <p className="context-note">One symbol per request. IEX covers one exchange, so prices and volume differ from consolidated data. We request split-adjusted daily bars and exclude the current UTC date. No broker order is placed.</p>
      <p className="context-note">Chart account: {historySource.configured?"Connected":"Missing"} &middot; Free plan: {historySource.freePlanConfirmed?"Confirmed":"Not confirmed"} &middot; {historySource.requestsToday}/{historySource.dailyLimit} requests today.</p>
      {!historySource.configured || !historySource.freePlanConfirmed ? <p className="context-note">Connect your own Alpaca chart account in <a href="#connections">Connections · Your chart data</a>. CSV import remains available without a provider account.</p> : null}
      <form className="paper-desk-form" onSubmit={async event=>{
        event.preventDefault();const form=event.currentTarget;const data=new FormData(form);
        setMessage("");
        if(await c.researchAction("fetch",{version:research.version,symbol:String(data.get("symbol")).trim().toUpperCase(),confirmed:data.get("confirmed")==="on"})) {
          form.reset();setCandidateId(null);setMessage("Alpaca IEX history checked. Unchanged bars keep existing research; changed bars need fresh research and a fresh price.");
        }
      }}>
        <label>Alpaca history symbol<input name="symbol" required maxLength={15} disabled={unavailable}/></label>
        <label className="paper-form-wide research-attestation"><input name="confirmed" type="checkbox" required disabled={unavailable}/>I understand this is IEX-only data and provider adjustments and calendar correctness are not independently verified.</label>
        <button className="primary-button" disabled={unavailable || !historySource.configured || !historySource.freePlanConfirmed}>Fetch IEX daily history</button>
      </form>
      <p className="context-note">At most 40 requests per UTC day and 12 per minute across local workspaces. Failed requests consume the budget. No automatic retry, pagination or paid feed fallback.</p>
    </details>
    {c.snapshot.historySync && <details className="paper-evidence">
      <summary>Automatic daily updates {c.snapshot.historySync.enabled ? "enabled" : "off"}</summary>
      <p className="context-note">Python checks your saved Alpaca IEX symbols once per UTC day after 00:30 UTC (08:30 in Malaysia). After a restart, reconnect your session chart account in Connections to resume overdue checks. Keep the bridge and computer running; your browser can be closed. CSV imports stay yours to update.</p>
      <p className="context-note">No AI tokens, price streaming or orders. Daily bars update the Daily, Weekly and Monthly views; minute and hourly candles remain unavailable. Fresh execution prices still require a separate observation.</p>
      <form key={c.snapshot.historySync.version} className="paper-desk-form" onSubmit={async event=>{
        event.preventDefault();
        if(unavailable) return;
        const enabled=new FormData(event.currentTarget).get("enabled")==="on";
        if(await c.saveHistorySync(enabled)) setMessage(enabled ? "Daily updates enabled. This visible tab refreshes saved data every minute." : "Daily updates stopped. Saved history remains available.");
      }}>
        <label className="paper-form-wide research-attestation"><input name="enabled" type="checkbox" defaultChecked={c.snapshot.historySync.enabled} disabled={unavailable || (!c.snapshot.historySync.enabled && (!historySource.configured || !historySource.freePlanConfirmed || !c.snapshot.historySync.eligibleSymbols.length))}/>Enable daily history requests with my free Alpaca IEX data connection. These share the existing 40/day and 12/minute limits.</label>
        <p className="context-note paper-form-wide">{c.snapshot.historySync.eligibleSymbols.length ? `Symbols to update: ${c.snapshot.historySync.eligibleSymbols.join(", ")}.` : "Fetch at least one symbol from Alpaca above before enabling daily updates."}</p>
        <button className="quiet-button" disabled={unavailable}>Save daily updates</button>
        {c.snapshot.historySync.enabled && <button type="button" className="quiet-button" disabled={unavailable} onClick={async()=>{if(await c.saveHistorySync(false)) setMessage("Daily updates stopped. Saved history remains available.");}}>Stop daily updates</button>}
      </form>
      {!!c.snapshot.historySync.latest.length && <ul className="context-note" aria-label="Daily update status">{c.snapshot.historySync.latest.map(item=><li key={item.symbol}><strong>{item.symbol}</strong> · {item.status} · <time dateTime={item.at}>{new Date(item.at).toLocaleString()}</time>. {item.reason}{item.lastSuccessAt && <> Last successful check: <time dateTime={item.lastSuccessAt}>{new Date(item.lastSuccessAt).toLocaleString()}</time>.</>}</li>)}</ul>}
      <p className="context-note">Weekends and holidays may add no new bars. Failed or interrupted attempts wait until the next UTC day; you can fetch manually after correcting the issue. There is no automatic retry or paid feed fallback.</p>
    </details>}
    <details className="paper-evidence"><summary>Import completed daily sessions</summary>
      <p className="context-note">Use your own CSV with timestamp,close,volume or timestamp,open,high,low,close,volume columns. Timestamps need a timezone. Import 20–400 completed daily inputs in date order, up to 64 KB. Required history depends on your saved settings in {timeframe} bars. Defaults: trend 200 bars; breakout 21. A weekly or monthly bar needs multiple daily inputs.</p>
      <form className="paper-desk-form" aria-busy={filePending || c.busy} onReset={()=>replaceCsv()} onSubmit={async event=>{
        event.preventDefault();
        if(unavailable || csvRead.current.pending || fileError || !csv.trim()) return;
        const form=event.currentTarget;const data=new FormData(form);
        setMessage("");
        if (await c.researchAction("history",{version:research.version,symbol:String(data.get("symbol")).trim().toUpperCase(),source:data.get("source"),csv,completed:data.get("completed")==="on"})) {
          replaceCsv();form.reset();setMessage("Daily history saved. Add a fresh price in the paper desk before running your team.");
        }
      }}>
        <label>History symbol<input name="symbol" required maxLength={15} disabled={unavailable}/></label>
        <label>Where this data came from<input name="source" required minLength={2} maxLength={120} disabled={unavailable}/></label>
        <label className="paper-form-wide">Daily CSV file<input type="file" accept=".csv,text/csv" disabled={unavailable}
          ref={input=>{if(input) input.oncancel=()=>replaceCsv();}} onChange={async event=>{
          const input=event.currentTarget;const file=input.files?.[0];
          replaceCsv();const generation=csvRead.current.generation;
          if (!file) return;
          if (file.size>64000) {setFileError("Choose a CSV no larger than 64 KB, or paste its completed sessions below.");setCsv("");event.target.value="";return;}
          csvRead.current.pending=true;setFilePending(true);
          try {
            const text=await file.text();
            if(generation===csvRead.current.generation) setCsv(text);
          } catch {
            if(generation===csvRead.current.generation) {input.value="";setFileError("The CSV could not be read. Choose it again or paste its text below.");}
          } finally {
            if(generation===csvRead.current.generation) {csvRead.current.pending=false;setFilePending(false);}
          }
        }}/></label>
        {filePending && <p className="context-note paper-form-wide" role="status">Reading CSV…</p>}
        {fileError && <p id="research-file-error" className="inline-notice paper-form-wide" role="alert">{fileError}</p>}
        <label className="paper-form-wide">Or paste CSV<textarea name="csv" rows={4} required value={csv} maxLength={64000} onChange={e=>replaceCsv(e.target.value)} disabled={unavailable} placeholder="timestamp,close,volume"/></label>
        <label className="paper-form-wide research-attestation"><input name="completed" type="checkbox" required disabled={unavailable}/>I checked that these are completed sessions with consistent split adjustments.</label>
        <p className="context-note paper-form-wide">Imported data remains labelled as your CSV. Gekko cannot independently verify its source, corporate actions or exchange calendar. No performance backtest is produced.</p>
        <button className="primary-button" disabled={unavailable || filePending || !!fileError || !csv.trim()}>Save daily history</button>
      </form>
    </details>
    {research.windows.length ? <div className="research-watchlist">{research.windows.map(w=><div key={w.symbol}>
      <p><strong>{w.symbol}</strong><span>{w.dailyCount ?? w.count} daily inputs &middot; {(w.timeframe ?? "daily")===timeframe && (w.barCount!==undefined || timeframe==="daily") ? `${w.barCount ?? w.count} completed ${timeframe} bars` : `${timeframe} bar count unavailable`} &middot; {w.source} &middot; {w.lastBarAt ? `Last completed bar ${new Date(w.lastBarAt).toLocaleString()}` : `Last daily input ${new Date(w.lastAt).toLocaleString()}`}</span>
        <button className="quiet-button" data-remove-symbol={w.symbol} disabled={unavailable} onClick={()=>{setCandidateId(null);setRemoveSymbol(w.symbol);}} aria-label={`Remove ${w.symbol} from research`}>Remove</button></p>
      {removeSymbol===w.symbol && <div ref={confirmation} tabIndex={-1} role="group" aria-label={`Remove ${w.symbol} research evidence`} className="paper-confirmation"><p>Remove {w.symbol} from future research? Previous data and records stay in the audit history. Existing runs and unfilled research drafts become outdated. Open positions stay unchanged.</p>
        <button className="quiet-button" disabled={unavailable} onClick={async()=>{
          setMessage("");
          if(await c.researchAction("history/remove",{version:research.version,symbol:w.symbol})) {
            setRemoveSymbol(null);setCandidateId(null);setMessage(`${w.symbol} removed from research. Import it again whenever you need it.`);
          }
        }}>Confirm removal of {w.symbol}</button>
        <button className="quiet-button" disabled={c.busy} onClick={()=>{const row=confirmation.current?.parentElement;setRemoveSymbol(null);requestAnimationFrame(()=>row?.querySelector<HTMLButtonElement>("[data-remove-symbol]")?.focus());}}>Cancel removal</button>
      </div>}
    </div>)}</div> : <p className="context-note">Import recent daily sessions to start. Your watchlist supports up to 10 symbols.</p>}
    <ResearchAssumptions connection={c}/>
    <form className="paper-desk-form" aria-label="Run saved research checks" onSubmit={async event=>{
      event.preventDefault();const assumptions=c.snapshot?.scanner;
      if(unavailable || !assumptions) return;
      setMessage("");
      if(await c.researchAction("run",{id:crypto.randomUUID(),quantity:assumptions.quantity,stopPercent:assumptions.stopPercent,versions})) {setCandidateId(null);setMessage("Research recorded. Review the checks and choose whether to prepare a proposal.");}
    }}>
      <p className="context-note paper-form-wide">Trend, mean reversion, volume breakout and relative strength techniques are supported. Relative strength needs at least two symbols with aligned {timeframe} bars from the same source type (61 bars with default settings). Indicators provide calculated context; selecting them does not create an entry rule. Other selected presets are listed as skipped. Raw daily history must end within 96 hours; matching signals need a quote within five minutes and 2% of the latest raw daily close. Stops are planning assumptions, not automatic stop orders.</p>
      <p id="research-run-help" className="context-note paper-form-wide">{prerequisite}</p>
      <button className="primary-button" aria-describedby="research-run-help" disabled={unavailable || !c.snapshot.scanner || !research.windows.length || !library.selected.length || desk.settings.version===0}>{c.busy?"Working…":"Run research checks"}</button>
      <button type="button" className="quiet-button" onClick={openDesk}>Open paper desk</button>
    </form>
    {c.snapshot.scanner && <details className="paper-evidence">
      <summary>Automatic research {c.snapshot.scanner.enabled?"enabled":"off"}</summary>
      <p className="context-note">Runs locally while the bridge is running, even if this page is closed. Checks imported history and existing observations only. No provider requests, AI calls, proposal drafts or orders. PC off means scanning stops.</p>
      <p className="context-note">Uses your shared saved research assumptions: {c.snapshot.scanner.quantity} shares · {c.snapshot.scanner.stopPercent}% planned stop. Edit Research assumptions above to change them.</p>
      <form key={c.snapshot.scanner.version} className="paper-desk-form" onSubmit={async event=>{
        event.preventDefault();const data=new FormData(event.currentTarget);
        const current=c.snapshot?.scanner;
        if(unavailable || !current) return;
        setMessage("");
        if(await c.saveScanner({enabled:data.get("enabled")==="on",intervalMinutes:Number(data.get("interval")),quantity:current.quantity,stopPercent:current.stopPercent})) {
          setMessage("Scanner settings saved. Refresh research to see its latest check.");
        }
      }}>
        <label>Check interval (minutes)<input name="interval" type="number" min="15" max="1440" step="1" required defaultValue={c.snapshot.scanner.intervalMinutes} disabled={unavailable}/></label>
        <label className="paper-form-wide research-attestation"><input name="enabled" type="checkbox" defaultChecked={c.snapshot.scanner.enabled} disabled={unavailable}/>Enable automatic research only. I will review and approve each paper proposal separately.</label>
        <button className="quiet-button" disabled={unavailable}>Save scanner settings</button>
        {c.snapshot.scanner.enabled && <button type="button" className="quiet-button" disabled={unavailable} onClick={()=>c.saveScanner({enabled:false,intervalMinutes:c.snapshot!.scanner!.intervalMinutes,quantity:c.snapshot!.scanner!.quantity,stopPercent:c.snapshot!.scanner!.stopPercent})}>Stop automatic research</button>}
      </form>
      {c.snapshot.scanner.latest && <p role="status" className="context-note">Last check: {new Date(c.snapshot.scanner.latest.at).toLocaleString()} — {c.snapshot.scanner.latest.status}. {c.snapshot.scanner.latest.reason}</p>}
      <p className="context-note">Manual stages pause scanning. Unchanged evidence does not create duplicate runs. Fresh prices are still required; old evidence cannot create a ready signal.</p>
    </details>}
    {run && <div className="research-result">
      <div className="section-heading"><h3>Your latest run</h3><time dateTime={run.at}>{new Date(run.at).toLocaleString()}</time></div>
      {awaitingLLM && <p className="inline-notice">Complete each selected AI agent’s explanation above before preparing a proposal.</p>}
      {expired && <p className="inline-notice">This run expired or its inputs changed. Run fresh research before preparing another proposal.</p>}
      <ol className="research-timeline">{run.stages.map(stage=><li key={stage.agent}><div><strong>{NAMES[stage.agent]}</strong><span>{stage.status.replaceAll("_"," ").replaceAll("llm","AI")}</span></div><p>{stage.summary}</p></li>)}</ol>
      {!run.candidates.length && <p className="context-note">No trade is ready. Read the stage reasons: a Manual stage may pause research, required data may be missing, or no rule may qualify. Waiting is valid; refresh evidence rather than loosening limits just to obtain a signal.</p>}
      {!!run.indicatorEvidence?.length && <details className="paper-evidence">
        <summary>Selected indicator evidence</summary>
        <IndicatorEvidence run={run}/>
      </details>}
      {run.candidates.length>0 && !run.candidates.some(candidate=>candidate.status==="ready") && <p role="status" className="context-note">No candidate is ready. Read each rule or data blocker below. Waiting is a complete decision; research approval cannot override a failed risk check.</p>}
      {run.candidates.map(candidate=>{
        const prepared=run.promoted.includes(candidate.id);
        const confirming=candidateId===candidate.id;
        return <article className="paper-review-item" key={candidate.id}>
          <div className="section-heading"><h3>{candidate.symbol} · {candidate.strategyId.replaceAll("_"," ")}</h3><span>{prepared?"Proposal prepared":candidate.status.replaceAll("_"," ")}</span></div>
          <p>{candidate.explanation}</p><p className="context-note">{candidate.reason}</p>
          {!!candidate.ruleChecks?.length && <details className="paper-evidence"><summary>My rules: condition evidence</summary>
            {candidate.ruleChecks.map((check,index)=><p key={index}><strong>{NAMES[check.agent]} · {check.status}</strong><br/>{check.reason}</p>)}
            <p className="context-note">Frozen {run.timeframe ?? "daily"} research filters. Personal notes are not executable; account risk checks remain separate.</p>
          </details>}
          <details className="paper-evidence"><summary>What this result does not tell you</summary><p>A {run.timeframe ?? "daily"} rule match is not a return forecast or suitability assessment. Check source limitations and competing evidence. Stops are planned references, not automatic exits; fees, price gaps and slippage can exceed planned loss. Five stages can share the same data and model.</p></details>
          {candidate.status==="ready" && <><p className="context-note">{candidate.quantity} shares · Reference ${candidate.referencePrice} · Planned stop ${candidate.stopPrice} · Planned loss ${candidate.plannedLoss}. Check again before submission.</p>
            {prepared?<button className="quiet-button" onClick={openDesk}>Review in paper desk</button>: confirming?<div ref={confirmation} tabIndex={-1} role="group" aria-label={`Prepare ${candidate.symbol} paper draft`} className="paper-confirmation"><p>Create a pending paper proposal from this signal? Approval and simulation remain separate.</p>
              <button className="primary-button" disabled={unavailable || expired || awaitingLLM} onClick={async()=>{setMessage("");if(await c.researchAction("proposal",{runId:run.id,candidateId:candidate.id})) {setCandidateId(null);setMessage("Proposal prepared. Open the paper desk for separate research approval.");}}}>{c.busy ? "Preparing…" : "Confirm proposal draft"}</button>
              <button className="quiet-button" disabled={c.busy} onClick={()=>{const article=confirmation.current?.closest("article");setCandidateId(null);requestAnimationFrame(()=>article?.querySelector<HTMLButtonElement>("[data-prepare-signal]")?.focus());}}>Cancel</button></div>
              :<button className="quiet-button" data-prepare-signal disabled={unavailable || expired || awaitingLLM} onClick={()=>{setRemoveSymbol(null);setCandidateId(candidate.id);}}>Prepare from signal</button>}
          </>}
        </article>;
      })}
    </div>}
    <PaperFeedback message={message} error={c.error ? `${c.error} Refresh before continuing.` : ""}/>
  </section>;
}
