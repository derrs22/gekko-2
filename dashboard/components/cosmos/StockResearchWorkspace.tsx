"use client";
import {useEffect,useRef,useState,type ReactNode} from "react";
import type {AgentId} from "./Art";
import {type Connection,usePaperClock} from "./PaperConnection";
import {evidenceTime,newsRecallStatus,researchRunCurrent} from "./ResearchEvidence";
import {AGENTS} from "./data";
import {researchHistoryFit} from "./ResearchHistoryFit";
import {ResearchAssumptions} from "./ResearchAssumptions";
import "./stock-research-workspace.css";

const techniqueNames:Record<string,string>={trend:"Momentum",mean_reversion:"Mean reversion",breakout:"Breakout",rotation:"Relative strength"};
const firstTechniques=[
  {id:"trend",name:"Momentum",description:"Checks a stock’s price trend."},
  {id:"mean_reversion",name:"Mean reversion",description:"Checks a pullback from its average."},
  {id:"breakout",name:"Breakout",description:"Checks a price and volume breakout."},
  {id:"rotation",name:"Relative strength",description:"Compares at least two saved stocks."},
];
const stageNames:Record<string,string>={complete:"Checked",waiting:"Your input needed",not_run:"Not checked",awaiting_llm:"AI explanation needed"};
const techniqueName=(value:string)=>techniqueNames[value] ?? value.replaceAll("_"," ");
const stageName=(value:string)=>stageNames[value] ?? value.replaceAll("_"," ");
const price=(value:string)=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:4}).format(Number(value));

export function StockResearchWorkspace({connection:c,renderChart,initialSymbol,onSelectSymbol,openSetup,openStrategies,openAgent,openDesk,openResearch}:{
  connection:Connection;
  renderChart:(symbol:string)=>ReactNode;
  initialSymbol?:string;
  onSelectSymbol?:(symbol:string)=>void;
  openSetup?:()=>void;
  openStrategies?:()=>void;
  openAgent?:(agent:AgentId)=>void;
  openDesk?:(symbol?:string)=>void;
  openResearch?:()=>void;
}) {
  const [draft,setDraft]=useState<string|null>(null);
  const [operation,setOperation]=useState<"research"|"price"|"technique"|"proposal"|null>(null);
  const [savingTechnique,setSavingTechnique]=useState("");
  const [reviewCandidate,setReviewCandidate]=useState<{runId:string;candidateId:string}|null>(null);
  const [newsFor,setNewsFor]=useState("");
  const [feedback,setFeedback]=useState({symbol:"",text:"",failed:false});
  const inFlight=useRef(false);
  const candidateReview=useRef<HTMLDivElement>(null);
  const reviewOpener=useRef<HTMLButtonElement|null>(null);
  useEffect(()=>{if(reviewCandidate) candidateReview.current?.focus();},[reviewCandidate]);
  const now=usePaperClock();
  const s=c.snapshot;
  const symbols=s?.research.windows.map(item=>item.symbol) ?? [];
  const symbol=(draft ?? initialSymbol ?? symbols[0] ?? "").trim().toUpperCase();
  const validSymbol=/^[A-Z][A-Z0-9.\-]{0,14}$/.test(symbol);
  const history=s?.research.windows.find(item=>item.symbol===symbol);
  const connected=!!s?.historySource.configured && !!s.historySource.freePlanConfirmed;
  const run=s?.research.runs[0];
  const candidates=run?.candidates.filter(item=>item.symbol===symbol) ?? [];
  const indicators=run?.indicatorEvidence?.find(item=>item.symbol===symbol);
  const relevantRun=!!run && (!run.requestedSymbol || run.requestedSymbol===symbol) && (!!candidates.length || !!indicators || run.stages.some(stage=>stage.status==="waiting"));
  const current=!!s && relevantRun && researchRunCurrent(s,now);
  const awaitingAI=!!run?.stages.some(stage=>stage.status==="awaiting_llm");
  const quote=s?.desk.quotes.filter(item=>item.symbol===symbol).sort((a,b)=>Date.parse(b.effectiveAt)-Date.parse(a.effectiveAt))[0];
  const quoteAge=quote ? now-Date.parse(quote.effectiveAt) : NaN;
  const freshPrice=Number.isFinite(quoteAge) && quoteAge>=0 && quoteAge<=5*60000;
  const tools=s?.researchTools;
  const journey=s?.stockResearch?.symbol===symbol?s.stockResearch:null;
  const newsScope=`${s?.workspace}:${symbol}:${tools?.selected}:${tools?.revision}`;
  const includeNews=newsFor===newsScope && !!tools?.ready;
  const stories=tools?.items.filter(item=>item.symbol===symbol) ?? [];
  const approvedNotes=s?.agentMemory ? Object.entries(s.agentMemory.agents).flatMap(([agent,state])=>state.items.filter(item=>item.status==="approved").map(item=>({...item,agent}))) : [];
  const blocked=c.busy || !!operation;
  const historyFit=s?researchHistoryFit(s.library,s.research.windows,s.library.timeframe ?? "daily",symbol)[0]:undefined;
  const historyBlocked=!!history && !!historyFit?.blocked;
  const canRefreshShortHistory=historyBlocked && connected && history?.provenance==="alpaca:iex";
  const prerequisite=!s ? "Connect your paper workspace to begin." : s.desk.settings.version===0 ? "Save your practice balance and limits first." : !s.library.selected.length ? "Choose a technique for your agents to check." : !validSymbol ? "Enter a stock ticker, such as NVDA." : canRefreshShortHistory?"Your IEX history is short. Research can check for a daily update; completed counts may still be insufficient.":historyBlocked?"Your selected techniques need more completed bars. Review the history fit below before research.":!history && !connected ? "Connect Alpaca or import this stock’s daily history." : "Your team will check the saved rules and show what needs attention.";
  const canResearch=!!s && s.desk.settings.version>0 && !!s.library.selected.length && (!historyBlocked || canRefreshShortHistory) && validSymbol && (!!history || connected);

  function select(value:string) {setDraft(value.toUpperCase());onSelectSymbol?.(value.trim().toUpperCase());setNewsFor("");setReviewCandidate(null);setFeedback({symbol:"",text:"",failed:false});}
  async function prepareCandidate(candidateId:string) {
    const latest=c.snapshot;
    const latestRun=latest?.research.runs[0];
    const candidate=latestRun?.candidates.find(item=>item.id===candidateId && item.symbol===symbol);
    if(inFlight.current || blocked || c.error || !latest || !latestRun || !researchRunCurrent(latest,now) ||
      reviewCandidate?.runId!==latestRun.id || reviewCandidate.candidateId!==candidateId || candidate?.status!=="ready" ||
      latestRun.stages.some(stage=>stage.status==="awaiting_llm") || latestRun.promoted?.includes(candidateId)) return;
    inFlight.current=true;setOperation("proposal");setFeedback({symbol,text:"",failed:false});
    try {
      if(await c.researchAction("proposal",{runId:latestRun.id,candidateId})) {
        setReviewCandidate(null);setFeedback({symbol,failed:false,text:"Paper draft prepared with these research values. Approval and simulation are separate."});
        openDesk?.();
      } else setFeedback({symbol,failed:true,text:"The paper draft could not be prepared. Review the message above and retry; no approval or simulation was requested."});
    } catch {setFeedback({symbol,failed:true,text:"The paper draft could not be prepared. Refresh the workspace before retrying."});}
    finally {inFlight.current=false;setOperation(null);}
  }
  async function chooseTechnique(id:string) {
    if(inFlight.current || blocked || !s || s.library.selected.length || !firstTechniques.some(item=>item.id===id)) return;
    inFlight.current=true;setOperation("technique");setSavingTechnique(id);setFeedback({symbol,text:"",failed:false});
    try {
      const okay=await c.saveStrategies([id]);
      setFeedback({symbol,failed:!okay,text:okay?`${techniqueName(id)} selected. Enter a stock ticker, then click Research.`:"The technique could not be saved. Retry your choice below."});
    } catch {setFeedback({symbol,failed:true,text:"The technique could not be saved. Retry your choice below."});}
    finally {inFlight.current=false;setOperation(null);setSavingTechnique("");}
  }
  async function act(kind:"research"|"price") {
    if(inFlight.current || blocked || !validSymbol || !s || (kind==="research" && !canResearch) || (kind==="price" && !connected)) return;
    inFlight.current=true;setOperation(kind);setReviewCandidate(null);setFeedback({symbol,text:"",failed:false});
    try {
      const okay=await (kind==="research" ? c.researchStock(symbol,includeNews) : c.fetchCurrentPrice(symbol));
      setFeedback({symbol,failed:!okay,text:okay ? kind==="research" ? `Checks recorded for ${symbol}. Read the findings below before deciding.` : `${symbol} price checked. Its source time is shown below.` : `Could not finish ${symbol} ${kind==="research"?"research":"price retrieval"}. Check the message below, then retry.`});
    } catch {
      setFeedback({symbol,failed:true,text:`Could not finish ${symbol} ${kind==="research"?"research":"price retrieval"}. Check your connection, then retry.`});
    } finally {inFlight.current=false;setOperation(null);}
  }

  return <section className="stock-research-workspace" aria-labelledby="stock-workspace-title" aria-busy={blocked}>
    <header className="stock-workspace-heading"><h2 id="stock-workspace-title" tabIndex={-1}>Research a stock <span>Paper only</span></h2><a className="quiet-button" href="#connections" onClick={openSetup}>{s?"Manage connections":"Connect workspace"}</a></header>
    <form className="stock-research-form" onSubmit={event=>{event.preventDefault();void act("research");}}>
      <label htmlFor="stock-research-symbol">Stock ticker<input id="stock-research-symbol" value={draft ?? initialSymbol ?? symbols[0] ?? ""} onChange={event=>select(event.target.value)} autoComplete="off" autoCapitalize="characters" spellCheck={false} placeholder="NVDA" maxLength={15} pattern="[A-Za-z][A-Za-z0-9.\-]{0,14}" aria-describedby="stock-research-help" required disabled={blocked}/></label>
      <button className="primary-button" aria-describedby="stock-research-help stock-history-fit" disabled={blocked || !canResearch}>{operation==="research" ? `Researching ${symbol}…` : `${canRefreshShortHistory?"Refresh history & research":"Research"} ${validSymbol?symbol:"a stock"}`}</button>
      <p id="stock-research-help" className="context-note">{operation==="research"?"Checking price history, the latest IEX trade and your saved rules. This can take a minute.":prerequisite}</p>
      {s && <label className="stock-news-consent"><input type="checkbox" checked={includeNews} disabled={blocked || !tools?.ready || !validSymbol} onChange={event=>setNewsFor(event.target.checked?newsScope:"")}/><span>Include news from {tools?.selected ?? "my research source"}. {tools?.ready?`Send ${validSymbol?symbol:"this ticker"} to this source when I click Research.`:"Connect a ready news source in Connections first."} No AI request.</span></label>}
    </form>
    {!!symbols.length && <div className="stock-symbols" role="group" aria-label="Saved stocks">{symbols.map(item=><button key={item} type="button" className="quiet-button" aria-pressed={symbol===item} disabled={blocked} onClick={()=>select(item)}>{item}</button>)}</div>}
    {s && <div className="stock-saved-rules"><span><strong>{s.library.timeframe ?? "daily"}</strong> chart &amp; research</span><span>{s.library.selected.length?`Selected: ${s.library.selected.map(techniqueName).join(" · ")}`:"No technique selected"}</span><a href="#strategies" onClick={openStrategies}>Change rules</a></div>}
    <div id="stock-history-fit" className="stock-history-fit" role="status">{s && validSymbol && s.library.selected.length>0 && historyFit && <><strong>{symbol} · {historyFit.available===null?"Completed bar count unavailable":`${historyFit.available} completed ${s.library.timeframe ?? "daily"} bars`}</strong><ul>{historyFit.techniques.map(item=><li key={item.id}>{item.name}: {item.required===null?"lookback unavailable":`needs ${item.required}`} · {item.reason}.</li>)}</ul>{historyBlocked?<p>{canRefreshShortHistory && "Research checks for an IEX history refresh when due (once per UTC day), then evaluates your saved rules. Counts can remain insufficient. "}Choose Daily or edit your lookback in <a href="#strategies" onClick={openStrategies}>Strategies</a>, or <a href="#agents" onClick={openResearch}>fetch/import more daily history</a> (up to 400 rows). No settings were changed.</p>:<p>Bar count only; signal, freshness and relative-strength alignment still need research.</p>}</>}</div>
    {s && !s.library.selected.length && <fieldset className="stock-first-technique" aria-describedby="stock-technique-help" disabled={blocked}><legend>Choose a technique</legend><p id="stock-technique-help" className="context-note">Choose one preset to begin. Its saved defaults can be changed in Strategies; no risk limits change here.</p><div>{firstTechniques.map(item=><button key={item.id} type="button" className="quiet-button" aria-label={`Use ${item.name}`} disabled={blocked} onClick={()=>void chooseTechnique(item.id)}><strong>{operation==="technique" && savingTechnique===item.id?"Saving…":`Use ${item.name}`}</strong><small>{item.description}</small></button>)}</div></fieldset>}
    {s && <div className="stock-assumptions"><ResearchAssumptions connection={c} disabled={blocked}/></div>}
    {!s || s.desk.settings.version===0 ? <p className="inline-notice"><a href="#connections" onClick={openSetup}>{s?"Set your practice balance & limits":"Connect your local workspace"}</a></p> : s.library.selected.length>0 && !history && !connected && <p className="inline-notice"><a href="#connections" onClick={openSetup}>Connect chart data</a> or <a href="#agents" onClick={openResearch}>import your CSV</a>. You do not need an AI key.</p>}
    {feedback.symbol===symbol && feedback.text && <p role={feedback.failed?"alert":"status"} className={feedback.failed?"inline-notice":"paper-feedback"}>{feedback.text}</p>}
    {journey && (journey.status!=="complete" || journey.warnings.length>0) && <div className="stock-journey-result" role="status">{journey.status!=="complete" && <p>{journey.message}</p>}{journey.warnings.length>0 && <ul className="context-note">{journey.warnings.map((warning,index)=><li key={index}>{warning}</li>)}</ul>}</div>}
    {(c.error || c.notice) && <div role="alert" className="inline-notice"><p>{c.error || c.notice}</p><div className="toolbar-buttons"><button className="quiet-button" disabled={blocked} onClick={c.refresh}>Refresh workspace</button>{!c.error && <button className="quiet-button" disabled={blocked} onClick={c.clearNotice}>Dismiss message</button>}</div><p className="context-note">{c.error?"Displayed evidence is from the last successful check.":"That request did not complete. Retry its action when ready; other controls remain available."}</p></div>}
    {s && validSymbol && <>
      <div className="stock-research-grid">
        <section className="stock-price-view" aria-labelledby="stock-price-title"><div className="section-heading"><h3 id="stock-price-title">{symbol}</h3>{history && <span>{s.library.timeframe ?? "daily"} · Saved history</span>}</div>
          {renderChart(symbol)}
          <div className="stock-current-price"><div><span>Latest observation</span><strong>{quote?price(quote.price):"Not fetched yet"}</strong>{quote && <small>{quote.provider} · {freshPrice?"Within 5 minutes":"Too old for a proposal"}<br/><time dateTime={quote.effectiveAt}>{evidenceTime(quote.effectiveAt)}</time></small>}</div><button className="quiet-button" disabled={blocked || !connected} onClick={()=>void act("price")}>{operation==="price"?"Fetching…":"Refresh price"}</button></div>
          <p className="context-note">IEX covers one exchange. Outside trading hours, the latest trade may be too old for a paper proposal.</p>
        </section>
        <section className="stock-findings" aria-labelledby="stock-findings-title"><div className="section-heading"><h3 id="stock-findings-title">Your team’s findings</h3><span className="stock-run-status">{!relevantRun?"Not checked":current&&!c.error?"Current checks":"Previous checks"}</span></div>
          {!relevantRun?<div className="empty-state"><h4>Start with Research {symbol}.</h4><p>Your saved technique, data and risk checks appear here. No trade or AI request is made.</p></div>:<>
            <p className="context-note">Recorded <time dateTime={run!.at}>{evidenceTime(run!.at)}</time></p>
            {!current && <p className="inline-notice" role="status">These checks expired or their inputs changed. Research {symbol} again before preparing a proposal.</p>}
            <div className="stock-finding"><h4>Technical</h4>{candidates.length ? candidates.map(candidate=><article key={candidate.id}><strong>{techniqueName(candidate.strategyId)}</strong><p>{candidate.explanation}</p><small>{candidate.source}</small></article>) : <p>No technique result was recorded for {symbol}. Check the team’s notes below.</p>}</div>
            <div className="stock-finding"><h4>Risk &amp; next decision</h4>{candidates.length ? candidates.map(candidate=><p key={candidate.id}><strong>{candidate.status==="ready"?"Passed recorded checks":candidate.status.replaceAll("_"," ")}</strong> · {candidate.reason || "Review the evidence before deciding."}{candidate.status==="ready" && <> Planned loss {price(candidate.plannedLoss)} for {candidate.quantity} shares.</>}</p>) : <p>No proposal is ready. Missing data, a Manual stage or an unmatched rule can pause research.</p>}
              {awaitingAI && <div><p>One or more agents use AI. Their explanation still needs your consent.</p>{openResearch && <button className="quiet-button" onClick={openResearch}>Complete AI explanations</button>}</div>}
              {current && !c.error && !awaitingAI && candidates.filter(candidate=>candidate.status==="ready").map(candidate=>{
                const prepared=run!.promoted?.includes(candidate.id);
                const reviewing=reviewCandidate?.runId===run!.id && reviewCandidate.candidateId===candidate.id;
                return <div className="stock-candidate-handoff" key={candidate.id}>{prepared?<><p className="context-note">{techniqueName(candidate.strategyId)} paper draft already prepared.</p>{openDesk && <button className="quiet-button" disabled={blocked} onClick={()=>openDesk()}>Open prepared draft</button>}</>:<>
                  <button className="quiet-button" disabled={blocked} aria-expanded={reviewing} onClick={event=>{if(blocked) return;reviewOpener.current=event.currentTarget;setReviewCandidate(reviewing?null:{runId:run!.id,candidateId:candidate.id});}}>Review {techniqueName(candidate.strategyId)} draft</button>
                  {reviewing && <div ref={candidateReview} tabIndex={-1} role="group" aria-label={`Review ${candidate.symbol} ${techniqueName(candidate.strategyId)} paper draft`} className="stock-candidate-review">
                    <h4>Check this paper draft</h4><dl><div><dt>Stock &amp; technique</dt><dd>{candidate.symbol} · {techniqueName(candidate.strategyId)}</dd></div><div><dt>Shares</dt><dd>{candidate.quantity}</dd></div><div><dt>Recorded source price</dt><dd>{price(candidate.referencePrice)}</dd></div><div><dt>Planned stop</dt><dd>{price(candidate.stopPrice)}</dd></div><div><dt>Recorded planned loss</dt><dd>{price(candidate.plannedLoss)}</dd></div><div><dt>Fee assumption</dt><dd>{s.desk.settings.feeBps!==undefined?`${s.desk.settings.feeBps} basis points per simulated fill`:"Not available · check paper limits"}</dd></div></dl>
                    <p className="context-note">{candidate.source} · Research recorded {evidenceTime(run!.at)}. The server checks price freshness and risk again. A planned stop does not guarantee a maximum loss.</p><p className="context-note">Prepare a pending draft using these values? This does not approve research or submit a paper order.</p>
                    <div className="toolbar-buttons"><button className="primary-button" disabled={blocked} onClick={()=>void prepareCandidate(candidate.id)}>{operation==="proposal"?"Preparing draft…":"Prepare paper draft"}</button><button className="quiet-button" disabled={blocked} onClick={()=>{setReviewCandidate(null);reviewOpener.current?.focus();}}>Cancel draft review</button></div>
                  </div>}
                </>}</div>;
              })}
            </div>
          </>}
          <div className="stock-finding"><h4>News</h4>{stories.length ? stories.slice(0,1).map(item=><div key={`${item.provider}:${item.fetchedAt}`}><p className="context-note">{item.provider} · Retrieved {evidenceTime(item.fetchedAt)} · {newsRecallStatus(tools!,item,now)}</p>{item.articles.length ? <ul>{item.articles.slice(0,2).map(article=><li key={article.url}><a href={article.url} target="_blank" rel="noopener noreferrer">{article.title}</a><small>Published {evidenceTime(article.publishedAt)}</small></li>)}</ul> : <p>No stories returned.</p>}</div>) : <p>No news retrieved for {symbol}. Technical checks do not imply that news or filings were read. <a href="#connections" onClick={openSetup}>Set up news</a></p>}</div>
        </section>
      </div>
      {relevantRun && <details className="paper-evidence stock-team-notes"><summary>Latest team checks &amp; evidence</summary><p className="context-note">Team summaries can cover the saved watchlist. Findings above are filtered to {symbol}.</p><ol>{run!.stages.map(stage=><li key={stage.agent}><div><strong>{AGENTS.find(agent=>agent.id===stage.agent)?.name ?? stage.agent}</strong><span>{stageName(stage.status)}</span></div><p>{stage.summary}</p>{openAgent && <button className="quiet-button" onClick={()=>openAgent(stage.agent)}>Open agent</button>}</li>)}</ol>{!!indicators?.indicators.length && <details className="paper-evidence"><summary>Calculated indicators for {symbol}</summary><p className="context-note">{indicators.source} · Last completed bar {evidenceTime(indicators.at)}</p>{indicators.indicators.map(item=><p key={item.id}><strong>{item.name}</strong> · {item.status==="calculated"?Object.entries(item.values).map(([key,value])=>`${key.replaceAll("_"," ")}: ${value}`).join(" · "):item.reason || "Unavailable"}</p>)}</details>}{openResearch && <button className="quiet-button" onClick={openResearch}>Detailed checks &amp; optional AI explanation</button>}</details>}
      {s.agentMemory && <details className="paper-evidence stock-memory"><summary>Your team remembers {approvedNotes.length} approved {approvedNotes.length===1?"note":"notes"}</summary><p className="context-note">{s.agentMemory.profile.goal || "No goal saved yet."} {s.agentMemory.profile.horizon}</p><p className="context-note">Saved notes can guide explanations. This research record does not identify which notes were used; notes never override risk limits.</p>{approvedNotes.map(item=><p key={`${item.agent}:${item.id}`}><strong>{AGENTS.find(agent=>agent.id===item.agent)?.name ?? item.agent}</strong> · {item.text}</p>)}{openAgent && <button className="quiet-button" onClick={()=>openAgent("gekko")}>Review preferences &amp; memory</button>}</details>}
      <p className="context-note stock-workspace-footnote">Python checks work without an AI key. Research makes no model request and never buys or sells. Any paper order needs a separate review and confirmation.</p>
    </>}
  </section>;
}
