"use client";
import {useRef,useState} from "react";
import {Connection,PaperFeedback} from "./PaperConnection";

export function PaperChartConnection({connection:c}:{connection:Connection}) {
  const [message,setMessage]=useState("");
  const sending=useRef(false);
  const source=c.snapshot?.historySource;
  const storage=c.snapshot?.credentialStorage;
  const remembered=storage?.rememberedSlots.includes("alpaca-history");
  const unavailable=c.busy || !!c.error;
  return <section className="paper-connection" aria-labelledby="chart-connection-title" aria-busy={c.busy}>
    <div className="section-heading"><h2 id="chart-connection-title" tabIndex={-1}>Your chart data</h2><span>{source?.configured && source.freePlanConfirmed?"Alpaca IEX connected":"Connect your account"}</span></div>
    <p className="context-note">Use your own Alpaca account for US stock and ETF charts. Daily history powers Daily, Weekly and Monthly views. Connecting makes no request and enables no broker orders.</p>
    {!source?<p>Pair your local workspace above to connect chart data.</p>:<>
      {source.configured && <p className="context-note">{remembered?"Saved encrypted on this computer · restores when Gekko starts.":source.connectionMode==="environment"?"Configured in this computer’s environment.":"Session only · reconnect after restarting Gekko."} {source.requestsToday}/{source.dailyLimit} shared history/price requests today.</p>}
      {source.configured && !remembered && storage?.available && <button className="quiet-button" disabled={unavailable || !!storage.error} onClick={async()=>{
        if(sending.current || unavailable || storage.error) return;
        setMessage("");sending.current=true;
        try {if(await c.rememberConnection("alpaca-history")) setMessage("Your current Alpaca chart connection is remembered securely. No need to copy its key again after restarting Gekko.");}
        finally {sending.current=false;}
      }}>Remember this connection</button>}
      <details className="paper-evidence" open={!source.configured}><summary>{source.configured?"Change chart account":"Connect Alpaca chart data"}</summary>
        <form className="paper-desk-form" onSubmit={async event=>{
          event.preventDefault();if(sending.current || unavailable) return;
          const form=event.currentTarget,data=new FormData(form);
          const key=String(data.get("key")??""),secret=String(data.get("secret")??"");
          form.querySelectorAll<HTMLInputElement>('input[type="password"]').forEach(input=>{input.value="";});
          setMessage("");sending.current=true;
          try {if(await c.researchAction("history-connection",{key,secret,freeConfirmed:data.get("freeConfirmed")==="on",...(storage?.available && !storage.error && data.get("remember")==="on"?{remember:true}:{})})) {
            form.reset();setMessage("Chart account connected. Open Markets & charts, choose a ticker and click Research.");
          }} finally {sending.current=false;}
        }}>
          <label>Chart API key<input name="key" type="password" autoComplete="off" spellCheck={false} required minLength={8} maxLength={512} disabled={unavailable}/></label>
          <label>Chart API secret<input name="secret" type="password" autoComplete="off" spellCheck={false} required minLength={8} maxLength={512} disabled={unavailable}/></label>
          <label className="paper-form-wide research-attestation"><input name="freeConfirmed" type="checkbox" required disabled={unavailable}/>I confirm my account can use the free IEX feed. Paid feeds and fallback requests stay disabled.</label>
          <label className="paper-form-wide research-attestation"><input name="remember" type="checkbox" disabled={unavailable || !storage?.available || !!storage.error}/>Remember on this computer · encrypt my key and secret for this Windows account.</label>
          {(!storage?.available || storage.error) && <p className="context-note paper-form-wide">{storage?.error || "Secure remembering is unavailable. You can still connect for this session."}</p>}
          <button className="primary-button" disabled={unavailable}>Connect chart account</button>
        </form>
      </details>
      {(source.configured || remembered) && <button className="quiet-button" disabled={unavailable} onClick={async()=>{
        setMessage("");if(await c.researchAction("history-connection",{key:"",secret:"",freeConfirmed:false})) setMessage("Chart connection and its saved credentials removed. Saved bars remain; daily updates wait for a connection.");
      }}>{remembered?"Forget saved chart connection":"Remove chart connection"}</button>}
      {storage?.restoreError && <p role="status" className="inline-notice">{storage.restoreError} Reconnect to replace the saved credentials.</p>}
      <p className="context-note">Remembering is optional. Checked: Windows encrypts the credentials locally and Gekko restores them at startup. Unchecked: keys stay in bridge memory for this session. Keys are never saved in browser storage or returned to this page. Removing a connection also forgets its saved credentials.</p>
      <a className="quiet-button" href="#markets">Open stock workspace</a>
    </>}
    <PaperFeedback message={message} error={c.error}/>
  </section>;
}
