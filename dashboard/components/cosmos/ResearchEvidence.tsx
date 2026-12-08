"use client";
import type { ResearchToolsState, Snapshot } from "./PaperConnection";

export const RESEARCH_SOURCE_NAMES = {openbb:"OpenBB · Nasdaq",finnhub:"Finnhub",alpaca:"Alpaca"};
export function evidenceTime(value:string|number) {
  const at=typeof value==="number"?value:Date.parse(value);
  return Number.isFinite(at) ? new Date(at).toLocaleString() : "Timestamp unavailable";
}

export function researchRunCurrent(snapshot:Snapshot,now:number) {
  const run=snapshot.research.runs[0];
  const versions={historyVersion:snapshot.research.version,agentVersion:snapshot.choices.version,
    settingsVersion:snapshot.desk.settings.version,libraryVersion:snapshot.library.version,configVersion:snapshot.configVersion};
  return !!run && Date.parse(run.at)<=now && Date.parse(run.expiresAt)>now &&
    Object.entries(versions).every(([key,value])=>run[key as keyof typeof versions]===value);
}

export function newsRecallStatus(tools:ResearchToolsState,item:ResearchToolsState["items"][number],now:number) {
  const age=now-Date.parse(item.fetchedAt);
  if(!Number.isFinite(age) || age<0) return "Timestamp unavailable";
  if(age>6*60*60*1000) return "Recall expired";
  if(item.provider!==tools.selected) return "Other source · not used by Owl";
  if(!tools.ready) return "Source unavailable · not used by Owl";
  return "Available for Owl";
}

export function IndicatorEvidence({run}:{run:Snapshot["research"]["runs"][number]}) {
  return <>
    <p className="context-note">Calculated from the frozen {run.timeframe ?? "daily"} bars in this run. These values explain context; selecting an indicator does not alter the technique’s entry rules. EMA/Wilder indicators depend on the available bar count.</p>
    {run.indicatorEvidence?.map(item=><div key={item.symbol}>
      <h4>{item.symbol}</h4><p className="context-note">Source: {item.source} · Last completed bar: <time dateTime={item.at}>{evidenceTime(item.at)}</time></p>
      {item.indicators.map(indicator=><div key={indicator.id} className="paper-review-item">
        <strong>{indicator.name}</strong>
        <p className="context-note">{Object.entries(indicator.parameters).map(([name,value])=>`${name}: ${value}`).join(", ") || "Uses imported history"}</p>
        <p>{indicator.status==="calculated"?Object.entries(indicator.values).map(([name,value])=>`${name.replaceAll("_"," ")}: ${value}`).join(" · "):indicator.reason || "Calculation unavailable"}</p>
      </div>)}
    </div>)}
    <p className="context-note">Ichimoku span values are projected 26 bars ahead, not the cloud at the current bar. Supertrend uses an initial uptrend seed; Stochastic reports fast K and its three-bar average.</p>
  </>;
}

export function ResearchNewsFeed({tools,now}:{tools:ResearchToolsState;now:number}) {
  return <>
    <p className="context-note">Selected source: {RESEARCH_SOURCE_NAMES[tools.selected]}. Titles and excerpts only; full articles, filings and prices are not verified. Retrieval age controls Owl’s six-hour recall, not the age of the story.</p>
    {!tools.ready && <p role="status" className="inline-notice">The selected research source is unavailable. Saved stories below are reference records; Owl cannot use them until the source is ready.</p>}
    {tools.items.slice(0,3).map(item=><article className="paper-review-item" key={`${item.provider}:${item.symbol}:${item.fetchedAt}`}>
      <div className="section-heading"><h3>{item.symbol} · {RESEARCH_SOURCE_NAMES[item.provider as keyof typeof RESEARCH_SOURCE_NAMES] ?? item.provider}</h3><span className="analysis-status">{newsRecallStatus(tools,item,now)}</span></div>
      <p className="context-note">Retrieved <time dateTime={item.fetchedAt}>{evidenceTime(item.fetchedAt)}</time> · Recall ends {evidenceTime(Date.parse(item.fetchedAt)+6*60*60*1000)}</p>
      <ul>{item.articles.slice(0,4).map(article=><li key={article.url}><a href={article.url} target="_blank" rel="noopener noreferrer">{article.title}</a><p>{article.summary}</p><small>Published <time dateTime={article.publishedAt}>{evidenceTime(article.publishedAt)}</time></small></li>)}</ul>
    </article>)}
    {!tools.items.length && <div className="empty-state"><h3>No news retrieved yet.</h3><p>Choose a ready source and retrieve evidence for a symbol in Connections. Opening this view makes no provider or AI request.</p></div>}
  </>;
}
