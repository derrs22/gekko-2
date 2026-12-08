"use client";
import {useRef,useState} from "react";
import {PaperFeedback,type Connection} from "./PaperConnection";

/** One saved input for both on-demand research and the optional scanner. */
export function ResearchAssumptions({connection:c,disabled=false}:{connection:Connection;disabled?:boolean}) {
  const sending=useRef(false);
  const [saving,setSaving]=useState(false);
  const [message,setMessage]=useState("");
  const [saveError,setSaveError]=useState("");
  const scanner=c.snapshot?.scanner;
  if(!scanner) return <p className="context-note">Restart the latest paper bridge to edit saved research assumptions.</p>;
  const unavailable=disabled || c.busy || !!c.error || saving;
  return <details className="paper-evidence">
    <summary>Research assumptions · {scanner.quantity} {scanner.quantity==="1"?"share":"shares"} · {scanner.stopPercent}% planned stop</summary>
    <p className="context-note">Saved for Markets and detailed research. {scanner.enabled?"Automatic research is on and uses these values too.":"Automatic research is off."} Saving does not turn automatic research on or off. These are planning inputs, not an order or automatic stop.</p>
    <form key={scanner.version} className="paper-desk-form" aria-label="Saved research assumptions" aria-busy={saving || c.busy} onSubmit={async event=>{
      event.preventDefault();
      const current=c.snapshot?.scanner;
      if(sending.current || unavailable || !current) return;
      const data=new FormData(event.currentTarget);
      sending.current=true;setSaving(true);setMessage("");setSaveError("");
      try {
        if(await c.saveScanner({enabled:current.enabled,intervalMinutes:current.intervalMinutes,quantity:String(data.get("quantity")),stopPercent:String(data.get("stopPercent"))}))
          setMessage("Research assumptions saved. Markets and detailed research use these values; existing checks keep their recorded inputs.");
        else setSaveError("Research assumptions were not saved. Your entered values remain available to retry; research still uses the saved values.");
      } catch {
        setSaveError("Research assumptions were not saved. Your entered values remain available to retry; research still uses the saved values.");
      } finally {sending.current=false;setSaving(false);}
    }}>
      <label>Shares to evaluate per signal<input name="quantity" type="number" min="0.0001" max="100000000" step="any" required defaultValue={scanner.quantity} disabled={unavailable}/></label>
      <label>Planned stop distance (%)<input name="stopPercent" type="number" min="0.01" max="20" step="any" required defaultValue={scanner.stopPercent} disabled={unavailable}/></label>
      <button className="quiet-button" disabled={unavailable}>{saving?"Saving assumptions…":"Save research assumptions"}</button>
    </form>
    <PaperFeedback message={message} error={c.error || c.notice || saveError}/>
  </details>;
}
