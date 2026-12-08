"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { AgentId } from "./Art";
import { AGENTS, csvCell } from "./data";
export const INDICATOR_BACKEND_IDS: Record<string,string> = {SMA:"sma",EMA:"ema",RSI:"rsi",MACD:"macd","Bollinger bands":"bollinger",ATR:"atr",ADX:"adx",Stochastic:"stochastic",OBV:"obv",VWAP:"vwap",ROC:"roc","Volume SMA":"volume_sma",Supertrend:"supertrend",Ichimoku:"ichimoku"};
export const STRATEGY_BACKEND_IDS: Record<string, string> = { momentum: "trend", reversion: "mean_reversion", breakout: "breakout", rotation: "rotation" };

export type AgentRule = {notes:string;conditions:{metric:string;operator:string;value:string}[]};
export type AgentRules = Record<AgentId,AgentRule>;
export type AgentAIConnection = {configured:boolean;freeConfirmed:boolean;model:string;revision:string;billingMode?:"free"|"paid";paidConfirmed?:boolean;usable?:boolean};
export function aiConnectionReady(config?:AgentAIConnection) {return !!config?.configured && (config.usable ?? (!!config.freeConfirmed || (config.billingMode === "paid" && !!config.paidConfirmed)));}
export type MemoryState = {version:number;learningEnabled:boolean;profile:{goal:string;horizon:string;style:string};agents:Record<AgentId,{items:{id:string;text:string;kind:string;sourceId:string;at:string;status:"approved"|"pending"}[]}>};
export type ResearchToolsState = {selected:"openbb"|"finnhub"|"alpaca";ready:boolean;revision:string;dailyLimit:number;minuteLimit:number;requestsToday:number;connections:Record<"openbb"|"finnhub"|"alpaca",{configured:boolean;keyRequired?:boolean;status?:string}>;items:{symbol:string;provider:string;fetchedAt:string;articles:{title:string;url:string;publishedAt:string;summary:string}[]}[]};
export type ResearchTimeframe = "daily"|"weekly"|"monthly";
export type HistoryOverlay = {id:"sma"|"ema";period:number;status:"calculated"|"unavailable";reason:string;points:{at:string;value:string}[]};
export type HistoryView = {symbol:string;source:string;provenance:string;timeframe?:ResearchTimeframe;libraryVersion?:number;count?:number;dailyCount?:number;lastBarAt?:string|null;overlays?:HistoryOverlay[];rows:{at:string;close:string;volume:string;open?:string;high?:string;low?:string}[]};
export type PaperAnalytics = {
  capital:string;cash:string;equity:string|null;netPnl:string|null;returnPercent:string|null;fees:string;
  realizedPnl:string;unrealizedPnl:string|null;closedTrades:number;winRate:string|null;maxDrawdownPercent:string|null;
  curve:{at:string;equity:string}[];
  positions:{symbol:string;quantity:string;costBasis:string;mark:string|null;marketValue:string|null;unrealizedPnl:string|null;stale:boolean}[];
  coverage:{complete:boolean;omittedPoints:number;sampledAt:string;note:string};
};

export type Snapshot = {
  workspace: string; mode: string; configVersion: number; approvalRequired: boolean;
  browserSessionEpoch?:number;
  credentialStorage?:{available:boolean;rememberedSlots:string[];error:string;restoreError?:string};
  stockResearch?:{id:string;symbol:string;status:string;message:string;warnings:string[];runId:string|null;at:string;includeNews:boolean}|null;
  choices: { version: number; agents: Record<AgentId, "python" | "manual" | "llm">;rules?:AgentRules };
  analytics?:PaperAnalytics|null;
  analyticsBlocker?:string;
  agentMemory?:MemoryState;
  researchTools?:ResearchToolsState;
  chat?:{items:{id:string;question:string;agent:AgentId;engine:"python"|"llm";model:string;at:string;summary:string;concerns:string[]}[]};
  library: { version: number; selected: string[]; timeframe?:ResearchTimeframe; supportedTimeframes?:ResearchTimeframe[]; indicators?: string[]; parameters?: Record<string, Record<string, number>>; parameterLimits?: Record<string, Record<string, {label:string;minimum:number;maximum:number;step:number}>> };
  reviews: { version: number; items: { id: string; strategyId: string; summary: string; expiresAt: string; status: string }[] };
  quoteSource: { version: number; selected: "manual" | "finnhub"; finnhubConfigured: boolean; freePlanConfirmed: boolean; requestsToday: number; dailyLimit: number; minuteLimit: number };
  desk: {
    settings: { version: number; capital?: string; tradeRisk?: string; portfolioRisk?: string; exposure?: string; feeBps?: string };
    execution: string; market: string; manualEvidence: boolean; blocker: string;
    account: null | { cash: string; equity: string; exposure: string; openRisk: string; fees: string; positions: { symbol: string; quantity: string }[] };
    quotes: { id: string; symbol: string; price: string; provider: string; effectiveAt: string }[];
    proposals: { id: string; strategyId: string; symbol: string; side: "buy" | "sell"; quantity: string; requestedQuantity: string; stopPrice: string; settingsVersion:number; libraryVersion:number; configVersion:number; researchRunId?:string; agentVersion?:number; historyVersion?:number;
      referencePrice: string; plannedLoss: string; summary: string; orderStatus: string | null; filledQuantity: string | null; fillPrice: string | null }[];
  };
  historySync?: {version:number;enabled:boolean;schedule:string;eligibleSymbols:string[];latest:{symbol:string;at:string;status:string;reason:string;lastSuccessAt?:string|null;lastAt?:string}[]};
  historySource: {configured:boolean;freePlanConfirmed:boolean;connectionMode?:"session"|"environment";requestsToday:number;dailyLimit:number;minuteLimit:number;feed:string};
  research: {
    version: number; supportedStrategies: string[];
    windows: {id:string;symbol:string;source:string;provenance:string;count:number;lastAt:string;timeframe?:ResearchTimeframe;barCount?:number;barCounts?:Record<ResearchTimeframe,number>;dailyCount?:number;lastBarAt?:string|null}[];
    runs: {id:string;at:string;expiresAt:string;historyVersion:number;agentVersion:number;settingsVersion:number;libraryVersion:number;configVersion:number;timeframe?:ResearchTimeframe;requestedSymbol?:string|null;
      indicatorEvidence?: {symbol:string;historyId:string;source:string;at:string;indicators:{id:string;name:string;parameters:Record<string,number>;status:string;reason:string;values:Record<string,string>}[]}[];
      stages:{agent:AgentId;status:string;summary:string}[];promoted:string[];
      candidates:{id:string;symbol:string;strategyId:string;source:string;explanation:string;status:string;reason:string;quantity:string;referencePrice:string;stopPrice:string;plannedLoss:string;ruleChecks?:{agent:AgentId;metric:string;operator:string;value:string;actual:string|null;status:string;reason:string}[]}[]}[];
  };
  adaptation?: {policy:{version:number;enabled:boolean;automatic:boolean;boundaries:Record<string,Record<string,{minimum:number;maximum:number}>>};items:{id:string;strategy:string;reason:string;status:string;before:Record<string,number>;after:Record<string,number>;evidence:{symbol:string;before:string;after:string;matchedBefore:boolean;matchedAfter:boolean}[]}[]};
  llm?: {agents:Record<AgentId,AgentAIConnection>;budgetVersion?:number;requestsToday:number;dailyLimit:number;minuteLimit:number;items:{id:string;runId:string;agent:string;model:string;summary:string;concerns:string[];at:string}[]};
  scanner?: {version:number;enabled:boolean;intervalMinutes:number;quantity:string;stopPercent:string;latest:null|{at:string;status:string;reason:string;runId:string|null}};
  journal: { id: number; at: string; kind: string; source: string; configVersion: number; detail: string }[];
};
export function usePaperClock() {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return now;
}
const BROWSER_PROOF_KEY="gekko2.browser-proof.v1";
function browserSessionProof():string|null {
  try {
    const storage=window.localStorage,previous=storage.getItem(BROWSER_PROOF_KEY);
    if(previous && /^[A-Za-z0-9_-]{43}$/.test(previous)) return previous;
    const bytes=window.crypto.getRandomValues(new Uint8Array(32));
    const proof=btoa(String.fromCharCode(...bytes)).replaceAll("+","-").replaceAll("/","_").replace(/=+$/,"");
    storage.setItem(BROWSER_PROOF_KEY,proof);
    return storage.getItem(BROWSER_PROOF_KEY)===proof?proof:null;
  } catch {return null;}
}
export function usePaperConnection(enabled = true) {
  const key = useRef(""); // Access keys stay in session memory, never browser storage.
  const generation = useRef(0);
  const activeRequest = useRef(false);
  const sessionEpoch = useRef<number|null>(null);
  const restoring = useRef(false);
  const ending = useRef(false);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [checkedAt, setCheckedAt] = useState("");
  const request = useCallback(async (accessKey: string, choices?: object, endpoint = "agents", background = false) => {
    if(!enabled || ending.current) return false;
    if (background && activeRequest.current) return false;
    const turn = background ? generation.current : ++generation.current;
    activeRequest.current = true;
    if (!background) setBusy(true);
    setError("");
    setNotice("");
    let recoverable = false;
    try {
      const response = await fetch(`http://127.0.0.1:8766/${choices ? endpoint : "workspace"}`, {
        method: choices ? "PUT" : "GET",
        headers: { Authorization: `Bearer ${accessKey}`, ...(choices ? { "Content-Type": "application/json" } : {}) },
        body: choices ? JSON.stringify(choices) : undefined,
        cache: "no-store", signal: AbortSignal.timeout(endpoint === "research/stock" ? 90000 : endpoint === "tools/research" ? 60000 : 8000),
      });
      if (response.status === 401) {
        if (turn === generation.current) {key.current = "";setSnapshot(null);setCheckedAt("");}
        throw new Error("Access key was not accepted. Paste the current key from your bridge terminal to pair again.");
      }
      const data = await response.json();
      if (!response.ok) {recoverable=!!choices && [400,422].includes(response.status);throw new Error(data.error || "The workspace could not be loaded.");}
      if (!data.library || !data.reviews || !data.desk || !data.quoteSource || !data.research) throw new Error("Restart the paper bridge to load the latest version.");
      if (turn !== generation.current) return false;
      key.current = accessKey;
      sessionEpoch.current=Number.isSafeInteger(data.browserSessionEpoch) && data.browserSessionEpoch>=0 ? data.browserSessionEpoch : null;
      setSnapshot(data); setCheckedAt(new Date().toLocaleTimeString());
      return true;
    } catch (e) {
      if (turn !== generation.current) return false;
      const message = e instanceof TypeError || (e instanceof Error && e.name === "TimeoutError")
        ? "Cannot reach the local paper bridge. Start it, then reconnect or refresh."
        : e instanceof Error ? e.message : "Connection failed.";
      if(recoverable) setNotice(message); else setError(message);
      return false;
    } finally { if (turn === generation.current) { activeRequest.current = false; setBusy(false); } }
  }, [enabled]);
  useEffect(()=>{
    if(!enabled || !window.location || restoring.current) return;
    restoring.current=true;
    const match=/^#(markets|connections)\?pair=([A-Za-z0-9_-]{43})$/.exec(window.location.hash);
    // One-use starter ticket, removed before any network request; never persisted.
    if(match) window.history.replaceState(null,"",window.location.pathname+window.location.search+"#"+match[1]);
    const turn=generation.current;
    void Promise.resolve().then(async()=>{
      if(turn!==generation.current) return;
      setBusy(true);
      let contacted=false;
      try {
        const browserProof=browserSessionProof();
        if(!match && !browserProof) return;
        const response=await fetch(`http://127.0.0.1:8766/session/${match?"pair":"resume"}`,{method:"PUT",credentials:"include",headers:{"Content-Type":"application/json"},
          body:JSON.stringify(match?{ticket:match[2],...(browserProof?{browserProof}:{})}:{browserProof}),cache:"no-store",signal:AbortSignal.timeout(8000)});
        contacted=true;
        if(turn!==generation.current || (!match && response.status===204)) return;
        const data=await response.json();
        if(turn!==generation.current) return;
        if(!response.ok || typeof data.accessKey!=="string" || !/^[A-Za-z0-9_-]{32,512}$/.test(data.accessKey)) throw new Error("Pairing handoff expired.");
        const loading=request(data.accessKey),connectedTurn=generation.current;
        if(await loading && connectedTurn===generation.current && !browserProof) setNotice("Workspace connected. Browser storage is unavailable, so reloading will require pairing again. API and access keys are not saved in browser storage.");
      } catch(e) {
        if(turn!==generation.current) return;
        if(match) setError("Automatic pairing expired. Open Gekko again or use the temporary terminal key in Connections.");
        else if(contacted || !(e instanceof TypeError || (e instanceof Error && e.name==="TimeoutError"))) setNotice("This browser session could not be restored. Open Gekko again or use the current terminal key in Connections.");
      } finally {if(turn===generation.current) setBusy(false);}
    });
  },[enabled,request]);
  const syncEnabled = !!snapshot?.historySync?.enabled;
  const workspace = snapshot?.workspace;
  useEffect(() => {
    if (!workspace || !syncEnabled || busy || error) return;
    const refreshVisible = () => {
      if (document.visibilityState === "visible" && key.current) void request(key.current, undefined, "agents", true);
    };
    const timer = window.setInterval(refreshVisible, 60000);
    document.addEventListener("visibilitychange", refreshVisible);
    return () => { window.clearInterval(timer); document.removeEventListener("visibilitychange", refreshVisible); };
  }, [workspace, syncEnabled, busy, error, request]);
  async function disconnect() {
    if(!enabled || ending.current) return false;
    ending.current=true;
    const turn=++generation.current;
    activeRequest.current=true;setBusy(true);setError("");setNotice("");
    try {
      const response=await fetch("http://127.0.0.1:8766/session/end",{method:"PUT",credentials:"include",headers:{"Content-Type":"application/json"},
        body:"{}",cache:"no-store",signal:AbortSignal.timeout(8000)});
      if(turn!==generation.current) return false;
      if(!response.ok) throw new Error("Browser session was not revoked.");
      try {window.localStorage.removeItem(BROWSER_PROOF_KEY);} catch { /* The revoked proof is unusable without a valid server session. */ }
      key.current="";sessionEpoch.current=null;setSnapshot(null);setCheckedAt("");
      return true;
    } catch {
      if(turn===generation.current) setNotice("Could not end browser session; retry Disconnect. Your current connection remains available.");
      return false;
    } finally {
      ending.current=false;
      if(turn===generation.current) {activeRequest.current=false;setBusy(false);}
    }
  }
  async function connect(value:string) {
    if(ending.current) return false;
    const accessKey=value.trim(),pending=request(accessKey),turn=generation.current;
    if(!await pending || turn!==generation.current) return false;
    const epoch=sessionEpoch.current;
    if(epoch===null) {setNotice("Workspace connected. Restart Gekko with the latest bridge version to restore pairing on reload.");return true;}
    const browserProof=browserSessionProof();
    if(!browserProof) {setNotice("Workspace connected. Browser storage is unavailable, so reloading will require pairing again. API and access keys are not saved in browser storage.");return true;}
    activeRequest.current=true;setBusy(true);
    try {
      const response=await fetch("http://127.0.0.1:8766/session/connect",{method:"PUT",credentials:"include",
        headers:{Authorization:`Bearer ${accessKey}`,"Content-Type":"application/json"},body:JSON.stringify({epoch,browserProof}),cache:"no-store",signal:AbortSignal.timeout(8000)});
      if(turn!==generation.current) return false;
      if(!response.ok) throw new Error("Browser session was not established.");
    } catch {
      if(turn===generation.current) setNotice("Workspace connected, but this browser session could not be remembered. Reloading may require pairing again.");
    } finally {if(turn===generation.current) {activeRequest.current=false;setBusy(false);}}
    return turn===generation.current;
  }
  async function loadHistory(symbol:string):Promise<HistoryView|null> {
    if(!enabled || !snapshot || !key.current || busy || error) return null;
    const turn=generation.current, accessKey=key.current;
    try {
      const response=await fetch(`http://127.0.0.1:8766/market/history?symbol=${encodeURIComponent(symbol)}`,{
        headers:{Authorization:`Bearer ${accessKey}`},cache:"no-store",signal:AbortSignal.timeout(8000)
      });
      if(turn!==generation.current) return null;
      if(response.status===401) {
        generation.current++;activeRequest.current=false;
        key.current="";setSnapshot(null);setCheckedAt("");setBusy(false);
        setError("Access key was not accepted. Paste the current key from your bridge terminal to pair again.");
        return null;
      }
      const data=await response.json();
      if(turn!==generation.current) return null;
      if(!response.ok) throw new Error(data.error || "Saved history could not be loaded.");
      if(data.symbol!==symbol || !Array.isArray(data.rows)) throw new Error("Saved history has an unsupported format. Restart the paper bridge.");
      const timeframe=snapshot.library.timeframe ?? "daily";
      const sameVersion=data.libraryVersion!==undefined ? data.libraryVersion===snapshot.library.version : data.timeframe===undefined && timeframe==="daily";
      if((data.timeframe ?? "daily")!==timeframe || !sameVersion) throw new Error("Saved chart settings changed. Refresh the workspace before loading history again.");
      return data;
    } catch(e) {
      if(turn===generation.current) setError(e instanceof TypeError || (e instanceof Error && e.name==="TimeoutError")
        ? "Cannot reach the local paper bridge. Start it, then reconnect or refresh."
        : e instanceof Error ? e.message : "Saved history could not be loaded.");
      return null;
    }
  }
  return { snapshot, busy, error, notice, checkedAt, disconnect,clearNotice:()=>setNotice(""),
    loadHistory,
    fetchCurrentPrice:(symbol:string)=>snapshot?request(key.current,{symbol:symbol.trim().toUpperCase()},"paper/current-price"):Promise.resolve(false),
    researchStock:(symbol:string,includeNews=false)=>snapshot?request(key.current,{id:crypto.randomUUID(),symbol:symbol.trim().toUpperCase(),includeNews,
      versions:{historyVersion:snapshot.research.version,agentVersion:snapshot.choices.version,settingsVersion:snapshot.desk.settings.version,libraryVersion:snapshot.library.version,configVersion:snapshot.configVersion}},"research/stock"):Promise.resolve(false),
    forgetConnections:()=>snapshot?request(key.current,{confirm:true},"connections/forget"):Promise.resolve(false),
    rememberConnection:(slot:string)=>snapshot?request(key.current,{slot},"connections/remember"):Promise.resolve(false),
    sendChat:(body:{id:string;question:string;engine:"python"|"llm";agent:AgentId;consent:boolean;contextConsent?:boolean}) => snapshot ? request(key.current,body,"chat") : Promise.resolve(false),
    saveAgentRules:(rules:AgentRules) => snapshot ? request(key.current,{version:snapshot.choices.version,rules},"agent-rules") : Promise.resolve(false),
    adaptationAction: (endpoint:"policy"|"propose"|"decide",body:object) => snapshot ? request(key.current,body,`adaptation/${endpoint}`) : Promise.resolve(false),
    connectLLM: (body: {agent:AgentId;key:string;model:string;freeConfirmed:boolean;billingMode?:"free"|"paid";paidConfirmed?:boolean;remember?:boolean}) => snapshot ? request(key.current, body, "llm/connection") : Promise.resolve(false),
    configureAILimits:(dailyLimit:number,minuteLimit:number) => snapshot?.llm ? request(key.current,{version:snapshot.llm.budgetVersion ?? 0,dailyLimit,minuteLimit},"llm/limits") : Promise.resolve(false),
    memoryAction:(body:object) => snapshot?.agentMemory ? request(key.current,{...body,version:snapshot.agentMemory.version},"agent-memory") : Promise.resolve(false),
    toolAction:(endpoint:"connection"|"selection"|"research",body:object) => snapshot?.researchTools ? request(key.current,body,`tools/${endpoint}`) : Promise.resolve(false),
    deskAction: (endpoint: "settings" | "observations" | "proposals" | "execute" | "quote", body: object) => snapshot
      ? request(key.current, body, `paper/${endpoint}`) : Promise.resolve(false),
    researchAction: (endpoint: "history" | "history/remove" | "history-connection" | "fetch" | "run" | "proposal" | "explain", body: object) => snapshot
      ? request(key.current, body, `research/${endpoint}`) : Promise.resolve(false),
    saveHistorySync: (enabled:boolean) => snapshot?.historySync
      ? request(key.current, {version:snapshot.historySync.version,enabled}, "research/history-sync") : Promise.resolve(false),
    saveScanner: (body: {enabled:boolean;intervalMinutes:number;quantity:string;stopPercent:string}) => snapshot?.scanner
      ? request(key.current, {...body,version:snapshot.scanner.version}, "research/scanner") : Promise.resolve(false),
    saveProvider: (provider: "manual" | "finnhub") => snapshot
      ? request(key.current, {version: snapshot.quoteSource.version, provider}, "providers") : Promise.resolve(false),
    saveIndicators: (indicators:string[]) => snapshot
      ? request(key.current,{version:snapshot.library.version,selected:snapshot.library.selected,indicators},"strategies") : Promise.resolve(false),
    saveTimeframe: (timeframe:ResearchTimeframe) => snapshot
      ? request(key.current,{version:snapshot.library.version,selected:snapshot.library.selected,indicators:snapshot.library.indicators ?? [],timeframe},"strategies") : Promise.resolve(false),
    saveStrategyParameters: (parameters: Record<string, Record<string, number>>) => snapshot
      ? request(key.current, {version:snapshot.library.version, selected:snapshot.library.selected, parameters}, "strategies") : Promise.resolve(false),
    saveStrategies: (selected: string[]) => snapshot
      ? request(key.current, { version: snapshot.library.version, selected }, "strategies") : Promise.resolve(false),
    decide: (id: string, decision: "approved" | "rejected") => snapshot
      ? request(key.current, { id, decision, version: snapshot.reviews.version }, "reviews") : Promise.resolve(false),
    connect, refresh: () => request(key.current),
    saveAgent: (id: AgentId, mode: "python" | "manual" | "llm") => snapshot
      ? request(key.current, { version: snapshot.choices.version, agents: { ...snapshot.choices.agents, [id]: mode } })
      : Promise.resolve(false),
  };
}
export type Connection = ReturnType<typeof usePaperConnection>;

export function PaperFeedback({ message, error }: { message: string; error?: string }) {
  const status = useRef<HTMLParagraphElement>(null);
  const previous = useRef("");
  useEffect(() => {
    if (message && message !== previous.current && !error) status.current?.focus();
    previous.current = message;
  }, [message, error]);
  return <>
    {message && !error && <p ref={status} tabIndex={-1} role="status" className="paper-feedback">{message}</p>}
    {error && <p role="alert" className="inline-notice">{error}</p>}
  </>;
}

export function PaperConnection({ connection: c }: { connection: Connection }) {
  const [value, setValue] = useState("");
  const [message, setMessage] = useState("");
  const [forget, setForget] = useState(false);
  return <section className="paper-connection" aria-labelledby="paper-connection-title" aria-busy={c.busy}>
    <div className="section-heading"><h2 id="paper-connection-title" tabIndex={-1}>Your paper workspace</h2>
      <span>{c.snapshot ? "Paired locally" : "Disconnected"}</span></div>
    {c.snapshot ? <>
      <p>{c.snapshot.workspace} · Paper only · Configuration {c.snapshot.configVersion}</p>
      <p className="context-note">Checked {c.checkedAt}.{c.snapshot.historySync?.enabled ? " This visible tab refreshes saved workspace data every minute while daily updates are enabled." : ""} Research, choices and records stay on this computer. Appearance stays in this browser.</p>
      <details className="paper-evidence"><summary>Privacy and revoking access</summary><p className="context-note">API and access keys stay out of browser storage. An origin-specific random proof and protected session cookie together restore pairing on reload for up to 8 hours while the bridge runs. Neither works alone. Disconnect revokes browser-session access; restarting the bridge also ends it. Provider connections you explicitly remember are separately encrypted for your Windows account. Session-only provider keys clear on restart.</p></details>
      {!!c.snapshot.credentialStorage?.rememberedSlots.length && <p className="context-note">{c.snapshot.credentialStorage.rememberedSlots.length} connections remembered securely on this computer.</p>}
      {(c.snapshot.credentialStorage?.error || c.snapshot.credentialStorage?.restoreError) && <p role="status" className="inline-notice">{c.snapshot.credentialStorage.error || c.snapshot.credentialStorage.restoreError}</p>}
      {(!!c.snapshot.credentialStorage?.rememberedSlots.length || !!c.snapshot.credentialStorage?.error || !!c.snapshot.credentialStorage?.restoreError) && <details className="paper-evidence"><summary>Forget saved connections</summary><p className="context-note">Removes saved keys and disconnects agent/data credentials on this workspace. Your charts, settings and journal stay.</p>{!forget?<button className="quiet-button" disabled={c.busy} onClick={()=>setForget(true)}>Review forgetting connections</button>:<div className="toolbar-buttons"><button className="quiet-button" disabled={c.busy} onClick={async()=>{if(await c.forgetConnections()){setForget(false);setMessage("Saved connections forgotten. Your paper records remain.");}}}>Confirm forget saved connections</button><button className="quiet-button" onClick={()=>setForget(false)}>Cancel</button></div>}</details>}
      <div className="toolbar-buttons">
        <button className="quiet-button" disabled={c.busy} onClick={c.refresh}>{c.busy ? "Refreshing…" : "Refresh workspace"}</button>
        <button className="quiet-button" disabled={c.busy} onClick={async () => {setMessage("");if(await c.disconnect()) setMessage("Disconnected. Browser-session access revoked. Your paper records and saved provider connections remain.");}}>Disconnect</button>
      </div>
    </> : <form onSubmit={async e => {
      e.preventDefault(); const accessKey = value; setValue(""); setMessage("");
      if (await c.connect(accessKey)) setMessage("Workspace paired. Set your paper boundaries below to begin.");
    }}>
      <p>Open <strong>Start Gekko 2.cmd</strong> to start or reopen Gekko. A new bridge pairs automatically; reopening can restore this browser’s session for up to 8 hours. After Disconnect or expiry, use the current temporary terminal key below.</p>
      <code>.venv\Scripts\python.exe -m gekko2.local_api</code>
      <label htmlFor="paper-key">Temporary access key</label>
      <div className="paper-pairing">
        <input id="paper-key" type="password" autoComplete="off" spellCheck={false} aria-describedby="paper-key-help" value={value}
          onChange={e => setValue(e.target.value)} required minLength={32} disabled={c.busy} />
        <button className="primary-button" disabled={c.busy || value.trim().length < 32}>{c.busy ? "Connecting…" : "Connect paper workspace"}</button>
      </div>
      <p id="paper-key-help" className="context-note">The key stays in this tab’s memory. An origin-specific random proof and protected session cookie together restore pairing on reload for up to 8 hours while the bridge runs. API and access keys are never saved in browser storage.</p>
    </form>}
    <PaperFeedback message={message} error={c.error}/>
  </section>;
}
export function PaperJournal({ connection: c }: { connection: Connection }) {
  return <section className="paper-connection" aria-label="Backend paper journal">
    <div className="section-heading"><h2 id="paper-journal-title" tabIndex={-1}>Paper execution journal</h2>
      {c.snapshot && <div className="toolbar-buttons"><button className="quiet-button" disabled={c.busy} onClick={c.refresh}>{c.busy ? "Refreshing…" : "Refresh records"}</button>
        <button className="quiet-button" disabled={c.busy || !!c.error || !c.snapshot.journal.length} onClick={() => {
          const records = c.snapshot!.journal;
          const text = [["Date", "Source", "Event", "Config version", "Details"], ...records.map(e => [e.at, e.source, e.kind, e.configVersion, e.detail])]
            .map(row => row.map(csvCell).join(",")).join("\r\n");
          const url = URL.createObjectURL(new Blob([text], {type:"text/csv;charset=utf-8"}));
          const link = document.createElement("a"); link.href = url; link.download = "gekko2-paper-events.csv"; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
        }}>Export paper events</button></div>}
    </div>
    {!c.snapshot ? <p>Connect your local workspace in Connections to see its execution records.</p> : <>
      <details className="paper-evidence"><summary>Review what you learned</summary><ol><li>Did you follow the recorded rule and use valid evidence?</li><li>What changed between the proposal and the outcome, including fees?</li><li>What would you keep or deliberately change next time?</li></ol><p className="context-note">Use the recorded decisions and account state. A winning trade does not prove a strategy; a losing trade does not by itself prove a broken process. Benchmark, drawdown and unseen-data validation are not supplied by this event list.</p></details>
      <p className="context-note">Latest 100 paper events · Last checked {c.checkedAt} · Local simulation events. Actual broker records and preview examples stay separate.</p>
      {c.snapshot.journal.length ? <div className="paper-event-list">{c.snapshot.journal.map(event => <article key={event.id}>
        <strong>{event.kind}</strong><span>{event.source}</span>
        <time dateTime={event.at}>{new Date(event.at).toLocaleString()}</time>
        <small>Configuration {event.configVersion}</small>
        {event.detail && <p className="paper-event-detail">{event.detail}</p>}
      </article>)}</div> : <div className="empty-state"><h3>No paper events yet.</h3><p>Executed paper workflows will appear here. Preview trades are kept separately.</p></div>}
    </>}
    {c.error && <p role="alert" className="inline-notice">{c.error} Displayed records are from the last successful refresh.</p>}
  </section>;
}

export function PaperReviews({ connection: c }: { connection: Connection }) {
  const now = usePaperClock();
  const [reviewId, setReviewId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const decision = useRef<HTMLDivElement>(null);
  useEffect(() => {if(reviewId) decision.current?.focus();},[reviewId]);
  const unavailable=c.busy || !!c.error;
  return <section className="paper-connection" aria-label="Paper research reviews" aria-busy={c.busy}>
    <div className="section-heading"><h2>Your review desk</h2>
      {c.snapshot && <button className="quiet-button" disabled={c.busy} onClick={c.refresh}>Refresh reviews</button>}</div>
    <p className="context-note">Approve research for paper trading. No order is submitted here; fresh data, account checks and risk validation are still required.</p>
    {!c.snapshot ? <p>Connect your paper workspace to review proposals.</p>
      : !c.snapshot.reviews.items.length ? <div className="empty-state"><h3>Nothing needs your decision.</h3><p>Research from a connected local producer will appear here.</p></div>
      : c.snapshot.reviews.items.map(item => <article key={item.id} className="paper-review-item">
        <h3>{item.strategyId.replaceAll("_", " ")}</h3><p>{item.summary}</p>
        <small>{item.status} · Expires {new Date(item.expiresAt).toLocaleString()}</small>
        {item.status === "pending" && <div className="toolbar-buttons">
          {reviewId !== item.id ? <button className="quiet-button" data-open-review disabled={unavailable} onClick={() => setReviewId(item.id)}>Review decision</button> : <div ref={decision} tabIndex={-1} role="group" aria-label="Review research decision" className="paper-confirmation">
            {Date.parse(item.expiresAt) <= now && <p>This research expired. Run fresh checks before approving a proposal.</p>}
            <button className="primary-button" disabled={unavailable || Date.parse(item.expiresAt) <= now} onClick={async () => {
              setMessage("");
              if (await c.decide(item.id, "approved")) { setReviewId(null); setMessage("Research approved. No order submitted."); }
            }}>Confirm research approval</button>
            <button className="quiet-button" disabled={unavailable} onClick={async () => {
              setMessage("");
              if (await c.decide(item.id, "rejected")) { setReviewId(null); setMessage("Research rejected."); }
            }}>Reject research</button>
            <button className="quiet-button" disabled={c.busy} onClick={() => {const article=decision.current?.closest("article");setReviewId(null);requestAnimationFrame(()=>article?.querySelector<HTMLButtonElement>("[data-open-review]")?.focus());}}>Cancel</button>
          </div>}
        </div>}
      </article>)}
    <PaperFeedback message={message} error={c.error ? `${c.error} Refresh before retrying.` : ""}/>
  </section>;
}

export function PaperAIConnections({connection:c,openAgent}:{connection:Connection;openAgent:(agent:AgentId)=>void}) {
  const [message,setMessage]=useState("");
  return <section className="paper-connection" aria-labelledby="paper-ai-connections-title">
    <div className="section-heading"><h2 id="paper-ai-connections-title" tabIndex={-1}>Your agents’ AI connections</h2><span>Five independent connections</span></div>
    <p className="context-note">Choose an agent, then AI, to add its own OpenRouter key. Choose a free or paid model. Python and Manual work without a model key.</p>
    <div className="paper-event-list">{AGENTS.map(agent=>{
      const config=c.snapshot?.llm?.agents?.[agent.id];
      return <article key={agent.id}><strong>{agent.name}</strong><span className="paper-ai-model">{aiConnectionReady(config) ? config!.model : "No AI connection"}</span><button className="quiet-button" onClick={()=>openAgent(agent.id)}>Configure {agent.name}</button></article>;
    })}</div>
    <p className="context-note">Keys stay in local bridge memory until restart. Paid usage is billed by your provider. Each request still needs your consent.</p>
    {c.snapshot?.llm && <details className="paper-evidence"><summary>Your team’s request limits</summary><p className="context-note">The team shares these limits. Changing them does not erase counted requests. Request limits are not a dollar spending cap.</p><form key={c.snapshot.llm.budgetVersion} className="paper-desk-form" onSubmit={async event=>{event.preventDefault();const data=new FormData(event.currentTarget);if(await c.configureAILimits(Number(data.get("daily")),Number(data.get("minute")))) setMessage("Team request limits saved.");}}><label>Requests per day<input name="daily" type="number" min={1} max={10000} required defaultValue={c.snapshot.llm.dailyLimit} disabled={c.busy || !!c.error}/></label><label>Requests per minute<input name="minute" type="number" min={1} max={120} required defaultValue={c.snapshot.llm.minuteLimit} disabled={c.busy || !!c.error}/></label><button className="quiet-button" disabled={c.busy || !!c.error}>Save request limits</button></form></details>}
    <PaperFeedback message={message} error={c.error}/>
  </section>;
}

export function PaperAgentAIConnection({connection:c,agent,openConnections}:{connection:Connection;agent:AgentId;openConnections?:()=>void}) {
  const [feedback,setFeedback]=useState({agent,text:""});
  const config=c.snapshot?.llm?.agents?.[agent];
  if(!c.snapshot) return <p className="inline-notice">Pair your local workspace in <a href="#connections" onClick={openConnections}>Connections</a> before adding this agent’s AI key.</p>;
  return <>
    <AgentAIConnectionForm key={`${c.snapshot.workspace}:${agent}:${config?.revision ?? ""}`} connection={c} agent={agent} onMessage={text=>setFeedback({agent,text})}/>
    <PaperFeedback message={feedback.agent===agent?feedback.text:""} error={c.error}/>
    {c.error && <button className="quiet-button" disabled={c.busy} onClick={c.refresh}>Refresh workspace before reconnecting</button>}
  </>;
}

function AgentAIConnectionForm({connection:c,agent,onMessage:setMessage}:{connection:Connection;agent:AgentId;onMessage:(message:string)=>void}) {
  const sending=useRef(false);
  const config=c.snapshot?.llm?.agents?.[agent];
  const [billingMode,setBillingMode]=useState<"free"|"paid">(config?.billingMode ?? "free");
  const name=AGENTS.find(item=>item.id===agent)!.name;
  const help=`${agent}-ai-help`;
  const unavailable=c.busy || !!c.error;
  const storage=c.snapshot?.credentialStorage;
  const remembered=!!storage?.rememberedSlots.includes(`ai:${agent}`);
  return <section className="paper-connection" aria-labelledby={`${agent}-ai-title`} aria-busy={c.busy}>
    <div className="section-heading"><h3 id={`${agent}-ai-title`}>{name}’s AI connection</h3><span>{config?.configured ? "Key configured" : "Not connected"}</span></div>
    <p id={help} className="context-note">Only {name} uses this connection. Remember it with Windows encryption to reconnect after restart, or keep it for this session. Keys never enter browser storage or the paper database. Connecting makes no model request.</p>
    {remembered && <p className="context-note">Remembered securely on this computer.</p>}
    {config?.configured && !remembered && storage?.available && <button className="quiet-button" disabled={unavailable} onClick={async()=>{if(await c.rememberConnection(`ai:${agent}`)) setMessage(`${name}’s current key remembered securely. You can restart without copying it again.`);}}>Remember this connection</button>}
    <form className="paper-desk-form" onChange={()=>setMessage("")} onSubmit={async event=>{
      event.preventDefault();
      if(sending.current || unavailable) return;
      const form=event.currentTarget;const data=new FormData(form);const secret=String(data.get("key")??"");
      const keyInput=form.elements.namedItem("key");if(keyInput instanceof HTMLInputElement) keyInput.value="";
      setMessage("");
      sending.current=true;
      try {
        if(await c.connectLLM({agent,key:secret,model:String(data.get("model")??""),freeConfirmed:billingMode==="free" && data.get("free")==="on",billingMode,paidConfirmed:billingMode==="paid" && data.get("paid")==="on",...(storage?.available && data.get("remember")==="on"?{remember:true}:{})})) {
          form.reset();setMessage(`${name}’s AI connection configured. Save AI as its mind below; each explanation needs your consent.`);
        }
      } finally {sending.current=false;}
    }}>
      <label htmlFor={`${agent}-ai-key`}>API key<input id={`${agent}-ai-key`} name="key" type="password" autoComplete="off" spellCheck={false} aria-describedby={help} required maxLength={512} disabled={unavailable}/></label>
      <label htmlFor={`${agent}-ai-billing`}>Model plan<select id={`${agent}-ai-billing`} value={billingMode} onChange={event=>setBillingMode(event.target.value as "free"|"paid")} disabled={unavailable}><option value="free">Free model</option><option value="paid">Paid model · my billing</option></select></label>
      <label htmlFor={`${agent}-ai-model`}>Model ID<input id={`${agent}-ai-model`} name="model" placeholder={billingMode==="free"?"provider/model:free":"provider/model"} defaultValue={config?.model || ""} autoComplete="off" spellCheck={false} required maxLength={150} disabled={unavailable}/></label>
      <label key={billingMode} className="paper-form-wide research-attestation"><input name={billingMode==="free"?"free":"paid"} type="checkbox" required disabled={unavailable}/>{billingMode==="free"?"I confirm this model and my provider plan are free.":"I allow paid requests to this model on my own provider account. Provider charges apply."}</label>
      <label className="paper-form-wide research-attestation"><input name="remember" type="checkbox" defaultChecked={remembered} disabled={unavailable || !storage?.available}/>Remember on this computer · encrypted for my Windows account</label>
      {!storage?.available && <p className="context-note paper-form-wide">Secure saving is unavailable here. This connection lasts until the bridge restarts.</p>}
      <button className="primary-button" disabled={unavailable}>{c.busy ? "Working…" : "Connect my key"}</button>
      <button type="button" className="quiet-button" disabled={unavailable || (!config?.configured && !remembered)} onClick={async event=>{
        if(sending.current || unavailable) return;
        const form=event.currentTarget.form;form?.reset();
        setMessage("");sending.current=true;
        try {if(await c.connectLLM({agent,key:"",model:"",freeConfirmed:false})) setMessage(`${name}’s AI connection removed. Python and Manual remain available.`);}
        finally {sending.current=false;}
      }}>Remove connection</button>
    </form>
    <p className="context-note">{config?.configured?`Configured model: ${config.model}`:"No AI connection configured for this agent."}</p>
  </section>;
}
