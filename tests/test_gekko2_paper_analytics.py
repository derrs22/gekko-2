from datetime import datetime, timedelta, timezone
from decimal import Decimal
import sqlite3
from unittest.mock import patch

import pytest

from gekko2.access_control import ActorContext, AuthorizationError
from gekko2.local_api import PaperWorkspace
from gekko2.paper_analytics import PaperAnalytics
from gekko2.paper_desk import DeskBlocked


def ready(tmp_path):
    owner = PaperWorkspace(tmp_path / "analytics.db")
    owner.desk_action("configure", {"version": 0, "capital": "10000", "tradeRisk": "1",
                                  "portfolioRisk": "5", "exposure": "100", "feeBps": "10"})
    owner.save_library({"version": 0, "selected": ["trend"]})
    return owner


def quote(owner, price="100", symbol="AAPL"):
    owner.desk_action("observe", {"symbol": symbol, "price": price,
                                 "effectiveAt": datetime.now(timezone.utc).isoformat()})


def trade(owner, quantity="10", side="buy"):
    desk = owner.snapshot()["desk"]
    proposal = owner.desk_action("prepare", {"strategyId": "trend", "symbol": "AAPL", "side": side,
        "quantity": quantity, "stopPrice": "95", "summary": "Fictional paper accounting check.",
        "settingsVersion": desk["settings"]["version"], "libraryVersion": owner.library()["version"]})["desk"]["proposals"][0]
    owner.decide_review({"id": proposal["id"], "version": owner.reviews()["version"], "decision": "approved"})
    owner.desk_action("execute", {"id": proposal["id"]})
    return proposal


def test_fifo_partial_exit_fees_marks_and_restart(tmp_path):
    owner = ready(tmp_path)
    quote(owner)
    trade(owner)
    bought = PaperAnalytics(owner).snapshot()
    assert Decimal(bought["cash"]) == 8999
    assert Decimal(bought["equity"]) == 9999
    assert Decimal(bought["positions"][0]["costBasis"]) == 1001
    assert Decimal(bought["unrealizedPnl"]) == -1
    assert bought["winRate"] is None and bought["closedTrades"] == 0
    quote(owner, "110")
    trade(owner, "4", "sell")
    partial = PaperAnalytics(owner).snapshot()
    assert Decimal(partial["cash"]) == Decimal("9438.56")
    assert Decimal(partial["realizedPnl"]) == Decimal("39.16")
    assert Decimal(partial["unrealizedPnl"]) == Decimal("59.4")
    assert Decimal(partial["netPnl"]) == Decimal("98.56")
    assert Decimal(partial["fees"]) == Decimal("1.44")
    assert partial["closedTrades"] == 1 and Decimal(partial["winRate"]) == 100
    assert Decimal(partial["positions"][0]["quantity"]) == 6
    assert Decimal(partial["positions"][0]["costBasis"]) == Decimal("600.6")
    restored = PaperAnalytics(PaperWorkspace(tmp_path / "analytics.db")).snapshot()
    for key in partial:
        if key != "coverage":
            assert restored[key] == partial[key]
    quote(owner, "90")
    trade(owner, "6", "sell")
    final = PaperAnalytics(owner).snapshot()
    assert final["positions"] == []
    assert final["closedTrades"] == 2 and Decimal(final["winRate"]) == 50
    assert Decimal(final["cash"]) == Decimal("9978.02")
    assert Decimal(final["realizedPnl"]) == Decimal("-21.98")
    assert Decimal(final["fees"]) == Decimal("1.98")
    assert Decimal(final["unrealizedPnl"]) == 0
    assert Decimal(final["maxDrawdownPercent"]) > 1


def test_history_never_uses_a_quote_that_arrived_later_and_stale_marks_are_not_zero(tmp_path):
    owner = ready(tmp_path)
    quote(owner)
    trade(owner)
    before = PaperAnalytics(owner).snapshot()
    quote(owner, "120")
    after = PaperAnalytics(owner).snapshot()
    assert after["curve"][:len(before["curve"])] == before["curve"]
    assert Decimal(after["curve"][-1]["equity"]) == 10199
    with patch("gekko2.paper_analytics.datetime") as clock:
        clock.now.return_value = datetime.now(timezone.utc) + timedelta(minutes=6)
        clock.fromisoformat.side_effect = datetime.fromisoformat
        stale = PaperAnalytics(owner).snapshot()
    assert stale["equity"] is None and stale["netPnl"] is None
    assert stale["unrealizedPnl"] is None
    assert stale["positions"][0]["stale"]
    assert stale["positions"][0]["mark"] == "120"
    assert stale["positions"][0]["marketValue"] is None
    assert stale["curve"] == after["curve"]
    assert not stale["coverage"]["complete"]
    assert Decimal(stale["cash"]) == 8999


def test_fifo_across_two_entries_and_partial_exit_matches_cash_account(tmp_path):
    owner = ready(tmp_path)
    owner.desk_action("configure", {"version": 1, "capital": "10000", "tradeRisk": "100",
                                  "portfolioRisk": "100", "exposure": "100", "feeBps": "10"})
    quote(owner)
    trade(owner)
    quote(owner, "110")
    trade(owner)
    quote(owner, "120")
    trade(owner, "12", "sell")
    result = PaperAnalytics(owner).snapshot()
    assert Decimal(result["realizedPnl"]) == Decimal("217.34")
    assert Decimal(result["positions"][0]["costBasis"]) == Decimal("880.88")
    assert Decimal(result["unrealizedPnl"]) == Decimal("79.12")
    assert Decimal(result["netPnl"]) == Decimal("296.46")
    account = owner.snapshot()["desk"]["account"]
    for field in ("cash", "fees", "equity"):
        assert Decimal(result[field]) == Decimal(account[field])


def test_missing_historical_mark_omits_sample_and_future_quote_cannot_fill_gap(tmp_path):
    owner = ready(tmp_path)
    quote(owner)
    proposal = trade(owner)
    # Append a valid later fill while the only stored mark has become stale.
    events = owner.events.load(proposal["intentId"])
    # Use a second broker order with a partial real fill, then finish it later.
    submitted = dict(events[0].payload, intent_id="partial-fixture", approved_quantity="2")
    owner.events.append("partial-fixture", "ORDER_SUBMITTED", submitted, "partial-submit")
    owner.events.append("desk:personal:proposals", "PAPER_PROPOSAL_CREATED",
                        dict(proposal, id="partial-fixture", intentId="partial-fixture"), "partial-proposal")
    later = datetime.now(timezone.utc) + timedelta(minutes=6)
    owner.events.append("partial-fixture", "ORDER_PARTIALLY_FILLED", {"fill_quantity": "1", "fill_price": "100", "cumulative_quantity": "1"}, "partial-fill", occurred_at=later)
    sampled = PaperAnalytics(owner).snapshot()
    assert sampled["coverage"]["omittedPoints"] == 1
    assert Decimal(sampled["positions"][0]["quantity"]) == 11
    assert len(sampled["curve"]) >= 2
    prefix = list(sampled["curve"])
    owner.events.append("desk:personal:quotes", "MANUAL_OBSERVATION_RECORDED",
        {"id": "later-mark", "symbol": "AAPL", "price": "150", "provider": "manual",
         "effectiveAt": later.isoformat(), "observedAt": later.isoformat()}, "later-mark", occurred_at=later)
    remarked = PaperAnalytics(owner).snapshot()
    assert remarked["curve"][:len(prefix)] == prefix
    assert remarked["coverage"]["omittedPoints"] == 1
    assert Decimal(remarked["curve"][-1]["equity"]) == 10549
    assert remarked["equity"] is None  # Future quote cannot mark today's account.


def test_initial_capital_revision_is_not_profit_and_auth_audit_are_enforced(tmp_path):
    owner = ready(tmp_path)
    quote(owner)
    owner.desk_action("configure", {"version": 1, "capital": "500", "tradeRisk": "1",
                                  "portfolioRisk": "5", "exposure": "100", "feeBps": "10"})
    result = PaperAnalytics(owner).snapshot()
    assert result["netPnl"] == "0" and result["equity"] == "500"
    assert all(point["equity"] == "500" for point in result["curve"])
    owner.actor = ActorContext("stranger")
    with pytest.raises(AuthorizationError):
        PaperAnalytics(owner).snapshot()
    owner.actor = ActorContext("local-owner")
    with sqlite3.connect(tmp_path / "analytics.db") as db:
        db.execute("UPDATE events SET payload_json=replace(payload_json, '500', '501') WHERE event_type='PAPER_LIMITS_SAVED'")
    with pytest.raises(DeskBlocked, match="audit failed"):
        PaperAnalytics(owner).snapshot()
