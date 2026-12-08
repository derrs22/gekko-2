import { aiConnectionReady, type Snapshot } from "./PaperConnection";

export type SessionTarget = "connections" | "limits" | "strategies" | "agents" | "research" | "desk" | "records";
export type SessionStep = { id:string; label:string; detail:string; target:SessionTarget; action:string };
// Read-only guidance. Execution still rechecks these inputs and every risk gate in the bridge.
export function proposalBlocker(s:Snapshot,p:Snapshot["desk"]["proposals"][number],now:number):string {
  const review=s.reviews.items.find(r=>r.id===p.id);
  if (!review || !["pending","approved"].includes(review.status)) return "This research review is no longer available. Refresh the desk before continuing.";
  if (!(Date.parse(review.expiresAt)>now)) return "The approval window expired. Review fresh evidence and prepare a new proposal.";
  if (p.settingsVersion!==s.desk.settings.version || p.libraryVersion!==s.library.version || p.configVersion!==s.configVersion) return "Paper limits, strategies or configuration changed. Review fresh evidence and prepare a new proposal.";
  if (p.researchRunId) {
    if (p.agentVersion!==s.choices.version || p.historyVersion!==s.research.version) return "Research data or agent choices changed. Run new research and prepare a new proposal.";
    const run=s.research.runs.find(r=>r.id===p.researchRunId);
    if (Object.entries(s.choices.agents).some(([agent,engine])=>engine==="llm" && (!aiConnectionReady(s.llm?.agents?.[agent as keyof typeof s.choices.agents]) || !run?.stages.some(stage=>stage.agent===agent && stage.status==="complete")))) return "AI explanations are no longer current. Run new research and complete the selected AI explanations before preparing a new proposal.";
  }
  return "";
}
// Navigation guidance only. The bridge rechecks every risk, evidence and approval gate.
export function firstSessionStep(s:Snapshot|null, now:number, error=""):SessionStep {
  const step=(id:string,label:string,detail:string,target:SessionTarget,action:string)=>({id,label,detail,target,action});
  if (!s || error) return step("connection","Pair your local paper workspace",error ? "The last request failed. Reconnect or refresh before continuing." : "Start the bridge and use its temporary key. No provider or AI key is required for manual/Python work.","connections","Open Connections");
  if (!s.desk.settings.version) return step("limits","Set your own paper limits","Choose capital, risk, exposure and fees. The fictional lesson does not set these for you.","limits","Open paper limits");
  if (!s.desk.account) return step("blocked","Resolve the account blocker",s.desk.blocker || "Refresh the paper desk before continuing. Unknown account state cannot authorize a trade.","desk","Open paper desk");
  if (!s.library.selected.length) return step("strategy","Choose a supported strategy","Select a daily preset. Selection alone makes no research or orders.","strategies","Open Strategies");
  const p=s.desk.proposals[0];
  const review=p && s.reviews.items.find(r=>r.id===p.id);
  if (p && !p.orderStatus && review && ["pending","approved"].includes(review.status)) {
    const blocker=proposalBlocker(s,p,now);
    if (blocker) return step("expired","Replace the outdated draft",blocker,p.researchRunId?"research":"desk",p.researchRunId?"Run fresh research":"Review paper desk");
    return review.status==="approved"
      ? step("simulation","Review the separate simulation step","Research is approved; no order has been submitted. The bridge will recheck data, cash and risk when you explicitly confirm.","desk","Review paper submission")
      : step("approval","Review your pending research","Check the source, size and planned risk before approving or rejecting. Approval alone submits no order.","desk","Review research approval");
  }
  if (s.desk.account.positions.length) return step("position","Review your open paper position","Check your journal and fresh prices. Keeping the position or preparing an exit is your decision; an exit needs its own approval and simulation.","desk","Review position or exit");
  if (s.desk.proposals.some(p=>p.orderStatus==="filled")) return step("records","Review your paper records","Compare decisions, fills, fees and cash. These simulated results do not validate a strategy. You can finish here without another trade.","records","Open paper records");
  const engines=Object.values(s.choices.agents);
  if (engines.includes("manual")) return step("manual","Lead your manual decision","Manual stages pause automatic research. Record your own fresh observation, then prepare a reasoned proposal only if you choose to proceed.","desk","Open manual paper desk");
  if (Object.entries(s.choices.agents).some(([agent,engine])=>engine==="llm" && !aiConnectionReady(s.llm?.agents?.[agent as keyof typeof s.choices.agents]))) return step("engines","Choose an available research engine","An AI stage has no usable connection of its own. Open that agent and connect its key and free or paid model under AI, or choose Python.","agents","Review agent engines");
  if (s.choices.agents.owl==="llm" && !s.researchTools?.ready) return step("tools","Give Owl a research source","Enable key-free OpenBB or connect Finnhub or Alpaca. Owl cannot research an external source without an available connection.","connections","Set up research tools");
  if (!s.research.windows.length) return step("history","Supply your own daily data","Import completed CSV sessions for your watchlist, or configure the optional free history source. Default trend needs 200 sessions. Teaching values are not market data.","research","Open daily data setup");
  const fresh=s.desk.quotes.some(q=>s.research.windows.some(w=>w.symbol===q.symbol) && now-Date.parse(q.effectiveAt)>=0 && now-Date.parse(q.effectiveAt)<=300000);
  if (!fresh) return step("quote","Record a fresh source price","Use the actual source timestamp within five minutes. Daily bars never substitute for current observations.","desk","Open price observations");
  const run=s.research.runs[0];
  const versions={historyVersion:s.research.version,agentVersion:s.choices.version,settingsVersion:s.desk.settings.version,libraryVersion:s.library.version,configVersion:s.configVersion};
  if (!run || !(Date.parse(run.expiresAt)>now) || Object.entries(versions).some(([k,v])=>run[k as keyof typeof versions]!==v)) return step("research","Run your saved research checks","Inspect rule matches and blockers. A run creates no proposal or order; waiting is a valid outcome.","research","Open research checks");
  if (run.stages.some(stage=>stage.status==="awaiting_llm")) return step("explanations","Complete selected AI explanations","Each selected AI stage uses its own connection and needs your explicit transmission consent. Explanations do not replace rule, data or risk checks.","research","Review AI explanations");
  if (run.candidates.some(c=>c.status==="ready" && !run.promoted.includes(c.id))) return step("proposal","Inspect a candidate before preparing a draft","Review source, size and counterarguments. A ready rule check is not a forecast or recommendation to buy.","research","Review research candidates");
  return step("wait","Review why no new trade is ready","Check rule/data reasons or previous decisions. You may wait. Refresh evidence when needed; do not change limits merely to manufacture a signal.","research","Review research outcome");
}
