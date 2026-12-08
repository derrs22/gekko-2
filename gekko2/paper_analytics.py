"""Read-only FIFO paper accounting and equity samples from observed ledger events.

This is an event-sampled account record, not a daily backtest. Quotes arriving
later never reprice an earlier sample; a missing or stale mark omits that sample.
"""
from datetime import datetime, timezone
from decimal import Decimal

from .access_control import WorkspacePermission
from .paper_desk import DeskBlocked, PaperDesk


ZERO = Decimal("0")


class PaperAnalytics:
    def __init__(self, owner):
        self.owner = owner
        self.desk = PaperDesk(owner)

    def snapshot(self):
        self.owner.require(WorkspacePermission.VIEW)
        now = datetime.now(timezone.utc)
        streams = {suffix: self.owner.audited_events(f"{self.desk.prefix}:{suffix}")
                   for suffix in ("settings", "quotes", "fees", "proposals")}
        if not streams["settings"]:
            raise DeskBlocked("Save paper account limits to begin its performance record.")
        capital = Decimal(streams["settings"][-1].payload["capital"])
        # Initial capital can be revised before the first proposal. Restart the
        # baseline at that revision instead of inventing an investment return.
        baseline = next(e for e in reversed(streams["settings"])
                        if Decimal(e.payload["capital"]) != capital) if any(
                            Decimal(e.payload["capital"]) != capital for e in streams["settings"]) else None
        start = next(e.sequence for e in streams["settings"] if e.sequence > (baseline.sequence if baseline else 0))
        events = streams["settings"] + streams["quotes"] + streams["fees"]
        orders = {}
        for proposal in streams["proposals"]:
            order_events = self.owner.audited_events(proposal.payload["intentId"])
            if order_events:
                state = self.desk.broker.state(proposal.payload["intentId"])
                if state.status.value == "unknown":
                    raise DeskBlocked("Reconcile the unknown paper order before viewing performance.")
                orders[order_events[0].stream_id] = order_events[0].payload
                events += order_events
        cash, fees, realized = capital, ZERO, ZERO
        quotes, fee_rates, lots, filled = {}, {}, {}, {}
        curve, omitted, wins, closed = [], 0, 0, 0
        sample_at = None

        def valuation(at):
            rows, values, unrealized = [], ZERO, ZERO
            complete = True
            for symbol, symbol_lots in sorted(lots.items()):
                quantity = sum((lot[0] for lot in symbol_lots), ZERO)
                if not quantity:
                    continue
                basis = sum((lot[1] for lot in symbol_lots), ZERO)
                quote = quotes.get(symbol)
                stale = not quote or not (datetime.fromisoformat(quote["observedAt"]) <= at
                    and 0 <= (at - datetime.fromisoformat(quote["effectiveAt"])).total_seconds() <= 300)
                mark = Decimal(quote["price"]) if quote else None
                value = quantity * mark if mark is not None and not stale else None
                pnl = value - basis if value is not None else None
                if value is None:
                    complete = False
                else:
                    values += value
                    unrealized += pnl
                rows.append({"symbol": symbol, "quantity": str(quantity), "costBasis": str(basis),
                             "mark": str(mark) if mark is not None else None,
                             "marketValue": str(value) if value is not None else None,
                             "unrealizedPnl": str(pnl) if pnl is not None else None, "stale": bool(stale)})
            return rows, cash + values if complete else None, unrealized if complete else None

        for event in sorted(events, key=lambda e: e.sequence):
            if event.sequence < start:
                if event.event_type in ("MANUAL_OBSERVATION_RECORDED", "PROVIDER_OBSERVATION_RECORDED"):
                    quotes[event.payload["symbol"]] = event.payload
                continue
            payload, kind = event.payload, event.event_type
            # Ingestion order is authoritative, including a backdated record.
            sample_at = max(sample_at or event.occurred_at, event.occurred_at)
            changed = False
            if kind == "PAPER_LIMITS_SAVED":
                changed = True
            elif kind in ("MANUAL_OBSERVATION_RECORDED", "PROVIDER_OBSERVATION_RECORDED"):
                quotes[payload["symbol"]] = payload
                changed = True
            elif kind == "PAPER_FEE_ASSUMPTION":
                fee_rates[payload["intentId"]] = Decimal(payload["feeRate"])
            elif kind in ("ORDER_PARTIALLY_FILLED", "ORDER_FILLED", "ORDER_RECONCILED"):
                order = orders[event.stream_id]
                old_quantity, old_value = filled.get(event.stream_id, (ZERO, ZERO))
                if kind == "ORDER_RECONCILED":
                    total_quantity = Decimal(payload["filled_quantity"])
                    total_value = total_quantity * Decimal(payload["average_fill_price"] or "0")
                    quantity, value = total_quantity - old_quantity, total_value - old_value
                    if quantity == 0:
                        if value:
                            raise DeskBlocked("A repriced reconciliation needs a verified accounting record.")
                        continue
                    price = value / quantity
                else:
                    quantity, price = Decimal(payload["fill_quantity"]), Decimal(payload["fill_price"])
                    value = quantity * price
                    total_quantity, total_value = old_quantity + quantity, old_value + value
                if quantity <= 0 or price <= 0:
                    raise DeskBlocked("Paper fills do not reconcile. Restore a verified backup.")
                filled[event.stream_id] = total_quantity, total_value
                fee = value * fee_rates.get(event.stream_id, ZERO)
                fees += fee
                symbol_lots = lots.setdefault(order["symbol"], [])
                if order["side"] == "buy":
                    cash -= value + fee
                    symbol_lots.append([quantity, value + fee])
                else:
                    remaining, basis = quantity, ZERO
                    for lot in symbol_lots:
                        used = min(lot[0], remaining)
                        if used:
                            cost = lot[1] * used / lot[0]
                            lot[0] -= used
                            lot[1] -= cost
                            remaining -= used
                            basis += cost
                    if remaining:
                        raise DeskBlocked("Paper exits exceed the available position.")
                    outcome = value - fee - basis
                    realized += outcome
                    closed += 1
                    wins += outcome > 0
                    cash += value - fee
                changed = True
            if changed:
                _, equity, _ = valuation(sample_at)
                if equity is None:
                    omitted += 1
                else:
                    curve.append({"at": sample_at.isoformat(), "equity": str(equity)})
        positions, equity, unrealized = valuation(now)
        pnl = equity - capital if equity is not None else None
        peak, drawdown = capital, ZERO
        for point in curve:
            value = Decimal(point["equity"])
            peak = max(peak, value)
            drawdown = max(drawdown, (peak - value) / peak * 100)
        return {"capital": str(capital), "cash": str(cash), "equity": str(equity) if equity is not None else None,
                "netPnl": str(pnl) if pnl is not None else None,
                "returnPercent": str(pnl / capital * 100) if pnl is not None else None,
                "fees": str(fees), "realizedPnl": str(realized),
                "unrealizedPnl": str(unrealized) if unrealized is not None else None,
                "closedTrades": closed, "winRate": str(Decimal(wins) / closed * 100) if closed else None,
                "maxDrawdownPercent": str(drawdown), "curve": curve, "positions": positions,
                "coverage": {"complete": omitted == 0 and equity is not None, "omittedPoints": omitted,
                             "sampledAt": now.isoformat(), "note": "Event samples only, not daily history. Missing or stale position marks omit samples; observed drawdown may understate losses between samples. Exit-fill win rate includes partial exits."}}
