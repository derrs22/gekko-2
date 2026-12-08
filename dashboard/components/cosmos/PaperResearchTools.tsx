"use client";
import {useRef,useState} from "react";
import {Connection,PaperFeedback,usePaperClock} from "./PaperConnection";
import {ResearchNewsFeed} from "./ResearchEvidence";

const NAMES={openbb:"OpenBB · Nasdaq",finnhub:"Finnhub",alpaca:"Alpaca"};
type Provider=keyof typeof NAMES;

export function PaperResearchTools({connection:c}:{connection:Connection}) {
  const now=usePaperClock();
  const [message,setMessage]=useState("");
  const [provider,setProvider]=useState<Provider>("finnhub");
  const [consentFor,setConsentFor]=useState("");
  const sending=useRef(false);
  const tools=c.snapshot?.researchTools;
  const storage=c.snapshot?.credentialStorage;
  const unavailable=c.busy || !!c.error;
  const consent=!!tools && consentFor===tools.revision;
  async function act(endpoint:"connection"|"selection",body:object,text:string){setMessage("");if(await c.toolAction(endpoint,body)){setConsentFor("");setMessage(text);}}
  async function remember(id:Provider) {
    if(id==="openbb" || sending.current || unavailable || !tools?.connections[id].configured || !storage?.available || storage.error || storage.rememberedSlots.includes(`research:${id}`)) return;
    sending.current=true;setMessage("");
    try {if(await c.rememberConnection(`research:${id}`)) setMessage(`${NAMES[id]}’s current research connection is remembered securely. No need to copy its credentials again after restarting Gekko.`);}
    finally {sending.current=false;}
  }
  return <section className="paper-connection" aria-labelledby="research-tools-title" aria-busy={c.busy}>
    <div className="section-heading"><h2 id="research-tools-title" tabIndex={-1}>Start with your own tools</h2><span>{tools?.ready?"Owl’s platform is ready":"Research platform required"}</span></div>
    <p className="context-note">Owl needs a research platform for online research. OpenBB is the default and needs no key. You can also connect Finnhub and Alpaca, keep all three, and choose which source to use.</p>
    {!tools ? <p>Pair your local workspace above to configure tools.</p> : <>
      <div className="paper-event-list">{(Object.keys(NAMES) as Provider[]).map(id=><article key={id}><strong>{NAMES[id]}</strong><span>{tools.connections[id].status?.replaceAll("_"," ") ?? (tools.connections[id].configured?"ready":"disconnected")}{id==="openbb"?" · no API key":storage?.rememberedSlots.includes(`research:${id}`)?" · saved encrypted on this computer":tools.connections[id].configured?" · session only":" · your own account"}</span><div className="toolbar-buttons"><button className="quiet-button" disabled={unavailable || !tools.connections[id].configured || tools.selected===id} onClick={()=>act("selection",{provider:id},`${NAMES[id]} selected for Owl.`)}>{tools.selected===id?"Selected for Owl":"Use for research"}</button>{id!=="openbb" && tools.connections[id].configured && !storage?.rememberedSlots.includes(`research:${id}`) && storage?.available && <button className="quiet-button" disabled={unavailable || !!storage.error} onClick={()=>remember(id)}>Remember this connection</button>}{id==="openbb" && tools.connections[id].status!=="not_installed" && <button className="quiet-button" disabled={unavailable} onClick={()=>act("connection",{provider:id,key:"",confirmed:!tools.connections[id].configured},tools.connections[id].configured?"OpenBB disabled. Choose a ready source before using Owl online.":"Keyless OpenBB enabled.")}>{tools.connections[id].configured?"Disable":"Enable"}</button>}</div></article>)}</div>
      {tools.connections.openbb.status==="not_installed" && <details className="paper-evidence" open><summary>Enable keyless OpenBB</summary><p className="context-note">Install the optional research packages in your local project environment, then restart your bridge.</p><code>.venv\Scripts\python.exe -m pip install &quot;.[research]&quot;</code></details>}
      <details className="paper-evidence"><summary>Connect my research account</summary>
        <label>Platform<select value={provider} onChange={event=>setProvider(event.target.value as Provider)} disabled={unavailable}><option value="finnhub">Finnhub</option><option value="alpaca">Alpaca</option></select></label>
        <form key={`${provider}:${tools.revision}`} className="paper-desk-form" onSubmit={async event=>{event.preventDefault();if(sending.current || unavailable) return;const form=event.currentTarget;const data=new FormData(form);const key=String(data.get("key")??""),secret=String(data.get("secret")??"");form.querySelectorAll<HTMLInputElement>('input[type="password"]').forEach(input=>{input.value="";});setMessage("");sending.current=true;try{if(await c.toolAction("connection",{provider,key,secret,confirmed:data.get("confirmed")==="on",...(storage?.available && !storage.error && data.get("remember")==="on"?{remember:true}:{})})){form.reset();setMessage(`${NAMES[provider]} research account connected. Select it above to use it.`);}}finally{sending.current=false;}}}>
          <label>Research API key<input name="key" type="password" autoComplete="off" spellCheck={false} required maxLength={512} disabled={unavailable}/></label>
          {provider==="alpaca" && <label>Research API secret<input name="secret" type="password" autoComplete="off" spellCheck={false} required maxLength={512} disabled={unavailable}/></label>}
          <label className="paper-form-wide research-attestation"><input name="confirmed" type="checkbox" required disabled={unavailable}/>I allow research requests using my own account and accept any provider charges. No broker orders are enabled.</label>
          <label className="paper-form-wide research-attestation"><input name="remember" type="checkbox" disabled={unavailable || !storage?.available || !!storage.error}/>Remember on this computer · encrypt my credentials for this Windows account.</label>
          {(!storage?.available || storage.error) && <p className="context-note paper-form-wide">{storage?.error || "Secure remembering is unavailable. Session-only connections still work."}</p>}
          <button className="quiet-button" disabled={unavailable}>Connect research account</button><button className="quiet-button" type="button" disabled={unavailable || (!tools.connections[provider].configured && !storage?.rememberedSlots.includes(`research:${provider}`))} onClick={()=>act("connection",{provider,key:"",secret:"",confirmed:false},`${NAMES[provider]} research connection and saved credentials removed.`)}>{storage?.rememberedSlots.includes(`research:${provider}`)?"Forget saved research connection":"Remove connection"}</button>
        </form>
        <p className="context-note">Remembering is optional. Checked: Windows encrypts the credentials locally and Gekko restores them at startup. Unchecked: credentials clear when the bridge stops. Removing the connection also forgets its saved credentials. These accounts fetch news; chart data is configured separately.</p>
        {storage?.restoreError && <p role="status" className="inline-notice">{storage.restoreError} Reconnect to replace saved credentials.</p>}
      </details>
      <details className="paper-evidence" open><summary>Owl’s research feed</summary>
        <p className="context-note">Titles and excerpts from {NAMES[tools.selected]}. This is not full article, filing or price verification. {tools.requestsToday}/{tools.dailyLimit} requests today.</p>
        <form className="paper-desk-form" onSubmit={async event=>{event.preventDefault();if(sending.current || unavailable || !tools.ready || !consent) return;const data=new FormData(event.currentTarget);setMessage("");sending.current=true;try{if(await c.toolAction("research",{id:crypto.randomUUID(),symbol:String(data.get("symbol")??"").trim().toUpperCase(),consent:true})){setConsentFor("");setMessage("Research feed recorded for Owl. Review the sources below.");}}finally{sending.current=false;}}}>
          <label>US stock symbol<input name="symbol" placeholder="AAPL" pattern="[a-zA-Z][a-zA-Z0-9.\-]{0,14}" required maxLength={15} disabled={unavailable}/></label>
          <label className="research-attestation paper-form-wide"><input type="checkbox" checked={consent} onChange={event=>setConsentFor(event.target.checked?tools.revision:"")} disabled={unavailable || !tools.ready}/>Send this symbol to {NAMES[tools.selected]} to retrieve research evidence.</label>
          <button className="primary-button" disabled={unavailable || !tools.ready || !consent}>{c.busy?"Retrieving research…":"Fetch research for Owl"}</button>
        </form>
        {!tools.ready && <p className="inline-notice">Choose a ready research platform above. Owl cannot use online research until it is available.</p>}
        <ResearchNewsFeed tools={tools} now={now}/>
      </details>
    </>}
    <PaperFeedback message={message} error={c.error}/>
  </section>;
}
