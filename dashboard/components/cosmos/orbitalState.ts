import type { AgentId } from "./Art";
import type { Snapshot } from "./PaperConnection";
import { AGENTS } from "./data";

// Display only observed state. This never authorizes a review, submission or order.
export function paperDeskStatus(snapshot: Snapshot | null, now: number, error: string): string {
  if (error) return "Refresh required";
  if (!snapshot) return "Workspace not paired";
  const { desk } = snapshot;
  if (!desk.account) return "Account unavailable";
  const statuses = desk.proposals.map(proposal => proposal.orderStatus).filter(Boolean);
  const known = ["submitted", "acknowledged", "partially_filled", "filled", "cancelled", "rejected", "expired"];
  if (statuses.some(status => status === "unknown" || !known.includes(status!))) return "Order reconciliation required";
  if (statuses.some(status => ["submitted", "acknowledged", "partially_filled"].includes(status!))) return "Paper order in progress";
  const pending = snapshot.reviews.items.filter(review => {
    if (review.status !== "pending" || !(Date.parse(review.expiresAt) > now)) return false;
    return desk.proposals.some(proposal => proposal.id === review.id && !proposal.orderStatus &&
      proposal.settingsVersion === desk.settings.version && proposal.libraryVersion === snapshot.library.version &&
      proposal.configVersion === snapshot.configVersion);
  }).length;
  if (pending) return `${pending} awaiting review`;
  const positions = desk.account.positions.length;
  if (positions) return `${positions} open paper position${positions === 1 ? "" : "s"}`;
  if (desk.proposals.some(proposal => proposal.orderStatus === "filled")) return "Paper records ready";
  if (statuses.length) return "Paper decisions recorded";
  return "No orders yet";
}

export function nextOrbitAgent(id: AgentId, key: string): AgentId | null {
  const index = AGENTS.findIndex(agent => agent.id === id);
  if (index < 0) return null;
  if (key === "Home") return AGENTS[0].id;
  if (key === "End") return AGENTS[AGENTS.length - 1].id;
  const step = key === "ArrowRight" || key === "ArrowDown" ? 1 : key === "ArrowLeft" || key === "ArrowUp" ? -1 : 0;
  return step ? AGENTS[(index + step + AGENTS.length) % AGENTS.length].id : null;
}
