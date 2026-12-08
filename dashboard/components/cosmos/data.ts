import type { AgentId } from "./Art";

export const AGENTS: {
  id: AgentId;
  name: string;
  role: string;
  description: string;
  tasks: string[];
}[] = [
  {
    id: "gekko",
    name: "Gekko",
    role: "Your coordinator",
    description:
      "A single place to bring every perspective together. You set the direction. Gekko connects the work.",
    tasks: [
      "Bring agent findings together",
      "Route decisions for your approval",
      "Keep every decision in your journal",
    ],
  },
  {
    id: "hawk",
    name: "Hawk",
    role: "Find the opportunity",
    description:
      "A wider view of your markets. Hawk screens your universe against the conditions you choose.",
    tasks: [
      "Check your imported daily watchlist",
      "Rank candidates against your rules",
      "Pass opportunities to your team",
    ],
  },
  {
    id: "owl",
    name: "Owl",
    role: "See the whole story",
    description:
      "Context before conviction. Owl checks the research and the freshness of the evidence behind an idea.",
    tasks: [
      "Review imported data quality and gaps",
      "Check sources and timestamps",
      "Flag missing or conflicting evidence",
    ],
  },
  {
    id: "beaver",
    name: "Beaver",
    role: "Protect your boundaries",
    description:
      "Every idea meets your limits. Beaver makes risk and portfolio impact clear before a decision.",
    tasks: [
      "Check position sizing and exposure",
      "Explain risk and portfolio impact",
      "Block ideas outside your limits",
    ],
  },
  {
    id: "octopus",
    name: "Octopus",
    role: "Explore what works",
    description:
      "Choose a supported preset, inspect its evidence and review your submitted changes within saved boundaries.",
    tasks: [
      "Explain supported preset rules",
      "Compare research evidence",
      "Review your submitted parameter changes",
    ],
  },
];
export const STRATEGIES = [
  {
    id: "momentum",
    name: "Momentum",
    family: "Trend following",
    description: "Daily close above the 50-session average, above the 200-session average.",
    indicators: ["SMA 50", "SMA 200"],
    color: "#9bafff",
    lightColor: "#5543bb",
  },
  {
    id: "reversion",
    name: "Mean reversion",
    family: "Pullback",
    description: "Daily close more than two population standard deviations below its 20-session mean.",
    indicators: ["20-session mean", "Z-score"],
    color: "#80c5cc",
    lightColor: "#16757c",
  },
  {
    id: "breakout",
    name: "Breakout",
    family: "Range expansion",
    description: "Close above the prior 20 closes with at least 1.5 times their average volume.",
    indicators: ["20-close high", "Volume SMA"],
    color: "#e3b58c",
    lightColor: "#956021",
  },
  {
    id: "rotation",
    name: "Relative strength",
    family: "Rotation",
    description: "Rank your aligned daily watchlist by 60-session return. Positive returns in the top five qualify for review.",
    indicators: ["ROC", "SMA"],
    color: "#bca4d9",
    lightColor: "#7c4397",
  },
];
export const INDICATORS = [
  "SMA",
  "EMA",
  "RSI",
  "MACD",
  "Bollinger bands",
  "ATR",
  "ADX",
  "Stochastic",
  "OBV",
  "VWAP",
  "ROC",
  "Volume SMA",
  "Supertrend",
  "Ichimoku",
];
export const PROVIDERS = [
  { id:"openbb", name:"OpenBB", mark:"OB", type:"Market data", note:"Future integration", availability:"Unavailable",
    detail:"OpenBB is not connected in this release. Use owned daily CSV data or the optional Alpaca history path." },
  { id:"finnhub", name:"Finnhub", mark:"fh", type:"Quote data", note:"Optional US quotes only", availability:"Setup required",
    detail:"Optional quote requests use your own server key and free-plan confirmation. No news/fundamentals integration or broker orders. Real-provider verification is pending." },
  { id:"alpaca", name:"Alpaca", mark:"a", type:"Daily data", note:"Optional IEX stock history only", availability:"Setup required",
    detail:"Configure your own free-plan data keys in the local bridge, then fetch daily IEX history in Research. Broker and crypto connections are unavailable. IEX is not consolidated market volume; real-provider verification is pending." },
  { id:"tradingview", name:"TradingView", mark:"TV", type:"Signals", note:"Future alert integration", availability:"Unavailable",
    detail:"TradingView alerts are not received by this local release. There is no active webhook-to-proposal connection." },
  { id:"moomoo", name:"Moomoo", mark:"m", type:"Broker", note:"Future broker integration", availability:"Unavailable",
    detail:"No Moomoo or OpenD account is connected. The current paper simulator does not send broker orders." },
];
export type Engine = "Python" | "Manual" | "LLM";
export type Preferences = {
  theme: "dark" | "light" | "system";
  motion: boolean;
  approval: boolean;
  adapt: boolean;
  engines: Record<AgentId, Engine>;
  strategies: string[];
  indicators: string[];
  market: string;
  timeframe: string;
};
export const DEFAULTS: Preferences = {
  theme: "dark",
  motion: true,
  approval: true,
  adapt: true,
  engines: {
    gekko: "Python",
    hawk: "Python",
    owl: "Manual",
    beaver: "Python",
    octopus: "Python",
  },
  strategies: ["momentum", "reversion"],
  indicators: ["EMA", "RSI", "ATR"],
  market: "US equities",
  timeframe: "Daily",
};
export type Trade = {
  id: string;
  symbol: string;
  source: "Gekko" | "Imported" | "Broker" | "Manual";
  side: "Buy" | "Sell";
  qty: number;
  price: number;
  date: string;
  note: string;
};
export const EXAMPLE_TRADES: Trade[] = [
  {
    id: "example-1",
    symbol: "AAPL",
    source: "Gekko",
    side: "Buy",
    qty: 2,
    price: 218.4,
    date: "2026-09-25",
    note: "Example momentum entry. Price is fictional.",
  },
  {
    id: "example-2",
    symbol: "NVDA",
    source: "Imported",
    side: "Buy",
    qty: 3,
    price: 125.6,
    date: "2026-09-24",
    note: "Example imported record. Price is fictional.",
  },
  {
    id: "example-3",
    symbol: "MSFT",
    source: "Broker",
    side: "Sell",
    qty: 1,
    price: 432.1,
    date: "2026-09-23",
    note: "Example broker record. No broker is connected.",
  },
];

export function readPreferences(value: unknown): Preferences {
  const p =
    value && typeof value === "object" ? (value as Partial<Preferences>) : {};
  const engines = { ...DEFAULTS.engines };
  for (const id of Object.keys(engines) as AgentId[])
    if (p.engines?.[id] === "Manual" || p.engines?.[id] === "Python")
      engines[id] = p.engines[id];
  return {
    ...DEFAULTS,
    theme: ["dark", "light", "system"].includes(String(p.theme))
      ? p.theme!
      : DEFAULTS.theme,
    motion: typeof p.motion === "boolean" ? p.motion : true,
    approval: true,
    adapt: typeof p.adapt === "boolean" ? p.adapt : true,
    engines,
    strategies: Array.isArray(p.strategies)
      ? p.strategies.filter((id) => STRATEGIES.some((s) => s.id === id))
      : DEFAULTS.strategies,
    indicators: Array.isArray(p.indicators)
      ? p.indicators.filter((id) => INDICATORS.includes(id))
      : DEFAULTS.indicators,
    market: DEFAULTS.market,
    timeframe: DEFAULTS.timeframe,
  };
}
export function validTrade(t: unknown): t is Trade {
  if (!t || typeof t !== "object") return false;
  const v = t as Trade;
  return (
    typeof v.id === "string" &&
    v.id.length > 0 &&
    typeof v.symbol === "string" &&
    /^[A-Z0-9.\/-]{1,15}$/.test(v.symbol) &&
    ["Gekko", "Imported", "Broker", "Manual"].includes(v.source) &&
    ["Buy", "Sell"].includes(v.side) &&
    Number.isFinite(v.qty) &&
    v.qty > 0 &&
    Number.isFinite(v.price) &&
    v.price > 0 &&
    typeof v.date === "string" &&
    /^\d{4}-\d{2}-\d{2}$/.test(v.date) &&
    Number.isFinite(Date.parse(v.date)) &&
    new Date(v.date).toISOString().slice(0, 10) === v.date &&
    typeof v.note === "string" &&
    v.note.length <= 1000
  );
}

export function journalCsv(trades: Trade[]): string {
  const rows: (string | number)[][] = [
    ["Symbol", "Source", "Side", "Quantity", "Price", "Date", "Note"],
    ...trades.map((t) => [
      t.symbol,
      t.source,
      t.side,
      t.qty,
      t.price,
      t.date,
      t.note,
    ]),
  ];
  return rows.map((row) => row.map(csvCell).join(",")).join("\r\n");
}

export function localDate(date = new Date()): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

export const csvCell = (value: string | number) =>
  `"${String(value)
      .replace(/^[\s]*[=+@-]/, "'$&")
      .replaceAll('"', '""')}"`;
