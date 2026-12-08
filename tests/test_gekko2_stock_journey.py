"""One stock task gathers evidence; proposal and order authority remain separate."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import sqlite3
from unittest.mock import patch

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.local_api import PaperWorkspace
from gekko2.local_history import LocalHistory
from gekko2.local_journey import StockResearch
from gekko2.paper_desk import DeskBlocked, PaperDesk
from gekko2.paper_research import PaperResearch

from tests.test_gekko2_alpaca_quotes import Transport as QuoteTransport, payload as quote_payload
from tests.test_gekko2_local_history import Transport as HistoryTransport, bars
from tests.test_gekko2_paper_research import daily_csv, ready
from tests.test_gekko2_research_tools import OpenBBMock


@pytest.fixture(autouse=True)
def no_models_orders_or_real_requests():
    with patch("gekko2.local_llm.LocalLLM.explain", side_effect=AssertionError("Unexpected AI explanation")), \
         patch("gekko2.local_chat.LocalChat.ask", side_effect=AssertionError("Unexpected chat/model request")), \
         patch("gekko2.paper_broker.PaperBroker.submit", side_effect=AssertionError("Unexpected order")), \
         patch("socket.create_connection", side_effect=AssertionError("Unexpected real provider request")):
        yield


def configured(tmp_path):
    # Existing helper creates a fake AAPL CSV window, a price and paper limits.
    state = ready(tmp_path)
    LocalHistory(state).connect({"key": "fake-alpaca-key", "secret": "fake-alpaca-secret", "freeConfirmed": True})
    return state


def request(state, *, ident="stock-task-0001", symbol="NVDA", news=False):
    return {"id": ident, "symbol": symbol, "includeNews": news, "versions": PaperResearch(state).versions()}


def history_payload(symbol="NVDA"):
    return {**bars(), "symbol": symbol}


def quote(*, age=15, action=None):
    now = datetime.now(timezone.utc)
    return QuoteTransport(quote_payload(now-timedelta(seconds=age), p="199.5"), action=action)


def prior_day_iex(state):
    class ImportClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.now(timezone.utc)-timedelta(days=1)

    data = history_payload()
    with patch("gekko2.event_store.datetime", ImportClock):
        LocalHistory(state).fetch({"version": PaperResearch(state).versions()["historyVersion"], "symbol": "NVDA", "confirmed": True},
                                 HistoryTransport(payload=data))
    return data


@contextmanager
def providers(*, history=None, latest=None, news=None):
    history = history or HistoryTransport(payload=history_payload())
    latest = latest or quote()
    news = news or OpenBBMock()
    with patch("gekko2.local_history.AlpacaHistoryTransport", return_value=history), \
         patch("gekko2.local_history.AlpacaQuoteTransport", return_value=latest), \
         patch("gekko2.research_tools.OpenBBTransport", return_value=news), \
         patch("gekko2.research_tools.openbb_available", return_value=True):
        yield history, latest, news


def assert_research_only(state):
    assert not PaperDesk(state).proposals()
    assert not PaperDesk(state).orders()
    assert not state.reviews()["items"]
    assert not state.events.load("local-ai-attempts")
    assert not state.events.load("local-llm-attempts")


def test_one_explicit_stock_task_fetches_missing_history_and_fresh_price(tmp_path):
    state = configured(tmp_path)
    body = request(state)
    with providers() as (history, latest, news):
        result = state.research_stock(body)
    completed = result["stockResearch"]
    run = result["research"]["runs"][0]
    assert completed["status"] == "complete" and completed["runId"] == body["id"]
    assert completed["symbol"] == "NVDA" and not completed["warnings"]
    assert len(history.calls) == len(latest.calls) == 1 and not news.calls
    assert run["requestedSymbol"] == "NVDA"
    assert {candidate["symbol"] for candidate in run["candidates"]} == {"NVDA"}
    assert run["candidates"][0]["status"] == "ready"
    observation = PaperDesk(state).observation("NVDA")
    assert observation.provider_id == "alpaca:iex" and str(observation.price) == "199.5"
    assert observation.effective_at == datetime.fromisoformat(latest.result["trade"]["t"])
    assert result["historySource"]["requestsToday"] == 2
    assert {window["symbol"] for window in result["research"]["windows"]} == {"AAPL", "NVDA"}
    assert_research_only(state)


def test_focused_stock_indicator_evidence_excludes_other_saved_stocks(tmp_path):
    state = configured(tmp_path)
    state.save_library({"version": 1, "selected": ["trend"], "indicators": ["sma", "atr"]})
    with providers():
        result = state.research_stock(request(state))
    run = result["research"]["runs"][0]
    assert run["requestedSymbol"] == "NVDA"
    assert [item["symbol"] for item in run["indicatorEvidence"]] == ["NVDA"]
    indicators = {item["id"]: item for item in run["indicatorEvidence"][0]["indicators"]}
    assert all(item["status"] == "calculated" for item in indicators.values())
    assert Decimal(indicators["sma"]["values"]["value"]) == Decimal("194.75")
    assert Decimal(indicators["atr"]["values"]["value"]) == Decimal("2")
    assert {window["symbol"] for window in result["research"]["windows"]} == {"AAPL", "NVDA"}
    # An unscoped watchlist check continues to include both symbols.
    watchlist = state.research_action("run", {"id": "whole-watchlist-check", "quantity": "1", "stopPercent": "2",
                                             "versions": PaperResearch(state).versions()})["research"]["runs"][0]
    assert {item["symbol"] for item in watchlist["indicatorEvidence"]} == {"AAPL", "NVDA"}
    assert_research_only(state)


def test_missing_history_without_alpaca_is_actionable_and_never_uses_another_stock(tmp_path):
    state = configured(tmp_path)
    LocalHistory(state).connect({"key": "", "secret": "", "freeConfirmed": False})
    original = PaperResearch(state).windows()
    with providers() as (history, latest, news):
        result = state.research_stock(request(state))
    assert result["stockResearch"]["status"] == "blocked"
    assert "Configure your own Alpaca chart account" in result["stockResearch"]["message"]
    assert not history.calls and not latest.calls and not news.calls
    assert PaperResearch(state).windows() == original and "NVDA" not in PaperDesk(state).quotes()
    assert not state.events.load("research:personal:runs")
    assert_research_only(state)


def test_existing_fresh_history_is_reused_and_repeated_task_makes_no_provider_calls(tmp_path):
    state = configured(tmp_path)
    body = request(state, symbol="AAPL")
    latest = QuoteTransport({**quote_payload(datetime.now(timezone.utc), p="199.5"), "symbol": "AAPL"})
    with providers(latest=latest) as (history, latest, news):
        first = state.research_stock(body)
        second = state.research_stock(body)
    assert first["stockResearch"] == second["stockResearch"]
    assert not history.calls and len(latest.calls) == 1 and not news.calls
    assert len(state.events.load("stock-research:personal")) == 2
    assert len(state.events.load("research:personal:runs")) == 1
    assert first["research"]["runs"][0]["candidates"][0]["status"] == "ready"
    assert_research_only(state)


def test_unchanged_iex_history_from_previous_day_is_checked_once_today(tmp_path):
    state = configured(tmp_path)
    data = prior_day_iex(state)
    original = PaperResearch(state).windows()["NVDA"]

    def no_sqlite_transaction_during_request():
        assert state.events._transaction.get() is None

    history = HistoryTransport(payload=data, action=no_sqlite_transaction_during_request)
    with providers(history=history) as (history, latest, _):
        first = state.research_stock(request(state))
        second = state.research_stock(request(state, ident="stock-task-0002"))
    assert first["stockResearch"]["status"] == second["stockResearch"]["status"] == "complete"
    assert len(history.calls) == 1 and len(latest.calls) == 2
    assert PaperResearch(state).windows()["NVDA"] == original
    markers = [event for event in state.events.load("stock-research:personal") if event.event_type == "STOCK_HISTORY_CHECKED"]
    assert len(markers) == 1 and markers[0].payload["symbol"] == "NVDA"
    assert markers[0].payload["status"] == "unchanged" and markers[0].payload["source"] == "alpaca:iex"
    assert markers[0].occurred_at.date() == datetime.now(timezone.utc).date()
    assert_research_only(state)


def test_todays_successful_iex_import_needs_no_second_history_read(tmp_path):
    state = configured(tmp_path)
    LocalHistory(state).fetch({"version": 1, "symbol": "NVDA", "confirmed": True}, HistoryTransport(payload=history_payload()))
    with providers() as (history, latest, _):
        first = state.research_stock(request(state))
        second = state.research_stock(request(state, ident="stock-task-0002"))
    assert first["stockResearch"]["status"] == second["stockResearch"]["status"] == "complete"
    assert not history.calls and len(latest.calls) == 2
    assert not [event for event in state.events.load("stock-research:personal") if event.event_type == "STOCK_HISTORY_CHECKED"]
    assert_research_only(state)


def test_stale_csv_is_preserved_and_requires_explicit_source_choice(tmp_path):
    state = configured(tmp_path)
    state.research_action("import_history", {"version": 1, "symbol": "AAPL", "source": "Old fictional CSV",
        "completed": True, "csv": daily_csv([100+i/2 for i in range(200)], end=datetime.now(timezone.utc)-timedelta(days=9))})
    original = PaperResearch(state).windows()["AAPL"]
    with providers() as (history, latest, news):
        result = state.research_stock(request(state, symbol="AAPL"))
    assert result["stockResearch"]["status"] == "blocked"
    assert "CSV" in result["stockResearch"]["message"] and "explicitly remove" in result["stockResearch"]["message"]
    assert not history.calls and not latest.calls and not news.calls
    assert PaperResearch(state).windows()["AAPL"] == original and original["provenance"] == "manual_csv"
    assert not [event for event in state.events.load("stock-research:personal") if event.event_type == "STOCK_HISTORY_CHECKED"]
    assert_research_only(state)


def test_fresh_csv_is_never_replaced_even_when_imported_before_today(tmp_path):
    class ImportClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.now(timezone.utc)-timedelta(days=1)

    with patch("gekko2.event_store.datetime", ImportClock):
        state = configured(tmp_path)
    original = PaperResearch(state).windows()["AAPL"]
    latest = QuoteTransport({**quote_payload(datetime.now(timezone.utc), p="199.5"), "symbol": "AAPL"})
    with providers(latest=latest) as (history, latest, _):
        result = state.research_stock(request(state, symbol="AAPL"))
    assert result["stockResearch"]["status"] == "complete" and not history.calls and len(latest.calls) == 1
    assert PaperResearch(state).windows()["AAPL"] == original
    assert_research_only(state)


def test_failed_daily_history_check_records_no_success_marker(tmp_path):
    state = configured(tmp_path)
    prior_day_iex(state)
    original = PaperResearch(state).windows()["NVDA"]
    with providers(history=HistoryTransport(status=429)) as (history, latest, _):
        result = state.research_stock(request(state))
    assert result["stockResearch"]["status"] == "blocked" and "rate_limit" in result["stockResearch"]["message"]
    assert len(history.calls) == 1 and not latest.calls
    assert not [event for event in state.events.load("stock-research:personal") if event.event_type == "STOCK_HISTORY_CHECKED"]
    assert PaperResearch(state).windows()["NVDA"] == original
    assert_research_only(state)


def test_csv_selected_while_daily_iex_refresh_is_inflight_is_preserved(tmp_path):
    state = configured(tmp_path)
    data = prior_day_iex(state)

    def select_csv():
        state.research_action("import_history", {"version": PaperResearch(state).versions()["historyVersion"],
            "symbol": "NVDA", "source": "Explicitly selected fictional CSV", "completed": True,
            "csv": daily_csv([100+i/2 for i in range(200)])})

    with providers(history=HistoryTransport(payload=data, action=select_csv)) as (history, latest, _):
        result = state.research_stock(request(state))
    assert result["stockResearch"]["status"] == "blocked" and "history source changed" in result["stockResearch"]["message"]
    assert len(history.calls) == 1 and not latest.calls
    window = PaperResearch(state).windows()["NVDA"]
    assert window["provenance"] == "manual_csv" and window["source"] == "Explicitly selected fictional CSV"
    assert not [event for event in state.events.load("stock-research:personal") if event.event_type == "STOCK_HISTORY_CHECKED"]
    assert_research_only(state)


def test_same_trade_can_be_fetched_by_a_new_explicit_task_without_duplicate_identity_failure(tmp_path):
    state = configured(tmp_path)
    latest = QuoteTransport({**quote_payload(datetime.now(timezone.utc), p="199.5"), "symbol": "AAPL"})
    with providers(latest=latest):
        state.research_stock(request(state, symbol="AAPL"))
        result = state.research_stock(request(state, ident="stock-task-0002", symbol="AAPL"))
    assert result["stockResearch"]["status"] == "complete" and len(latest.calls) == 2
    assert len(state.events.load("research:personal:runs")) == 2
    assert_research_only(state)


def test_market_closed_latest_trade_allows_historical_checks_but_not_proposal(tmp_path):
    state = configured(tmp_path)
    with providers(latest=quote(age=86400)) as (history, latest, news):
        result = state.research_stock(request(state))
    completed = result["stockResearch"]
    run = result["research"]["runs"][0]
    assert completed["status"] == "complete" and completed["warnings"]
    assert "market may be closed" in completed["warnings"][0]
    assert run["candidates"][0]["status"] == "blocked"
    assert "observation" in run["candidates"][0]["reason"]
    assert "NVDA" not in PaperDesk(state).quotes()
    with pytest.raises(DeskBlocked, match="ready"):
        state.research_action("promote", {"runId": run["id"], "candidateId": run["candidates"][0]["id"]})
    assert len(history.calls) == len(latest.calls) == 1 and not news.calls
    assert_research_only(state)


def test_existing_stale_price_is_not_relabelled_fresh_when_provider_has_no_current_trade(tmp_path):
    state = configured(tmp_path)
    old = datetime.now(timezone.utc)-timedelta(minutes=10)
    state.events.append("desk:personal:quotes", "MANUAL_OBSERVATION_RECORDED", {
        "id": "old-price", "symbol": "NVDA", "price": "199.5", "provider": "manual",
        "effectiveAt": old.isoformat(), "observedAt": old.isoformat()}, "old-quote-fixture")
    with providers(latest=quote(age=86400)):
        result = state.research_stock(request(state))
    candidate = result["research"]["runs"][0]["candidates"][0]
    assert candidate["status"] == "blocked" and "stale" in candidate["reason"]
    assert PaperDesk(state).quotes()["NVDA"]["effectiveAt"] == old.isoformat()
    assert_research_only(state)


@pytest.mark.parametrize("include_news", [False, True])
def test_optional_news_only_fetches_when_checked_and_reuses_task_identity(tmp_path, include_news):
    state = configured(tmp_path)
    body = request(state, news=include_news)
    with providers() as (_, _, news):
        result = state.research_stock(body)
        state.research_stock(body)
    assert news.calls == (["NVDA"] if include_news else [])
    evidence = result["research"]["runs"][0]["researchToolEvidence"]["items"]
    assert bool(evidence) is include_news
    if include_news:
        assert evidence[0]["source"] == "openbb:nasdaq" and evidence[0]["symbol"] == "NVDA"
    assert_research_only(state)


def test_unavailable_optional_news_is_a_visible_warning_and_does_not_discard_price_research(tmp_path):
    state = configured(tmp_path)
    with providers() as (_, _, news), patch("gekko2.research_tools.openbb_available", return_value=False):
        result = state.research_stock(request(state, news=True))
    assert result["stockResearch"]["status"] == "complete"
    assert "Owl needs" in result["stockResearch"]["warnings"][0] and not news.calls
    assert result["research"]["runs"][0]["candidates"][0]["status"] == "ready"
    assert_research_only(state)


def test_permission_and_changed_initial_versions_block_before_provider_calls(tmp_path):
    state = configured(tmp_path)
    body = request(state)
    state.members.grant(state.actor, state.workspace, "reader", WorkspaceRole.VIEWER)
    owner = state.actor
    state.actor = ActorContext("reader")
    with providers() as (history, latest, news):
        with pytest.raises(AuthorizationError):
            state.research_stock(body)
        state.actor = owner
        stale = {**body, "versions": {**body["versions"], "settingsVersion": 100}}
        with pytest.raises(DeskBlocked, match="settings changed"):
            state.research_stock(stale)
    assert not history.calls and not latest.calls and not news.calls
    assert not state.events.load("stock-research:personal")
    assert_research_only(state)


def test_missing_setup_is_actionable_and_makes_no_provider_request(tmp_path):
    state = PaperWorkspace(tmp_path / "new.db")
    with providers() as (history, latest, news):
        with pytest.raises(DeskBlocked, match="paper account limits"):
            state.research_stock(request(state))
        state.desk_action("configure", {"version": 0, "capital": "500", "tradeRisk": "1", "portfolioRisk": "5", "exposure": "100", "feeBps": "10"})
        with pytest.raises(DeskBlocked, match="Choose a strategy"):
            state.research_stock(request(state))
    assert not history.calls and not latest.calls and not news.calls
    assert not state.events.load("stock-research:personal")
    assert_research_only(state)


def test_failed_history_task_is_recorded_and_never_retries_on_duplicate_submission(tmp_path):
    state = configured(tmp_path)
    body = request(state)
    with providers(history=HistoryTransport(status=429)) as (history, latest, news):
        first = state.research_stock(body)
        second = state.research_stock(body)
    assert first["stockResearch"]["status"] == "blocked"
    assert "rate_limit" in first["stockResearch"]["message"]
    assert first["stockResearch"] == second["stockResearch"]
    assert len(history.calls) == 1 and not latest.calls and not news.calls
    assert len(state.events.load("stock-research:personal")) == 2
    assert not state.events.load("research:personal:runs")
    assert_research_only(state)


@pytest.mark.parametrize("stage", ["history", "price"])
def test_midflight_rule_change_blocks_result_and_never_records_a_proposal(tmp_path, stage):
    state = configured(tmp_path)

    def change_rules():
        state.save_library({"version": state.library()["version"], "selected": ["mean_reversion"]})

    history = HistoryTransport(payload=history_payload(), action=change_rules if stage == "history" else None)
    latest = quote(action=change_rules if stage == "price" else None)
    with providers(history=history, latest=latest):
        result = state.research_stock(request(state))
    assert result["stockResearch"]["status"] == "blocked"
    assert "changed during research" in result["stockResearch"]["message"]
    assert not result["research"]["runs"] and "NVDA" not in PaperDesk(state).quotes()
    assert len(history.calls) == 1
    assert len(latest.calls) == (0 if stage == "history" else 1)
    assert_research_only(state)


def test_midflight_permission_revocation_discards_response(tmp_path):
    state = configured(tmp_path)

    def revoke():
        state.members.grant(state.actor, state.workspace, "reader", WorkspaceRole.VIEWER)
        state.actor = ActorContext("reader")

    with providers(history=HistoryTransport(payload=history_payload(), action=revoke)) as (history, latest, news):
        with pytest.raises(AuthorizationError):
            state.research_stock(request(state))
    assert len(history.calls) == 1 and not latest.calls and not news.calls
    assert "NVDA" not in PaperResearch(state).windows() and not PaperDesk(state).quotes().get("NVDA")
    assert not state.events.load("research:personal:runs")
    assert_research_only(state)


@pytest.mark.parametrize("stage", ["history", "price"])
def test_revoked_alpaca_connection_discards_inflight_evidence(tmp_path, stage):
    state = configured(tmp_path)

    def disconnect():
        LocalHistory(state).connect({"key": "", "secret": "", "freeConfirmed": False})

    history = HistoryTransport(payload=history_payload(), action=disconnect if stage == "history" else None)
    latest = quote(action=disconnect if stage == "price" else None)
    with providers(history=history, latest=latest):
        result = state.research_stock(request(state))
    assert "NVDA" not in PaperDesk(state).quotes()
    if stage == "history":
        assert result["stockResearch"]["status"] == "blocked" and not latest.calls
        assert "NVDA" not in PaperResearch(state).windows()
    else:
        assert result["stockResearch"]["status"] == "complete" and result["stockResearch"]["warnings"]
        assert "configuration changed" in result["stockResearch"]["warnings"][0]
        assert result["research"]["runs"][0]["candidates"][0]["status"] == "blocked"
    assert_research_only(state)


def test_request_identity_cannot_be_reused_for_a_different_stock_or_options(tmp_path):
    state = configured(tmp_path)
    body = request(state)
    with providers() as (history, latest, news):
        state.research_stock(body)
        with pytest.raises(DeskBlocked, match="identity was reused"):
            state.research_stock({**body, "symbol": "MSFT"})
        with pytest.raises(DeskBlocked, match="identity was reused"):
            state.research_stock({**body, "includeNews": True})
    assert len(history.calls) == len(latest.calls) == 1 and not news.calls
    assert_research_only(state)


def test_tampered_task_journal_blocks_before_another_provider_request(tmp_path):
    state = configured(tmp_path)
    with providers():
        state.research_stock(request(state))
    with sqlite3.connect(state.events.path) as connection:
        connection.execute("UPDATE events SET payload_json=? WHERE stream_id=? AND stream_version=1",
                           (json.dumps({"tampered": True}), "stock-research:personal"))
    with providers() as (history, latest, news):
        with pytest.raises(DeskBlocked, match="audit"):
            state.research_stock(request(state, ident="stock-task-0002"))
    assert not history.calls and not latest.calls and not news.calls
    assert len(state.events.load("research:personal:runs")) == 1
    assert_research_only(state)


def test_task_journal_tampered_during_price_request_discards_response_and_research(tmp_path):
    state = configured(tmp_path)

    def tamper_started_task():
        with sqlite3.connect(state.events.path) as connection:
            connection.execute("UPDATE events SET payload_json=? WHERE stream_id=? AND stream_version=1",
                               (json.dumps({"tampered": True}), "stock-research:personal"))

    with providers(latest=quote(action=tamper_started_task)) as (history, latest, news):
        with pytest.raises(DeskBlocked, match="audit"):
            state.research_stock(request(state))
    assert len(history.calls) == len(latest.calls) == 1 and not news.calls
    assert "NVDA" not in PaperDesk(state).quotes()
    assert not state.events.load("research:personal:runs")
    assert_research_only(state)


def test_targeted_rotation_still_ranks_against_the_complete_watchlist(tmp_path):
    state = configured(tmp_path)
    # Match provider/date coverage for both symbols so ranking is meaningful.
    LocalHistory(state).fetch({"version": 1, "symbol": "AAPL", "confirmed": True},
                             HistoryTransport(payload=history_payload("AAPL")))
    with providers():
        state.research_stock(request(state))
    state.save_library({"version": 1, "selected": ["rotation"],
                        "parameters": {**state.library()["parameters"], "rotation": {"lookback": 60, "selection_count": 1}}})
    with providers():
        result = state.research_stock(request(state, ident="stock-task-0002"))
    run = result["research"]["runs"][0]
    assert len(run["candidates"]) == 1 and run["candidates"][0]["symbol"] == "NVDA"
    assert "rank 2 of 2" in run["candidates"][0]["explanation"]
    assert run["candidates"][0]["status"] == "no_signal"
    assert_research_only(state)
