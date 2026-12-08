"use client";

import type { KeyboardEvent } from "react";
import { AGENTS, type Preferences } from "./data";
import { BlackHole, Constellation, Icon, type AgentId } from "./Art";
import { SceneMotion, useSceneMotion } from "./SceneMotion";
import { firstSessionStep, type SessionTarget } from "./firstSession";
import { nextOrbitAgent, paperDeskStatus } from "./orbitalState";
import { usePaperClock, type Connection } from "./PaperConnection";

const ROLES: Record<AgentId, string> = { gekko: "Coordinator", hawk: "Screener", owl: "Researcher", beaver: "Risk analyst", octopus: "Strategy builder" };
const TASKS: Record<AgentId, { label: string; target: SessionTarget }> = {
  gekko: { label: "Bring your team together", target: "agents" },
  hawk: { label: "Scan your watchlist", target: "research" },
  owl: { label: "Inspect your evidence", target: "research" },
  beaver: { label: "Review your risk limits", target: "limits" },
  octopus: { label: "Shape your strategies", target: "strategies" },
};

export default function OrbitalOverview({ connection, preferences, selected, paused, hostedDemo, onSelect, onOpen, onNavigate, onMotion, onBoundaries, onPractice }: {
  connection: Connection; preferences: Preferences; selected: AgentId; paused: boolean; hostedDemo: boolean;
  onSelect: (id: AgentId) => void; onOpen: (id: AgentId) => void;
  onNavigate: (target: SessionTarget) => void; onMotion: () => void; onBoundaries: () => void; onPractice: () => void;
}) {
  const sceneRef = useSceneMotion(preferences.motion && !paused);
  const now = usePaperClock();
  const agent = AGENTS.find(a => a.id === selected)!;
  const current = connection.snapshot?.choices.agents[selected];
  const engine = current ? current === "llm" ? "AI" : current === "manual" ? "Manual" : "Python" : preferences.engines[selected] === "LLM" ? "AI" : preferences.engines[selected];
  const next = firstSessionStep(connection.snapshot, now, connection.error);
  const orderState = paperDeskStatus(connection.snapshot, now, connection.error);
  function moveFocus(event: KeyboardEvent<HTMLButtonElement>, id: AgentId) {
    const target = nextOrbitAgent(id, event.key);
    if (!target) return;
    event.preventDefault();
    onSelect(target);
    document.getElementById(`orbit-agent-${target}`)?.focus();
  }
  return <div className="orbital-overview">
    <div className="orbital-invitation">
      <h1 id="workspace-title" tabIndex={-1}>Your universe. Your rules.</h1>
      <button className="orbital-explore" onClick={onPractice}>{hostedDemo ? "Try the practice lesson" : "Help me explore"} <Icon name="arrow" size={15}/></button>
    </div>
    <section ref={sceneRef} className="universe-stage orbital-stage" aria-label="Select one of your five agents">
      <SceneMotion orbital/>
      <div className="orbit-track orbit-track-outer" aria-hidden="true"/>
      <div className="orbit-track orbit-track-inner" aria-hidden="true"/>
      {AGENTS.map(a => <button key={a.id} id={`orbit-agent-${a.id}`} type="button"
        className={`celestial-agent agent-${a.id}${selected === a.id ? " is-selected" : ""}`}
        aria-label={`Select ${a.name}, ${ROLES[a.id]}`} aria-pressed={selected === a.id} aria-controls="orbit-inspector"
        onClick={() => onSelect(a.id)} onFocus={() => onSelect(a.id)} onKeyDown={event => moveFocus(event, a.id)}>
        <span className="agent-portrait">{a.id === "gekko" ? <BlackHole/> : <Constellation animal={a.id}/>}</span>
        <span className="agent-name">{a.name}</span><span className="agent-role">{ROLES[a.id]}</span>
        <span className="agent-selection-ring" aria-hidden="true"/>
      </button>)}
      <span className="orbit-instruction">Choose a perspective</span>
    </section>
    <aside id="orbit-inspector" className="orbit-inspector" aria-label="Selected agent">
      <div className="inspector-heading" aria-live="polite" aria-atomic="true">
        <span className={`inspector-symbol symbol-${selected}`} aria-hidden="true"><Icon name={selected === "gekko" ? "universe" : selected === "beaver" ? "shield" : selected === "octopus" ? "strategies" : selected === "owl" ? "agents" : "sparkle"} size={26}/></span>
        <div><h2>{agent.name}</h2><p>{ROLES[selected]}</p></div>
      </div>
      <button className="inspector-engine" onClick={() => onOpen(selected)} aria-label={`Change ${agent.name} engine. Current engine: ${engine}`}><Icon name={engine === "Python" ? "code" : engine === "Manual" ? "user" : "sparkle"} size={18}/><span>{engine}</span><Icon name="arrow" size={14}/></button>
      <p className="inspector-task">{TASKS[selected].label}</p>
      <button className="primary-button inspector-open" onClick={() => onOpen(selected)}>Open agent <Icon name="arrow" size={17}/></button>
      {(!hostedDemo || selected === "octopus" || selected === "gekko") &&
        <button className="inspector-work" onClick={() => onNavigate(TASKS[selected].target)}>{selected === "beaver" ? "Open limits" : selected === "octopus" ? "Open strategies" : selected === "gekko" ? "Open My team" : "Open research"}</button>}
      <span className="inspector-context">{hostedDemo ? "Browser preferences" : connection.snapshot ? "Your saved workspace" : "Local preference preview"}</span>
    </aside>
    <section className="orbital-deck" aria-label="Paper workspace controls">
      <button className="deck-desk" onClick={() => hostedDemo ? onPractice() : onNavigate("desk")}><Icon name="journal" size={21}/><span>{hostedDemo ? "Practice lesson" : "Paper desk"}<small>{hostedDemo ? "Fictional data" : connection.snapshot ? "Local simulator" : "Workspace not paired"}</small></span></button>
      <button className="deck-approval" onClick={onBoundaries}><span className="approval-beacon"/>Approval required</button>
      <span className="deck-order-state">{hostedDemo ? "Paper workspace runs locally" : orderState}</span>
      <button className="deck-next" onClick={() => onNavigate(hostedDemo ? "connections" : next.target)} title={hostedDemo ? undefined : next.detail}>{hostedDemo ? "Get the paper workspace" : connection.snapshot ? next.action : "Connect your workspace"}<Icon name="arrow" size={17}/></button>
      <button className="deck-motion" role="switch" aria-checked={preferences.motion} aria-label="Ambient motion" onClick={onMotion}><Icon name={preferences.motion ? "pause" : "play"} size={16}/><span>Motion</span><span className="motion-track" aria-hidden="true"><span/></span></button>
    </section>
  </div>;
}
