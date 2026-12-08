"use client";
import { useEffect, useRef, useState } from "react";
import { PaperFeedback, usePaperClock, type Connection } from "./PaperConnection";
import { firstSessionStep, proposalBlocker, type SessionTarget } from "./firstSession";

export function PaperSetup({ connection: c }: { connection: Connection }) {
  const [editing, setEditing] = useState(false);
  const [message, setMessage] = useState("");
  if (!c.snapshot) return null;
  const settings = c.snapshot.desk.settings;
  return <section className="paper-connection" aria-labelledby="paper-setup-title" aria-busy={c.busy}>
    <div className="section-heading"><h2 id="paper-setup-title" tabIndex={-1}>Your paper boundaries</h2>
      {settings.version > 0 && <button className="quiet-button" disabled={c.busy} aria-expanded={editing} onClick={() => setEditing(!editing)}>{editing ? "Cancel" : "Change limits"}</button>}</div>
    <p className="context-note">Local simulation · US equities · USD · No borrowing. These limits apply to every paper submission.</p>
    {settings.version > 0 && !editing ? <dl className="paper-account-grid">
      <div><dt>Starting capital</dt><dd>${settings.capital}</dd></div>
      <div><dt>Risk per trade</dt><dd>{settings.tradeRisk}%</dd></div>
      <div><dt>Portfolio risk</dt><dd>{settings.portfolioRisk}%</dd></div>
      <div><dt>Exposure cap</dt><dd>{settings.exposure}%</dd></div>
      <div><dt>Simulated fee</dt><dd>{settings.feeBps} bps</dd></div>
    </dl> : <form className="paper-desk-form" onSubmit={async event => {
      event.preventDefault(); const data = new FormData(event.currentTarget);
      setMessage("");
      if (await c.deskAction("settings", { version: settings.version, capital: data.get("capital"), tradeRisk: data.get("tradeRisk"),
        portfolioRisk: data.get("portfolioRisk"), exposure: data.get("exposure"), feeBps: data.get("feeBps") })) {
        setEditing(false);setMessage("Paper limits saved. These boundaries apply to every simulated submission.");
      }
    }}>
      {[["capital", "Starting capital (USD)", "10000", "0.01", "100000000"], ["tradeRisk", "Risk per trade (%)", "1", "0.01", "100"],
        ["portfolioRisk", "Portfolio risk (%)", "5", "0.01", "100"], ["exposure", "Maximum exposure (%)", "100", "0.01", "100"],
        ["feeBps", "Fee assumption (basis points)", "10", "0", "1000"]].map(([name, label, value, min, max]) => <label key={name}>
          {label}<input name={name} type="number" min={min} max={max} step="0.01" required disabled={c.busy}
            defaultValue={settings[name as keyof typeof settings] ?? value} /></label>)}
      <p className="context-note paper-form-wide">A stop defines planned risk; it cannot guarantee a maximum loss. Initial capital is fixed after your first proposal. Changing limits invalidates pending approvals.</p>
      <button className="primary-button" disabled={c.busy}>{c.busy ? "Saving…" : "Save paper limits"}</button>
    </form>}
    <PaperFeedback message={message} error={c.error}/>
  </section>;
}

export function PaperDesk({ connection: c,prefill }: { connection: Connection;prefill?:{symbol:string;side:"buy"|"sell"} }) {
  const now = usePaperClock();
  const [confirm, setConfirm] = useState<{ id: string; action: "approve" | "execute" } | null>(null);
  const [message, setMessage] = useState("");
  const [proposalForm, setProposalForm] = useState(!!prefill);
  const [exitPosition,setExitPosition] = useState<{symbol:string;quantity:string}|null>(null);
  const [pricePending,setPricePending] = useState(false);
  const fetchingPrice = useRef(false);
  const confirmation = useRef<HTMLDivElement>(null);
  const draft = useRef<HTMLFormElement>(null);
  const latestConnection=useRef(c);
  useEffect(()=>{latestConnection.current=c;},[c]);
  function reviewAction(id:string,action:"approve"|"execute",at:number) {
    const current=latestConnection.current,snapshot=current.snapshot;
    const proposal=snapshot?.desk.proposals.find(p=>p.id===id);
    const review=snapshot?.reviews.items.find(r=>r.id===id);
    const blocker=!snapshot || !proposal ? "Refresh the desk before continuing."
      : proposal.orderStatus || review?.status!==(action==="approve"?"pending":"approved") ? "This proposal’s review state changed. Refresh the desk before continuing."
      : proposalBlocker(snapshot,proposal,at) || (action==="execute"?snapshot.desk.blocker:"");
    if (current.busy || current.error || blocker) {
      setConfirm(null);setMessage(current.error || blocker || "Wait for the current request to finish.");return null;
    }
    return current;
  }
  useEffect(() => {
    if (confirm) confirmation.current?.focus();
    else if (proposalForm) draft.current?.querySelector<HTMLElement>("select,input:not([readonly])")?.focus();
  }, [confirm, proposalForm, exitPosition]);
  if (!c.snapshot) return <section className="paper-connection"><h2>Your paper desk</h2><p>Pair your workspace in Connections to set limits and prepare a paper proposal.</p><a className="quiet-button" href="#connections">Open Connections</a></section>;
  const snapshot=c.snapshot;
  const { desk, reviews, library, quoteSource } = snapshot;
  const configured = desk.settings.version > 0;
  const unavailable = c.busy || !!c.error;
  const alpacaReady = c.snapshot.historySource?.configured && c.snapshot.historySource.freePlanConfirmed;
  return <section className="paper-connection" aria-labelledby="paper-desk-title" aria-busy={c.busy}>
    <div className="section-heading"><h2 id="paper-desk-title" tabIndex={-1}>Your paper desk</h2><button className="quiet-button" disabled={c.busy} onClick={c.refresh}>Refresh desk</button></div>
    <p className="context-note">Local simulation. Prices use your selected quote source; no broker is connected. Fills assume the latest observation price and your fee setting.</p>
    <ol className="paper-workflow" aria-label="Paper decision workflow"><li>Prepare a draft</li><li>Approve research</li><li>Confirm simulation</li></ol>
    {!configured ? <p>Set your paper limits in <a href="#connections">Connections</a> before creating a proposal.</p> : <>
      {desk.account && <dl className="paper-account-grid">
        <div><dt>Paper equity</dt><dd>${Number(desk.account.equity).toFixed(2)}</dd></div>
        <div><dt>Cash available</dt><dd>${Number(desk.account.cash).toFixed(2)}</dd></div>
        <div><dt>Exposure</dt><dd>${Number(desk.account.exposure).toFixed(2)}</dd></div>
        <div><dt>Planned risk</dt><dd>${Number(desk.account.openRisk).toFixed(2)}</dd></div>
        <div><dt>Simulated fees</dt><dd>${Number(desk.account.fees).toFixed(2)}</dd></div>
      </dl>}
      {desk.blocker && <p role="status" className="inline-notice">{desk.blocker}</p>}
      {desk.account?.positions.length ? <div className="paper-quotes">{desk.account.positions.map(p=><span key={p.symbol}>{p.symbol} · {p.quantity} shares <button className="quiet-button" disabled={unavailable || !library.selected.length} onClick={()=>{setExitPosition(p);setProposalForm(true);setConfirm(null);}}>Prepare exit for {p.symbol}</button></span>)}</div> : null}
      {alpacaReady && <form className="paper-desk-form" aria-label="Fetch current IEX price" aria-busy={pricePending || c.busy} onSubmit={async event=>{
        event.preventDefault();if(fetchingPrice.current || unavailable) return;
        const symbol=String(new FormData(event.currentTarget).get("symbol")??"").trim().toUpperCase();
        if(!/^[A-Z][A-Z0-9.\-]{0,14}$/.test(symbol)) return;
        fetchingPrice.current=true;setPricePending(true);setMessage("");
        try {if(await c.fetchCurrentPrice(symbol)) setMessage(`${symbol} IEX observation checked. Review its source timestamp below.`);}
        finally {fetchingPrice.current=false;setPricePending(false);}
      }}><label>Stock ticker<input name="symbol" required maxLength={15} pattern="[A-Za-z][A-Za-z0-9.\-]{0,14}" placeholder="NVDA" defaultValue={prefill?.symbol} disabled={unavailable || pricePending}/></label><button className="primary-button" disabled={unavailable || pricePending}>{pricePending?"Fetching IEX price…":"Fetch current IEX price"}</button><p className="context-note paper-form-wide">Uses your connected Alpaca account. IEX covers one exchange; its latest trade can be too old outside trading hours. No order is placed.</p></form>}
      {quoteSource.selected === "finnhub" && <form className="paper-desk-form" onSubmit={async event => {
        event.preventDefault(); const data = new FormData(event.currentTarget);
        setMessage("");
        if (await c.deskAction("quote", {symbol:String(data.get("symbol")).trim().toUpperCase()})) setMessage("Finnhub observation recorded.");
      }}><label>US quote symbol<input name="symbol" required maxLength={15} placeholder="AAPL" disabled={unavailable} /></label>
        <button className="primary-button" disabled={unavailable}>Fetch selected quote</button>
        <p className="context-note paper-form-wide">Finnhub · {quoteSource.requestsToday}/{quoteSource.dailyLimit} requests used today (UTC). No fallback or automatic retry.</p></form>}
      <details className="paper-evidence"><summary>Advanced · Enter a price manually</summary>
        <p className="context-note">Use the price’s source timestamp, within the last five minutes. Refresh every open position’s observation before a new submission.</p>
        <form className="paper-desk-form" onSubmit={async event => {
          event.preventDefault(); const form = event.currentTarget; const data = new FormData(form);
          setMessage("");
          const date = new Date(String(data.get("effectiveAt")));
          if (!Number.isFinite(date.getTime())) return;
          if (await c.deskAction("observations", {symbol: String(data.get("symbol")).trim().toUpperCase(), price: data.get("price"), effectiveAt: date.toISOString()})) {
            form.reset(); setMessage("Manual observation recorded.");
          }
        }}>
          <label>US symbol<input name="symbol" required maxLength={15} pattern="[A-Za-z][A-Za-z0-9.\-]*" placeholder="AAPL" disabled={unavailable} /></label>
          <label>Observed price (USD)<input name="price" type="number" required min="0.0001" step="any" disabled={unavailable} /></label>
          <label className="paper-form-wide">Source time (your local time)<input name="effectiveAt" type="datetime-local" step="1" required disabled={unavailable} /></label>
          <button className="primary-button" disabled={unavailable}>Record observation</button>
        </form>
      </details>
      {desk.quotes.length > 0 && <div className="paper-quotes">{desk.quotes.map(q => <span key={q.id}>{q.symbol} ${q.price}<small><time dateTime={q.effectiveAt}>{new Date(q.effectiveAt).toLocaleString()}</time> · {q.provider === "manual" ? "Manual evidence" : q.provider === "finnhub"?"Finnhub":q.provider.toLowerCase().includes("alpaca")?"Alpaca IEX":q.provider} · {now-Date.parse(q.effectiveAt)>=0 && now-Date.parse(q.effectiveAt)<=300000?"Recent timestamp":"Refresh needed"}</small></span>)}</div>}
      <div className="section-heading"><h3>Paper proposals</h3><button className="quiet-button" aria-expanded={proposalForm} disabled={unavailable || !library.selected.length} onClick={() => {setExitPosition(null);setProposalForm(!proposalForm);setConfirm(null);}}>{proposalForm ? "Close draft" : "Prepare a proposal"}</button></div>
      {!library.selected.length && <p>Select at least one strategy in <a href="#strategies">Strategies</a>.</p>}
      {proposalForm && <form ref={draft} key={exitPosition?`${exitPosition.symbol}:${exitPosition.quantity}`:"manual"} className="paper-desk-form" onSubmit={async event => {
        event.preventDefault(); const data = new FormData(event.currentTarget);
        if (unavailable || !library.selected.length) return;
        setMessage("");
        if (await c.deskAction("proposals", {strategyId: data.get("strategyId"), side: data.get("side"), symbol: String(data.get("symbol")).trim().toUpperCase(), quantity: data.get("quantity"),
          stopPrice: data.get("stopPrice"), summary: data.get("summary"), settingsVersion: desk.settings.version, libraryVersion: library.version})) {
          setProposalForm(false); setExitPosition(null); setMessage("Proposal prepared. Review its research before submitting to the simulator.");
        }
      }}>
        <label>Strategy<select name="strategyId" disabled={unavailable}>{library.selected.map(id => <option key={id} value={id}>{id.replaceAll("_", " ")}</option>)}</select></label>
        <label>US symbol<input name="symbol" required maxLength={15} placeholder="AAPL" defaultValue={exitPosition?.symbol ?? prefill?.symbol} readOnly={!!exitPosition} disabled={unavailable} /></label>
        <label>Side<select name="side" defaultValue={exitPosition?"sell":prefill?.side ?? "buy"} disabled={unavailable}>{!exitPosition && <option value="buy">Buy entry</option>}<option value="sell">Sell existing position</option></select></label>
        <label>Requested shares<input name="quantity" type="number" min="0.0001" step="any" defaultValue={exitPosition?.quantity} required disabled={unavailable} /></label>
        <label>Stop price (USD)<input name="stopPrice" type="number" min="0.0001" step="any" required disabled={unavailable} /></label>
        <label className="paper-form-wide">Why this decision?<textarea name="summary" required maxLength={2000} rows={3} disabled={unavailable} /></label>
        <p className="context-note paper-form-wide">Buys may be reduced by your risk limits. Sells require an available paper position. Preparing a proposal submits no order.</p>
        <button className="primary-button" disabled={unavailable || !library.selected.length}>{c.busy ? "Preparing…" : "Prepare paper proposal"}</button>
      </form>}
      {desk.proposals.length === 0 ? <div className="empty-state"><h3>No paper proposals yet.</h3><p>Use <a href="#markets">your stock workspace</a> to research a stock and review its checks before preparing a draft.</p></div>
        : desk.proposals.map(p => {
          const review = reviews.items.find(r => r.id === p.id);
          const expired = !!review && ["pending", "approved"].includes(review.status) && Date.parse(review.expiresAt) <= now;
          const blocker=!p.orderStatus && review && ["pending","approved"].includes(review.status) ? proposalBlocker(snapshot,p,now) : "";
          const confirming = confirm?.id === p.id ? confirm.action : null;
          const confirmBlocked=!!confirming && (review?.status!==(confirming==="approve"?"pending":"approved") || !!p.orderStatus || !!blocker || (confirming==="execute" && !!desk.blocker));
          return <article className="paper-review-item" key={p.id}>
            <div className="section-heading"><h3>{p.symbol} · {p.side === "sell" ? "Sell" : "Buy"} {p.quantity}</h3><span>{p.orderStatus || (expired ? "Expired" : blocker ? "Outdated" : review?.status || "Awaiting review")}</span></div>
            <p>{p.summary}</p><p className="context-note">{p.strategyId.replaceAll("_", " ")} · Reference ${p.referencePrice} · Stop ${p.stopPrice} · Planned loss ${p.plannedLoss}</p>
            {blocker && <p role="status" className="inline-notice">{blocker} {p.researchRunId?<a href="#markets">Open fresh stock research</a>:<button className="quiet-button" disabled={unavailable || !library.selected.length} onClick={()=>{setExitPosition(null);setProposalForm(true);setConfirm(null);}}>Prepare a new manual draft</button>}</p>}
            {Number(p.quantity) < Number(p.requestedQuantity) && <p className="context-note">Reduced from {p.requestedQuantity} shares by your risk limits.</p>}
            {p.orderStatus ? <p role="status">Simulated fill: {p.filledQuantity} shares at ${p.fillPrice}. Recorded in the paper journal.</p> : <div className="toolbar-buttons">
              {!confirming && review?.status === "pending" && <>
                <button className="primary-button" data-review-action="approve" disabled={unavailable || !!blocker} onClick={() => {if(reviewAction(p.id,"approve",Date.now())){setProposalForm(false);setConfirm({id: p.id, action: "approve"});}}}>Review research approval</button>
                <button className="quiet-button" disabled={unavailable} onClick={async () => {setMessage("");if (await c.decide(p.id, "rejected")) setMessage("Research rejected.");}}>Reject research</button>
              </>}
              {!confirming && review?.status === "approved" && <button className="primary-button" data-review-action="execute" disabled={unavailable || !!blocker || !!desk.blocker} onClick={() => {if(reviewAction(p.id,"execute",Date.now())){setProposalForm(false);setConfirm({id: p.id, action: "execute"});}}}>Review paper submission</button>}
              {confirming && <div ref={confirmation} tabIndex={-1} role="group" aria-label={`${p.symbol} ${confirming === "approve" ? "research approval" : "paper submission"}`} className="paper-confirmation"><p>{confirming === "approve" ? "Approve this research? Approval alone does not submit an order." : "Submit this approved proposal to the local simulator? Fresh data and account risk will be checked again; the quantity may be reduced."}</p>
                <button className="primary-button" disabled={unavailable || confirmBlocked} onClick={async () => {
                  const current=reviewAction(p.id,confirming,Date.now());if(!current)return;
                  setMessage("");const ok = confirming === "approve" ? await current.decide(p.id, "approved") : await current.deskAction("execute", {id: p.id});
                  if (ok) { setConfirm(null); setMessage(confirming === "approve" ? "Research approved. Ready for a separate paper submission." : "Paper simulation recorded. Review the account and journal."); }
                }}>{c.busy ? "Checking…" : confirming === "approve" ? "Confirm research approval" : "Confirm local paper simulation"}</button>
                <button className="quiet-button" disabled={c.busy} onClick={() => {const article=confirmation.current?.closest("article");setConfirm(null);requestAnimationFrame(()=>article?.querySelector<HTMLButtonElement>(`[data-review-action="${confirming}"]`)?.focus());}}>Cancel</button>
              </div>}
            </div>}
          </article>;
        })}
    </>}
    <PaperFeedback message={message} error={c.error ? `${c.error} Refresh the desk before retrying.` : ""}/>
  </section>;
}

export function PaperProviderSetup({connection:c}:{connection:Connection}) {
  if (!c.snapshot) return null;
  const source = c.snapshot.quoteSource;
  return <section className="paper-connection" aria-labelledby="quote-source-title">
    <div className="section-heading"><h2 id="quote-source-title">Your quote source</h2><span>{source.selected === "manual" ? "Manual observations" : "Finnhub selected"}</span></div>
    <p className="context-note">Manual mode works without an API key. Finnhub uses your own server key and an explicitly confirmed free plan. Selecting a source makes no request.</p>
    <div className="toolbar-buttons">
      <button className="quiet-button" aria-pressed={source.selected === "manual"} disabled={c.busy || !!c.error} onClick={() => c.saveProvider("manual")}>Use manual observations</button>
      <button className="quiet-button" aria-pressed={source.selected === "finnhub"} disabled={c.busy || !!c.error || !source.finnhubConfigured || !source.freePlanConfirmed} onClick={() => c.saveProvider("finnhub")}>Use Finnhub quotes</button>
    </div>
    <p className="context-note">Server key: {source.finnhubConfigured ? "Present" : "Missing"} · Free plan confirmation: {source.freePlanConfirmed ? "Present" : "Missing"}. No credential value is returned to this page.</p>
    <details className="paper-evidence"><summary>Configure Finnhub on your computer</summary>
      <p>Set <code>GEKKO2_FINNHUB_API_KEY</code> privately in the bridge’s environment and <code>GEKKO2_FINNHUB_FREE_PLAN=1</code> only after confirming your provider plan is free. Restart the bridge, pair again, and select Finnhub.</p>
      <p className="context-note">The local budget is 40 requests/day (UTC), at most 12/minute. Provider limits may be lower. Rate limits and stale responses block entries; no paid service or fallback is selected.</p>
    </details>
    {c.error && <p className="inline-notice" role="alert">{c.error}</p>}
  </section>;
}

export function PaperOnboarding({connection:c,onNavigate}:{connection:Connection;onNavigate:(target:SessionTarget)=>void}) {
  const now=usePaperClock();
  const next=firstSessionStep(c.snapshot,now,c.error);
  return <section className="paper-connection paper-onboarding" aria-labelledby="paper-first-title">
    <div className="section-heading"><h2 id="paper-first-title">Your next paper step</h2><button className="quiet-button" disabled={c.busy} onClick={()=>onNavigate(next.target)}>{next.action}</button></div>
    <p><strong>{next.label}</strong></p><p className="context-note" role="status">{next.detail}</p>
    <details className="paper-evidence"><summary>How the first session works</summary><ol>
      <li><span>Pair and save your own limits</span><small>Manual/Python needs no AI key; no account or deposit is connected.</small></li>
      <li><span>Choose a rule and supply trustworthy evidence</span><small>Python needs your completed daily data and fresh observations. Manual stages leave the decision with you.</small></li>
      <li><span>Review or wait</span><small>No signal or missing evidence can end the session without a trade.</small></li>
      <li><span>Approve research, then confirm simulation separately</span><small>Each action is yours. The bridge rechecks authority, evidence, cash and risk.</small></li>
      <li><span>Review positions, exits and your journal</span><small>Exits require separate approval. Records persist; your protected browser session can reconnect for up to eight hours while the bridge runs. Restarting the bridge requires a fresh pairing.</small></li>
    </ol></details>
  </section>;
}
