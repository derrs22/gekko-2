"use client";
import {useState} from "react";
import {usePaperClock,type Connection} from "./PaperConnection";
import {OrbitRail} from "./OrbitControls";
import {PaperPerformance} from "./PaperMarketDesk";
import {evidenceTime,IndicatorEvidence,ResearchNewsFeed,researchRunCurrent} from "./ResearchEvidence";

export function PaperAnalysis({connection:c,openResearch}:{connection:Connection;openResearch:()=>void}) {
  const [view,setView]=useState("performance");
  const now=usePaperClock();
  const run=c.snapshot?.research.runs[0];
  const current=!!c.snapshot && researchRunCurrent(c.snapshot,now);
  return <section className="paper-analysis" aria-label="Analysis workspace" aria-busy={c.busy}>
    <OrbitRail className="analysis-rail" label="Analysis areas" value={view} onChange={setView} items={[
      {id:"performance",label:"Performance",icon:"journal",detail:"Your paper account"},
      {id:"technical",label:"Technical",icon:"strategies",detail:"Your saved rule checks"},
      {id:"news",label:"News",icon:"sparkle",detail:"Owl’s source evidence"},
    ]}/>
    {c.error && <p role="alert" className="inline-notice">{c.error} Displayed records are from the last successful refresh. Refresh or reconnect before relying on them.</p>}
    {view==="performance" && <PaperPerformance connection={c}/>}
    {view==="technical" && <section className="paper-connection" aria-labelledby="technical-analysis-title">
      <div className="section-heading"><h2 id="technical-analysis-title">Technical analysis</h2><span className="analysis-status">{!c.snapshot?"Pair to begin":!run?"No research run":c.error?"Connection needs attention":current?"Run current":"Historical run"}</span></div>
      {!run?<div className="empty-state"><h3>Your rules need evidence.</h3><p>Choose techniques and indicators in Strategies, then run your team’s checks on completed price history.</p></div>:<>
        <p className="context-note">{run.timeframe ?? "daily"} bars · Recorded <time dateTime={run.at}>{evidenceTime(run.at)}</time> · Run expires <time dateTime={run.expiresAt}>{evidenceTime(run.expiresAt)}</time></p>
        {!current && <p role="status" className="inline-notice">This run expired or its saved inputs changed. The results are historical; run fresh research before preparing a proposal.</p>}
        {run.indicatorEvidence?.length?<IndicatorEvidence run={run}/>:<p className="context-note">No indicator values were recorded in this run. Select indicators and run fresh research; unavailable calculations never become zero values.</p>}
        <details className="paper-evidence"><summary>Technique checks and data blockers</summary>
          {run.candidates.length?run.candidates.map(candidate=><article className="paper-review-item" key={candidate.id}><h3>{candidate.symbol} · {candidate.strategyId.replaceAll("_"," ")}</h3><p>{candidate.explanation}</p><p className="context-note">Source: {candidate.source} · Recorded status: {candidate.status} · {candidate.reason}</p></article>):<p>No candidates were recorded. Read the team’s research stages for missing data, manual pauses or unmatched rules.</p>}
        </details>
      </>}
      <p className="context-note">Signals describe completed bars; they are not return forecasts or a backtest. The price chart currently draws SMA and EMA overlays.</p>
      <div className="toolbar-buttons"><button className="primary-button" onClick={openResearch}>Open research checks</button><a className="quiet-button" href="#strategies">Choose techniques &amp; indicators</a><a className="quiet-button" href="#markets">Open price chart</a></div>
    </section>}
    {view==="news" && <section className="paper-connection" aria-labelledby="news-analysis-title">
      <div className="section-heading"><h2 id="news-analysis-title">News evidence</h2><span>Owl’s research sources</span></div>
      {c.snapshot?.researchTools?<ResearchNewsFeed tools={c.snapshot.researchTools} now={now}/>:<div className="empty-state"><h3>Connect Owl’s research source.</h3><p>Pair your workspace, then enable keyless OpenBB or connect your own Finnhub or Alpaca account in Connections.</p></div>}
      <p className="context-note">No automatic sentiment score or macro/FOMC analysis is produced. Owl’s optional AI explanation uses retrieved evidence only with your connected model and explicit consent.</p>
      <div className="toolbar-buttons"><a className="primary-button" href="#connections">Set up &amp; fetch news</a><button className="quiet-button" onClick={openResearch}>Open AI explanations</button></div>
    </section>}
  </section>;
}
