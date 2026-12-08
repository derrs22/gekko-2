// Fictional teaching evidence only. Never imported by the paper API.
export const PRACTICE_CASES = {
  qualifies: { name: "A rule qualifies", close: 50, mean50: 48, mean200: 45, sessions: 200,
    reason: "The fictional close is above both example averages. A rule match is not a forecast." },
  no_signal: { name: "No signal", close: 44, mean50: 48, mean200: 45, sessions: 200,
    reason: "The fictional close is below both example averages. Waiting completes the decision." },
  missing: { name: "Missing evidence", close: 50, mean50: null, mean200: null, sessions: 20,
    reason: "Twenty example sessions cannot establish a 200-session average. Missing values are not invented." },
} as const;
export type PracticeCase = keyof typeof PRACTICE_CASES;
export function practicePlan(budget: number, riskPercent: number, scenario: PracticeCase) {
  if (!Number.isFinite(budget) || budget < 10 || budget > 1000000 ||
      !Number.isFinite(riskPercent) || riskPercent < 0.1 || riskPercent > 5 || !Object.hasOwn(PRACTICE_CASES, scenario))
    throw new RangeError("Use a fictional budget from $10 to $1,000,000 and an example risk from 0.1% to 5%.");
  const evidence = PRACTICE_CASES[scenario];
  const qualifies = evidence.mean50 !== null && evidence.mean200 !== null &&
    evidence.close > evidence.mean50 && evidence.mean50 > evidence.mean200;
  const capitalCents = Math.round(budget * 100);
  const riskCents = Math.floor(capitalCents * riskPercent / 100);
  const priceCents = evidence.close * 100;
  const stopCents = priceCents - 100; // Example $1 distance; never an automatic stop.
  const quantity = qualifies ? Math.floor(Math.min(riskCents / (100 + priceCents / 1000), capitalCents / (priceCents * 1.001))) : 0;
  const notionalCents = quantity * priceCents;
  const feeCents = Math.ceil(notionalCents / 1000); // Example 10 bps entry fee, rounded up to cents.
  return { qualifies, quantity, price: priceCents / 100, stop: stopCents / 100,
    plannedLoss: (quantity * 100 + feeCents) / 100, riskBudget: riskCents / 100, notional: notionalCents / 100,
    fee: feeCents / 100, cashAfter: (capitalCents - notionalCents - feeCents) / 100 };
}
