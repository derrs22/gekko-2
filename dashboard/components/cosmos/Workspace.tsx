"use client";

import { useEffect, useRef, useState } from "react";
import OrbitalOverview from "./OrbitalOverview";
import ThreeUniverse from "./ThreeUniverse";
import PracticeGuide from "./PracticeGuide";
import { PaperResearch } from "./PaperResearch";
import { ResearchTimeframeSettings, StrategySettings } from "./StrategySettings";
import { ConnectionOrbit, InstrumentRing, OrbitRail } from "./OrbitControls";
import { AgentRules } from "./AgentRules";
import { PaperChat } from "./PaperChat";
import { PaperAgentMemory } from "./PaperAgentMemory";
import { PaperResearchTools } from "./PaperResearchTools";
import { PaperChartConnection } from "./PaperChartConnection";
import { PaperMarketDesk, SavedStockChart } from "./PaperMarketDesk";
import { StockResearchWorkspace } from "./StockResearchWorkspace";
import { PaperAnalysis } from "./PaperAnalysis";
import type { SessionTarget } from "./firstSession";
import { PaperDesk, PaperSetup, PaperProviderSetup, PaperOnboarding } from "./PaperDesk";
import { aiConnectionReady, PaperAIConnections, PaperAgentAIConnection, PaperConnection, PaperJournal, PaperReviews, INDICATOR_BACKEND_IDS, STRATEGY_BACKEND_IDS, usePaperConnection } from "./PaperConnection";
import {
  AgentId,
  BlackHole,
  Constellation,
  Icon,
  IconName,
} from "./Art";
import {
  AGENTS,
  DEFAULTS,
  Engine,
  EXAMPLE_TRADES,
  INDICATORS,
  Preferences,
  PROVIDERS,
  journalCsv,
  localDate,
  readPreferences,
  STRATEGIES,
  Trade,
  validTrade,
} from "./data";

type View = "universe" | "agents" | "strategies" | "markets" | "analysis" | "journal" | "connections";
type Panel =
  | { kind: "agent"; id: AgentId }
  | { kind: "appearance" | "boundaries" | "entry" | "practice" | "chat" }
  | { kind: "provider"; id: string }
  | { kind: "trade"; trade: Trade };
const NAV: { id: View; label: string }[] = [
  { id: "universe", label: "Universe" },
  { id: "agents", label: "My team" },
  { id: "strategies", label: "Strategies" },
  { id: "markets", label: "Markets & charts" },
  { id: "analysis", label: "Analysis" },
  { id: "journal", label: "Journal" },
  { id: "connections", label: "Connections" },
];
const TITLES: Record<View, { title: string; sub: string }> = {
  universe: {
    title: "Endless possibilities.",
    sub: "Your universe. Your rules.",
  },
  agents: {
    title: "A team that thinks your way.",
    sub: "Five perspectives. You choose how each one works.",
  },
  strategies: {
    title: "Find your own approach.",
    sub: "Choose the ideas and indicators that shape your research.",
  },
  markets: {
    title: "Your market, in focus.",
    sub: "Your price chart and watchlist. Account results live in Analysis.",
  },
  analysis: {title:"Evidence, in perspective.",sub:"Your performance, technical checks and Owl’s news sources."},
  journal: {
    title: "Every decision has a story.",
    sub: "Your trades, their sources, and what you learned.",
  },
  connections: {
    title: "Bring your world together.",
    sub: "Your tools. Your accounts. Your choice.",
  },
};
const HOSTED_DEMO = process.env.NEXT_PUBLIC_GEKKO_DEMO === "1";
const DOWNLOAD = "/downloads/gekko2-paper-beta.zip";
const SOURCE_URL = process.env.NEXT_PUBLIC_GEKKO_SOURCE_URL;
const VISIBLE_NAV = HOSTED_DEMO
  ? NAV.filter(item => ["universe", "agents", "strategies", "connections"].includes(item.id))
  : NAV;

function Toggle({
  label,
  checked,
  onChange,
  description,
}: {
  label: string;
  checked: boolean;
  onChange: () => void;
  description?: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={onChange}
      className="setting-switch"
    >
      <span>
        <strong>{label}</strong>
        {description && <small>{description}</small>}
      </span>
      <span className="switch-track">
        <span />
      </span>
    </button>
  );
}
function Dialog({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    el?.showModal();
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      el?.close();
      document.body.style.overflow = previous;
    };
  }, []);
  return (
    <dialog
      ref={ref}
      className="cosmos-dialog"
      aria-labelledby="dialog-title"
      onCancel={close}
      onKeyDown={(event) => {
        if (event.key !== "Tab") return;
        const targets = Array.from(event.currentTarget.querySelectorAll<HTMLElement>("a[href],button,input,textarea,select,summary,[tabindex]"))
          .filter((target) => target.tabIndex >= 0 && !target.matches(":disabled") && target.getClientRects().length > 0);
        const first = targets[0], last = targets[targets.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault(); last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault(); first?.focus();
        }
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          const r = e.currentTarget.getBoundingClientRect();
          if (
            e.clientX < r.left ||
            e.clientX > r.right ||
            e.clientY < r.top ||
            e.clientY > r.bottom
          )
            close();
        }
      }}
    >
      <header className="dialog-top">
        <span>Gekko 2 / Your workspace</span>
        <button
          className="icon-button"
          onClick={close}
          aria-label="Close panel"
          autoFocus
        >
          <Icon name="close" />
        </button>
      </header>
      <div className="dialog-body">
        <h2 id="dialog-title">{title}</h2>
        {children}
      </div>
    </dialog>
  );
}
export default function CosmosWorkspace() {
  const paper = usePaperConnection(!HOSTED_DEMO);
  const [journalSource, setJournalSource] = useState("Paper desk");
  const [marketDraft,setMarketDraft] = useState<{id:string;symbol:string;side:"buy"|"sell"}|null>(null);
  const [fullMarketTools,setFullMarketTools] = useState(false);
  const [researchSymbol,setResearchSymbol] = useState<string|undefined>(undefined);
  const [view, setView] = useState<View>("universe");
  const [prefs, setPrefs] = useState<Preferences>(DEFAULTS);
  const [ready, setReady] = useState(false);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [orbitAgent, setOrbitAgent] = useState<AgentId>("hawk");
  const [toast, setToast] = useState("");
  const [systemDark, setSystemDark] = useState(true);
  const [trades, setTrades] = useState<Trade[]>(EXAMPLE_TRADES);
  const [filter, setFilter] = useState("All sources");
  const [account, setAccount] = useState("Paper");
  const [query, setQuery] = useState("");
  const [strategyTab, setStrategyTab] = useState("Strategies");
  const [strategyFocus,setStrategyFocus]=useState("momentum");
  const [engine, setEngine] = useState<Engine>("Python");
  const opener = useRef<HTMLElement | null>(null);
  // SSR uses defaults; this one-time hydration synchronizes browser-only preferences.
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    try {
      const stored = localStorage.getItem("gekko2.preferences.v1");
      if (stored) setPrefs(readPreferences(JSON.parse(stored)));
      const journal = localStorage.getItem("gekko2.preview-journal.v1");
      if (journal) {
        const items = JSON.parse(journal);
        if (Array.isArray(items)) setTrades(items.filter(validTrade));
      }
    } catch {
      setToast("Saved preview could not be loaded. Defaults restored.");
    }
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    setSystemDark(media.matches);
    const changed = () => setSystemDark(media.matches);
    media.addEventListener("change", changed);
    const route = () => {
      const id = window.location.hash.slice(1).split("?")[0];
      if (VISIBLE_NAV.some((n) => n.id === id)) setView(id as View);
      else if (HOSTED_DEMO && NAV.some(n => n.id === id)) setView("connections");
    };
    route();
    window.addEventListener("hashchange", route);
    setReady(true);
    return () => {
      media.removeEventListener("change", changed);
      window.removeEventListener("hashchange", route);
    };
  }, []);
  useEffect(() => {
    if (!ready) return;
    try {
      localStorage.setItem("gekko2.preferences.v1", JSON.stringify(prefs));
    } catch {
      setToast("Browser storage is unavailable. Changes last for this visit.");
    }
  }, [prefs, ready]);
  useEffect(() => {
    if (!ready) return;
    try {
      localStorage.setItem("gekko2.preview-journal.v1", JSON.stringify(trades));
    } catch {
      setToast("Journal could not be saved locally. Export it before leaving.");
    }
  }, [trades, ready]);
  /* eslint-enable react-hooks/set-state-in-effect */
  useEffect(() => {
    if (!toast) return;
    const timeout = setTimeout(() => setToast(""), 5000);
    return () => clearTimeout(timeout);
  }, [toast]);
  function openSessionTarget(target:SessionTarget) {
    if (["research","desk","records"].includes(target)) {
      setJournalSource(target==="research"?"Research":target==="desk"?"Paper desk":"Paper workspace");
      navigate("journal");
    } else navigate(target==="limits"?"connections":target as View);
    requestAnimationFrame(()=>{
      const id={connections:"paper-connection-title",limits:"paper-setup-title",strategies:"workspace-title",agents:"workspace-title",research:"research-desk-title",desk:"paper-desk-title",records:"paper-journal-title"}[target];
      const heading=document.getElementById(id);
      heading?.scrollIntoView({block:"start",behavior:"auto"});
      heading?.focus();
    });
  }
  const firstSession=<PaperOnboarding connection={paper} onNavigate={openSessionTarget}/>;
  const theme =
    prefs.theme === "system" ? (systemDark ? "dark" : "light") : prefs.theme;
  function navigate(id: View) {
    if (HOSTED_DEMO && !VISIBLE_NAV.some(item => item.id === id)) id = "connections";
    setMarketDraft(null);
    setView(id);
    window.location.hash = id;
    setQuery("");
    requestAnimationFrame(() => {
      document.getElementById("workspace-title")?.focus({preventScroll:true});
      window.scrollTo({top:0,behavior:"instant"});
    });
  }
  function open(p: Panel) {
    opener.current = document.activeElement as HTMLElement;
    if (p.kind === "agent") setEngine(paper.snapshot
      ? paper.snapshot.choices.agents[p.id] === "manual" ? "Manual" : paper.snapshot.choices.agents[p.id] === "llm" ? "LLM" : "Python"
      : prefs.engines[p.id]);
    setPanel(p);
  }
  function close() {
    setPanel(null);
    requestAnimationFrame(() => {
      const target = opener.current?.isConnected ? opener.current : document.getElementById("workspace-title") ?? document.getElementById("workspace-content");
      target?.focus({ preventScroll: true });
    });
  }
  function patch(p: Partial<Preferences>) {
    setPrefs((old) => ({ ...old, ...p }));
  }
  async function toggleStrategy(id: string) {
    if (paper.snapshot) {
      const key = STRATEGY_BACKEND_IDS[id];
      const selected = paper.snapshot.library.selected;
      if (await paper.saveStrategies(selected.includes(key) ? selected.filter(s => s !== key) : [...selected, key])) setToast("Strategy selection saved to paper workspace.");
      return;
    }
    patch({
      strategies: prefs.strategies.includes(id)
        ? prefs.strategies.filter((s) => s !== id)
        : [...prefs.strategies, id],
    });
  }
  async function toggleIndicator(name:string) {
    if (paper.snapshot) {
      const selected = paper.snapshot.library.indicators ?? [];
      const id = INDICATOR_BACKEND_IDS[name];
      if (await paper.saveIndicators(selected.includes(id)?selected.filter(i=>i!==id):[...selected,id])) setToast("Indicator selection saved. Run fresh research to calculate evidence.");
      return;
    }
    patch({indicators:prefs.indicators.includes(name)?prefs.indicators.filter(i=>i!==name):[...prefs.indicators,name]});
  }
  function exportJournal() {
    const url = URL.createObjectURL(
      new Blob([journalCsv(filteredTrades)], {
        type: "text/csv;charset=utf-8",
      }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "gekko2-preview-journal.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setToast("Preview journal exported.");
  }
  const filteredTrades =
    account === "Live"
      ? []
      : trades.filter(
          (t) =>
            (filter === "All sources" || t.source === filter) &&
            t.symbol.toLowerCase().includes(query.toLowerCase()),
        );
  const selectedAgent =
    panel?.kind === "agent" ? AGENTS.find((a) => a.id === panel.id) : undefined;
  const selectedProvider =
    panel?.kind === "provider"
      ? PROVIDERS.find((p) => p.id === panel.id)
      : undefined;
  const title =
    selectedAgent?.name ||
    selectedProvider?.name ||
    (panel?.kind === "appearance"
      ? "Make space for yourself."
      : panel?.kind === "boundaries"
        ? "Your boundaries come first."
        : panel?.kind === "chat"
          ? "Ask your team."
        : panel?.kind === "practice"
          ? "Help me explore."
          : panel?.kind === "entry"
          ? "Record a paper trade."
          : panel?.kind === "trade"
            ? panel.trade.symbol
            : "");

  const selectedStrategies = paper.snapshot ? Object.keys(STRATEGY_BACKEND_IDS).filter(id => paper.snapshot!.library.selected.includes(STRATEGY_BACKEND_IDS[id])) : prefs.strategies;
  const selectedIndicators = paper.snapshot ? INDICATORS.filter(name=>(paper.snapshot!.library.indicators ?? []).includes(INDICATOR_BACKEND_IDS[name])) : prefs.indicators;
  const researchFrame=paper.snapshot?.library.timeframe ?? "daily";
  const researchFrameLabel=researchFrame[0].toUpperCase()+researchFrame.slice(1);
  const matchingStrategies=STRATEGIES.filter(s=>(s.name+" "+s.family).toLowerCase().includes(query.toLowerCase()));
  const inspectedStrategy=matchingStrategies.find(s=>s.id===strategyFocus) ?? matchingStrategies[0];
  return (
    <div
      className="cosmos-app orbital-app"
      data-theme={theme}
      data-view={view}
      data-selected={orbitAgent}
      data-motion={prefs.motion ? "on" : "off"}
    >
      <ThreeUniverse theme={theme} active={view === "universe"} enabled={prefs.motion} paused={!!panel} focused={view === "universe" ? orbitAgent : undefined} />
      <a href="#workspace-content" className="cosmos-skip">
        Skip to workspace
      </a>
      <header className="cosmos-navigation">
        <a className="orbital-brand" href="#universe" onClick={() => navigate("universe")} aria-label="Gekko 2 home">Gekko <span>2</span></a>
        <nav className="orbital-navigation" aria-label="Main navigation">
          {VISIBLE_NAV.map(n => <a key={n.id} href={`#${n.id}`} onClick={() => navigate(n.id)} className={`orbital-nav-link ${view === n.id ? "active" : ""}`} aria-current={view === n.id ? "page" : undefined}><span className="nav-orbit" aria-hidden="true"/><Icon name={n.id === "markets" ? "strategies" : n.id === "analysis" ? "sparkle" : n.id} size={18}/><span>{HOSTED_DEMO && n.id === "connections" ? "Download" : n.label}</span></a>)}
        </nav>
        <div className="orbital-header-actions">
          <span className={`orbital-mode${paper.error ? " needs-refresh" : ""}`}><span/>{HOSTED_DEMO ? "Web demo" : paper.snapshot ? "Paper" : "Paper preview"}</span>
          {!HOSTED_DEMO && <button className="icon-button" onClick={() => open({kind:"chat"})} aria-label="Ask your team"><Icon name="sparkle" size={18}/></button>}
          <button className="icon-button" onClick={() => open({kind:"appearance"})} aria-label="Customize appearance"><Icon name="settings" size={18}/></button>
          <button className="icon-button" onClick={() => open({kind:"boundaries"})} aria-label="Workspace boundaries"><Icon name="shield" size={18}/></button>
        </div>
      </header>
      <main id="workspace-content" className="cosmos-main" tabIndex={-1}>
        {view !== "universe" && <div className="orbital-workspace-meta"><span>{HOSTED_DEMO && view === "connections" ? "Download" : NAV.find(n => n.id === view)?.label}</span><span>{HOSTED_DEMO ? "Web demo" : paper.snapshot ? "Local paper simulator" : "Local preference preview"}</span></div>}
        {view !== "universe" && <section className="page-heading">
          <div><h1 id="workspace-title" tabIndex={-1}>{HOSTED_DEMO && view === "connections" ? "Get Gekko 2" : TITLES[view].title}</h1>
            <p>{HOSTED_DEMO && view === "connections" ? "Run the paper workspace on your own computer." : TITLES[view].sub}</p>
          </div>
        </section>}
        {paper.notice && <div className="inline-notice" role="alert"><p>{paper.notice}</p><button className="quiet-button" onClick={paper.clearNotice}>Dismiss message</button></div>}
        {view === "universe" && <OrbitalOverview connection={paper} preferences={prefs} selected={orbitAgent} paused={!!panel} hostedDemo={HOSTED_DEMO}
          onSelect={setOrbitAgent} onOpen={id => open({kind:"agent",id})} onNavigate={openSessionTarget}
          onMotion={() => patch({motion:!prefs.motion})} onBoundaries={() => open({kind:"boundaries"})} onPractice={() => open({kind:"practice"})}/>}

        {paper.snapshot && ["agents","strategies","journal"].includes(view) && <div className="compact-onboarding">{firstSession}</div>}

        {view === "markets" && <><StockResearchWorkspace connection={paper} initialSymbol={researchSymbol} onSelectSymbol={setResearchSymbol}
          renderChart={symbol=><SavedStockChart connection={paper} symbol={symbol}/>}
          openSetup={()=>navigate("connections")} openStrategies={()=>navigate("strategies")}
          openAgent={id=>open({kind:"agent",id})} openResearch={()=>openSessionTarget("research")}
          openDesk={symbol=>{setJournalSource("Paper desk");navigate("journal");if(symbol) setMarketDraft({id:crypto.randomUUID(),symbol,side:"buy"});}}/>
          <details className="paper-evidence" open={fullMarketTools} onToggle={event=>setFullMarketTools(event.currentTarget.open)}><summary>Full chart &amp; watchlist tools</summary>{fullMarketTools && <PaperMarketDesk connection={paper}
          openResearch={() => navigate("agents")}
            openDesk={(symbol,side) => {setJournalSource("Paper desk");navigate("journal");if(symbol && side) setMarketDraft({id:crypto.randomUUID(),symbol,side});}}/>}</details></>}

        {view === "analysis" && <PaperAnalysis connection={paper} openResearch={() => openSessionTarget("research")}/>}

        {view === "agents" && (
          <section className="agent-roster" aria-label="Agent workspaces">
            <div className="team-constellation">
            <svg className="team-paths" viewBox="0 0 1000 360" preserveAspectRatio="none" fill="none" aria-hidden="true"><path d="M500 170 Q250 70 130 180 M500 170 Q360 380 320 225 M500 170 Q670 30 680 120 M500 170 Q730 360 875 205"/></svg>
            {AGENTS.map((a) => (
              <button
                className={`agent-row team-${a.id}`}
                key={a.id}
                onClick={() => open({ kind: "agent", id: a.id })}
              >
                <span className="roster-art">
                    <InstrumentRing className="agent-instrument-ring"/>
                  {a.id === "gekko" ? (
                    <BlackHole />
                  ) : (
                    <Constellation animal={a.id} />
                  )}
                </span>
                <span className="roster-copy">
                  <strong>{a.name}</strong>
                  <span>{a.role}</span>
                </span>
                <span className="engine-label">{paper.snapshot
                  ? paper.snapshot.choices.agents[a.id] === "manual" ? "Manual" : paper.snapshot.choices.agents[a.id] === "llm" ? "AI" : "Python"
                  : prefs.engines[a.id] === "LLM" ? "AI" : prefs.engines[a.id]}</span>
                <Icon name="arrow" />
              </button>
            ))}
            </div>
            {!HOSTED_DEMO && <>
              <a className="quiet-button" href="#analysis" onClick={() => navigate("analysis")}>Open Analysis · performance, technical &amp; news</a>
              <PaperResearch connection={paper} openDesk={() => { setJournalSource("Paper desk"); navigate("journal"); }} />
            </>}
          </section>
        )}

        {view === "strategies" && (
          <section className="operational-content">
            <div className="toolbar">
              <OrbitRail label="Library view" items={[{id:"Strategies",label:"Techniques",icon:"strategies"},{id:"Indicators",label:"Indicators",icon:"sparkle"}]} value={strategyTab} onChange={setStrategyTab}/>
              <label className="search-label">
                <span className="sr-only">Search library</span>
                <input
                  type="search"
                  placeholder="Find your approach…"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </label>
            </div>
            <div className="library-context">
              <span>
                US equities <span>/</span> {paper.snapshot ? researchFrameLabel : "Unpaired preview"}
              </span>
              <button
                className="text-button"
                onClick={() => open({ kind: "boundaries" })}
              >
                View boundaries
              </button>
            </div>
            {strategyTab === "Strategies" ? (
              <div className="strategy-library">
                <OrbitRail className="technique-orbits" label="Inspect a technique" items={matchingStrategies.map(s=>({id:s.id,label:s.name,detail:selectedStrategies.includes(s.id)?"In your research":s.family}))} value={inspectedStrategy?.id ?? ""} onChange={setStrategyFocus}/>
                {matchingStrategies.filter(s=>s.id===inspectedStrategy?.id).map((s) => (
                  <article className="strategy-item" key={s.id}>
                    <div
                      className={`strategy-art strategy-art-${STRATEGIES.indexOf(s)}`}
                      style={
                        { "--orbit-color": theme === "light" ? s.lightColor : s.color } as React.CSSProperties
                      }
                    >
                      <span />
                      <span />
                      <i />
                    </div>
                    <div className="strategy-copy">
                      <small>{s.family}</small>
                      <h2>{s.name}</h2>
                      <p>{s.description.replaceAll("Daily",researchFrameLabel).replaceAll("daily",researchFrame).replaceAll("session","bar")} {paper.snapshot ? "Technique default; your saved parameters apply to research." : "Preview only; pair your workspace to use this technique."}</p>
                      <div className="tag-list">
                        {s.indicators.map((t) => (
                          <span key={t}>{t.replaceAll("session","bar")}</span>
                        ))}
                      </div>
                      <StrategySettings connection={paper} strategyId={STRATEGY_BACKEND_IDS[s.id]}/>
                    </div>
                    <button
                      className={`selection-button ${selectedStrategies.includes(s.id) ? "selected" : ""}`}
                      disabled={paper.busy || (!!paper.snapshot && !!paper.error)} onClick={() => toggleStrategy(s.id)}
                      aria-pressed={selectedStrategies.includes(s.id)}
                      aria-label={`${selectedStrategies.includes(s.id) ? "Remove" : "Choose"} ${s.name}`}
                    >
                      <Icon
                        name={
                          selectedStrategies.includes(s.id) ? "check" : "plus"
                        }
                      />
                      <span>
                        {selectedStrategies.includes(s.id)
                          ? "Selected for research"
                          : "Use this strategy"}
                      </span>
                    </button>
                  </article>
                ))}
                {!STRATEGIES.some((s) =>
                  (s.name + " " + s.family)
                    .toLowerCase()
                    .includes(query.toLowerCase()),
                ) && (
                  <div className="empty-state">
                    <h2>No matching strategies.</h2>
                    <p>Try a name like momentum or breakout.</p>
                  </div>
                )}
              </div>
            ) : (
              <div className="indicator-library">
                {INDICATORS.filter((i) =>
                  i.toLowerCase().includes(query.toLowerCase()),
                ).map((i, index) => (
                  <button
                    key={i}
                    className={selectedIndicators.includes(i) ? "selected" : ""}
                    aria-pressed={selectedIndicators.includes(i)}
                    disabled={paper.busy || (!!paper.snapshot && !!paper.error)} onClick={()=>toggleIndicator(i)}
                  >
                      <span className="indicator-glyph" aria-hidden="true"><InstrumentRing/>
                      {index % 2 === 0 ? "∿" : "⌁"}
                    </span>
                    <span>{i}</span>
                    <Icon
                      name={selectedIndicators.includes(i) ? "check" : "plus"}
                      size={18}
                    />
                  </button>
                ))}
                {!INDICATORS.some((i) =>
                  i.toLowerCase().includes(query.toLowerCase()),
                ) && <p>No indicators match your search.</p>}
              </div>
            )}
            {!HOSTED_DEMO && <details className="strategy-rhythm">
              <summary>Timeframe &amp; market availability <span>{paper.snapshot ? `${researchFrameLabel} saved` : "Preview"} · Shared with your chart</span></summary>
              <ResearchTimeframeSettings connection={paper}/>
            </details>}
            <p className="context-note">
              {HOSTED_DEMO ? "Choices here stay in this browser. Use the downloaded workspace to apply techniques and indicators to your data." : <>
                {paper.snapshot ? "Techniques define entry rules and save to your paper workspace." : "Technique choices are a browser preview until you pair the local workspace."}
                {" "}{paper.snapshot ? `Selected indicators calculate evidence from completed ${researchFrame} bars when you run research; they do not add or change entry rules. VWAP requires intraday data.` : "Indicator choices are browser preferences until you pair the local workspace."} Selecting a technique does not run it.
              </>}
            </p>
            {paper.error && paper.snapshot && <p className="inline-notice" role="alert">{paper.error} Refresh in Connections before retrying.</p>}
          </section>
        )}

        {view === "journal" && (
          <section className="operational-content">
            <OrbitRail className="journal-source-tabs" label="Journal data source" items={[{id:"Preview",label:"Fictional preview",icon:"universe"},{id:"Research",label:"Research",icon:"sparkle"},{id:"Paper desk",label:"Paper desk",icon:"strategies"},{id:"Paper workspace",label:"Paper records",icon:"journal"},{id:"Reviews",label:"Reviews",icon:"shield"}]} value={journalSource} onChange={setJournalSource}/>
            {journalSource === "Research" ? <PaperResearch connection={paper} openDesk={() => setJournalSource("Paper desk")} /> : journalSource === "Paper desk" ? <PaperDesk key={marketDraft?.id ?? "desk"} connection={paper} prefill={marketDraft ?? undefined}/> : journalSource === "Reviews" ? <PaperReviews connection={paper} /> : journalSource === "Paper workspace" ? <PaperJournal connection={paper} /> : <>
            <div className="toolbar">
              <div className="segmented" aria-label="Journal account">
                {["Paper", "Live"].map((a) => (
                  <button
                    key={a}
                    aria-pressed={account === a}
                    onClick={() => setAccount(a)}
                  >
                    {a}
                  </button>
                ))}
              </div>
              <div className="toolbar-buttons">
                <button
                  className="quiet-button"
                  onClick={exportJournal}
                  disabled={!filteredTrades.length}
                >
                  <Icon name="download" size={16} />
                  Export
                </button>
                <button
                  className="primary-button"
                  onClick={() => open({ kind: "entry" })}
                  disabled={account === "Live"}
                >
                  <Icon name="plus" size={17} />
                  Add record
                </button>
              </div>
            </div>
            <div className="journal-filters">
              <div className="filter-tabs" aria-label="Journal source">
                {["All sources", "Gekko", "Imported", "Broker", "Manual"].map(
                  (f) => (
                    <button
                      key={f}
                      aria-pressed={filter === f}
                      onClick={() => setFilter(f)}
                    >
                      {f}
                    </button>
                  ),
                )}
              </div>
              <input
                aria-label="Search symbols"
                type="search"
                placeholder="Search symbols"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            {filteredTrades.length ? (
              <div className="table-scroll">
                <table className="journal-table">
                  <caption className="sr-only">
                    Fictional paper preview records
                  </caption>
                  <thead>
                    <tr>
                      <th>Asset</th>
                      <th>Source</th>
                      <th>Side</th>
                      <th>Quantity</th>
                      <th>Price (USD)</th>
                      <th>Date</th>
                      <th>
                        <span className="sr-only">Details</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredTrades.map((t) => (
                      <tr key={t.id}>
                        <td>
                          <strong>{t.symbol}</strong>
                        </td>
                        <td>
                          <span
                            className={`source-dot source-${t.source.toLowerCase()}`}
                          />
                          {t.source}
                        </td>
                        <td>{t.side}</td>
                        <td>{t.qty}</td>
                        <td>{t.price.toFixed(2)}</td>
                        <td>{t.date}</td>
                        <td>
                          <button
                            className="icon-button"
                            aria-label={`View ${t.symbol} record`}
                            onClick={() => open({ kind: "trade", trade: t })}
                          >
                            <Icon name="arrow" size={17} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="empty-state">
                <Icon name="journal" size={36} />
                <h2>
                  {account === "Live"
                    ? "A clean page for live trading."
                    : "No records here yet."}
                </h2>
                <p>
                  {account === "Live"
                    ? "Live accounts are not connected. Your paper records stay separate."
                    : "Choose another source or add a manual paper record."}
                </p>
                {account !== "Live" && (
                  <button
                    className="quiet-button"
                    onClick={() => {
                      setFilter("All sources");
                      setQuery("");
                    }}
                  >
                    Clear filters
                  </button>
                )}
              </div>
            )}
            <p className="context-note">
              Example records and manual entries are local preview data. No
              orders are placed.
            </p>
            </>}
          </section>
        )}

        {view === "connections" && HOSTED_DEMO && (
          <section className="operational-content" aria-label="Download and setup">
            <div className="toolbar-buttons">
              <a className="primary-button" href={DOWNLOAD} download><Icon name="download" size={16}/>Download paper workspace</a>
              <button className="quiet-button" onClick={() => open({kind:"practice"})}>Try the browser lesson</button>
            </div>
            <p>Install Python 3.11 or newer, extract the ZIP, and open <strong>Start Gekko 2.cmd</strong> on Windows. Instructions for macOS and Linux are in the ZIP.</p>
            <p className="context-note">Use the local copy for charts with your own data, agent research and simulated orders. Your provider keys and paper records stay with that copy. The browser lesson uses fictional data.</p>
            <div className="toolbar-buttons">
              {SOURCE_URL && <a className="text-link" href={SOURCE_URL}>Source on GitHub</a>}
              <a className="text-link" href="/third-party-notices.txt">Third-party notices</a>
            </div>
          </section>
        )}
        {view === "connections" && !HOSTED_DEMO && (
          <section className="operational-content">
            <PaperConnection connection={paper} />
            <div className="section-heading"><h2>Set up once. Return to your stock.</h2><a className="primary-button" href="#markets" onClick={event=>{event.preventDefault();navigate("markets");}}>Open stock workspace</a></div>
            <p className="context-note">Start with a practice account and market data. Python agents work without AI keys. Remember your connections with Windows encryption to restore them next time.</p>
            <PaperSetup connection={paper} />
            <PaperChartConnection connection={paper}/>
            <details className="paper-evidence"><summary>Optional AI · choose each agent’s model</summary><PaperAIConnections connection={paper} openAgent={id=>open({kind:"agent",id})}/></details>
            <details className="paper-evidence"><summary>Advanced sources &amp; connection map</summary><ConnectionOrbit paired={!!paper.snapshot}/><PaperProviderSetup connection={paper}/><PaperResearchTools connection={paper}/>
            <div className="provider-list">
              {PROVIDERS.filter(p=>!["openbb","finnhub","alpaca"].includes(p.id)).map((p) => (
                <button
                  key={p.id}
                  className="provider-row"
                  onClick={() => open({ kind: "provider", id: p.id })}
                >
                  <span className={`provider-mark provider-${p.id}`}>
                    {p.mark}
                  </span>
                  <span className="provider-copy">
                    <strong>{p.name}</strong>
                    <small>{p.note}</small>
                  </span>
                  <span className="provider-type">{p.type}</span>
                  <span className="connection-state">{p.id === "finnhub" && paper.snapshot?.quoteSource.selected === "finnhub" ? "Quote source selected" : p.availability}</span>
                  <Icon name="arrow" size={19} />
                </button>
              ))}
            </div>
            </details>
            <div className="connection-note">
              <Icon name="shield" />
              <p>
                Your account permissions and provider plan apply. Gekko never
                silently selects a paid service.
              </p>
            </div>
          </section>
        )}

        <footer className="workspace-footer">
          <span>
            <span className="status-dot" />
            {HOSTED_DEMO ? "Web demo" : paper.snapshot ? "Paper workspace paired" : "Local preview"}
            <span className="footer-separator">/</span> No broker accounts connected
          </span>
          <span>Built around you.</span>
        </footer>
      </main>
      {panel && (
        <Dialog title={title} close={close}>
          {panel.kind === "practice" && <PracticeGuide hostedDemo={HOSTED_DEMO} openWorkspace={() => {close();navigate("connections");}} />}
          {panel.kind === "chat" && <PaperChat connection={paper}/>}
          {selectedAgent && (
            <>
              <div className="dialog-agent-art">
                {selectedAgent.id === "gekko" ? (
                  <BlackHole />
                ) : (
                  <Constellation animal={selectedAgent.id} />
                )}
              </div>
              <p className="dialog-lead">{selectedAgent.description}</p>
              <div className="task-list">
                {selectedAgent.tasks.map((t) => (
                  <p key={t}>
                    <Icon name="check" size={16} />
                    {t}
                  </p>
                ))}
              </div>
              {!HOSTED_DEMO && <>
                <AgentRules connection={paper} agent={selectedAgent.id}/>
                <PaperAgentMemory connection={paper} agent={selectedAgent.id}/>
              </>}
              <h3>Choose a mind</h3>
              <div className="engine-options">
                {(["Python", "Manual", "LLM"] as Engine[]).map((e) => (
                  <button
                    key={e}
                    aria-pressed={engine === e}
                    onClick={() => setEngine(e)}
                  >
                    <strong>{e === "LLM" ? "AI" : e}</strong>
                    <small>
                      {e === "Python"
                        ? "Rules, no API key"
                        : e === "Manual"
                          ? "You lead the work"
                          : "Your own model"}
                    </small>
                  </button>
                ))}
              </div>
              {engine === "LLM" && !HOSTED_DEMO && (
                <PaperAgentAIConnection connection={paper} agent={selectedAgent.id} openConnections={()=>{close();navigate("connections");}}/>
              )}
              <p className="context-note">{HOSTED_DEMO ? "Use the downloaded workspace to run this agent, set rules or connect an AI model."
                : paper.snapshot ? "This choice applies to your next research run. Open My team to import data and run your team; Manual pauses the run and selected AI stages need explicit explanations."
                  : "Engine selection is a local preview preference. It does not start an agent."}</p>
              {paper.error && paper.snapshot && <p className="inline-notice" role="alert">{paper.error} Refresh in Connections before retrying.</p>}
              <button
                className="primary-button full-width"
                disabled={paper.busy || !!paper.error || (!HOSTED_DEMO && engine === "LLM" && !aiConnectionReady(paper.snapshot?.llm?.agents?.[selectedAgent.id]))}
                onClick={async () => {
                  if (paper.snapshot) {
                    if (!await paper.saveAgent(selectedAgent.id, engine === "Manual" ? "manual" : engine === "LLM" ? "llm" : "python")) return;
                    close();
                    setToast(`${selectedAgent.name} choice saved to paper workspace: ${engine === "LLM" ? "AI" : engine}.`);
                    return;
                  }
                  patch({
                    engines: { ...prefs.engines, [selectedAgent.id]: engine },
                  });
                  close();
                  setToast(
                    `${selectedAgent.name} preference saved: ${engine === "LLM" ? "AI" : engine}.`,
                  );
                }}
              >
                {paper.busy ? "Saving…" : paper.snapshot ? "Save to paper workspace" : "Save agent preference"}
              </button>
            </>
          )}
          {panel.kind === "appearance" && (
            <>
              <p className="dialog-lead">The same universe, in your light.</p>
              <div className="theme-options">
                {(["dark", "light", "system"] as const).map((t) => (
                  <button
                    key={t}
                    className={`theme-option theme-${t}`}
                    aria-pressed={prefs.theme === t}
                    onClick={() => patch({ theme: t })}
                  >
                    <span className="theme-sample">
                      <span />
                    </span>
                    <span>
                      <Icon
                        name={
                          t === "dark"
                            ? "moon"
                            : t === "light"
                              ? "sun"
                              : "system"
                        }
                        size={15}
                      />
                      {t[0].toUpperCase() + t.slice(1)}
                      {prefs.theme === t && <Icon name="check" size={15} />}
                    </span>
                  </button>
                ))}
              </div>
              <Toggle
                label="Ambient motion"
                description="A subtle movement around your universe."
                checked={prefs.motion}
                onChange={() => patch({ motion: !prefs.motion })}
              />
              <p className="context-note">
                Your device’s reduced-motion setting always takes priority.
              </p>
              <button className="primary-button full-width" onClick={close}>
                Done
              </button>
            </>
          )}
          {panel.kind === "boundaries" && (
            <>
              <p className="dialog-lead">
                Local paper research uses US equities in USD and your saved timeframe. Every simulation requires your approval. No broker is connected.
              </p>
              <div className="field-pair">
                <label>
                  Market
                  <input readOnly value="US equities"/>
                </label>
                <label>
                  Timeframe
                  <input readOnly value={paper.snapshot ? researchFrameLabel : "Pair your workspace first"}/>
                </label>
              </div>
              <a className="text-link" href="#strategies" onClick={()=>{close();navigate("strategies");}}>Choose the saved timeframe in Strategies</a>
              <p className="context-note">Human approval is required. Autonomous buying, intraday/crypto/Asia workflows and live orders are unavailable.</p>
              <p className="context-note">For bounded parameter changes, open a strategy’s saved research settings. Only submitted changes within your saved ranges can apply; no background optimizer invents changes.</p>
              <div className="inline-notice">
                <Icon name="shield" />
                <span>
                  Account limits apply to the paired paper workspace. A qualifying signal does not assess your financial needs or guarantee returns.
                </span>
              </div>
              <button
                className="primary-button full-width"
                onClick={close}
              >
                Done
              </button>
            </>
          )}
          {selectedProvider && (
            <>
              <div
                className={`provider-mark provider-${selectedProvider.id} large-mark`}
              >
                {selectedProvider.mark}
              </div>
              <p className="dialog-lead">{selectedProvider.detail}</p>
              <dl className="detail-list">
                <div>
                  <dt>Connection</dt>
                  <dd>{selectedProvider.type}</dd>
                </div>
                <div>
                  <dt>Status</dt>
                  <dd>{selectedProvider.id === "finnhub" && paper.snapshot?.quoteSource.selected === "finnhub" ? "Selected for quote requests" : selectedProvider.availability}</dd>
                </div>
                <div>
                  <dt>Account mode</dt>
                  <dd>Paper first</dd>
                </div>
              </dl>
              <div className="inline-notice">
                <Icon name="shield" />
                <span>
                  Secure account connections are the next integration step. API
                  keys cannot be entered or saved here yet.
                </span>
              </div>
              <button className="quiet-button full-width" onClick={close}>
                Back to workspace
              </button>
            </>
          )}
          {panel.kind === "entry" && (
            <EntryForm
              onSave={(trade) => {
                setTrades((old) => [trade, ...old]);
                setAccount("Paper");
                setFilter("All sources");
                setQuery("");
                close();
                setToast("Paper record saved in this browser.");
              }}
            />
          )}
          {panel.kind === "trade" && (
            <>
              <p className="dialog-lead">
                {panel.trade.note || "No note added to this record."}
              </p>
              <dl className="detail-list">
                {[
                  ["Source", panel.trade.source],
                  ["Side", panel.trade.side],
                  ["Quantity", panel.trade.qty],
                  ["Price (USD)", panel.trade.price.toFixed(2)],
                  ["Date", panel.trade.date],
                  ["Account", "Paper preview"],
                ].map(([k, v]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
              <p className="context-note">
                This record is preview data, not evidence of a broker execution.
              </p>
            </>
          )}
        </Dialog>
      )}
      <div
        className={`cosmos-toast ${toast ? "visible" : ""}`}
        role="status"
        aria-live="polite"
      >
        {toast && (
          <>
            <Icon name="check" size={17} />
            {toast}
          </>
        )}
      </div>
    </div>
  );
}

function EntryForm({ onSave }: { onSave: (trade: Trade) => void }) {
  const [error, setError] = useState("");
  return (
    <form
      className="entry-form"
      onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        const date = String(f.get("date"));
        const trade: Trade = {
          id: `manual-${crypto.randomUUID()}`,
          symbol: String(f.get("symbol")).trim().toUpperCase(),
          source: "Manual",
          side: f.get("side") === "Sell" ? "Sell" : "Buy",
          qty: Number(f.get("qty")),
          price: Number(f.get("price")),
          date,
          note: String(f.get("note")).slice(0, 1000),
        };
        if (!validTrade(trade) || !Number.isFinite(Date.parse(date))) {
          setError(
            "Use a valid symbol, date, and positive quantity and price.",
          );
          return;
        }
        onSave(trade);
      }}
    >
      <p className="dialog-lead">
        A note for your own records. This never places an order.
      </p>
      <div className="field-pair">
        <label>
          Symbol
          <input
            name="symbol"
            placeholder="AAPL"
            required
            maxLength={15}
            pattern="[A-Za-z0-9./-]+"
          />
        </label>
        <label>
          Side
          <select name="side">
            <option>Buy</option>
            <option>Sell</option>
          </select>
        </label>
      </div>
      <div className="field-pair">
        <label>
          Quantity
          <input
            name="qty"
            type="number"
            step="any"
            min="0.000001"
            required
            placeholder="2"
          />
        </label>
        <label>
          Price (USD)
          <input
            name="price"
            type="number"
            step="any"
            min="0.000001"
            required
            placeholder="100.00"
          />
        </label>
      </div>
      <label>
        Date
        <input name="date" type="date" required defaultValue={localDate()} />
      </label>
      <label>
        Your reasoning
        <textarea
          name="note"
          rows={3}
          maxLength={1000}
          placeholder="What made this worth considering?"
        />
      </label>
      {error && (
        <p role="alert" className="form-error">
          {error}
        </p>
      )}
      <button type="submit" className="primary-button full-width">
        Save paper record
      </button>
    </form>
  );
}
