"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Connection, HistoryOverlay, HistoryView, PaperAnalytics } from "./PaperConnection";
import type { IChartApi, UTCTimestamp } from "lightweight-charts";
import { ResearchTimeframeSettings } from "./StrategySettings";
import { InstrumentRing } from "./OrbitControls";
import { Icon } from "./Art";
import "./paper-market-desk.css";

export type { HistoryView } from "./PaperConnection";
export type PaperAnalyticsSnapshot = PaperAnalytics;
type Range = "1M"|"3M"|"ALL";
export function sessionsForRange(rows:HistoryView["rows"],range:Range) {
  return rows.slice(range==="1M"?-21:range==="3M"?-63:0);
}
export function hasCandles(rows:HistoryView["rows"]) {
  return rows.length>0 && rows.every(row=>[row.open,row.high,row.low].every(value=>value!==undefined && Number.isFinite(Number(value))));
}
const usd = (value:string|null) => value===null?"Unavailable":new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(Number(value));
const percent = (value:string|null) => value===null?"—":`${Number(value).toFixed(2)}%`;

const NO_OVERLAYS:HistoryOverlay[]=[];
export function overlaysForRows(overlays:HistoryOverlay[],rows:HistoryView["rows"]) {
  const dates=new Set(rows.map(row=>row.at));
  return overlays.map(overlay=>({...overlay,points:overlay.points.filter(point=>dates.has(point.at))}));
}

export function HistoryChart({rows,overlays=NO_OVERLAYS,symbol,timeframe}:{rows:HistoryView["rows"];overlays?:HistoryOverlay[];symbol:string;timeframe:string}) {
  const host = useRef<HTMLDivElement>(null);
  const [error,setError] = useState("");
  const [hover,setHover] = useState<string>("");
  const candles=hasCandles(rows);
  useEffect(()=>{
    const container=host.current;
    if(!container || !rows.length) return;
    let cancelled=false;
    let chart:IChartApi|undefined;
    let resize:ResizeObserver|undefined;
    let theme:MutationObserver|undefined;
    setError("");setHover("");
    import("lightweight-charts").then(({createChart,ColorType})=>{
      if(cancelled) return;
      const app=container.closest(".cosmos-app");
      const colors=()=>{
        const css=getComputedStyle(container);
        return {text:css.getPropertyValue("--text").trim() || "#e4eaff",muted:css.getPropertyValue("--muted").trim() || "#93a2bc",
          line:css.getPropertyValue("--line").trim() || "#243047",accent:css.getPropertyValue("--accent").trim() || "#937cff",
          positive:css.getPropertyValue("--positive").trim() || "#54bea4",negative:css.getPropertyValue("--negative").trim() || "#d97a91",
          ema:css.getPropertyValue("--chart-ema").trim() || "#e2b66e"};
      };
      const palette=colors();
      chart=createChart(container,{width:Math.max(container.clientWidth,1),height:300,
        layout:{background:{type:ColorType.Solid,color:"transparent"},textColor:palette.muted,fontFamily:"Instrument Sans"},
        grid:{vertLines:{color:palette.line},horzLines:{color:palette.line}},
        rightPriceScale:{borderColor:palette.line,scaleMargins:{top:.08,bottom:.26}},timeScale:{borderColor:palette.line,timeVisible:false},
        localization:{priceFormatter:(price:number)=>usd(String(price))}});
      const points=rows.map(row=>({time:Math.floor(Date.parse(row.at)/1000) as UTCTimestamp,value:Number(row.close)}));
      const series=candles?chart.addCandlestickSeries({upColor:palette.positive,downColor:palette.negative,borderVisible:false,wickUpColor:palette.positive,wickDownColor:palette.negative})
        :chart.addLineSeries({color:palette.accent,lineWidth:2});
      if(candles) series.setData(rows.map(row=>({time:Math.floor(Date.parse(row.at)/1000) as UTCTimestamp,open:Number(row.open),high:Number(row.high),low:Number(row.low),close:Number(row.close)})));
      else series.setData(points);
      const volume=chart.addHistogramSeries({priceScaleId:"volume",priceFormat:{type:"volume"},priceLineVisible:false,lastValueVisible:false});
      volume.priceScale().applyOptions({scaleMargins:{top:.82,bottom:0},visible:false});
      const volumePoints=(next:ReturnType<typeof colors>)=>rows.map((row,index)=>({
        time:points[index].time,value:Number(row.volume),
        color:Number(row.close)>=Number(row.open ?? rows[Math.max(index-1,0)].close)?next.positive:next.negative
      }));
      volume.setData(volumePoints(palette));
      const averages=overlays.filter(overlay=>overlay.points.length).map(overlay=>{
        const line=chart!.addLineSeries({color:overlay.id==="sma"?palette.accent:palette.ema,lineWidth:2,
          lineStyle:overlay.id==="ema"?2:0,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:true});
        line.setData(overlay.points.map(point=>({time:Math.floor(Date.parse(point.at)/1000) as UTCTimestamp,value:Number(point.value)})));
        return {overlay,line};
      });
      chart.timeScale().fitContent();
      chart.subscribeCrosshairMove(event=>{
        const data=event.seriesData.get(series);
        if(!event.time || !data) {setHover("");return;}
        const price="close" in data?data.close:"value" in data?data.value:undefined;
        if(price!==undefined && typeof event.time==="number") {
          const traded=event.seriesData.get(volume);
          const readings=[new Date(event.time*1000).toISOString().slice(0,10),usd(String(price))];
          if(traded && "value" in traded) readings.push(`Volume ${Number(traded.value).toLocaleString("en-US")}`);
          for(const {overlay,line} of averages) {
            const value=event.seriesData.get(line);
            if(value && "value" in value) readings.push(`${overlay.id.toUpperCase()} ${overlay.period} ${usd(String(value.value))}`);
          }
          setHover(readings.join(" · "));
        }
      });
      resize=new ResizeObserver(()=>chart?.applyOptions({width:Math.max(container.clientWidth,1)}));resize.observe(container);
      theme=new MutationObserver(()=>{
        const next=colors();
        chart?.applyOptions({layout:{textColor:next.muted},grid:{vertLines:{color:next.line},horzLines:{color:next.line}},rightPriceScale:{borderColor:next.line},timeScale:{borderColor:next.line}});
        if(candles) series.applyOptions({upColor:next.positive,downColor:next.negative,wickUpColor:next.positive,wickDownColor:next.negative});
        else series.applyOptions({color:next.accent});
        volume.setData(volumePoints(next));
        for(const {overlay,line} of averages) line.applyOptions({color:overlay.id==="sma"?next.accent:next.ema});
      });
      if(app) theme.observe(app,{attributes:true,attributeFilter:["data-theme"]});
    }).catch(()=>{if(!cancelled) setError("The chart could not render. Your imported sessions remain available in the data table.");});
    return ()=>{cancelled=true;resize?.disconnect();theme?.disconnect();chart?.remove();};
  },[rows,overlays,candles]);
  return <>
    <div ref={host} className="market-history-chart" role="img" aria-label={`${symbol} saved ${timeframe} ${candles?"candlestick":"closing-price"} chart with volume${overlays.length?` and ${overlays.map(overlay=>`${overlay.id.toUpperCase()} ${overlay.period}`).join(", ")}`:""}. Read the bar table below for exact values.`}/>
    <ul className="market-chart-legend" aria-label="Chart layers"><li><span className="market-layer-volume" aria-hidden="true"/>Volume · shares</li>{overlays.map(overlay=><li key={overlay.id}><span className={`market-layer-${overlay.id}`} aria-hidden="true"/>{overlay.id.toUpperCase()} {overlay.period}{!overlay.points.length && <small> · {overlay.reason || "No values in this range"}</small>}</li>)}</ul>
    <p className="market-chart-caption">{hover || `${timeframe} ${candles?"OHLC candles":"closing prices"} · Drag to pan, scroll to zoom`}</p>
    {error && <p role="status" className="inline-notice">{error}</p>}
  </>;
}

export function SavedStockChart({connection:c,symbol}:{connection:Connection;symbol:string}) {
  const [loaded,setLoaded]=useState<{id:string;view:HistoryView|null}|null>(null);
  const loader=useRef(c.loadHistory);
  useEffect(()=>{loader.current=c.loadHistory;},[c.loadHistory]);
  const available=!!c.snapshot?.research.windows.some(item=>item.symbol===symbol);
  const id=`${c.snapshot?.workspace}:${symbol}:${c.snapshot?.research.version}:${c.snapshot?.library.version}`;
  useEffect(()=>{
    let active=true;
    if(!available || c.busy || c.error) return;
    void loader.current(symbol).then(view=>{if(active) setLoaded({id,view});});
    return ()=>{active=false;};
  },[id,symbol,available,c.busy,c.error]);
  const view=loaded?.id===id?loaded.view:null;
  const rows=useMemo(()=>view?.rows.slice(-63) ?? [],[view]);
  const overlays=useMemo(()=>overlaysForRows(view?.overlays ?? NO_OVERLAYS,rows),[view,rows]);
  if(!available) return <p className="context-note">Research {symbol} to load its daily history from your connected Alpaca account. Imported CSV history also works.</p>;
  if(loaded?.id!==id) return <p role="status" className="context-note">Loading your saved chart…</p>;
  if(!view) return <p role="status" className="inline-notice">The chart could not load. Refresh your workspace and try again.</p>;
  if(!view.rows.length) return <p role="status" className="context-note">More completed daily history is needed for this timeframe. Daily has the most available bars.</p>;
  return <div className="market-history">
    <HistoryChart rows={rows} overlays={overlays} symbol={symbol} timeframe={view.timeframe ?? "daily"}/>
    <p className="context-note market-source">{view.source} · {rows.length} saved {view.timeframe ?? "daily"} bars · Last completed bar {new Date(view.lastBarAt ?? rows.at(-1)!.at).toLocaleString()}</p>
    <p className="context-note market-source"><a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™</a> · Copyright (с) 2024 TradingView, Inc.</p>
    <details className="paper-evidence"><summary>Read saved bar values</summary><div className="market-table-wrap"><table><caption>{symbol} saved {view.timeframe ?? "daily"} prices in USD</caption><thead><tr><th scope="col">Date</th>{hasCandles(rows) && <><th scope="col">Open</th><th scope="col">High</th><th scope="col">Low</th></>}<th scope="col">Close</th><th scope="col">Volume</th>{overlays.map(item=><th scope="col" key={item.id}>{item.id.toUpperCase()} {item.period}</th>)}</tr></thead><tbody>{rows.map(row=><tr key={row.at}><th scope="row">{row.at.slice(0,10)}</th>{hasCandles(rows) && <><td>{row.open}</td><td>{row.high}</td><td>{row.low}</td></>}<td>{row.close}</td><td>{row.volume}</td>{overlays.map(item=><td key={item.id}>{item.points.find(point=>point.at===row.at)?.value ?? "Unavailable"}</td>)}</tr>)}</tbody></table></div></details>
  </div>;
}

function EquityCurve({points}:{points:PaperAnalyticsSnapshot["curve"]}) {
  if(points.length<2) return <p className="context-note">Your account curve begins after more recorded account or price events.</p>;
  const values=points.map(point=>Number(point.equity));
  const minimum=Math.min(...values),maximum=Math.max(...values),span=maximum-minimum || Math.max(1,maximum*.01);
  const path=values.map((value,index)=>`${index?"L":"M"}${(index/(values.length-1)*600).toFixed(2)},${(12+(maximum-value)/span*136).toFixed(2)}`).join(" ");
  return <div className="market-equity-plot">
    <svg viewBox="0 0 600 170" role="img" aria-label={`Event-sampled paper equity, ${usd(points[0].equity)} to ${usd(points.at(-1)!.equity)}. Time between events is not evenly spaced.`}>
      <path d="M0 148 H600 M0 80 H600 M0 12 H600" className="market-plot-grid"/><path d={path} className="market-plot-line"/>
    </svg>
    <div><time dateTime={points[0].at}>{new Date(points[0].at).toLocaleDateString()}</time><span>{points.length} event samples</span><time dateTime={points.at(-1)!.at}>{new Date(points.at(-1)!.at).toLocaleDateString()}</time></div>
  </div>;
}

export function PaperMarketDesk({connection:c,openResearch,openDesk}:{connection:Connection;openResearch:()=>void;openDesk:(symbol?:string,side?:"buy"|"sell")=>void}) {
  const [selection,setSelection] = useState("");
  const [range,setRange] = useState<Range>("3M");
  const [loaded,setLoaded] = useState<{id:string;view:HistoryView|null;error:string}|null>(null);
  const [retry,setRetry] = useState(0);
  const loader=useRef(c.loadHistory);
  useEffect(()=>{loader.current=c.loadHistory;},[c.loadHistory]);
  const windows=c.snapshot?.research.windows;
  const selected=windows?.some(window=>window.symbol===selection)?selection:windows?.[0]?.symbol || "";
  const workspace=c.snapshot?.workspace;
  const historyVersion=c.snapshot?.research.version;
  const timeframe=c.snapshot?.library?.timeframe ?? "daily";
  const frameLabel=timeframe[0].toUpperCase()+timeframe.slice(1);
  const libraryVersion=c.snapshot?.library?.version;
  const requestId=`${workspace}:${selected}:${historyVersion}:${libraryVersion}:${timeframe}:${retry}`;
  useEffect(()=>{
    let active=true;
    if(!workspace || !selected) return;
    loader.current(selected).then(view=>{
      if(!active) return;
      const sameVersion=view?.libraryVersion!==undefined ? view.libraryVersion===libraryVersion : view?.timeframe===undefined && timeframe==="daily";
      const matches=view?.symbol===selected && (view.timeframe ?? "daily")===timeframe && sameVersion;
      setLoaded({id:requestId,view:matches?view:null,error:matches?"":"Saved history could not be loaded for the current timeframe and strategy version. Refresh the workspace, then retry."});
    }).catch(()=>{if(active) setLoaded({id:requestId,view:null,error:"Saved history could not be loaded. Check your local bridge and refresh."});});
    return ()=>{active=false;};
  },[workspace,selected,historyVersion,libraryVersion,timeframe,retry,requestId]);
  const history=loaded?.id===requestId?loaded.view:null;
  const loadError=loaded?.id===requestId?loaded.error:"";
  const loading=!!workspace && !!selected && loaded?.id!==requestId;
  const rows=useMemo(()=>history?sessionsForRange(history.rows,range):[],[history,range]);
  const overlays=useMemo(()=>overlaysForRows(history?.overlays ?? NO_OVERLAYS,rows),[history,rows]);
  const overlayValues=useMemo(()=>overlays.map(overlay=>new Map(overlay.points.map(point=>[point.at,point.value]))),[overlays]);
  const unavailable=c.busy || !!c.error;
  return <div className="paper-market-workspace">
    <section className="paper-connection market-observatory" aria-labelledby="paper-markets-title">
      <div className="market-observatory-heading"><h2 id="paper-markets-title" tabIndex={-1}>Market observatory</h2><span>{c.snapshot?`${frameLabel} chart · Saved history`:"Explore first · Pair to save"}</span></div>
      <ResearchTimeframeSettings connection={c} compact/>
      {c.snapshot?.historySync && <p className="context-note">{c.snapshot.historySync.enabled ? c.snapshot.historySource?.configured && c.snapshot.historySource.freePlanConfirmed ? "Daily history updates are enabled. This visible tab checks saved data every minute." : "Daily updates are waiting for your chart connection. Reconnect in Connections." : "Daily history updates are off. Enable them in My team after fetching Alpaca IEX history."} Saved bars are not a live price feed.</p>}
      {!c.snapshot?<div className="empty-state market-chart-launch"><div className="market-empty-aperture" aria-hidden="true"><InstrumentRing/><Icon name="strategies" size={30}/></div><div><span className="instrument-caption">02 / Your chart</span><h3>Your price chart starts here.</h3><p>Pair your workspace, then add daily price history in My team. Your own chart appears here.</p><a className="quiet-button" href="#connections">Open Connections<Icon name="arrow" size={16}/></a></div></div>:<div className="market-desk-grid">
        <aside className="market-watchlist" aria-labelledby="market-watchlist-title"><div className="section-heading"><h3 id="market-watchlist-title">Watchlist</h3><button className="quiet-button" onClick={openResearch}>Add history</button></div>
          {windows?.length?<ul>{windows.map(window=><li key={window.symbol}><button aria-pressed={selected===window.symbol} onClick={()=>setSelection(window.symbol)}><strong>{window.symbol}</strong><span>{window.dailyCount ?? window.count} daily inputs</span><small>{(window.timeframe ?? "daily")===timeframe && (window.barCount!==undefined || timeframe==="daily") ? `${window.barCount ?? window.count} completed ${timeframe} bars` : `${frameLabel} bar count unavailable`} · {window.source}</small></button></li>)}</ul>:<p className="context-note">Import completed daily sessions or fetch your own Alpaca history to add a symbol.</p>}
        </aside>
        <div className="market-history" aria-busy={loading}>
          {selected?<><div className="section-heading"><h3>{selected}</h3><div className="market-ranges" role="group" aria-label="Chart bar range">{(["1M","3M","ALL"] as const).map(value=><button key={value} className="quiet-button" aria-pressed={range===value} onClick={()=>setRange(value)}>{value==="ALL"?"All":value==="1M"?"21 bars":"63 bars"}</button>)}</div></div>
            {loading?<p role="status" className="context-note">Loading saved {timeframe} bars…</p>:history && rows.length?<>
              <HistoryChart rows={rows} overlays={overlays} symbol={selected} timeframe={timeframe}/>
              {history.overlays===undefined && c.snapshot.library?.indicators?.some(id=>id==="sma" || id==="ema") && <p className="context-note" role="status">Restart your local bridge to show the selected moving averages.</p>}
              <p className="context-note market-source"><a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™</a> · Copyright (с) 2024 TradingView, Inc.</p>
              <p className="context-note market-source">{history.source} · {history.provenance} · Last completed bar {new Date(history.lastBarAt ?? rows.at(-1)!.at).toLocaleString()}. {range==="ALL"?`All ${rows.length} saved chart bars`:`Last ${rows.length} ${timeframe} bars`}. Chart prices do not replace a fresh execution observation.</p>
              <details className="paper-evidence"><summary>Read {timeframe} bar data</summary><div className="market-table-wrap"><table><caption>{selected} saved {timeframe} bars · USD prices · Moving averages use all saved completed bars; range changes only the view. Volume colors compare close with open, or the previous close for close-only data.</caption><thead><tr><th scope="col">Date</th>{hasCandles(rows) && <><th scope="col">Open</th><th scope="col">High</th><th scope="col">Low</th></>}<th scope="col">Close</th><th scope="col">Volume</th>{overlays.map(overlay=><th scope="col" key={overlay.id}>{overlay.id.toUpperCase()} {overlay.period}</th>)}</tr></thead><tbody>{rows.map(row=><tr key={row.at}><th scope="row"><time dateTime={row.at}>{row.at.slice(0,10)}</time></th>{hasCandles(rows) && <><td>{row.open}</td><td>{row.high}</td><td>{row.low}</td></>}<td>{row.close}</td><td>{row.volume}</td>{overlays.map((overlay,index)=><td key={overlay.id}>{overlayValues[index].get(row.at) ?? "Unavailable"}</td>)}</tr>)}</tbody></table></div></details>
            </>:null}
            {history && <p className="context-note" role={!history.rows.length?"status":undefined}>{history.count ?? history.rows.length} completed {timeframe} bars from {history.dailyCount ?? (timeframe==="daily"?history.rows.length:"unavailable")} raw daily inputs. Incomplete UTC calendar buckets are omitted. The 400 daily-input cap can leave too few bars for a technique or indicator; research reports the missing history and blocks affected signals.</p>}
            {loadError && <><p className="inline-notice" role="alert">{loadError}</p><button className="quiet-button" disabled={unavailable || loading} onClick={()=>setRetry(value=>value+1)}>Retry saved history</button></>}
            <div className="toolbar-buttons"><button className="primary-button" disabled={unavailable} onClick={()=>openDesk(selected,"buy")}>Review a paper buy</button><button className="quiet-button" disabled={unavailable} onClick={()=>openDesk(selected,"sell")}>Review a paper exit</button><button className="quiet-button" onClick={openResearch}>Check your rules</button></div>
          </>:<div className="empty-state"><h3>Add history to see your price chart.</h3><p>Connect your own Alpaca chart account in Connections, then fetch a symbol in My team. CSV import also works without an account.</p><div className="toolbar-buttons"><a className="quiet-button" href="#connections">Connect chart data</a><button className="primary-button" onClick={openResearch}>Add price history</button></div></div>}
        </div>
      </div>}
      {c.error && <p role="alert" className="inline-notice">{c.error} Displayed records are from the last successful refresh.</p>}
    </section>
    <a className="quiet-button" href="#analysis">Review paper performance in Analysis</a>
  </div>;
}

export function PaperPerformance({connection:c}:{connection:Connection}) {
  const analytics=c.snapshot?.analytics;
  return <section className="paper-connection market-portfolio" aria-labelledby="market-portfolio-title"><div className="section-heading"><h2 id="market-portfolio-title" tabIndex={-1}>Paper performance</h2>{c.snapshot && <button className="quiet-button" onClick={c.refresh} disabled={c.busy}>Refresh account</button>}</div>
      <p className="context-note">Source: your local audited paper ledger · FIFO fills and simulated fees. {analytics && <>Calculated <time dateTime={analytics.coverage.sampledAt}>{new Date(analytics.coverage.sampledAt).toLocaleString()}</time> · {analytics.coverage.complete ? "Mark coverage complete at calculation" : "Incomplete mark coverage"}.</>}</p>
      {!analytics?(c.snapshot?.analyticsBlocker || c.snapshot?.desk?.blocker)?<div className="empty-state"><h3>Performance unavailable.</h3><p role="status" className="inline-notice">{c.snapshot.analyticsBlocker || c.snapshot.desk.blocker}</p><p>Resolve this blocker, then refresh your workspace. Existing paper events remain in <a href="#journal">Journal</a>.</p></div>:<div className="empty-state"><h3>Your account record starts here.</h3><p>Pair your workspace and save paper boundaries in Connections. Only your local simulated fills appear here.</p><a className="quiet-button" href="#connections">Set up paper account</a></div>:<>
        <dl className="paper-account-grid market-metrics"><div><dt>Paper equity</dt><dd>{usd(analytics.equity)}</dd></div><div><dt>Settled cash</dt><dd>{usd(analytics.cash)}</dd></div><div><dt>Net return</dt><dd>{percent(analytics.returnPercent)}</dd></div><div><dt>Realized P&amp;L</dt><dd>{usd(analytics.realizedPnl)}</dd></div><div><dt>Open P&amp;L</dt><dd>{usd(analytics.unrealizedPnl)}</dd></div><div><dt>Simulated fees</dt><dd>{usd(analytics.fees)}</dd></div></dl>
        <EquityCurve points={analytics.curve}/>
        <p className="context-note">{analytics.coverage.note}</p>
        {!analytics.coverage.complete && <p role="status" className="inline-notice">Incomplete mark coverage. {analytics.coverage.omittedPoints} historical samples omitted. Refresh stale or missing position observations before relying on current equity.</p>}
        <div className="market-account-notes"><span>Observed drawdown {percent(analytics.maxDrawdownPercent)}</span><span>{analytics.closedTrades} exit fills</span><span>Exit-fill win rate {percent(analytics.winRate)}</span></div>
        {analytics.positions.length?<div className="market-table-wrap"><table><caption>Open paper positions · FIFO cost includes entry fees</caption><thead><tr><th scope="col">Symbol</th><th scope="col">Shares</th><th scope="col">Cost basis</th><th scope="col">Observed mark</th><th scope="col">Market value</th><th scope="col">Open P&amp;L</th></tr></thead><tbody>{analytics.positions.map(position=><tr key={position.symbol}><th scope="row">{position.symbol}</th><td>{position.quantity}</td><td>{usd(position.costBasis)}</td><td>{usd(position.mark)}{position.stale && <small>Stale or missing</small>}</td><td>{usd(position.marketValue)}</td><td>{usd(position.unrealizedPnl)}</td></tr>)}</tbody></table></div>:<p className="context-note">No open paper positions. Cash is a valid position.</p>}
        <details className="paper-evidence"><summary>Read exact equity samples</summary><div className="market-table-wrap"><table><caption>Observed equity at recorded events, not evenly spaced daily prices</caption><thead><tr><th scope="col">Recorded at</th><th scope="col">Equity (USD)</th></tr></thead><tbody>{analytics.curve.map((point,index)=><tr key={`${point.at}:${index}`}><th scope="row"><time dateTime={point.at}>{new Date(point.at).toLocaleString()}</time></th><td>{point.equity}</td></tr>)}</tbody></table></div></details>
      </>}
    </section>;
}
