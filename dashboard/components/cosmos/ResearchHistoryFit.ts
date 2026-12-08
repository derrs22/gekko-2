import type {ResearchTimeframe} from "./PaperConnection";

type Library = {selected:string[];parameters?:Record<string,Record<string,number>>};
type History = {symbol:string;count:number;timeframe?:ResearchTimeframe;barCount?:number;dailyCount?:number;barCounts?:Partial<Record<ResearchTimeframe,number>>};
const names:Record<string,string>={trend:"Momentum",mean_reversion:"Mean reversion",breakout:"Breakout",rotation:"Relative strength"};

export function requiredResearchBars(strategy:string,parameters?:Record<string,number>):number|null {
  const value=strategy==="trend"?parameters?.slow:parameters?.lookback;
  if(!(strategy in names) || typeof value!=="number" || !Number.isInteger(value) || value<1) return null;
  return value+(["breakout","rotation"].includes(strategy)?1:0);
}

export function completedBarCount(history:History|undefined,timeframe:ResearchTimeframe):number|null {
  if(!history) return null;
  const count=history.barCounts?.[timeframe] ?? (timeframe==="daily"?history.dailyCount ?? history.count:history.timeframe===timeframe?history.barCount:undefined);
  return typeof count==="number" && Number.isInteger(count) && count>=0?count:null;
}

/** Bar-count preflight only. Matching rules, freshness and rotation alignment remain server checks. */
export function researchHistoryFit(library:Library,windows:History[],timeframe:ResearchTimeframe,symbol?:string) {
  const stocks=symbol?[symbol]:windows.map(window=>window.symbol);
  return stocks.map(stock=>{
    const available=completedBarCount(windows.find(window=>window.symbol===stock),timeframe);
    const techniques=(library.selected ?? []).map(id=>{
      const required=requiredResearchBars(id,library.parameters?.[id]);
      let reason=required===null?"Saved lookback unavailable":available===null?"Count available after history is loaded":available<required?`${required-available} more needed`:"Enough bars for this lookback";
      let blocked=required!==null && available!==null && available<required;
      if(id==="rotation" && windows.length<2) {blocked=true;reason="Needs at least two saved stocks";}
      else if(id==="rotation" && required!==null && windows.some(window=>{const count=completedBarCount(window,timeframe);return count!==null && count<required;})) {blocked=true;reason="Every saved stock needs this many bars";}
      return {id,name:names[id] ?? id.replaceAll("_"," "),required,blocked,reason};
    });
    return {symbol:stock,available,techniques,blocked:techniques.length>0 && techniques.every(item=>item.blocked)};
  });
}
